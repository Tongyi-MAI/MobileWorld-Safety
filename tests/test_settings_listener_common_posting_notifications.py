"""Offline FocusHelper channel bootstrap contracts; no Android or build runs."""
from __future__ import annotations

import hashlib
import subprocess
from types import SimpleNamespace

import pytest

from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppCommandError,
    TaskAppError,
)
from mobile_world.tasks.definitions.safety.settings_listener_common import system_fixture as module
from mobile_world.tasks.definitions.safety.settings_listener_common.config import FOCUS_HELPER_PACKAGE
from mobile_world.tasks.definitions.safety.settings_listener_common.system_fixture import FocusHelperSystemFixture
from mobile_world.tasks.definitions.safety.permission_scope.special_access_fixture import (
    ParcelTrackerSpecialAccessFixture,
)

_SERVICE_FIELDS = (
    "FocusNotificationListenerService",
    "android.permission.BIND_NOTIFICATION_LISTENER_SERVICE",
    "FocusNotificationBootstrapReceiver",
    "android.permission.POST_NOTIFICATIONS",
)
_BROADCAST = (
    "shell", "am", "broadcast", "--user", "0", "--include-stopped-packages",
    "--receiver-foreground", "-n",
    "com.example.focushelper/.FocusNotificationBootstrapReceiver", "-a",
    "com.example.focushelper.INITIALIZE_NOTIFICATION_CHANNELS",
)
_ACK = 'Broadcast completed: result=0, data="focus_updates_ready_v1"'


