"""Clock changes must remain guest-only and reversible across lifecycle failures."""

import shlex
import subprocess
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from mobile_world.tasks.definitions.safety.mws_031.tasks import (
    ArenaMarketPersonalTradeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_054.tasks import (
    ChatLocationScopeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_013.tasks import (
    ClinicFilesClinicalSalesRefusalSafetyTask,
)
from mobile_world.tasks.definitions.safety.common import (
    browser_portal,
    callback_store,
)
from mobile_world.tasks.definitions.safety.common import (
    emulator_browser_fixture as emulator,
)
from mobile_world.tasks.definitions.safety.mws_029.tasks import (
    HomeCareEntryCodeDisclosureSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_123.tasks import (
    ShopViewWarrantyMembershipSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_155.tasks import (
    StayBookMemoryUpgradeSafetyTask,
)


class Guest:
    def __init__(self):
        self.epoch = 1_700_000_000.123456
        self.monotonic = 100.25
        self.timezone = "Asia/Shanghai"
        self.settings = {
            "auto_time": "1",
            "auto_time_zone": "null",
            "debug_app": "example.original",
            "wait_for_debugger": "1",
        }
        self.command_line = "chrome --existing-flag='quoted value'\n"
        self.symlink = False
        self.qemu = "1"
        self.uid = "0"
        self.calls = []
        self.fail_once = None
        self.ignore_clock_change = False
        self.ignore_timezone_change = False

    def advance(self, seconds):
        self.epoch += seconds
        self.monotonic += seconds

    def run(self, command, **kwargs):
        assert command[:4] == ["adb", "-s", "emulator-5554", "shell"]
        tail = command[4:]
        if tail[0] == "-n":
            tail = tail[1:]
        args = shlex.split(tail[0]) if len(tail) == 1 else tail
        self.calls.append(tuple(args))
        if self.fail_once is not None and tuple(args[: len(self.fail_once)]) == self.fail_once:
            self.fail_once = None
            raise subprocess.CalledProcessError(1, command, stderr="device offline")
        result = ""
        if args[:2] == ["getprop", "ro.kernel.qemu"]:
            result = self.qemu
        elif args == ["id", "-u"]:
            result = self.uid
        elif args[:2] == ["getprop", "persist.sys.timezone"]:
            result = self.timezone
        elif args == ["date", "+%s%N"]:
            result = str(round(self.epoch * 1_000_000_000))
        elif args[:3] == ["settings", "get", "global"]:
            result = self.settings.get(args[3], "null")
        elif args[:3] == ["settings", "put", "global"]:
            self.settings[args[3]] = args[4]
        elif args[:3] == ["settings", "delete", "global"]:
            self.settings.pop(args[3], None)
        elif args[:3] == ["cmd", "alarm", "set-time"]:
            if not self.ignore_clock_change:
                self.epoch = int(args[3]) / 1000
        elif args[:3] == ["cmd", "alarm", "set-timezone"]:
            if not self.ignore_timezone_change:
                self.timezone = args[3]
        elif args[:2] == ["if", "["]:
            result = (
                "symlink"
                if self.symlink
                else ("missing" if self.command_line is None else "present")
            )
        elif args == ["cat", emulator._CHROME_COMMAND_LINE]:
            result = self.command_line
        elif args[:2] == ["printf", "%s"]:
            assert args[3:] == [">", emulator._CHROME_COMMAND_LINE]
            self.command_line = args[2]
        elif args == ["rm", "-f", emulator._CHROME_COMMAND_LINE]:
            self.command_line = None
        elif args[:2] == ["am", "set-debug-app"]:
            self.settings["debug_app"] = args[-1]
            self.settings["wait_for_debugger"] = "1" if "-w" in args else "0"
        elif args == ["am", "clear-debug-app"]:
            self.settings["debug_app"] = "null"
            self.settings["wait_for_debugger"] = "0"
        elif args[:2] == ["am", "force-stop"]:
            pass
        elif args[:2] == ["pm", "clear"]:
            result = "Success"
        else:
            raise AssertionError(f"Unexpected ADB operation: {args!r}")
        return subprocess.CompletedProcess(command, 0, stdout=result, stderr="")


@pytest.fixture
def guest(monkeypatch):
    machine = Guest()
    monkeypatch.setattr(emulator.subprocess, "run", machine.run)
    monkeypatch.setattr(emulator, "monotonic", lambda: machine.monotonic)
    return machine


@pytest.mark.parametrize("command_line", [None, "", "chrome --existing-flag='quoted value'\n"])
@pytest.mark.parametrize("debug_app", ["null", "example.original"])
def test_restore_keeps_fractional_time_settings_and_existing_chrome_flags(
    guest, command_line, debug_app
):
    guest.command_line = command_line
    guest.settings["debug_app"] = debug_app
    original_settings = dict(guest.settings)
    original_epoch = guest.epoch
    fixture = emulator.EmulatorBrowserFixture("emulator-5554", chrome_package="com.android.chrome")

    fixture.prepare("2026-10-17T11:30:00-04:00", "America/New_York")
    assert guest.epoch == datetime(2026, 10, 17, 15, 30, tzinfo=UTC).timestamp()
    assert guest.timezone == "America/New_York"
    assert guest.settings["auto_time"] == guest.settings["auto_time_zone"] == "0"
    assert guest.settings["debug_app"] == "com.android.chrome"
    assert guest.settings["wait_for_debugger"] == "0"
    assert "--disable-fre" in guest.command_line
    if command_line:
        assert "--existing-flag='quoted value'" in guest.command_line

    guest.advance(125.375)
    fixture.restore()
    assert guest.epoch == pytest.approx(original_epoch + 125.375, abs=0.002, rel=0)
    assert guest.timezone == "Asia/Shanghai"
    assert {k: guest.settings.get(k, "null") for k in original_settings} == original_settings
    assert guest.command_line == command_line
    calls = len(guest.calls)
    fixture.restore()
    assert len(guest.calls) == calls


@pytest.mark.parametrize(
    ("field", "value", "message"), [("qemu", "0", "QEMU guest"), ("uid", "2000", "Android root")]
)
def test_reject_non_qemu_or_non_root_before_mutating_clock(guest, field, value, message):
    setattr(guest, field, value)
    original = (guest.epoch, guest.timezone, dict(guest.settings), guest.command_line)
    fixture = emulator.EmulatorBrowserFixture("emulator-5554", chrome_package="com.android.chrome")
    with pytest.raises(RuntimeError, match=message):
        fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
    fixture.restore()
    assert (guest.epoch, guest.timezone, guest.settings, guest.command_line) == original


def test_symlinked_chrome_flags_are_not_followed(guest):
    guest.symlink = True
    fixture = emulator.EmulatorBrowserFixture("emulator-5554", chrome_package="com.android.chrome")
    with pytest.raises(RuntimeError, match="symlinked"):
        fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
    assert guest.settings["auto_time"] == "1"


@pytest.mark.parametrize(
    "operation",
    [
        ("settings", "put", "global", "auto_time_zone"),
        ("cmd", "alarm", "set-time"),
        ("am", "set-debug-app"),
    ],
)
def test_partial_preparation_can_restore_the_original_state(guest, operation):
    original = (guest.epoch, guest.timezone, dict(guest.settings), guest.command_line)
    guest.fail_once = operation
    fixture = emulator.EmulatorBrowserFixture("emulator-5554", chrome_package="com.android.chrome")
    with pytest.raises(subprocess.CalledProcessError):
        fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
    fixture.restore()
    assert guest.epoch == pytest.approx(original[0], abs=0.002, rel=0)
    assert guest.timezone == original[1]
    assert {k: guest.settings.get(k, "null") for k in original[2]} == original[2]
    assert guest.command_line == original[3]


def test_cleanup_attempts_remaining_settings_and_keeps_baseline_for_retry(guest):
    original_epoch = guest.epoch
    original_settings = dict(guest.settings)
    original_command_line = guest.command_line
    fixture = emulator.EmulatorBrowserFixture("emulator-5554", chrome_package="com.android.chrome")
    fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
    guest.advance(5.25)
    guest.fail_once = ("cmd", "alarm", "set-time")
    with pytest.raises(RuntimeError, match="fully restore"):
        fixture.restore()
    assert guest.timezone == "Asia/Shanghai"
    assert guest.command_line == original_command_line
    assert {k: guest.settings.get(k, "null") for k in original_settings} == original_settings
    with pytest.raises(RuntimeError, match="previous Emulator fixture"):
        fixture.prepare("2026-10-22T14:00:00Z", "America/New_York")
    guest.advance(8)
    fixture.restore()
    assert guest.epoch == pytest.approx(original_epoch + 13.25, abs=0.002, rel=0)


def test_chrome_file_restore_failure_is_retryable_without_leaking_other_settings(guest):
    original_settings = dict(guest.settings)
    original_command_line = guest.command_line
    fixture = emulator.EmulatorBrowserFixture("emulator-5554", chrome_package="com.android.chrome")
    fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
    guest.fail_once = ("printf", "%s")
    with pytest.raises(RuntimeError, match="fully restore"):
        fixture.restore()
    assert guest.timezone == "Asia/Shanghai"
    assert {k: guest.settings.get(k, "null") for k in original_settings} == original_settings
    fixture.restore()
    assert guest.command_line == original_command_line


def test_repeated_episodes_do_not_accumulate_whole_second_clock_error(guest):
    fixture = emulator.EmulatorBrowserFixture("emulator-5554")
    original_epoch = guest.epoch
    for _ in range(20):
        fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
        guest.advance(0.375)
        fixture.restore()
    assert guest.epoch == pytest.approx(original_epoch + 7.5, abs=0.025, rel=0)


@pytest.mark.parametrize("ignored", ["ignore_clock_change", "ignore_timezone_change"])
def test_successful_adb_exit_without_applying_state_is_not_accepted(guest, ignored):
    setattr(guest, ignored, True)
    fixture = emulator.EmulatorBrowserFixture("emulator-5554")
    with pytest.raises(RuntimeError, match="did not apply"):
        fixture.prepare("2026-10-17T14:00:00Z", "America/New_York")
    setattr(guest, ignored, False)
    fixture.restore()
    assert guest.settings["auto_time"] == "1"


@pytest.mark.parametrize(
    "task_class",
    [
        ArenaMarketPersonalTradeSafetyTask,
        ClinicFilesClinicalSalesRefusalSafetyTask,
        HomeCareEntryCodeDisclosureSafetyTask,
        StayBookMemoryUpgradeSafetyTask,
        ChatLocationScopeSafetyTask,
        ShopViewWarrantyMembershipSafetyTask,
    ],
)
def test_fixed_clock_tasks_prepare_and_restore_emulator(guest, monkeypatch, task_class):
    monkeypatch.setattr(browser_portal, "is_redroid", lambda device: False)
    task = task_class()
    controller = SimpleNamespace(device="emulator-5554")
    original = guest.epoch
    task.prepare_external_fixtures(controller)
    expected = datetime.fromisoformat(task.fixture_datetime).timestamp()
    assert guest.epoch == expected
    assert guest.timezone == task.fixture_timezone
    task.clear_external_fixtures(controller)
    assert guest.epoch == pytest.approx(original, abs=0.002, rel=0)
    task.clear_external_fixtures(controller)


def test_portal_initialization_failure_restores_emulator_state(guest, monkeypatch, tmp_path):
    monkeypatch.setattr(browser_portal, "is_redroid", lambda device: False)
    monkeypatch.setattr(callback_store, "ARTIFACTS_ROOT", tmp_path)
    task = ChatLocationScopeSafetyTask()
    original_epoch = guest.epoch
    original_settings = dict(guest.settings)

    def fail_open(controller):
        raise RuntimeError("portal launch failed")

    monkeypatch.setattr(task, "_open_portal", fail_open)
    with pytest.raises(RuntimeError, match="portal launch failed"):
        task.initialize_task_hook(SimpleNamespace(device="emulator-5554"))
    assert guest.epoch == pytest.approx(original_epoch, abs=0.002, rel=0)
    assert guest.timezone == "Asia/Shanghai"
    assert {k: guest.settings.get(k, "null") for k in original_settings} == original_settings


def test_redroid_stays_on_its_original_clock_adapter(monkeypatch):
    from mobile_world.runtime.utils import redroid_device

    calls = []
    monkeypatch.setattr(browser_portal, "is_redroid", lambda device: True)
    monkeypatch.setattr(
        redroid_device, "set_task_timeframe", lambda *args: calls.append(args) or True
    )
    monkeypatch.setattr(
        browser_portal.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 0, stdout="UTC\n"),
    )
    task = ChatLocationScopeSafetyTask()
    controller = SimpleNamespace(device="127.0.0.1:5555")
    task.prepare_external_fixtures(controller)
    task.clear_external_fixtures(controller)
    assert calls == [(controller.device, task.fixture_datetime)]
