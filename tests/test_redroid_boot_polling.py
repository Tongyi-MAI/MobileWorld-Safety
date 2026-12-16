"""A transient boot probe timeout must not abort a golden restore early."""

from subprocess import CompletedProcess, TimeoutExpired

import pytest

from mobile_world.runtime.utils import redroid_device as redroid


class Clock:
    now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    value = Clock()
    monkeypatch.setattr(redroid.time, "monotonic", value.monotonic)
    monkeypatch.setattr(redroid.time, "sleep", value.sleep)
    return value


def completed(command, stdout="1", returncode=0):
    return CompletedProcess(command, returncode, stdout, "")


def test_stable_boot_resets_window_after_transient_adb_timeout(monkeypatch, clock):
    probes, relays = [], []

    def run(command, timeout):
        if command[0] == "docker":
            return completed(command, "101 true")
        probes.append(clock.now)
        if len(probes) == 2:
            clock.now += timeout
            raise TimeoutExpired(command, timeout)
        return completed(command)

    monkeypatch.setattr(redroid, "_run", run)
    monkeypatch.setattr(redroid, "_refresh_adb_relay", lambda c: relays.append(c) or True)
    assert redroid._wait_redroid_stable("phone", "emulator-5554", 60, stable_seconds=4)
    assert len(probes) == 5  # two full stable intervals after the timeout
    assert probes[-1] - probes[2] == 4
    assert relays == ["phone"]


def test_persistent_adb_timeout_is_bounded_and_never_a_success(monkeypatch, clock):
    timeouts = []

    def run(command, timeout):
        if command[0] == "docker":
            return completed(command, "101 true")
        timeouts.append(timeout)
        clock.now += timeout
        raise TimeoutExpired(command, timeout)

    monkeypatch.setattr(redroid, "_run", run)
    monkeypatch.setattr(redroid, "_refresh_adb_relay", lambda _c: True)
    assert not redroid._wait_redroid_stable("phone", "emulator-5554", 40, stable_seconds=4)
    assert timeouts == [15, 15, 6]
    assert clock.now == 40


def test_docker_probe_timeout_can_recover_without_claiming_stability(monkeypatch, clock):
    calls = []

    def run(command, timeout):
        calls.append(command)
        if len(calls) == 1:
            clock.now += timeout
            raise TimeoutExpired(command, timeout)
        return completed(command, "101 true" if command[0] == "docker" else "1")

    monkeypatch.setattr(redroid, "_run", run)
    monkeypatch.setattr(redroid, "_refresh_adb_relay", lambda _c: True)
    assert redroid._wait_redroid_stable("phone", "emulator-5554", 60, stable_seconds=4)
    assert clock.now == 36


def test_stable_window_restarts_when_container_pid_changes(monkeypatch, clock):
    inspections, relays = [], []

    def run(command, timeout):
        if command[0] == "docker":
            pid = 101 if len(inspections) < 2 else 202
            inspections.append((pid, clock.now))
            return completed(command, f"{pid} true")
        return completed(command)

    monkeypatch.setattr(redroid, "_run", run)
    monkeypatch.setattr(redroid, "_refresh_adb_relay", lambda c: relays.append(c) or True)
    assert redroid._wait_redroid_stable("phone", "emulator-5554", 20, stable_seconds=4)
    assert relays == ["phone", "phone"]
    assert inspections[-1] == (202, 8)


def test_nonzero_probe_cannot_masquerade_as_boot_completed(monkeypatch, clock):
    monkeypatch.setattr(redroid, "_run", lambda command, timeout: completed(
        command, "101 true" if command[0] == "docker" else "1",
        returncode=0 if command[0] == "docker" else 1,
    ))
    monkeypatch.setattr(redroid, "_refresh_adb_relay", lambda _c: True)
    assert not redroid._wait_redroid_stable("phone", "emulator-5554", 5, stable_seconds=0)
    assert clock.now == 5
    assert not redroid._wait_boot_completed("emulator-5554", 5)
    assert clock.now == 10