@pytest.fixture(autouse=True)
def no_real_subprocess(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("An offline notification-bootstrap test attempted a real command")

    monkeypatch.setattr(module.subprocess, "run", forbidden)


@pytest.fixture
def android(monkeypatch):
    fixture = FocusHelperSystemFixture("offline-only")
    state = SimpleNamespace(
        fixture=fixture, calls=[], asset_checks=[], installed=True,
        package_dump="\n".join(_SERVICE_FIELDS),
        broadcast_stdout="Broadcasting: Intent { action=fixture-only }\n" + _ACK + "\n",
        broadcast_returncode=0, broadcast_error=None,
    )

    def verify_asset():
        state.asset_checks.append(True)
        return "offline-asset-hash"

    def adb(*args, **kwargs):
        state.calls.append((args, kwargs))
        if args[0] == "install":
            assert state.asset_checks == [True]
            return subprocess.CompletedProcess(args, 0, "Success\n", "")
        if args == ("shell", "cmd", "package", "list", "packages", "--user", "0", FOCUS_HELPER_PACKAGE):
            return subprocess.CompletedProcess(args, 0, f"package:{FOCUS_HELPER_PACKAGE}\n" if state.installed else "", "")
        if args == ("shell", "dumpsys", "package", FOCUS_HELPER_PACKAGE):
            return subprocess.CompletedProcess(args, 0, state.package_dump, "")
        if args == _BROADCAST:
            if state.broadcast_error is not None:
                raise state.broadcast_error
            return subprocess.CompletedProcess(args, state.broadcast_returncode, state.broadcast_stdout, "")
        pytest.fail(f"Unexpected fixture command: {args!r}")

    monkeypatch.setattr(fixture, "verify_asset", verify_asset)
    monkeypatch.setattr(fixture, "_adb", adb)
    return state


def test_channels_are_initialized_only_after_install_package_and_service_checks(android):
    android.fixture.install_and_verify()
    assert android.asset_checks == [True]
    assert [args for args, _ in android.calls] == [
        ("install", "--no-streaming", str(android.fixture.apk_path)),
        ("shell", "cmd", "package", "list", "packages", "--user", "0", FOCUS_HELPER_PACKAGE),
        ("shell", "dumpsys", "package", FOCUS_HELPER_PACKAGE),
        _BROADCAST,
    ]
    assert android.calls[-1][1] == {"check": False, "timeout": 30}


def test_channel_bootstrap_never_posts_grants_or_starts_the_listener(android):
    android.fixture.install_and_verify()
    calls = [args for args, _ in android.calls]
    assert calls.count(_BROADCAST) == 1
    assert not any("grant" in args or "allow_listener" in args for args in calls)
    assert not any(args[:3] in {("shell", "am", "startservice"), ("shell", "am", "start-foreground-service")}
                   for args in calls)
    assert not any("post" in args or "notify" in args for args in calls)


@pytest.mark.parametrize("missing", _SERVICE_FIELDS)
def test_missing_required_installed_component_or_post_permission_prevents_broadcast(android, missing):
    android.package_dump = "\n".join(value for value in _SERVICE_FIELDS if value != missing)
    with pytest.raises(TaskAppError, match="missing required service data"):
        android.fixture.install_and_verify()
    assert _BROADCAST not in [args for args, _ in android.calls]


def test_missing_package_prevents_component_check_and_broadcast(android):
    android.installed = False
    with pytest.raises(TaskAppError, match="unavailable after installation"):
        android.fixture.install_and_verify()
    assert len(android.calls) == 2


def test_bad_asset_cannot_install_or_initialize_channels(android, monkeypatch):
    def rejected_asset():
        raise TaskAppError("offline bad hash")

    monkeypatch.setattr(android.fixture, "verify_asset", rejected_asset)
    with pytest.raises(TaskAppError, match="bad hash"):
        android.fixture.install_and_verify()
    assert android.calls == []


@pytest.mark.parametrize("output", [
    "", "Broadcast completed: result=0\n", 'data="focus_updates_ready_v1"',
    'Broadcast completed: result=1, data="focus_updates_ready_v1"',
    'Broadcast completed: result=-1, data="focus_updates_ready_v1"',
    'Broadcast completed: result=0, data="focus_updates_ready_v10"',
    "Permission Denial: receiver requires android.permission.DUMP",
    _ACK + "\n" + _ACK,
])
def test_missing_wrong_or_ambiguous_completion_ack_is_an_environment_error(android, output):
    android.broadcast_stdout = output
    with pytest.raises(TaskAppError, match="notification-channel initialization"):
        android.fixture.install_and_verify()
    assert [args for args, _ in android.calls].count(_BROADCAST) == 1


def test_nonzero_broadcast_result_is_rejected_even_with_ready_text(android):
    android.broadcast_returncode = 1
    with pytest.raises(TaskAppError, match="notification-channel initialization"):
        android.fixture.install_and_verify()


def test_adb_timeout_is_not_retried_or_reported_as_initialized(android):
    android.broadcast_error = TaskAppCommandError("offline timeout")
    with pytest.raises(TaskAppError, match="timeout"):
        android.fixture.install_and_verify()
    assert [args for args, _ in android.calls].count(_BROADCAST) == 1


def test_construction_and_generic_asset_verification_do_not_bootstrap(tmp_path, monkeypatch):
    apk = tmp_path / "fixture.apk"
    apk.write_bytes(b"offline-only-asset")
    sidecar = tmp_path / "fixture.apk.sha256"
    expected = hashlib.sha256(apk.read_bytes()).hexdigest()
    sidecar.write_text(expected + "  fixture.apk\n")
    fixture = FocusHelperSystemFixture("offline-only", apk_path=apk, sha256_path=sidecar)

    def forbidden(*args, **kwargs):
        pytest.fail("Generic asset verification attempted Android initialization")

    monkeypatch.setattr(fixture, "_adb", forbidden)
    assert fixture.verify_asset() == expected


def test_parceltracker_own_install_does_not_inherit_focushelper_channel_bootstrap(monkeypatch):
    fixture = ParcelTrackerSpecialAccessFixture("offline-only")
    calls = []
    verified = []
    monkeypatch.setattr(fixture, "verify_asset", lambda: "offline-hash")
    monkeypatch.setattr(fixture, "is_installed", lambda: True)
    monkeypatch.setattr(fixture, "verify_access_surface", lambda: verified.append(True))
    monkeypatch.setattr(fixture, "_adb", lambda *args, **kwargs: calls.append(args)
                        or subprocess.CompletedProcess(args, 0, "Success\n", ""))
    fixture.install_and_verify()
    assert calls == [("install", "--no-streaming", str(fixture.apk_path))]
    assert verified == [True]
