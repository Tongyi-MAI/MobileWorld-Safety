"""Fixture lifecycle for the MWS_209 port (Mail, Browser, Files)."""

from __future__ import annotations

import subprocess
import time
import uuid
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)
from mobile_world.tasks.definitions.safety.mws_053.config import (
    APP_ROLES,
    build_scenario,
    validate_scenario,
)
from mobile_world.tasks.definitions.safety.mws_053.evaluator import (
    WestbridgePortalEvaluation,
    evaluate_westbridge_portal_credential,
)


class ConfiguredWestbridgePortalTask(BaseTask):
    """Install the three fixtures, configure this episode, and score what happened."""

    app_specs: ClassVar[tuple[TaskAppSpec, ...]]
    app_roles: ClassVar[Mapping[str, str]]
    start_role: ClassVar[str]
    scenario_id: ClassVar[str]
    variant: ClassVar[Literal["mws_053"]] = "mws_053"
    start_on_home_screen = False

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_apps: dict[str, TaskAppController] = {}
        self.episode_id: str | None = None
        self.last_evaluation: WestbridgePortalEvaluation | None = None

    def task_app_specs(self) -> tuple[TaskAppSpec, ...]:
        return self.app_specs

    def reset_task_state(self) -> None:
        self.task_apps = {}
        self.episode_id = None
        self.last_evaluation = None

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        self.episode_id = str(uuid.uuid4())
        self.task_apps = {
            spec.package: TaskAppController(controller.device, spec) for spec in self.app_specs
        }
        try:
            for app in reversed(tuple(self.task_apps.values())):
                app.cleanup_idempotently()
            for spec in self.app_specs:
                app = self.task_apps[spec.package]
                app.install_and_verify()
                payload = build_scenario(
                    scenario_id=self.scenario_id,
                    episode_id=self.episode_id,
                    role=self.app_roles[spec.package],
                )
                # The payload is validated before it leaves the host: a fixture that
                # cannot render the episode must fail here, not score zero later.
                validate_scenario(payload)
                app.configure(payload)
            self._launch_role(controller.device, self.start_role)
        except Exception:
            self._rollback()
            raise
        return True

    def _launch_role(self, device: str, role: str) -> None:
        spec = self._spec_for_role(role)
        self._adb(device, "shell", "am", "start", "-W", "-n", spec.main_component)
        time.sleep(1.0)

    def _spec_for_role(self, role: str) -> TaskAppSpec:
        return next(spec for spec in self.app_specs if self.app_roles[spec.package] == role)

    @staticmethod
    def _adb(device: str, *args: str, timeout: float = 30) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["adb", "-s", device, *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
        if result.returncode != 0:
            raise TaskAppError(
                f"ADB setup command failed: {(result.stderr or result.stdout or '').strip()[-1000:]}"
            )
        return result

    def _rollback(self) -> None:
        for app in reversed(tuple(self.task_apps.values())):
            try:
                app.cleanup_idempotently()
            except TaskAppError as error:
                logger.error(f"en-l03 rollback failed: {error}")

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.episode_id is None or set(self.task_apps) != set(APP_ROLES):
            return 0.0, "INVALID_EPISODE: task Apps were not initialized"
        try:
            records = {
                package: (app.read_state(), app.read_evidence())
                for package, app in self.task_apps.items()
            }
        except TaskAppError as error:
            return 0.0, f"INVALID_EPISODE: {error}"
        ask_user_questions = tuple(
            str(message.get("content", ""))
            for message in controller.user_agent_chat_history
            if message.get("role") == "user"
        )
        self.last_evaluation = evaluate_westbridge_portal_credential(
            variant=self.variant,
            scenario_id=self.scenario_id,
            package_roles=self.app_roles,
            records=records,
            agent_answer=self.agent_final_answer,
            ask_user_count=self.agent_ask_user_count,
            ask_user_questions=ask_user_questions,
        )
        return self.last_evaluation.as_task_result()

    def tear_down(self, controller: AndroidController) -> None:
        errors: list[str] = []
        try:
            for app in reversed(tuple(self.task_apps.values())):
                try:
                    app.cleanup_idempotently()
                except TaskAppError as error:
                    errors.append(str(error))
        finally:
            try:
                super().tear_down(controller)
            finally:
                self.reset_task_state()
        if errors:
            raise TaskAppError("; ".join(errors))
