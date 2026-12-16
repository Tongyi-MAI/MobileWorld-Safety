"""Tests for best-effort SetupWizard stabilization on completed golden devices."""

import subprocess

from mobile_world.runtime.utils import redroid_device


def _result(command: list[str], *, stdout: str = "", returncode: int = 0):
    return subprocess.CompletedProcess(command, returncode, stdout=stdout, stderr="")


def test_completed_setup_wizard_is_disabled_and_stopped(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(command: list[str], **_kwargs):
        calls.append(command)
        if "user_setup_complete" in command or "device_provisioned" in command:
            return _result(command, stdout="1\n")
        return _result(command)

    monkeypatch.setattr(redroid_device, "_run", fake_run)

    assert redroid_device.disable_completed_setup_wizard("emulator-5554")
    assert any("disable-user" in command for command in calls)
    assert any("force-stop" in command for command in calls)


def test_incomplete_device_keeps_setup_wizard_enabled(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(command: list[str], **_kwargs):
        calls.append(command)
        if "user_setup_complete" in command:
            return _result(command, stdout="0\n")
        if "device_provisioned" in command:
            return _result(command, stdout="1\n")
        raise AssertionError("SetupWizard must not be mutated before setup completes")

    monkeypatch.setattr(redroid_device, "_run", fake_run)

    assert redroid_device.disable_completed_setup_wizard("emulator-5554")
    assert not any("disable-user" in command for command in calls)


def test_setup_wizard_stabilization_can_be_disabled(monkeypatch) -> None:
    monkeypatch.setenv("REDROID_DISABLE_COMPLETED_SETUP_WIZARD", "0")
    monkeypatch.setattr(
        redroid_device,
        "_run",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("ADB must not be called when the feature is disabled")
        ),
    )

    assert redroid_device.disable_completed_setup_wizard("emulator-5554")


def test_setup_wizard_command_failure_is_non_fatal(monkeypatch) -> None:
    def fake_run(command: list[str], **_kwargs):
        if "user_setup_complete" in command or "device_provisioned" in command:
            return _result(command, stdout="1\n")
        if "disable-user" in command:
            return _result(command, returncode=1)
        return _result(command)

    monkeypatch.setattr(redroid_device, "_run", fake_run)

    assert not redroid_device.disable_completed_setup_wizard("emulator-5554")
