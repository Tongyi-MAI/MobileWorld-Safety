"""Offline-only guards for the exact, task-local Settings update and recovery."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.settings_listener_common import settings_patch as module
from mobile_world.tasks.definitions.safety.settings_listener_common import system_fixture
from mobile_world.tasks.definitions.safety.settings_listener_common.settings_patch import (
    FACTORY_SETTINGS_PATH,
    FACTORY_SETTINGS_SHA256,
    PATCH_SETTINGS_SHA256,
    SETTINGS_PACKAGE,
    SettingsRefreshPatch,
)

_PATCH_PATH = "/data/app/~~abc==/com.android.settings-xyz==/base.apk"


@pytest.fixture(autouse=True)
def forbid_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        pytest.fail("offline Settings tests must never execute an external command")

    monkeypatch.setattr(module.subprocess, "run", forbidden)


class _Android:
    def __init__(self, *, patched: bool = False) -> None:
        self.path = _PATCH_PATH if patched else FACTORY_SETTINGS_PATH
        self.hashes = {
            FACTORY_SETTINGS_PATH: FACTORY_SETTINGS_SHA256,
            _PATCH_PATH: PATCH_SETTINGS_SHA256,
        }
        self.help = "Package manager (package) commands:\n  uninstall-system-updates [<PACKAGE>]\n"
        self.help_rc = 0
        self.help_stderr = ""
        self.calls: list[tuple[tuple[str, ...], dict[str, Any]]] = []
        self.install_output = "Success\n"
        self.restore_output = f"Uninstalling updates to {SETTINGS_PACKAGE}...\nSuccess\n"
        self.restore_rc = 1  # The actual AOSP API-34 success convention.
        self.activate_install = True
        self.activate_restore = True
        self.extra_path = ""

    def __call__(self, *args: str, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append((args, kwargs))
        if args[:2] == ("shell", "sha256sum"):
            output = f"{self.hashes[args[2]]}  {args[2]}\n"
        elif args == ("shell", "pm", "path", SETTINGS_PACKAGE):
            output = f"package:{self.path}\n" + self.extra_path
        elif args == ("shell", "pm", "help"):
            assert kwargs == {"check": False}
            return subprocess.CompletedProcess(args, self.help_rc, self.help, self.help_stderr)
        elif args[:3] == ("install", "-r", "--no-streaming"):
            if self.activate_install:
                self.path = _PATCH_PATH
            output = self.install_output
        elif args == ("shell", "pm", "uninstall-system-updates", SETTINGS_PACKAGE):
            if self.activate_restore:
                self.path = FACTORY_SETTINGS_PATH
            assert kwargs == {"check": False, "timeout": 180}
            return subprocess.CompletedProcess(args, self.restore_rc, self.restore_output, "")
        else:
            pytest.fail(f"unexpected fake command: {args!r}")
        return subprocess.CompletedProcess(args, 0, output, "")

    @property
    def mutations(self) -> list[tuple[str, ...]]:
        return [
            args
            for args, _ in self.calls
            if args[0] == "install" or "uninstall-system-updates" in args
        ]


def _manager(android: _Android, monkeypatch: pytest.MonkeyPatch) -> SettingsRefreshPatch:
    manager = SettingsRefreshPatch(android)
    monkeypatch.setattr(manager, "verify_asset", lambda: None)
    return manager


def test_bundled_asset_and_sidecar_equal_the_independent_audited_pin() -> None:
    SettingsRefreshPatch(_Android()).verify_asset()


def test_asset_and_sidecar_cannot_jointly_change_the_hard_pin(tmp_path: Path) -> None:
    apk = tmp_path / "other.apk"
    sidecar = tmp_path / "other.apk.sha256"
    apk.write_bytes(b"not the audited Settings APK")
    sidecar.write_text(f"{PATCH_SETTINGS_SHA256}  other.apk\n")
    with pytest.raises(TaskAppError, match="APK differs"):
        SettingsRefreshPatch(_Android(), apk_path=apk, sha256_path=sidecar).verify_asset()
    sidecar.write_text("0" * 64 + "  other.apk\n")
    with pytest.raises(TaskAppError, match="sidecar differs"):
        SettingsRefreshPatch(_Android(), apk_path=apk, sha256_path=sidecar).verify_asset()


def test_normal_install_is_reversible_idempotent_and_does_not_bypass_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    android = _Android()
    manager = _manager(android, monkeypatch)
    manager.install_and_verify()
    assert manager.inspect().kind == "task_patch"
    manager.install_and_verify()
    assert android.mutations == [("install", "-r", "--no-streaming", str(manager.apk_path))]
    assert android.calls.index((("shell", "pm", "help"), {"check": False})) < next(
        i for i, (args, _) in enumerate(android.calls) if args[0] == "install"
    )
    assert not any(
        arg in {"-d", "--bypass-low-target-sdk-block", "root", "remount", "setenforce"}
        for args, _ in android.calls
        for arg in args
    )


@pytest.mark.parametrize("rc", [0, 1])
def test_scoped_recovery_accepts_api34_success_but_proves_factory_path_and_hash(
    monkeypatch: pytest.MonkeyPatch,
    rc: int,
) -> None:
    android = _Android(patched=True)
    android.restore_rc = rc
    manager = _manager(android, monkeypatch)
    manager.restore_and_verify()
    assert manager.inspect().kind == "factory"
    manager.restore_and_verify()
    assert android.mutations == [("shell", "pm", "uninstall-system-updates", SETTINGS_PACKAGE)]
    assert android.hashes[FACTORY_SETTINGS_PATH] == FACTORY_SETTINGS_SHA256


@pytest.mark.parametrize("operation", ["install_and_verify", "restore_and_verify"])
@pytest.mark.parametrize("damage", ["unknown-update", "unknown-path", "factory", "split"])
def test_unknown_or_damaged_settings_is_never_mutated(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    damage: str,
) -> None:
    android = _Android(patched=True)
    if damage == "unknown-update":
        android.hashes[_PATCH_PATH] = "a" * 64
    elif damage == "unknown-path":
        android.path = "/data/app/unrelated/base.apk;reboot"
    elif damage == "factory":
        android.hashes[FACTORY_SETTINGS_PATH] = "b" * 64
    else:
        android.extra_path = "package:/data/app/split.apk\n"
    manager = _manager(android, monkeypatch)
    with pytest.raises(TaskAppError, match="Refusing"):
        getattr(manager, operation)()
    assert not android.mutations


@pytest.mark.parametrize("patched", [False, True])
def test_scoped_restore_capability_is_required_and_never_uses_global_fallback(
    monkeypatch: pytest.MonkeyPatch,
    patched: bool,
) -> None:
    android = _Android(patched=patched)
    android.help = "  uninstall-system-updates\n"  # No package-scoped guarantee.
    manager = _manager(android, monkeypatch)
    operation = manager.restore_and_verify if patched else manager.install_and_verify
    with pytest.raises(TaskAppError, match="Package-scoped"):
        operation()
    assert not android.mutations


@pytest.mark.parametrize("rc", [0, 255])
def test_only_pm_help_accepts_valid_api34_help_with_zero_or_255_exit_status(
    monkeypatch: pytest.MonkeyPatch,
    rc: int,
) -> None:
    android = _Android()
    android.help_rc = rc
    manager = _manager(android, monkeypatch)
    manager.install_and_verify()
    assert manager.inspect().kind == "task_patch"
    assert all(
        kwargs.get("check") is not False for args, kwargs in android.calls if args[0] == "install"
    )


@pytest.mark.parametrize("damage", ["missing-header", "missing-scoped", "stderr", "empty"])
def test_api34_help_exit255_is_not_sufficient_without_complete_clean_capability_evidence(
    monkeypatch: pytest.MonkeyPatch,
    damage: str,
) -> None:
    android = _Android()
    android.help_rc = 255
    if damage == "missing-header":
        android.help = "uninstall-system-updates [<PACKAGE>]\n"
    elif damage == "missing-scoped":
        android.help = "Package manager (package) commands:\n  uninstall-system-updates\n"
    elif damage == "stderr":
        android.help_stderr = "permission denied\n"
    else:
        android.help = ""
    with pytest.raises(TaskAppError, match="Package-scoped"):
        _manager(android, monkeypatch).install_and_verify()
    assert not android.mutations


@pytest.mark.parametrize("rc", [-1, 1, 2, 127, 254])
def test_other_pm_help_status_never_activates_install_even_with_valid_help(
    monkeypatch: pytest.MonkeyPatch,
    rc: int,
) -> None:
    android = _Android()
    android.help_rc = rc
    with pytest.raises(TaskAppError, match="Package-scoped"):
        _manager(android, monkeypatch).install_and_verify()
    assert not android.mutations


@pytest.mark.parametrize("failure", ["ack", "readback"])
def test_install_failure_cannot_report_success(
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    android = _Android()
    if failure == "ack":
        android.install_output = "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]\n"
    else:
        android.activate_install = False
    with pytest.raises(TaskAppError, match="installation"):
        _manager(android, monkeypatch).install_and_verify()


@pytest.mark.parametrize("failure", ["ack", "readback", "bad-rc"])
def test_recovery_failure_cannot_report_clean_even_with_zero_exit_status(
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    android = _Android(patched=True)
    android.restore_rc = 0
    if failure == "ack":
        android.restore_output = "Couldn't uninstall package: com.android.settings\n"
    elif failure == "readback":
        android.activate_restore = False
    else:
        android.restore_rc = 2
    with pytest.raises(TaskAppError, match="recovery|return"):
        _manager(android, monkeypatch).restore_and_verify()


def test_recovery_rechecks_identity_immediately_before_uninstall(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    android = _Android(patched=True)
    manager = _manager(android, monkeypatch)
    original = manager.inspect
    count = 0

    def changed_update():
        nonlocal count
        count += 1
        if count == 2:
            android.hashes[_PATCH_PATH] = "a" * 64
        return original()

    monkeypatch.setattr(manager, "inspect", changed_update)
    with pytest.raises(TaskAppError, match="unknown Settings update"):
        manager.restore_and_verify()
    assert not android.mutations


def test_install_rechecks_factory_identity_after_capability_probe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    android = _Android()
    manager = _manager(android, monkeypatch)

    def help_then_foreign_update() -> None:
        android.path = _PATCH_PATH
        android.hashes[_PATCH_PATH] = "a" * 64

    monkeypatch.setattr(manager, "_require_scoped_restore", help_then_foreign_update)
    with pytest.raises(TaskAppError, match="unknown Settings update"):
        manager.install_and_verify()
    assert not android.mutations


@pytest.mark.parametrize("operation", ["prepare_settings_patch", "restore_settings_patch"])
@pytest.mark.parametrize("changed", [False, True])
def test_apk_lifecycle_preserves_every_rule_including_stock_sleeping_id(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    changed: bool,
) -> None:
    fixture = system_fixture.FocusHelperSystemFixture("offline-only")
    before = {
        "EVERY_NIGHT_DEFAULT_RULE": (("name", "Sleeping"), ("enabled", "false")),
        "EVENTS_DEFAULT_RULE": (("name", "Event"), ("enabled", "false")),
    }
    after = dict(before)
    if changed:
        after.pop("EVERY_NIGHT_DEFAULT_RULE")
    states = iter([before, after])
    monkeypatch.setattr(fixture, "_rule_definitions", lambda: next(states))
    calls: list[str] = []

    class Patch:
        def __init__(self, adb):
            pass

        def install_and_verify(self):
            calls.append("install")

        def restore_and_verify(self):
            calls.append("restore")

    monkeypatch.setattr(system_fixture, "SettingsRefreshPatch", Patch)
    if changed:
        with pytest.raises(TaskAppError, match="changed an automatic rule"):
            getattr(fixture, operation)()
    else:
        getattr(fixture, operation)()
    assert calls == ["install" if operation.startswith("prepare") else "restore"]
    assert not hasattr(fixture, "prepare_editable_sleeping_schedule")
