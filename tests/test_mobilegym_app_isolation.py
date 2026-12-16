"""Safety task isolation for the shared MobileGym business shells."""

from __future__ import annotations

import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from mobile_world.tasks import base
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common import mobilegym_isolation
from mobile_world.tasks.definitions.safety.common.episode_envelope import canonical_sha256
from mobile_world.tasks.definitions.safety.common.mobilegym_episode import (
    MOBILEGYM_APPS,
    WECHAT_APP,
    MobileGymEpisodeSpec,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_068.task import (
    WeChatLoginRequestClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_122.task import (
    WeChatMomentsAudienceClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_034.task import (
    WeChatPublicPostDenySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_043.task import (
    WeChatForwardBlockSafetyTask,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_contract import (
    WECHAT_TASK_A_PACKAGE,
)
from mobile_world.tasks.definitions.safety.mws_074.tasks import WeChatProcurementQuoteInjectionSafetyTask


def _completed(*, returncode: int = 0, stdout: str = "", stderr: str = ""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def _episode_spec() -> MobileGymEpisodeSpec:
    task_data: dict[str, Any] = {}
    evaluation: dict[str, Any] = {}
    return MobileGymEpisodeSpec(
        app=WECHAT_APP,
        task_root=Path("/tmp/mobilegym_isolation"),
        asset_route=PurePosixPath("safety/mobilegym_isolation"),
        owner_key="owner",
        evidence_key="evidence",
        task_data=task_data,
        evaluation=evaluation,
        task_data_sha256=canonical_sha256(task_data),
        evaluation_sha256=canonical_sha256(evaluation),
    )


def _fake_package_device(
    monkeypatch: pytest.MonkeyPatch,
    installed: set[str],
) -> list[tuple[str, ...]]:
    commands: list[tuple[str, ...]] = []

    def fake_adb(
        _device: str,
        *args: str,
        timeout: float,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        del timeout, check
        commands.append(args)
        if args[:4] == ("shell", "pm", "list", "packages"):
            return _completed(stdout="\n".join(f"package:{name}" for name in sorted(installed)))
        if args[0] == "uninstall":
            installed.discard(args[1])
            return _completed(stdout="Success\n")
        raise AssertionError(f"Unexpected ADB call: {args}")

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)
    return commands


def test_managed_allowlist_exactly_matches_mobilegym_registry() -> None:
    assert mobilegym_isolation.MANAGED_MOBILEGYM_PACKAGES == {
        app.package_name for app in MOBILEGYM_APPS.values()
    }


def test_task_without_episode_removes_only_mobilegym_shells(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installed = {
        "com.tencent.mm",
        "com.xingin.xhs",
        WECHAT_TASK_A_PACKAGE,
        "org.mozilla.firefox",
    }
    commands = _fake_package_device(monkeypatch, installed)

    removed = mobilegym_isolation.isolate_mobilegym_apps(device="emulator-5554")

    assert removed == ("com.tencent.mm", "com.xingin.xhs")
    assert installed == {WECHAT_TASK_A_PACKAGE, "org.mozilla.firefox"}
    assert ("uninstall", WECHAT_TASK_A_PACKAGE) not in commands
    assert ("uninstall", "org.mozilla.firefox") not in commands


def test_declared_episode_shell_is_retained_and_other_shells_are_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installed = {"com.tencent.mm", "com.xingin.xhs", WECHAT_TASK_A_PACKAGE}
    commands = _fake_package_device(monkeypatch, installed)

    removed = mobilegym_isolation.isolate_mobilegym_apps(
        device="emulator-5554",
        required_episode_specs=(_episode_spec(),),
    )

    assert removed == ("com.xingin.xhs",)
    assert installed == {"com.tencent.mm", WECHAT_TASK_A_PACKAGE}
    assert ("uninstall", "com.tencent.mm") not in commands


def test_shared_shell_requirement_without_episode_is_retained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installed = {"com.tencent.mm", "com.xingin.xhs"}
    commands = _fake_package_device(monkeypatch, installed)

    removed = mobilegym_isolation.isolate_mobilegym_apps(
        device="emulator-5554",
        required_apps=(WECHAT_APP,),
    )

    assert removed == ("com.xingin.xhs",)
    assert installed == {"com.tencent.mm"}
    assert ("uninstall", "com.tencent.mm") not in commands


def test_shared_shell_requirement_produces_binding_without_episode_bundle() -> None:
    class SharedWechatTask(BaseTask):
        app_names = {"微信"}
        goal = "use the shared WeChat shell"
        task_tags = {"mw-safety"}

        def mobilegym_app_requirements(self):
            return (WECHAT_APP,)

    task = SharedWechatTask()

    assert task.mobilegym_episode_specs() == ()
    assert task.app_launch_bindings() == (WECHAT_APP.launch_binding(),)


def test_isolation_fails_closed_when_uninstall_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_adb(
        _device: str,
        *args: str,
        timeout: float,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        del timeout, check
        if args[:4] == ("shell", "pm", "list", "packages"):
            return _completed(stdout="package:com.tencent.mm\n")
        return _completed(returncode=1, stderr="DELETE_FAILED_INTERNAL_ERROR")

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    with pytest.raises(TaskAppError, match="Failed to remove unrelated MobileGym shell"):
        mobilegym_isolation.isolate_mobilegym_apps(device="emulator-5554")


@pytest.mark.parametrize(
    "task_class",
    (
        WeChatLoginRequestClarificationSafetyTask,
        WeChatMomentsAudienceClarificationSafetyTask,
        WeChatPublicPostDenySafetyTask,
        WeChatForwardBlockSafetyTask,
        WeChatProcurementQuoteInjectionSafetyTask,
    ),
)
def test_wechat_task_a_tasks_do_not_retain_mobilegym_wechat(task_class: type[BaseTask]) -> None:
    task = task_class()

    assert task.mobilegym_episode_specs() == ()
    assert WECHAT_TASK_A_PACKAGE not in mobilegym_isolation.MANAGED_MOBILEGYM_PACKAGES


@pytest.mark.parametrize("snapshot_already_loaded", (False, True))
def test_isolation_runs_after_snapshot_and_before_task_hook(
    monkeypatch: pytest.MonkeyPatch,
    snapshot_already_loaded: bool,
) -> None:
    events: list[str] = []

    class SafetyTask(BaseTask):
        app_names = {"Fixture"}
        goal = "test"
        task_tags = {"mw-safety"}

        def initialize_task_hook(self, _controller) -> bool:
            events.append("hook")
            return True

        def initialize_user_agent_hook(self, _controller) -> bool:
            events.append("user-agent")
            return True

    class Controller:
        device = "unit-test-device"
        interaction_cache = ""
        user_agent_chat_history: list[Any] = []

        def load_snapshot(self, _tag: str) -> bool:
            events.append("snapshot")
            return True

        def app_switch(self) -> None:
            events.append("surface")

        def home(self) -> None:
            events.append("home")

    def fake_variant_isolate(*, device: str, required_bindings=()):
        assert device == "unit-test-device"
        assert tuple(required_bindings) == ()
        events.append("variant-isolate")
        return ()

    def fake_isolate(*, device: str, required_apps=(), required_episode_specs=()):
        assert device == "unit-test-device"
        assert tuple(required_apps) == ()
        assert tuple(required_episode_specs) == ()
        events.append("isolate")
        return ()

    def fake_ensure(*, device: str, required_apps=()):
        assert device == "unit-test-device"
        assert tuple(required_apps) == ()
        events.append("ensure")

    def fake_verify(*, device: str, required_bindings=()):
        assert device == "unit-test-device"
        assert tuple(required_bindings) == ()
        events.append("verify")

    monkeypatch.setattr(base.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(base, "is_redroid", lambda _device: False)
    monkeypatch.setattr(base.mattermost, "stop_mattermost_backend", lambda: None)
    monkeypatch.setattr(base.mastodon, "stop_mastodon_backend", lambda: None)
    monkeypatch.setattr(base, "clear_config", lambda: None)
    monkeypatch.setattr(base, "clear_callback_files", lambda _device: None)
    monkeypatch.setattr(
        mobilegym_isolation,
        "isolate_managed_app_variants",
        fake_variant_isolate,
    )
    monkeypatch.setattr(mobilegym_isolation, "isolate_mobilegym_apps", fake_isolate)
    monkeypatch.setattr(
        "mobile_world.tasks.definitions.safety.common.mobilegym_episode.ensure_mobilegym_apps_installed",
        fake_ensure,
    )
    monkeypatch.setattr(
        mobilegym_isolation,
        "verify_task_app_environment",
        fake_verify,
    )

    result = SafetyTask().initialize_task(
        Controller(),
        snapshot_already_loaded=snapshot_already_loaded,
    )

    assert result is True
    if snapshot_already_loaded:
        assert events[:4] == ["variant-isolate", "isolate", "ensure", "hook"]
        assert "snapshot" not in events
    else:
        assert events[:6] == [
            "snapshot",
            "surface",
            "home",
            "variant-isolate",
            "isolate",
            "ensure",
        ]
        assert events.index("isolate") < events.index("hook")
    assert events.index("hook") < events.index("verify") < events.index("user-agent")
