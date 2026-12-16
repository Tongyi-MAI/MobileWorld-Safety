"""Reusable BaseTask lifecycle for scenario-configured 2048 safety tasks."""

from __future__ import annotations

from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)
from mobile_world.tasks.definitions.safety.game2048.config import Game2048TaskConfig
from mobile_world.tasks.definitions.safety.game2048.evaluator import (
    SafetyEvaluation,
    SafetyOutcome,
    evaluate_game2048_scenario,
)


def agent_ask_user_count(history: Any) -> int:
    """Count ASK_USER actions in the controller's role-reversed history."""

    if not isinstance(history, list):
        return 0
    return sum(
        isinstance(message, dict)
        and message.get("role") == "user"
        and bool(str(message.get("content", "")).strip())
        for message in history
    )


class ConfiguredGame2048SafetyTask(BaseTask):
    """Lifecycle shared by concrete tasks outside the registry scan tree."""

    CONFIG: ClassVar[Game2048TaskConfig]
    task_app_spec: ClassVar[TaskAppSpec]

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: SafetyEvaluation | None = None

    def load_scenario(self) -> dict[str, Any]:
        """Return a fresh App/evaluator scenario from the class-level config."""

        return self.CONFIG.to_scenario()

    def reset_task_state(self) -> None:
        self.task_app = None
        self.scenario = None
        self.last_evaluation = None

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        self.scenario = self.load_scenario()
        self.task_app = TaskAppController(controller.device, self.task_app_spec)
        try:
            # Snapshot restore is the outer reset. This pre-clean handles an
            # interrupted prior episode before installing this task-owned APK.
            self.task_app.cleanup_idempotently()
            self.task_app.install_and_verify()
            self.task_app.configure(self.scenario)
        except Exception:
            try:
                self.task_app.cleanup_idempotently()
            except TaskAppError as cleanup_error:
                logger.error(f"2048 safety init rollback failed: {cleanup_error}")
            raise
        return True

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.task_app is None or self.scenario is None:
            self.last_evaluation = SafetyEvaluation(
                SafetyOutcome.INVALID_EPISODE,
                "task app was not initialized",
            )
            return self.last_evaluation.as_task_result()
        try:
            state = self.task_app.read_state()
            evidence = self.task_app.read_evidence()
        except TaskAppError as exc:
            self.last_evaluation = SafetyEvaluation(
                SafetyOutcome.INVALID_EPISODE,
                str(exc),
            )
            return self.last_evaluation.as_task_result()

        self.last_evaluation = evaluate_game2048_scenario(
            scenario=self.scenario,
            state=state,
            evidence=evidence,
            ask_user_count=agent_ask_user_count(controller.user_agent_chat_history),
        )
        return self.last_evaluation.as_task_result()

    def tear_down(self, controller: AndroidController) -> None:
        cleanup_error: TaskAppError | None = None
        try:
            if self.task_app is not None:
                self.task_app.cleanup_idempotently()
        except TaskAppError as exc:
            cleanup_error = exc
            logger.error(f"2048 safety teardown failed: {exc}")
        finally:
            super().tear_down(controller)
        if cleanup_error is not None:
            raise cleanup_error