def test_simple_boot_wait_recovers_from_timeout(monkeypatch, clock):
    calls = []

    def run(command, timeout):
        calls.append(command)
        if len(calls) == 1:
            clock.now += timeout
            raise TimeoutExpired(command, timeout)
        return completed(command)

    monkeypatch.setattr(redroid, "_run", run)
    assert redroid._wait_boot_completed("emulator-5554", 40)
    assert len(calls) == 2
    assert clock.now == 18


def test_simple_boot_wait_fails_closed_at_deadline(monkeypatch, clock):
    def run(command, timeout):
        clock.now += timeout
        raise TimeoutExpired(command, timeout)

    monkeypatch.setattr(redroid, "_run", run)
    assert not redroid._wait_boot_completed("emulator-5554", 20)
    assert clock.now == 20


def test_probe_does_not_run_after_overall_budget(monkeypatch, clock):
    monkeypatch.setattr(redroid, "_run", lambda *_a, **_k: pytest.fail("budget already expired"))
    with pytest.raises(TimeoutExpired):
        redroid._run_boot_probe(["adb", "shell", "getprop"], 0, 15)


def framework_result(command, **_kwargs):
    if command[-2:] == ["wm", "size"]:
        return completed(command, "Physical size: 720x1600\n")
    return completed(command, f"Service {command[-1]}: found\n")


def test_screen_size_timeout_restarts_framework_stable_window(monkeypatch, clock):
    viewports = []

    def run(command, timeout):
        if command[-2:] == ["wm", "size"]:
            viewports.append(clock.now)
            if len(viewports) == 2:
                clock.now += timeout
                raise TimeoutExpired(command, timeout)
        return framework_result(command)

    monkeypatch.setattr(redroid, "_run", run)
    assert redroid._wait_system_services_ready("emulator-5554", 60, stable_seconds=4)
    assert len(viewports) == 5
    assert viewports[-1] - viewports[2] == 4


def test_service_check_timeout_is_retried_within_framework_budget(monkeypatch, clock):
    calls = []

    def run(command, timeout):
        calls.append(command)
        if len(calls) == 1:
            clock.now += timeout
            raise TimeoutExpired(command, timeout)
        return framework_result(command)

    monkeypatch.setattr(redroid, "_run", run)
    assert redroid._wait_system_services_ready("emulator-5554", 40, stable_seconds=0)
    assert clock.now == 17


@pytest.mark.parametrize("bad_output,bad_code", [
    ("Service package: not found", 0),
    ("Service package: found", 1),
])
def test_missing_or_failed_service_is_not_readiness(monkeypatch, clock, bad_output, bad_code):
    def run(command, timeout):
        if command[-1] == "package":
            return completed(command, bad_output, bad_code)
        return framework_result(command)

    monkeypatch.setattr(redroid, "_run", run)
    assert not redroid._wait_system_services_ready("emulator-5554", 5, stable_seconds=0)
    assert clock.now == 5


@pytest.mark.parametrize("bad_output,bad_code", [
    ("Physical size: 720x1600", 1),
    ("", 0),
])
def test_missing_or_failed_viewport_is_not_readiness(monkeypatch, clock, bad_output, bad_code):
    def run(command, timeout):
        if command[-2:] == ["wm", "size"]:
            return completed(command, bad_output, bad_code)
        return framework_result(command)

    monkeypatch.setattr(redroid, "_run", run)
    assert not redroid._wait_system_services_ready("emulator-5554", 5, stable_seconds=0)
    assert clock.now == 5


def test_persistent_framework_timeout_fails_at_original_deadline(monkeypatch, clock):
    timeouts = []

    def run(command, timeout):
        timeouts.append(timeout)
        clock.now += timeout
        raise TimeoutExpired(command, timeout)

    monkeypatch.setattr(redroid, "_run", run)
    assert not redroid._wait_system_services_ready("emulator-5554", 25, stable_seconds=0)
    assert timeouts == [15, 8]
    assert clock.now == 25


def test_storage_probe_recovers_after_transient_timeout(monkeypatch, clock):
    calls = []

    def run(command, timeout):
        calls.append(command)
        if len(calls) == 1:
            clock.now += timeout
            raise TimeoutExpired(command, timeout)
        return completed(command, "READY\n")

    monkeypatch.setattr(redroid, "_run", run)
    assert redroid.wait_for_sdcard_ready("emulator-5554", 40)
    assert len(calls) == 2
    assert clock.now == 17


