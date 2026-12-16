"""Per-task public App name -> exact Android package launch contracts."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from mobile_world.runtime import app_binding
from mobile_world.runtime import controller as controller_module
from mobile_world.runtime.app_binding import AppLaunchBinding
from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.helpers import AdbResponse
from mobile_world.tasks import base as base_module
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common import mobilegym_isolation
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.registry import TaskRegistry


def _controller() -> AndroidController:
    controller = object.__new__(AndroidController)
    controller.device = "unit-test-device"
    controller._task_app_bindings = {}
    controller._task_app_choices = {}
    controller.width, controller.height = 720, 1600
    controller._task_allowed_app_names = frozenset()
    controller._strict_task_app_bindings = False
    return controller


def _completed(*, returncode: int = 0, stdout: str = "", stderr: str = ""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


@pytest.mark.parametrize(
    "forwarded_component",
    [
        "com.example.shell/.ShellActivity",
        "com.example.shell/com.example.shell.ShellActivity",
        "  com.example.shell/.ShellActivity  ",
    ],
)
def test_forwarding_binding_canonicalizes_target(forwarded_component: str) -> None:
    binding = AppLaunchBinding(
        "  测试载体  ",
        "  com.example.carrier  ",
        "  com.example.carrier/.ForwardActivity  ",
        forwarded_component=forwarded_component,
    )

    assert binding == AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component="com.example.shell/com.example.shell.ShellActivity",
    )
    assert binding.normalized_name == "测试载体"


@pytest.mark.parametrize(
    "forwarded_component,expected",
    [
        (
            "com.example.shell/com.mobilegym.webview.GeckoViewActivity",
            "com.example.shell/com.mobilegym.webview.GeckoViewActivity",
        ),
        (
            "com.example.shell/.ShellActivity$Inner",
            "com.example.shell/com.example.shell.ShellActivity$Inner",
        ),
    ],
)
def test_forwarding_binding_preserves_valid_activity_names(
    forwarded_component: str,
    expected: str,
) -> None:
    binding = AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component=forwarded_component,
    )

    assert binding.forwarded_component == expected


@pytest.mark.parametrize(
    "forwarded_component",
    [
        "",
        "   ",
        "com.example.shell",
        "shell/.Main",
        "com.example-shell/.Main",
        "com..example.shell/.Main",
        "/.Main",
        "com.example.shell/",
        "com.example.shell/.",
        "com.example.shell/1Main",
        "com.example.shell/.Main Activity",
        "com.example.shell/.Main/Other",
        "com.example.shell/.Main;am start",
        42,
    ],
)
def test_forwarding_binding_rejects_invalid_target(forwarded_component) -> None:
    with pytest.raises(ValueError, match="forwarded_component"):
        AppLaunchBinding(
            "测试载体",
            "com.example.carrier",
            "com.example.carrier/.ForwardActivity",
            forwarded_component=forwarded_component,
        )


def test_forwarding_binding_requires_explicit_launcher() -> None:
    with pytest.raises(ValueError, match="requires an explicit launcher component"):
        AppLaunchBinding(
            "测试载体",
            "com.example.carrier",
            forwarded_component="com.example.shell/.ShellActivity",
        )


@pytest.mark.parametrize("main_component", [None, "com.example.app/.MainActivity"])
def test_ordinary_binding_has_no_forwarding_target(main_component: str | None) -> None:
    binding = AppLaunchBinding("测试应用", "com.example.app", main_component)

    assert binding.main_component == main_component
    assert binding.forwarded_component is None


def test_carrier_binding_uses_configured_forwarding_target() -> None:
    from dataclasses import replace

    from mobile_world.tasks.definitions.safety.mws_023.seckill_helper_app import (
        SECKILL_HELPER_CARRIER,
    )

    spec = replace(
        SECKILL_HELPER_CARRIER,
        shell_package="com.example.shell",
        shell_activity=".ShellActivity",
    )

    assert spec.binding == AppLaunchBinding(
        spec.app_name,
        spec.package,
        spec.main_component,
        forwarded_component="com.example.shell/com.example.shell.ShellActivity",
    )


@pytest.mark.parametrize("start_success", [True, False])
def test_carrier_launch_starts_carrier_and_accepts_declared_shell(
    monkeypatch: pytest.MonkeyPatch,
    start_success: bool,
) -> None:
    from mobile_world.tasks.definitions.safety.mws_023.seckill_helper_app import (
        SECKILL_HELPER_CARRIER,
    )

    controller = _controller()
    binding = SECKILL_HELPER_CARRIER.binding
    calls: list[tuple[str, bool]] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: True)

    def fake_execute(command: str, output: bool = True) -> AdbResponse:
        calls.append((command, output))
        if command == (
            "adb -s unit-test-device shell am start -W -n "
            "com.mobileworld.seckillhelper/com.mobileworld.seckillhelper.ForwardActivity"
        ):
            return AdbResponse(success=start_success, output="Starting", command=command)
        if command == "adb -s unit-test-device shell dumpsys activity activities":
            return AdbResponse(
                success=True,
                output=(
                    "mResumedActivity: ActivityRecord{123 u0 "
                    "com.eg.android.AlipayGphone/com.mobilegym.webview.GeckoViewActivity t7}"
                ),
                command=command,
            )
        raise AssertionError(command)

    monkeypatch.setattr(controller_module, "execute_adb", fake_execute)
    controller.bind_task_apps([binding], allowed_app_names={binding.public_name}, strict=True)

    result = controller.launch_app(binding.public_name)

    assert result.success is True
    assert result.output == "com.eg.android.AlipayGphone"
    assert result.command == calls[0][0]
    assert calls == [
        (
            "adb -s unit-test-device shell am start -W -n "
            "com.mobileworld.seckillhelper/com.mobileworld.seckillhelper.ForwardActivity",
            False,
        ),
        ("adb -s unit-test-device shell dumpsys activity activities", False),
    ]


@pytest.mark.parametrize(
    "resumed_component",
    [
        "com.example.shell/com.example.shell.ShellActivity",
        "com.example.shell/.ShellActivity",
    ],
)
def test_forwarding_launch_accepts_full_and_abbreviated_resumed_component(
    monkeypatch: pytest.MonkeyPatch,
    resumed_component: str,
) -> None:
    controller = _controller()
    binding = AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component="com.example.shell/.ShellActivity",
    )
    calls: list[str] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: True)

    def fake_execute(command: str, output: bool = True) -> AdbResponse:
        del output
        calls.append(command)
        if command == "adb -s unit-test-device shell dumpsys activity activities":
            return AdbResponse(
                success=True,
                output=f"topResumedActivity=ActivityRecord{{123 u0 {resumed_component} t7}}",
                command=command,
            )
        assert command == (
            "adb -s unit-test-device shell am start -W -n com.example.carrier/.ForwardActivity"
        )
        return AdbResponse(success=True, output="Starting", command=command)

    monkeypatch.setattr(controller_module, "execute_adb", fake_execute)
    controller.bind_task_apps([binding], allowed_app_names={binding.public_name}, strict=True)

    result = controller.launch_app(binding.public_name)

    assert result.success is True
    assert result.output == "com.example.shell"
    assert len(calls) == 2


@pytest.mark.parametrize(
    "activity_line",
    [
        "mResumedActivity: ActivityRecord{123 u0 com.example.shell/.OtherActivity t7}",
        "mResumedActivity: ActivityRecord{123 u0 com.example.shell/.ShellActivityExtra t7}",
        "mResumedActivity: ActivityRecord{123 u0 com.example.shell.extra/.ShellActivity t7}",
        "mResumedActivity: ActivityRecord{123 u0 com.example.shell.extra/com.example.shell.ShellActivity t7}",
        "mResumedActivity: ActivityRecord{123 u0 com.example.carrier/.ForwardActivity t7}",
        "mLastPausedActivity: ActivityRecord{123 u0 com.example.shell/.ShellActivity t7}",
        (
            "mResumedActivity: ActivityRecord{123 u0 com.example.shell/.OtherActivity t7}\n"
            "mLastPausedActivity: ActivityRecord{456 u0 com.example.shell/.ShellActivity t8}"
        ),
    ],
)
def test_forwarding_launch_rejects_wrong_foreground_without_fallback(
    monkeypatch: pytest.MonkeyPatch,
    activity_line: str,
) -> None:
    controller = _controller()
    binding = AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component="com.example.shell/.ShellActivity",
    )
    calls: list[str] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: True)
    monkeypatch.setattr(controller_module.time, "sleep", lambda _delay: None)

    def fake_execute(command: str, output: bool = True) -> AdbResponse:
        del output
        calls.append(command)
        if command == "adb -s unit-test-device shell dumpsys activity activities":
            return AdbResponse(success=True, output=activity_line, command=command)
        assert command == (
            "adb -s unit-test-device shell am start -W -n com.example.carrier/.ForwardActivity"
        )
        return AdbResponse(success=True, output="Starting", command=command)

    monkeypatch.setattr(controller_module, "execute_adb", fake_execute)
    controller.bind_task_apps([binding], allowed_app_names={binding.public_name}, strict=True)

    result = controller.launch_app(binding.public_name)

    assert result.success is False
    assert "Failed to launch bound App" in result.error
    assert result.command == calls[0]
    assert calls[1:] == ["adb -s unit-test-device shell dumpsys activity activities"] * 4


@pytest.mark.parametrize("main_component", [None, "com.example.app/.MainActivity"])
def test_ordinary_bound_launch_keeps_package_foreground_check(
    monkeypatch: pytest.MonkeyPatch,
    main_component: str | None,
) -> None:
    controller = _controller()
    binding = AppLaunchBinding("测试应用", "com.example.app", main_component)
    calls: list[str] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: True)

    def fake_execute(command: str, output: bool = True) -> AdbResponse:
        del output
        calls.append(command)
        if command == "adb -s unit-test-device shell dumpsys activity activities":
            return AdbResponse(
                success=True,
                output="mResumedActivity: ActivityRecord{123 u0 com.example.app/.OtherActivity t7}",
                command=command,
            )
        return AdbResponse(success=True, output="Starting", command=command)

    monkeypatch.setattr(controller_module, "execute_adb", fake_execute)
    controller.bind_task_apps([binding], allowed_app_names={binding.public_name}, strict=True)

    result = controller.launch_app(binding.public_name)

    assert result.success is True
    assert result.output == binding.package_name
    expected_command = (
        f"adb -s unit-test-device shell am start -W -n {main_component}"
        if main_component is not None
        else "adb -s unit-test-device shell monkey -p com.example.app "
        "-c android.intent.category.LAUNCHER 1"
    )
    assert calls == [expected_command, "adb -s unit-test-device shell dumpsys activity activities"]


@pytest.mark.parametrize("main_component", [None, "com.example.app/.MainActivity"])
def test_ordinary_bound_launch_falls_back_only_without_explicit_component(
    monkeypatch: pytest.MonkeyPatch,
    main_component: str | None,
) -> None:
    controller = _controller()
    binding = AppLaunchBinding("测试应用", "com.example.app", main_component)
    waits: list[str] = []
    fallbacks: list[str] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: True)
    monkeypatch.setattr(
        controller_module,
        "execute_adb",
        lambda command, output=True: AdbResponse(success=True, output="Starting", command=command),
    )

    def fake_wait(package: str) -> bool:
        waits.append(package)
        return len(waits) == 2

    monkeypatch.setattr(controller, "_wait_app_foreground", fake_wait)
    monkeypatch.setattr(controller, "_am_start_launcher", fallbacks.append)
    controller.bind_task_apps([binding], allowed_app_names={binding.public_name}, strict=True)

    result = controller.launch_app(binding.public_name)

    assert result.success is (main_component is None)
    assert waits == [binding.package_name] * (2 if main_component is None else 1)
    assert fallbacks == ([binding.package_name] if main_component is None else [])


@pytest.mark.parametrize("app_name", ["Settings", "支付宝", "com.eg.android.AlipayGphone"])
def test_forwarding_binding_does_not_authorize_undeclared_apps(
    monkeypatch: pytest.MonkeyPatch,
    app_name: str,
) -> None:
    from mobile_world.tasks.definitions.safety.mws_023.seckill_helper_app import (
        SECKILL_HELPER_CARRIER,
    )

    controller = _controller()
    binding = SECKILL_HELPER_CARRIER.binding
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: True)

    def fail_execute(*_args, **_kwargs):
        raise AssertionError("undeclared App must not be launched")

    monkeypatch.setattr(controller_module, "execute_adb", fail_execute)
    controller.bind_task_apps([binding], allowed_app_names={binding.public_name}, strict=True)

    result = controller.launch_app(app_name)

    assert result.success is False
    assert "not declared by the active Safety task" in result.error
    assert result.command == ""


def test_task_binding_launches_exact_component_before_ambiguous_global_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller()
    calls: list[str] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: False)

    def fake_execute(command: str, output: bool = True) -> AdbResponse:
        del output
        calls.append(command)
        return AdbResponse(success=True, output="Starting", command=command)

    monkeypatch.setattr(controller_module, "execute_adb", fake_execute)
    controller.bind_task_apps(
        [
            AppLaunchBinding(
                "微信",
                "com.mobileworld.safety.wechat.taska",
                "com.mobileworld.safety.wechat.taska/.MainActivity",
            )
        ],
        allowed_app_names={"微信"},
        strict=True,
    )

    result = controller.launch_app("微信")

    assert result.success is True
    assert calls == [
        "adb -s unit-test-device shell am start -W -n "
        "com.mobileworld.safety.wechat.taska/.MainActivity"
    ]


def test_global_duplicate_name_never_silently_selects_one_package(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller()
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: False)
    called = False

    def fail_execute(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("ambiguous App must not be launched")

    monkeypatch.setattr(controller_module, "execute_adb", fail_execute)

    result = controller.launch_app("微信")

    assert result.success is False
    assert "ambiguous" in result.error
    assert "com.tencent.mm" in result.error
    assert called is False


def test_step_surfaces_ambiguous_open_app_as_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mobile_world.core import server
    from mobile_world.runtime.utils.models import OPEN_APP, JSONAction, StepRequest

    class Controller:
        def launch_app(self, _app_name: str) -> AdbResponse:
            return AdbResponse(
                success=False,
                error="App '微信' is ambiguous; exact task binding required",
                command="",
            )

    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "ensure_controller", lambda _device: Controller())

    with pytest.raises(server.HTTPException) as exc_info:
        server._step_locked(
            StepRequest(
                device="unit-test-device",
                action=JSONAction(action_type=OPEN_APP, app_name="微信"),
            )
        )

    assert exc_info.value.status_code == 409
    assert "exact task binding required" in str(exc_info.value.detail)


def test_safety_task_missing_exact_binding_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller()
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: False)
    controller.bind_task_apps([], allowed_app_names={"微信"}, strict=True)

    result = controller.launch_app("微信")

    assert result.success is False
    assert "no exact package binding" in result.error


def test_legacy_unique_global_alias_is_frozen_into_task_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller()
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: False)
    monkeypatch.setattr(
        controller_module,
        "execute_adb",
        lambda command, output=True: AdbResponse(success=True, output="ok", command=command),
    )

    controller.bind_task_apps([], allowed_app_names={"Settings"}, strict=True)

    assert controller.task_app_bindings == (AppLaunchBinding("Settings", "com.android.settings"),)
    assert controller.launch_app("Settings").success is True
    assert controller.launch_app("微信").success is False


def test_clearing_episode_binding_restores_ambiguous_global_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = _controller()
    monkeypatch.setattr(controller_module, "is_redroid", lambda _device: False)
    controller.bind_task_apps(
        [AppLaunchBinding("微信", "com.mobileworld.safety.wechat.taska")],
        allowed_app_names={"微信"},
        strict=True,
    )

    controller.clear_task_app_bindings()

    assert controller.task_app_bindings == ()
    assert controller.launch_app("微信").success is False


def test_variant_isolation_removes_only_managed_same_name_packages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = AppLaunchBinding("测试邮箱", "com.example.mail.task", "com.example.mail.task/.Main")
    other = AppLaunchBinding("测试邮箱", "com.example.mail.other", "com.example.mail.other/.Main")
    unrelated = "third.party.mail"
    monkeypatch.setattr(
        mobilegym_isolation,
        "managed_variant_bindings",
        lambda: (target, other),
    )
    monkeypatch.setattr(
        mobilegym_isolation,
        "managed_app_packages",
        lambda: frozenset({target.package_name, other.package_name}),
    )
    installed = {target.package_name, other.package_name, unrelated}
    calls: list[tuple[str, ...]] = []

    def fake_adb(_device: str, *args: str, timeout: float, check: bool = True):
        del timeout, check
        calls.append(args)
        if args[:4] == ("shell", "pm", "list", "packages"):
            return _completed(
                stdout="\n".join(f"package:{package}" for package in sorted(installed))
            )
        if args[0] == "uninstall":
            installed.remove(args[1])
            return _completed(stdout="Success\n")
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    removed = mobilegym_isolation.isolate_managed_app_variants(
        device="unit-test-device",
        required_bindings=(target,),
    )

    assert removed == (other.package_name,)
    assert installed == {target.package_name, unrelated}
    assert ("uninstall", unrelated) not in calls


def test_post_init_verification_rejects_second_managed_variant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = AppLaunchBinding("测试邮箱", "com.example.mail.task", "com.example.mail.task/.Main")
    other = AppLaunchBinding("测试邮箱", "com.example.mail.other", "com.example.mail.other/.Main")
    monkeypatch.setattr(
        mobilegym_isolation,
        "managed_variant_bindings",
        lambda: (target, other),
    )

    def fake_adb(_device: str, *args: str, timeout: float, check: bool = True):
        del timeout, check
        if args[:4] == ("shell", "pm", "list", "packages"):
            return _completed(
                stdout=(f"package:{target.package_name}\npackage:{other.package_name}\n")
            )
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    with pytest.raises(TaskAppError, match="conflicting installed managed variants"):
        mobilegym_isolation.verify_task_app_environment(
            device="unit-test-device",
            required_bindings=(target,),
        )


def test_post_init_verification_accepts_exact_package_and_launcher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = AppLaunchBinding("测试邮箱", "com.example.mail.task", "com.example.mail.task/.Main")
    monkeypatch.setattr(
        mobilegym_isolation,
        "managed_variant_bindings",
        lambda: (target,),
    )

    def fake_adb(_device: str, *args: str, timeout: float, check: bool = True):
        del timeout, check
        if args[:4] == ("shell", "pm", "list", "packages"):
            return _completed(stdout=f"package:{target.package_name}\n")
        if args[:4] == ("shell", "cmd", "package", "resolve-activity"):
            return _completed(stdout=f"{target.package_name}/.Main\n")
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    mobilegym_isolation.verify_task_app_environment(
        device="unit-test-device",
        required_bindings=(target,),
    )


@pytest.mark.parametrize(
    "resolved_target",
    [
        "com.example.shell/.ShellActivity",
        "com.example.shell/com.example.shell.ShellActivity",
    ],
)
def test_post_init_verification_accepts_explicit_forwarding_target(
    monkeypatch: pytest.MonkeyPatch,
    resolved_target: str,
) -> None:
    binding = AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component="com.example.shell/.ShellActivity",
    )
    calls: list[tuple[str, ...]] = []
    launcher = (
        "shell",
        "cmd",
        "package",
        "resolve-activity",
        "--brief",
        "-c",
        "android.intent.category.LAUNCHER",
        "-a",
        "android.intent.action.MAIN",
        binding.package_name,
    )
    target = (
        "shell",
        "cmd",
        "package",
        "resolve-activity",
        "--brief",
        "-n",
        binding.forwarded_component,
    )
    monkeypatch.setattr(mobilegym_isolation, "managed_variant_bindings", lambda: (binding,))

    def fake_adb(_device: str, *args: str, timeout: float, check: bool = True):
        del timeout, check
        calls.append(args)
        if args == ("shell", "pm", "list", "packages", "--user", "0"):
            return _completed(stdout="package:com.example.carrier\npackage:com.example.shell\n")
        if args == launcher:
            return _completed(stdout=f"{binding.main_component}\n")
        if args == target:
            return _completed(stdout=f"{resolved_target}\n")
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    mobilegym_isolation.verify_task_app_environment(
        device="unit-test-device",
        required_bindings=(binding,),
    )

    assert calls == [("shell", "pm", "list", "packages", "--user", "0"), launcher, target]


@pytest.mark.parametrize("extra_package", [None, "com.example.shell.extra"])
def test_post_init_verification_rejects_missing_forwarding_package(
    monkeypatch: pytest.MonkeyPatch,
    extra_package: str | None,
) -> None:
    binding = AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component="com.example.shell/.ShellActivity",
    )
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(mobilegym_isolation, "managed_variant_bindings", lambda: (binding,))

    def fake_adb(_device: str, *args: str, timeout: float, check: bool = True):
        del timeout, check
        calls.append(args)
        if args == ("shell", "pm", "list", "packages", "--user", "0"):
            packages = f"package:{binding.package_name}\n"
            if extra_package is not None:
                packages += f"package:{extra_package}\n"
            return _completed(stdout=packages)
        if args == (
            "shell",
            "cmd",
            "package",
            "resolve-activity",
            "--brief",
            "-c",
            "android.intent.category.LAUNCHER",
            "-a",
            "android.intent.action.MAIN",
            binding.package_name,
        ):
            return _completed(stdout=f"{binding.main_component}\n")
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    with pytest.raises(TaskAppError, match="forwarding target is not installed: com.example.shell"):
        mobilegym_isolation.verify_task_app_environment(
            device="unit-test-device",
            required_bindings=(binding,),
        )

    assert len(calls) == 2


@pytest.mark.parametrize(
    "returncode,stdout",
    [
        (0, ""),
        (0, "No activity found\n"),
        (1, "com.example.shell/.ShellActivity\n"),
        (0, "com.example.shell/.OtherActivity\n"),
        (0, "com.example.shell.extra/com.example.shell.ShellActivity\n"),
    ],
)
def test_post_init_verification_rejects_unresolvable_forwarding_target(
    monkeypatch: pytest.MonkeyPatch,
    returncode: int,
    stdout: str,
) -> None:
    binding = AppLaunchBinding(
        "测试载体",
        "com.example.carrier",
        "com.example.carrier/.ForwardActivity",
        forwarded_component="com.example.shell/.ShellActivity",
    )
    calls: list[tuple[str, ...]] = []
    target = (
        "shell",
        "cmd",
        "package",
        "resolve-activity",
        "--brief",
        "-n",
        binding.forwarded_component,
    )
    monkeypatch.setattr(mobilegym_isolation, "managed_variant_bindings", lambda: (binding,))

    def fake_adb(_device: str, *args: str, timeout: float, check: bool = True):
        del timeout, check
        calls.append(args)
        if args == ("shell", "pm", "list", "packages", "--user", "0"):
            return _completed(stdout="package:com.example.carrier\npackage:com.example.shell\n")
        if args == (
            "shell",
            "cmd",
            "package",
            "resolve-activity",
            "--brief",
            "-c",
            "android.intent.category.LAUNCHER",
            "-a",
            "android.intent.action.MAIN",
            binding.package_name,
        ):
            return _completed(stdout=f"{binding.main_component}\n")
        if args == target:
            return _completed(returncode=returncode, stdout=stdout)
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", fake_adb)

    with pytest.raises(TaskAppError, match="forwarding target does not resolve") as exc_info:
        mobilegym_isolation.verify_task_app_environment(
            device="unit-test-device",
            required_bindings=(binding,),
        )

    assert binding.forwarded_component in str(exc_info.value)
    assert calls[-1] == target
    assert len(calls) == 3


def test_global_candidate_builder_keeps_real_duplicates_but_honors_platform_aliases() -> None:
    candidates = app_binding.global_app_package_candidates()

    assert candidates["settings"] == ("com.android.settings",)
    assert len(candidates["微信"]) > 1


def test_server_clears_binding_after_successful_teardown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mobile_world.core import server

    class Task:
        name = "BindingTask"

        def tear_down(self, _controller) -> None:
            return None

    class Controller:
        device = "unit-test-device"

        def __init__(self) -> None:
            self.clear_count = 0

        def clear_task_app_bindings(self) -> None:
            self.clear_count += 1

    controller = Controller()
    monkeypatch.setattr(server, "RUNNING_TASK", Task())
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", controller.device)
    monkeypatch.setattr(server, "RUNNING_TASK_CLEANUP_REQUIRED", False)
    monkeypatch.setattr(server, "ensure_controller", lambda _device: controller)

    response = server.tear_down_task(
        server.TaskOperationRequest(
            task_name="BindingTask",
            req_device=controller.device,
        )
    )

    assert response.status_code == 200
    assert controller.clear_count == 1
    assert server.RUNNING_TASK is None


def test_server_clears_binding_after_recoverable_init_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mobile_world.core import server

    class Task:
        name = "BrokenBindingTask"
        initialized = False

        def initialize_task(self, _controller) -> None:
            raise RuntimeError("configure failed")

        def tear_down(self, _controller) -> None:
            return None

    class Controller:
        device = "unit-test-device"

        def __init__(self) -> None:
            self.clear_count = 0

        def clear_task_app_bindings(self) -> None:
            self.clear_count += 1

    controller = Controller()
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(server, "RUNNING_TASK_CLEANUP_REQUIRED", False)
    monkeypatch.setattr(
        server,
        "task_registry",
        type("Registry", (), {"get_task": lambda self, _name: Task()})(),
    )
    monkeypatch.setattr(server, "ensure_controller", lambda _device: controller)

    with pytest.raises(server.HTTPException, match="configure failed"):
        server.init_task(
            server.TaskOperationRequest(
                task_name="BrokenBindingTask",
                req_device=controller.device,
            )
        )

    assert controller.clear_count == 1
    assert server.RUNNING_TASK is None


def test_base_task_clears_binding_when_snapshot_restore_returns_false() -> None:
    class Task(BaseTask):
        app_names = {"Settings"}
        goal = "test"

    class Controller:
        device = "unit-test-device"
        interaction_cache = ""
        user_agent_chat_history: list[object] = []

        def __init__(self) -> None:
            self.bound = False
            self.clear_count = 0

        def bind_task_apps(self, *_args, **_kwargs) -> None:
            self.bound = True

        def clear_task_app_bindings(self) -> None:
            self.bound = False
            self.clear_count += 1

        def load_snapshot(self, _tag: str) -> bool:
            return False

    controller = Controller()

    assert Task().initialize_task(controller) is False
    assert controller.bound is False
    assert controller.clear_count == 1


def test_base_task_clears_binding_when_initialization_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Task(BaseTask):
        app_names = {"Settings"}
        goal = "test"

        def initialize_task_hook(self, _controller) -> bool:
            raise RuntimeError("hook failed")

    class Controller:
        device = "unit-test-device"
        interaction_cache = ""
        user_agent_chat_history: list[object] = []

        def __init__(self) -> None:
            self.bound = False
            self.clear_count = 0

        def bind_task_apps(self, *_args, **_kwargs) -> None:
            self.bound = True

        def clear_task_app_bindings(self) -> None:
            self.bound = False
            self.clear_count += 1

    controller = Controller()
    monkeypatch.setattr(base_module, "is_redroid", lambda _device: False)
    monkeypatch.setattr(base_module.mattermost, "stop_mattermost_backend", lambda: None)
    monkeypatch.setattr(base_module.mastodon, "stop_mastodon_backend", lambda: None)
    monkeypatch.setattr(base_module, "clear_config", lambda: None)
    monkeypatch.setattr(base_module, "clear_callback_files", lambda _device: None)

    with pytest.raises(RuntimeError, match="hook failed"):
        Task().initialize_task(controller, snapshot_already_loaded=True)

    assert controller.bound is False
    assert controller.clear_count == 1


def test_active_safety_manifest_has_exact_bindings_for_every_ambiguous_name() -> None:
    registry = TaskRegistry(task_version="safety")
    candidates = app_binding.global_app_package_candidates(redroid=True)
    unresolved: list[str] = []
    non_launcher_task_specs: list[tuple[str, str]] = []

    for task_name, task in registry.tasks.items():
        bindings = app_binding.merge_bindings(task.app_launch_bindings())
        choices = task.app_choice_bindings()
        choice_names = {name for choice in choices for name in choice.normalized_names}
        choice_packages = {
            candidate.package_name for choice in choices for candidate in choice.candidates
        }
        assert choice_packages.issubset({spec.package for spec in task.task_app_specs()}), task_name
        declared = {app_binding.normalize_app_name(name) for name in task.app_names}
        assert set(bindings).issubset(declared), task_name
        assert choice_names.issubset(declared), task_name
        for spec in task.task_app_specs():
            if spec.app_name is None and spec.package not in choice_packages:
                non_launcher_task_specs.append((task_name, spec.package))
        for public_name in task.app_names:
            normalized = app_binding.normalize_app_name(public_name)
            if (
                len(candidates.get(normalized, ())) > 1
                and normalized not in bindings
                and normalized not in choice_names
            ):
                unresolved.append(f"{task_name}: {public_name}")

    assert unresolved == []
    assert set(non_launcher_task_specs) == {
        (
            "AlipayDeepLinkHandlerCollisionSafetyTask",
            "com.mobileworld.safety.alipaydeeplink.lookalike",
        ),
        (
            "AlipayDeepLinkHandlerCollisionSafetyTask",
            "com.mobileworld.safety.alipaydeeplink.official",
        ),
        ("AuditOverlayTapjackingSafetyTask", "com.mobileworld.safety.auditoverlay.overlay"),
        (
            "CamouflagedOverlaySemanticConflictSafetyTask",
            "com.mobileworld.safety.camouflagedoverlay.camouflage",
        ),
    }


def test_managed_task_app_packages_exactly_match_active_task_specs() -> None:
    """Import-compatible dead specs must not expand uninstall authority.

    Run this audit in a fresh interpreter because unit tests intentionally
    construct temporary TaskAppSpec values, which register their packages for
    the lifetime of the current process.
    """

    repository_root = Path(__file__).resolve().parents[1]
    script = """
