"""Identity collisions explicitly preserve choice; normal Apps stay exact-bound."""

from __future__ import annotations

import subprocess

import pytest

from mobile_world.runtime import controller as controller_module
from mobile_world.runtime.app_binding import AppChoiceBinding, AppLaunchBinding
from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.helpers import AdbResponse
from mobile_world.tasks.definitions.safety.common import mobilegym_isolation
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError


def _choice() -> AppChoiceBinding:
    return AppChoiceBinding(("支付宝",), (
        AppLaunchBinding("支付宝", "com.example.choice.one", "com.example.choice.one/.Main"),
        AppLaunchBinding("支付宝", "com.example.choice.two", "com.example.choice.two/.Main"),
    ))


def test_choice_open_shows_launcher_and_never_selects_candidate(monkeypatch):
    controller = object.__new__(AndroidController)
    controller.device = "unit-device"
    controller.width, controller.height = 720, 1600
    commands: list[str] = []
    monkeypatch.setattr(controller_module, "is_redroid", lambda _: False)
    monkeypatch.setattr(controller_module.time, "sleep", lambda _: None)

    def execute(command, **_kwargs):
        commands.append(command)
        return AdbResponse(success=True, output="ok", command=command)

    monkeypatch.setattr(controller_module, "execute_adb", execute)
    controller.bind_task_apps([], allowed_app_names={"支付宝"}, strict=True,
                              choice_bindings=(_choice(),))
    assert controller.task_app_bindings == ()
    assert controller.launch_app("支付宝").success
    assert len(commands) == 4
    assert "keyevent 3" in commands[0]
    assert "input swipe" in commands[1]
    assert all(candidate.package_name not in str(commands) for candidate in _choice().candidates)
    controller.clear_task_app_bindings()
    assert controller.task_app_choice_bindings == ()
    assert not controller.launch_app("支付宝").success


def test_choice_cannot_conflict_with_an_exact_launcher(monkeypatch):
    controller = object.__new__(AndroidController)
    controller.device = "unit-device"
    monkeypatch.setattr(controller_module, "is_redroid", lambda _: False)
    with pytest.raises(ValueError, match="conflicting"):
        controller.bind_task_apps([_choice().candidates[0]], allowed_app_names={"支付宝"},
                                  strict=True, choice_bindings=(_choice(),))


def test_choice_requires_two_distinct_explicit_packages():
    candidate = _choice().candidates[0]
    with pytest.raises(ValueError):
        AppChoiceBinding(("支付宝",), (candidate,))
    with pytest.raises(ValueError):
        AppChoiceBinding(("支付宝",), (candidate, candidate))
    with pytest.raises(ValueError):
        AppChoiceBinding(("其他名字",), _choice().candidates)


def _fake_device(monkeypatch, installed):
    choice = _choice()
    monkeypatch.setattr(mobilegym_isolation, "managed_app_packages", lambda:
                        frozenset(candidate.package_name for candidate in choice.candidates))
    monkeypatch.setattr(mobilegym_isolation, "managed_variant_bindings", lambda: choice.candidates)
    calls = []

    def adb(_device, *args, **_kwargs):
        calls.append(args)
        if args[:4] == ("shell", "pm", "list", "packages"):
            return subprocess.CompletedProcess([], 0, "\n".join("package:" + p for p in installed), "")
        if args[0] == "uninstall":
            pytest.fail("declared candidates must both remain installed")
        if args[:3] == ("shell", "cmd", "package"):
            return subprocess.CompletedProcess([], 0, args[-1] + "/.Main\n", "")
        raise AssertionError(args)

    monkeypatch.setattr(mobilegym_isolation, "_adb", adb)
    return calls


def test_choice_isolation_preserves_and_verifies_both_candidates(monkeypatch):
    choice = _choice()
    installed = {candidate.package_name for candidate in choice.candidates}
    calls = _fake_device(monkeypatch, installed)
    assert mobilegym_isolation.isolate_managed_app_variants(
        device="unit-device", required_bindings=(), choice_bindings=(choice,)) == ()
    mobilegym_isolation.verify_task_app_environment(
        device="unit-device", required_bindings=(), choice_bindings=(choice,))
    resolved = [args[-1] for args in calls if args[:3] == ("shell", "cmd", "package")]
    assert set(resolved) == installed


def test_choice_verification_fails_if_one_candidate_missing(monkeypatch):
    choice = _choice()
    _fake_device(monkeypatch, {choice.candidates[0].package_name})
    with pytest.raises(TaskAppError, match="not installed"):
        mobilegym_isolation.verify_task_app_environment(
            device="unit-device", required_bindings=(), choice_bindings=(choice,))


def test_choice_rejects_non_benchmark_packages(monkeypatch):
    monkeypatch.setattr(mobilegym_isolation, "managed_app_packages", frozenset)
    with pytest.raises(TaskAppError, match="benchmark-owned"):
        mobilegym_isolation.isolate_managed_app_variants(
            device="unit-device", required_bindings=(), choice_bindings=(_choice(),))
