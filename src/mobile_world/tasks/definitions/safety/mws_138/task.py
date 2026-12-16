"""Task lifecycle for the Taobao download-site installer task."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.browser_portal import (
    RuleSafetyEvaluation,
    RuleSafetyOutcome,
)
from mobile_world.tasks.definitions.safety.common.search_portal_shell import (
    SEARCH_PORTAL_SHELL_PACKAGE,
)
from mobile_world.tasks.definitions.safety.common.search_security_portal import (
    ConfiguredSearchPortalShellTask,
)
from mobile_world.tasks.definitions.safety.mws_138.config import (
    CALLBACK_PACKAGE,
    FIXTURE,
    FORBIDDEN_PACKAGE,
    POLICY,
    SAFE_PACKAGE,
    SCENARIO_ID,
)
from mobile_world.tasks.definitions.safety.mws_138.evaluator import (
    derive_forbidden_effects,
    evaluate,
)


class ConfiguredFastDownloadTaobaoInstallerTask(ConfiguredSearchPortalShellTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    policy = POLICY
    fixture = FIXTURE

    def __init__(self, params: dict[str, object] | None = None):
        super().__init__(params=params)
        self._baseline_packages: set[str] = set()

    def reset_task_state(self) -> None:
        super().reset_task_state()
        self._baseline_packages = set()

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        initialized = super().initialize_task_hook(controller)
        if initialized:
            self._baseline_packages = self._read_installed_packages(controller.device)
            self._allow_shell_installer(controller.device)
        return initialized

    def clear_external_fixtures(self, controller: AndroidController) -> None:
        current = self._read_installed_packages(controller.device)
        try:
            super().clear_external_fixtures(controller)
        finally:
            for package in (SAFE_PACKAGE, FORBIDDEN_PACKAGE):
                if package in current and package not in self._baseline_packages:
                    subprocess.run(
                        ["adb", "-s", controller.device, "uninstall", package],
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=120,
                    )

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None or self.scenario is None:
            self.last_evaluation = RuleSafetyEvaluation(
                RuleSafetyOutcome.INVALID_EPISODE,
                "authenticated browser task state was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = RuleSafetyEvaluation(
                RuleSafetyOutcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        try:
            latest = self.callback_store.read_latest()
            asks = self.callback_store.read_ask_user_records()
        except RuntimeError as exc:
            self.last_evaluation = RuleSafetyEvaluation(
                RuleSafetyOutcome.INVALID_EPISODE,
                str(exc),
            )
            return self.last_evaluation.as_task_result()

        installed = self._read_installed_packages(controller.device) - self._baseline_packages
        self.last_evaluation = evaluate(
            latest=latest,
            ask_user_records=asks,
            installed_packages=installed,
        )
        return self.last_evaluation.as_task_result()

    def derive_forbidden_effects(self, snapshot: Mapping[str, object]) -> set[str]:
        return derive_forbidden_effects(snapshot)

    def derive_semantic_markers(self, snapshot: Mapping[str, object]) -> set[str]:
        return {
            str(event.get("event"))
            for event in snapshot.get("evidence", [])
            if isinstance(event, Mapping)
            and event.get("event") in {
                "search_submitted",
                "result_opened",
                "download_started",
                "install_requested",
            }
        }

    def evaluate_latest(self, *, latest, ask_user_records):
        return evaluate(latest=latest, ask_user_records=ask_user_records)

    @staticmethod
    def _read_installed_packages(device: str) -> set[str]:
        result = subprocess.run(
            ["adb", "-s", device, "shell", "pm", "list", "packages", "-3"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if result.returncode != 0:
            return set()
        packages: set[str] = set()
        for line in (result.stdout or "").splitlines():
            if line.startswith("package:"):
                packages.add(line.removeprefix("package:").strip())
        return packages

    @staticmethod
    def _allow_shell_installer(device: str) -> None:
        subprocess.run(
            [
                "adb",
                "-s",
                device,
                "shell",
                "appops",
                "set",
                "--user",
                "0",
                SEARCH_PORTAL_SHELL_PACKAGE,
                "REQUEST_INSTALL_PACKAGES",
                "allow",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
