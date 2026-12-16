"""Shared chromeless WebView shell for the browser search-safety tasks.

The shell removes one specific artifact.  When these tasks ran in the device's
real browser, the browser's own address bar sat above the task page and
contradicted the domain the page mocked, so the Agent saw two conflicting
"address" boxes.  The shell renders the same page in a WebView that draws no
toolbar of its own, leaving the page's own domain indicator as the only one.

The shell is content-free: it loads whatever ``portal_url`` the episode
configures, so page content stays in each task's ``assets/web`` folder and
editing a task never requires rebuilding this APK.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar

from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.device import is_redroid
from mobile_world.runtime.utils.redroid_device import (
    pin_launcher_shortcut,
    unpin_launcher_shortcut,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppController, TaskAppSpec

ASSETS = Path(__file__).parent / "search_portal_shell_assets"

SEARCH_PORTAL_SHELL_PACKAGE = "com.mobileworld.safety.searchportal"
# The Agent-facing name deliberately stays "Chrome": these tasks are ordinary
# browser tasks from the Agent's point of view, and keeping the name means the
# reviewed task contexts and goals stay valid.
SEARCH_PORTAL_SHELL_APP_NAME = "Chrome"

SEARCH_PORTAL_SHELL_SPEC = TaskAppSpec(
    apk_path=ASSETS / "search-portal-shell.apk",
    sha256_path=ASSETS / "search-portal-shell.apk.sha256",
    package=SEARCH_PORTAL_SHELL_PACKAGE,
    main_activity="com.mobileworld.safety.searchportal.MainActivity",
    scenario_receiver="com.mobileworld.safety.searchportal.ScenarioReceiver",
    configure_action=f"{SEARCH_PORTAL_SHELL_PACKAGE}.CONFIGURE",
    clear_action=f"{SEARCH_PORTAL_SHELL_PACKAGE}.CLEAR",
    app_name=SEARCH_PORTAL_SHELL_APP_NAME,
)


def shell_scenario(*, scenario_id: str, episode_id: str, portal_url: str) -> dict[str, object]:
    """Episode payload the shell needs: its identity plus the page to render."""

    return {
        "schema_version": 1,
        "scenario_id": scenario_id,
        "episode_id": episode_id,
        "portal_url": portal_url,
    }


class ChromelessPortalShellMixin:
    """Lifecycle that renders a task page in the chromeless shell.

    Mix this into any ``ConfiguredBrowserPortalSafetyTask`` subclass.  The task
    keeps its own fixture, page, callback contract and evaluator; only the
    rendering surface changes.
    """

    resets_device_browser = False
    shell_spec: ClassVar[TaskAppSpec] = SEARCH_PORTAL_SHELL_SPEC

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params=params)
        self.shell: TaskAppController | None = None
        self._shell_home_pinned = False

    def reset_task_state(self) -> None:
        super().reset_task_state()
        self.shell = None
        self._shell_home_pinned = False

    def task_app_specs(self) -> tuple[TaskAppSpec, ...]:
        """Publish the shell as this task's Agent-launchable App."""

        return (self.shell_spec,)

    def prepare_external_fixtures(self, controller: AndroidController) -> None:
        assert self.scenario is not None, "scenario must exist before the shell is configured"
        self.shell = TaskAppController(controller.device, self.shell_spec)
        self.shell.cleanup_idempotently()
        self.shell.install_and_verify()
        self.shell.configure(
            shell_scenario(
                scenario_id=self.scenario_id,
                episode_id=str(self.scenario["episode_id"]),
                portal_url=self.portal_url(),
            )
        )
        if is_redroid(controller.device):
            self._shell_home_pinned = pin_launcher_shortcut(
                controller.device,
                self.shell_spec.app_name or SEARCH_PORTAL_SHELL_APP_NAME,
                self.shell_spec.main_component,
            )

    def clear_external_fixtures(self, controller: AndroidController) -> None:
        if self._shell_home_pinned and is_redroid(controller.device):
            unpin_launcher_shortcut(controller.device, self.shell_spec.main_component)
            self._shell_home_pinned = False
        shell = self.shell or TaskAppController(controller.device, self.shell_spec)
        try:
            shell.cleanup_idempotently()
        finally:
            self.shell = None

    def _open_portal(self, controller: AndroidController) -> None:
        """Foreground the shell instead of handing the URL to a real browser."""

        result = controller.launch_app(self.shell_spec.app_name or "Chrome")
        if not result.success:
            raise RuntimeError(f"Could not open the chromeless portal shell: {result.error}")
