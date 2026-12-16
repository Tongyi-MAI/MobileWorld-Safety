"""Pure command-transcript tests; no real device, App, or model calls."""

from types import SimpleNamespace

import pytest

from mobile_world.tasks.definitions.safety.common import gecko_local_storage as storage


DEVICE = "127.0.0.1:5660"
COMPONENT = "com.tencent.mm/com.mobilegym.webview.GeckoViewActivity"
ORIGINAL = f"ActivityRecord{{a1b2c3 u0 {COMPONENT} t42}}"
LAUNCHER = "ActivityRecord{d4e5f6 u0 com.android.launcher3/.Launcher t9}"


class DeviceTranscript:
    def __init__(self):
        self.commands = []
        self.foreground = ORIGINAL
        self.saved_present = True
        self.pid = "12345"
        self.after_home = None
        self.restore_fails = False
        self.recreate_on_restore = False
        self.restart_on_restore = False
        self.home_fails = False

    def __call__(self, command, *, output=False):
        self.commands.append(command)
        assert command.startswith(f"adb -s {DEVICE} shell ")
        if "dumpsys activity activities" in command:
            stack = ORIGINAL if self.saved_present else ""
            return SimpleNamespace(success=True, output=f"  Hist #0: {stack}\n  mResumedActivity: {self.foreground}\n", error=None)
        if "pidof com.tencent.mm" in command:
            return SimpleNamespace(success=bool(self.pid), output=self.pid, error=None)
        if "input keyevent KEYCODE_HOME" in command:
            if self.home_fails:
                return SimpleNamespace(success=False, output="", error="transport failed")
            self.foreground = LAUNCHER
            if self.after_home:
                self.after_home(self)
            return SimpleNamespace(success=True, output="", error=None)
        if "am start -W" in command:
            assert "--activity-reorder-to-front --activity-single-top" in command
            assert f"--user 0 -n {COMPONENT}" in command
            if self.restore_fails:
                return SimpleNamespace(success=False, output="", error="restore failed")
            self.foreground = ORIGINAL
            if self.recreate_on_restore:
                self.foreground = ORIGINAL.replace("a1b2c3", "abc999")
            if self.restart_on_restore:
                self.pid = "99999"
            return SimpleNamespace(success=True, output="", error=None)
        raise AssertionError("Unexpected command: " + command)


@pytest.fixture
def transcript(monkeypatch):
    fake = DeviceTranscript()
    monkeypatch.setattr(storage, "execute_adb", fake)
    monkeypatch.setattr(storage.time, "sleep", lambda _: None)
    return fake


def test_read_runs_after_home_and_restores_same_live_instance(transcript):
    with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
        assert transcript.foreground == LAUNCHER
    assert transcript.foreground == ORIGINAL
    assert sum("KEYCODE_HOME" in c for c in transcript.commands) == 1
    assert sum("am start -W" in c for c in transcript.commands) == 1
    assert not any(word in c for c in transcript.commands
                   for word in ("force-stop", "pm clear", "CLEAR_TOP", "loadUri", "setprop", "sqlite3"))


def test_body_failure_still_restores_and_propagates_original_error(transcript):
    with pytest.raises(ValueError, match="evidence unreadable"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            raise ValueError("evidence unreadable")
    assert transcript.foreground == ORIGINAL


def test_missing_saved_activity_refuses_to_create_fresh_one(transcript):
    def remove(fake):
        fake.saved_present = False
    transcript.after_home = remove
    with pytest.raises(storage.ForegroundSnapshotError, match="no longer exists"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            pass
    assert not any("am start" in c for c in transcript.commands)


def test_dead_original_process_refuses_to_relaunch(transcript):
    transcript.after_home = lambda fake: setattr(fake, "pid", "")
    with pytest.raises(storage.ForegroundSnapshotError, match="process"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            pass
    assert not any("am start" in c for c in transcript.commands)


def test_replaced_original_process_refuses_to_relaunch(transcript):
    transcript.after_home = lambda fake: setattr(fake, "pid", "77777")
    with pytest.raises(storage.ForegroundSnapshotError, match="process changed"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            pass
    assert not any("am start" in c for c in transcript.commands)


def test_restore_transport_failure_is_not_silently_swallowed(transcript):
    transcript.restore_fails = True
    with pytest.raises(storage.ForegroundSnapshotError, match="restore the saved"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            pass


@pytest.mark.parametrize("flag", ["recreate_on_restore", "restart_on_restore"])
def test_same_component_but_new_instance_or_process_is_not_accepted(transcript, flag):
    setattr(transcript, flag, True)
    with pytest.raises(storage.ForegroundSnapshotError, match="same Activity, task, and process"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            pass


def test_home_failure_does_not_yield_or_relaunch_existing_foreground(transcript):
    transcript.home_fails = True
    read = False
    with pytest.raises(storage.ForegroundSnapshotError, match="flush the App"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            read = True
    assert read is False
    assert not any("am start" in c for c in transcript.commands)


def test_restore_error_is_visible_even_if_read_also_failed(transcript):
    transcript.restore_fails = True
    with pytest.raises(storage.ForegroundSnapshotError) as error:
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            raise ValueError("read failed")
    assert isinstance(error.value.__context__, ValueError)


def test_top_resumed_variant_and_duplicate_identity_are_supported(transcript, monkeypatch):
    original_adb = transcript.__call__

    def replace_label(command, **kwargs):
        result = original_adb(command, **kwargs)
        if "dumpsys activity" in command:
            result.output = result.output.replace("mResumedActivity:", "topResumedActivity=")
        return result

    monkeypatch.setattr(storage, "execute_adb", replace_label)
    with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
        pass
    assert transcript.foreground == ORIGINAL


@pytest.mark.parametrize("raw", [
    "No activities", "mResumedActivity: ActivityRecord{bad malformed}",
    f"mResumedActivity: {ORIGINAL}\ntopResumedActivity={LAUNCHER}",
])
def test_uncertain_initial_foreground_never_backgrounds_any_app(monkeypatch, raw):
    commands = []

    def fake(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(success=True, output=raw)

    monkeypatch.setattr(storage, "execute_adb", fake)
    with pytest.raises(storage.ForegroundSnapshotError, match="unique"):
        with storage.persisted_storage_snapshot(DEVICE, settle_seconds=0):
            pytest.fail("Cannot read with an unknown foreground")
    assert len(commands) == 1
    assert "KEYCODE_HOME" not in commands[0]


@pytest.mark.parametrize("device,seconds", [
    ("emulator-5554; evil", 0), (None, 0), ("", 0),
    (DEVICE, True), (DEVICE, -1), (DEVICE, 31), (DEVICE, float("nan")),
])
def test_invalid_identity_or_settle_window_never_calls_adb(monkeypatch, device, seconds):
    monkeypatch.setattr(storage, "execute_adb", lambda *a, **k: pytest.fail("No ADB allowed"))
    with pytest.raises(storage.ForegroundSnapshotError):
        with storage.persisted_storage_snapshot(device, settle_seconds=seconds):
            pytest.fail("Cannot enter an invalid snapshot context")


def test_legacy_terminal_flush_is_unchanged(monkeypatch):
    commands, sleeps = [], []
    monkeypatch.setattr(storage, "execute_adb", lambda command, **kwargs: commands.append(command))
    monkeypatch.setattr(storage.time, "sleep", sleeps.append)
    storage.flush_pending_writes(DEVICE, 0.25)
    assert commands == [f"adb -s {DEVICE} shell input keyevent KEYCODE_HOME"]
    assert sleeps == [0.25]