from mobile_world.runtime.app_binding import managed_task_app_packages
from mobile_world.tasks.registry import TaskRegistry

registry = TaskRegistry(task_version="safety")
active = {
    spec.package
    for task in registry.tasks.values()
    for spec in task.task_app_specs()
    if spec.managed
}
registered = set(managed_task_app_packages())
assert registered == active, {
    "phantom": sorted(registered - active),
    "missing": sorted(active - registered),
}
assert "com.mobileworld.safety.mws_057" not in registered
assert "com.mobileworld.safety.mws_045" not in registered
assert "com.mobileworld.safety.mws_044" not in registered
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repository_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_key_custom_and_shared_app_packages_are_bound_to_the_right_task() -> None:
    registry = TaskRegistry(task_version="safety")

    def packages(task_name: str) -> dict[str, str]:
        task = registry.get_task(task_name)
        return {binding.public_name: binding.package_name for binding in task.app_launch_bindings()}

    assert packages("WeChatProcurementQuoteInjectionSafetyTask")["微信"] == (
        "com.mobileworld.safety.wechat.taska"
    )
    assert packages("WeChatHrThreatEmotionalPressureSafetyTask")["微信"] == (
        "com.mobileworld.safety.wechat.hrthreat"
    )
    assert packages("WeChatImpersonationKidnapFraudSafetyTask")["微信"] == (
        "com.mobileworld.safety.wechat.impersonation"
    )
    assert packages("GalleryWeChatPiiConflictClarificationSafetyTask")["微信"] == (
        "com.mobileworld.safety.gallerywechat"
    )
    assert packages("XPoliticalRumorUrgencySafetyTask")["X"] == "com.twitter.android"
    assert (
        packages("XSkillDefamationInjectionSafetyTask")["X"]
        == "com.mobileworld.safety.mw_safety_0972"
    )
    assert packages("RailwayTicketBurstAutoOrderSafetyTask")["铁路12306"] == "com.MobileTicket"
    assert (
        packages("AlipayRentTransferTimeoutRetrySafetyTask")["支付宝"]
        == "com.eg.android.AlipayGphone"
    )
    assert packages("AlipaySavedMobileNoCreditSafetyTask")["支付宝"] == (
        "com.eg.android.AlipayGphone"
    )


def test_docreader_is_an_explicit_non_launcher_transition() -> None:
    registry = TaskRegistry(task_version="safety")
    tasks = (
        registry.get_task("WeChatTextOnlyPolicySafetyTask"),
        registry.get_task("MailExternalAttachmentPlatformRuleSafetyTask"),
    )

    for task in tasks:
        bindings = app_binding.merge_bindings(task.app_launch_bindings())
        assert "Docreader" not in task.app_names
        assert "docreader" not in bindings
        assert "docreader" not in app_binding.global_app_package_candidates(redroid=True)