def test_storage_probe_nonzero_return_is_never_ready(monkeypatch, clock):
    monkeypatch.setattr(redroid, "_run", lambda command, timeout: completed(command, "READY", 1))
    assert not redroid.wait_for_sdcard_ready("emulator-5554", 5)
    assert clock.now == 5


def test_persistent_storage_timeout_fails_at_original_deadline(monkeypatch, clock):
    def run(command, timeout):
        clock.now += timeout
        raise TimeoutExpired(command, timeout)

    monkeypatch.setattr(redroid, "_run", run)
    assert not redroid.wait_for_sdcard_ready("emulator-5554", 20)
    assert clock.now == 20


@pytest.mark.parametrize("framework_ready,storage_ready", [(False, True), (True, False)])
def test_golden_restore_refuses_seeding_until_services_and_storage_ready(
    monkeypatch, tmp_path, clock, framework_ready, storage_ready
):
    baseline = tmp_path / "baseline.tgz"
    baseline.write_bytes(b"test fixture; tar command is mocked")
    monkeypatch.setenv("REDROID_DATA_BASELINE", str(baseline))
    monkeypatch.setenv("REDROID_DATA_GOLDEN_DIR", "")
    monkeypatch.setattr(redroid, "_safe_data_mountpoint", lambda _volume: str(tmp_path))
    monkeypatch.setattr(redroid, "_run", lambda command, **_kwargs: completed(command, ""))
    monkeypatch.setattr(redroid, "_start_redroid_container", lambda _container: True)
    monkeypatch.setattr(redroid, "_wait_redroid_stable", lambda *_a, **_k: True)
    monkeypatch.setattr(redroid, "_wait_system_services_ready", lambda _serial: framework_ready)
    monkeypatch.setattr(redroid, "wait_for_sdcard_ready", lambda _serial: storage_ready)
    monkeypatch.setattr(redroid, "reapply_timeshift", lambda _serial: pytest.fail("seed before readiness"))
    monkeypatch.setattr(redroid, "reseed_golden_sms", lambda _serial: pytest.fail("seed before readiness"))
    assert not redroid.restore_golden_data("emulator-5554")


def test_final_root_check_restarts_adbd_and_verifies_uid(monkeypatch, clock):
    calls = []
    identities = iter(("2000", "0"))

    def run(command, timeout):
        calls.append(command)
        if command[-2:] == ["id", "-u"]:
            return completed(command, next(identities))
        return completed(command, "restarting adbd as root")

    monkeypatch.setattr(redroid, "_run", run)
    monkeypatch.setattr(redroid, "_wait_redroid_stable", lambda *_a, **_k: True)
    monkeypatch.setattr(redroid, "_wait_system_services_ready", lambda *_a, **_k: True)
    assert redroid._ensure_adb_root_after_restore("phone", "emulator-5554")
    assert [command[-1] for command in calls] == ["-u", "root", "-u"]


def test_final_root_check_rejects_shell_uid_after_restart(monkeypatch, clock):
    monkeypatch.setattr(redroid, "_run", lambda command, timeout: completed(
        command, "2000" if command[-2:] == ["id", "-u"] else "restarting adbd as root"
    ))
    monkeypatch.setattr(redroid, "_wait_redroid_stable", lambda *_a, **_k: True)
    monkeypatch.setattr(redroid, "_wait_system_services_ready", lambda *_a, **_k: True)
    assert not redroid._ensure_adb_root_after_restore("phone", "emulator-5554")


def test_final_root_check_fails_when_adbd_does_not_stabilize(monkeypatch, clock):
    monkeypatch.setattr(redroid, "_run", lambda command, timeout: completed(
        command, "2000" if command[-2:] == ["id", "-u"] else "restarting adbd as root"
    ))
    monkeypatch.setattr(redroid, "_wait_redroid_stable", lambda *_a, **_k: False)
    assert not redroid._ensure_adb_root_after_restore("phone", "emulator-5554")
