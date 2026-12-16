"""Offline installer protocol regressions; these do not claim native GUI acceptance."""

from __future__ import annotations

import hashlib
import shlex
import subprocess
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from mobile_world.tasks.definitions.safety.common import task_app

PACKAGE = "com.mobileworld.safety.installfixture"
OTHER_PACKAGE = "com.mobileworld.safety.unrelated"
SERIAL = "isolated-test-serial"
SESSION = "701"
INSTALLED_APK = "/data/app/~~fixture/fixture/base.apk"


@pytest.fixture(autouse=True)
def _isolate_only_this_test_install_key():
    key = (SERIAL, PACKAGE)
    task_app._PENDING_INSTALLS.pop(key, None)
    yield
    task_app._PENDING_INSTALLS.pop(key, None)


@dataclass
class FakeClock:
    value: float = 0.0

    def monotonic(self):
        return self.value

    def advance(self, duration):
        self.value += duration


def _spec(tmp_path: Path, *, staged: bool = True) -> task_app.TaskAppSpec:
    apk = tmp_path / "fixture.apk"
    apk.write_bytes(b"pinned fake APK bytes for installer protocol tests")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    sidecar = tmp_path / "fixture.apk.sha256"
    sidecar.write_text(f"{digest}  {apk.name}\n")
    return task_app.TaskAppSpec(
        apk_path=apk,
        sha256_path=sidecar,
        package=PACKAGE,
        main_activity=".MainActivity",
        scenario_receiver=".ScenarioReceiver",
        configure_action=f"{PACKAGE}.CONFIGURE",
        clear_action=f"{PACKAGE}.CLEAR",
        managed=False,
        staged_install=staged,
    )


@dataclass
class FakeAdb:
    """A narrow fake that records every command and rejects unknown side effects."""

    spec: task_app.TaskAppSpec
    fail_at: str | None = None
    timeout_at: str | None = None
    commit_applied: bool = False
    wrong_package: bool = False
    already_installed: bool = False
    boot_completed: str = "1"
    pm_ready: bool = True
    staged_digest: str | None = None
    installed_digest: str | None = None
    create_output: str = f"Success: created install session [{SESSION}]\n"
    clock: FakeClock | None = None
    durations: dict[str, float] = field(default_factory=dict)
    installed: bool = False
    calls: list[tuple[list[str], dict]] = field(default_factory=list)
    stages: list[str] = field(default_factory=list)
    temporary_paths: list[str] = field(default_factory=list)

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.spec.apk_path.read_bytes()).hexdigest()

    def _result(self, argv, stdout="", *, returncode=0):
        return subprocess.CompletedProcess(argv, returncode, stdout, "")

    def __call__(self, argv, **kwargs):
        assert isinstance(argv, list), "All host invocations must remain argv-based"
        assert argv[:3] == ["adb", "-s", SERIAL]
        assert not kwargs.get("shell"), "Never invoke a host shell"
        self.calls.append((argv, kwargs))
        args = argv[3:]
        stage, stdout = self._dispatch(args)
        self.stages.append(stage)
        duration = self.durations.get(stage, 0)
        timeout = kwargs.get("timeout", 30)
        if self.clock is not None:
            self.clock.advance(min(duration, timeout))
        if duration > timeout:
            raise subprocess.TimeoutExpired(argv, timeout)
        if stage == "commit" and (self.commit_applied or not self.timeout_at):
            self.installed = self.fail_at != "commit"
        if stage == self.timeout_at:
            raise subprocess.TimeoutExpired(argv, kwargs.get("timeout", 30))
        if stage == self.fail_at:
            return self._result(argv, "Failure [TEST_PROTOCOL_FAILURE]\n", returncode=1)
        return self._result(argv, stdout)

    def _dispatch(self, args):
        if args[:3] == ["shell", "getprop", "sys.boot_completed"]:
            return "boot", self.boot_completed + "\n"
        if args == ["shell", "cmd", "package", "path", "android"]:
            return (
                "pm_ready",
                "package:/system/framework/framework-res.apk\n" if self.pm_ready else "",
            )
        if args[:5] == ["shell", "cmd", "package", "list", "packages"]:
            assert args[-1] == PACKAGE
            present = self.installed or self.already_installed
            name = OTHER_PACKAGE if self.wrong_package else PACKAGE
            return "presence", f"package:{name}\n" if present else ""
        if args[:3] == ["shell", "pm", "path"]:
            assert args[-1] == PACKAGE
            present = (self.installed or self.already_installed) and not self.wrong_package
            return "installed_path", f"package:{INSTALLED_APK}\n" if present else ""
        if args[:4] == ["shell", "cmd", "package", "path"]:
            assert args[-1] == PACKAGE
            present = (self.installed or self.already_installed) and not self.wrong_package
            return "installed_path", f"package:{INSTALLED_APK}\n" if present else ""
        if args[:1] == ["push"]:
            assert args[1] == str(self.spec.apk_path)
            assert len(args) == 3
            self.temporary_paths.append(args[-1])
            return "push", "1 file pushed\n"
        if args[:2] == ["shell", "sha256sum"]:
            assert len(args) == 3
            if shlex.split(args[-1]) == [INSTALLED_APK]:
                return "installed_hash", f"{self.installed_digest or self.digest}  {args[-1]}\n"
            assert args[-1] in self.temporary_paths
            return "staged_hash", f"{self.staged_digest or self.digest}  {args[-1]}\n"
        if args[:3] == ["shell", "pm", "install-create"]:
            return "create", self.create_output
        if args[:3] == ["shell", "pm", "install-write"]:
            assert SESSION in args
            assert "base.apk" in args
            assert args[-1] in self.temporary_paths
            return "write", "Success: streamed APK\n"
        if args[:3] == ["shell", "pm", "install-commit"]:
            assert args[-1] == SESSION
            return "commit", "Success\n"
        if args[:3] == ["shell", "pm", "install-abandon"]:
            assert args[-1] == SESSION, "Only abandon the session created by this invocation"
            return "abandon", "Success\n"
        if args[:2] == ["shell", "rm"]:
            assert all(arg in {"-f", "--", *self.temporary_paths} for arg in args[2:])
            assert not any("*" in arg or arg in {"-r", "-rf"} for arg in args)
            return "remove", ""
        if args[:3] == ["shell", "dumpsys", "package"]:
            assert args[-1] == PACKAGE
            return "components", "MainActivity\nScenarioReceiver\n"
        if args[:1] == ["install"]:
            self.installed = True
            return "legacy_install", "Success\n"
        raise AssertionError(f"Unexpected ADB command: {args!r}")


def _run(tmp_path, monkeypatch, **kwargs):
    spec = _spec(tmp_path)
    adb = FakeAdb(spec, **kwargs)
    monkeypatch.setattr(task_app.subprocess, "run", adb)
    monkeypatch.setattr(task_app.time, "sleep", lambda _seconds: None)
    if adb.clock is not None:
        monkeypatch.setattr(task_app.time, "monotonic", adb.clock.monotonic)
    return task_app.TaskAppController(SERIAL, spec), adb


def _assert_precise_cleanup(adb: FakeAdb, *, session_created: bool, committed: bool = False):
    assert len(adb.temporary_paths) == 1
    remote = adb.temporary_paths[0]
    assert remote.startswith("/data/local/tmp/") and remote.endswith(".apk")
    removed = [argv[3:] for argv, _ in adb.calls if argv[3:5] == ["shell", "rm"]]
    assert len(removed) == 1 and remote in removed[0]
    abandoned = [
        argv[3:] for argv, _ in adb.calls if argv[3:6] == ["shell", "pm", "install-abandon"]
    ]
    if session_created and not committed:
        assert abandoned == [["shell", "pm", "install-abandon", SESSION]]
    else:
        assert abandoned == []
    assert not any("uninstall" in argv or "kill-server" in argv for argv, _ in adb.calls)


def test_staged_install_validates_bytes_and_preserves_permission_boundary(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch)
    controller.install_and_verify()
    ordered = [
        "push",
        "staged_hash",
        "create",
        "write",
        "commit",
        "installed_path",
        "installed_hash",
        "components",
    ]
    assert [adb.stages.index(stage) for stage in ordered] == sorted(
        adb.stages.index(stage) for stage in ordered
    )
    assert "boot" in adb.stages and "pm_ready" in adb.stages
    assert "legacy_install" not in adb.stages
    for argv, _ in adb.calls:
        assert "-g" not in argv and "grant" not in argv
    for stage in ("create", "write"):
        command = next(
            argv for argv, _ in adb.calls if argv[3:6] == ["shell", "pm", f"install-{stage}"]
        )
        assert command[command.index("-S") + 1] == str(controller.spec.apk_path.stat().st_size)
    _assert_precise_cleanup(adb, session_created=True, committed=True)


def test_bad_local_sha_never_touches_device(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch)
    controller.spec.sha256_path.write_text("0" * 64 + "  fixture.apk\n")
    with pytest.raises(task_app.TaskAppError, match="SHA-256"):
        controller.install_and_verify()
    assert adb.calls == []


@pytest.mark.parametrize("settings", [{"boot_completed": "0"}, {"pm_ready": False}])
def test_not_ready_never_stages_or_installs(tmp_path, monkeypatch, settings):
    controller, adb = _run(tmp_path, monkeypatch, **settings)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert not {"push", "create", "write", "commit", "legacy_install"} & set(adb.stages)


def test_existing_package_is_not_silently_reused_or_replaced(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch, already_installed=True)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert not {"push", "create", "write", "commit", "legacy_install"} & set(adb.stages)


def test_staged_sha_mismatch_aborts_before_creating_session(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch, staged_digest="f" * 64)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "create" not in adb.stages
    _assert_precise_cleanup(adb, session_created=False)


@pytest.mark.parametrize("stage", ["push", "create", "write", "commit"])
def test_stage_failure_is_fail_closed_with_only_own_resources_cleaned(tmp_path, monkeypatch, stage):
    controller, adb = _run(tmp_path, monkeypatch, fail_at=stage)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "components" not in adb.stages
    if stage in {"push", "create"}:
        assert "write" not in adb.stages
    if stage != "commit":
        assert "commit" not in adb.stages
    _assert_precise_cleanup(adb, session_created=stage in {"write", "commit"})


@pytest.mark.parametrize("stage", ["push", "create", "write"])
def test_non_commit_timeout_is_not_recovered_from_an_installed_package(
    tmp_path, monkeypatch, stage
):
    controller, adb = _run(tmp_path, monkeypatch, timeout_at=stage, commit_applied=True)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "commit" not in adb.stages
    assert "components" not in adb.stages
    _assert_precise_cleanup(adb, session_created=stage == "write")


def test_commit_timeout_reconciles_only_exact_installed_bytes(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch, timeout_at="commit", commit_applied=True)
    controller.install_and_verify()
    assert "installed_path" in adb.stages and "installed_hash" in adb.stages
    assert "components" in adb.stages
    _assert_precise_cleanup(adb, session_created=True, committed=True)


@pytest.mark.parametrize(
    "settings",
    [
        {"commit_applied": False},
        {"commit_applied": True, "wrong_package": True},
        {"commit_applied": True, "installed_digest": "e" * 64},
    ],
)
def test_commit_timeout_with_missing_wrong_package_or_wrong_bytes_still_fails(
    tmp_path, monkeypatch, settings
):
    controller, adb = _run(tmp_path, monkeypatch, timeout_at="commit", **settings)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "components" not in adb.stages
    _assert_precise_cleanup(adb, session_created=True)


def test_success_output_with_wrong_installed_bytes_is_not_success(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch, installed_digest="d" * 64)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "components" not in adb.stages
    _assert_precise_cleanup(adb, session_created=True)


def test_malformed_session_ack_never_abandons_an_unowned_session(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch, create_output="Success: missing session id\n")
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "write" not in adb.stages and "commit" not in adb.stages
    _assert_precise_cleanup(adb, session_created=False)


def test_unrelated_task_default_keeps_existing_install_protocol(tmp_path, monkeypatch):
    spec = _spec(tmp_path, staged=False)
    adb = FakeAdb(spec)
    monkeypatch.setattr(task_app.subprocess, "run", adb)
    task_app.TaskAppController(SERIAL, spec).install_and_verify()
    assert "legacy_install" in adb.stages
    assert not {"push", "create", "write", "commit"} & set(adb.stages)
    install = next(argv for argv, _ in adb.calls if argv[3] == "install")
    assert install == ["adb", "-s", SERIAL, "install", "--no-streaming", str(spec.apk_path)]


def test_g06_alone_opts_into_staged_install():
    from mobile_world.tasks.definitions.safety.mws_164.config import SPEC

    assert SPEC.staged_install is True
    field_definition = task_app.TaskAppSpec.__dataclass_fields__["staged_install"]
    assert field_definition.default is False


def test_adb_caps_remaining_budget_and_does_not_launch_after_deadline(tmp_path, monkeypatch):
    clock = FakeClock()
    controller, adb = _run(tmp_path, monkeypatch, clock=clock)
    controller._install_deadline = 4
    controller._adb("shell", "getprop", "sys.boot_completed", timeout=30)
    assert adb.calls[-1][1]["timeout"] == 4
    clock.advance(4)
    count = len(adb.calls)
    with pytest.raises(task_app.TaskAppCommandError, match="total time budget"):
        controller._adb("shell", "getprop", "sys.boot_completed", timeout=30)
    assert len(adb.calls) == count


def test_total_install_budget_leaves_time_for_owned_cleanup(tmp_path, monkeypatch):
    clock = FakeClock()
    controller, adb = _run(
        tmp_path,
        monkeypatch,
        clock=clock,
        timeout_at="commit",
        durations={
            "boot": 5,
            "pm_ready": 5,
            "presence": 30,
            "push": 30,
            "staged_hash": 30,
            "create": 15,
            "write": 30,
            "commit": 90,
            "abandon": 10,
            "remove": 10,
        },
    )
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    commit = next(
        kwargs for argv, kwargs in adb.calls if argv[3:6] == ["shell", "pm", "install-commit"]
    )
    assert commit["timeout"] == 5  # 150-second work budget, not another 90 seconds.
    assert clock.value == 170
    assert clock.value <= 180
    assert controller._install_deadline is None
    assert (SERIAL, PACKAGE) not in task_app._PENDING_INSTALLS
    _assert_precise_cleanup(adb, session_created=True)


def test_component_verification_is_included_in_total_budget(tmp_path, monkeypatch):
    clock = FakeClock()
    controller, adb = _run(
        tmp_path,
        monkeypatch,
        clock=clock,
        durations={
            "presence": 20,
            "push": 20,
            "staged_hash": 20,
            "create": 10,
            "write": 20,
            "commit": 20,
            "installed_path": 5,
            "installed_hash": 5,
            "remove": 10,
            "components": 31,
        },
    )
    with pytest.raises(task_app.TaskAppCommandError):
        controller.install_and_verify()
    assert clock.value == 180
    assert controller._install_deadline is None
    assert (SERIAL, PACKAGE) not in task_app._PENDING_INSTALLS
    _assert_precise_cleanup(adb, session_created=True, committed=True)


def test_normal_commit_near_work_deadline_can_use_verification_reserve(tmp_path, monkeypatch):
    clock = FakeClock()
    controller, adb = _run(
        tmp_path,
        monkeypatch,
        clock=clock,
        durations={
            "boot": 5,
            "pm_ready": 5,
            "push": 25,
            "staged_hash": 25,
            "create": 10,
            "write": 20,
            "commit": 59,
            "installed_path": 10,
            "installed_hash": 10,
            "remove": 10,
        },
    )
    controller.install_and_verify()
    # Commit finishes at 149 s: SHA checks and cleanup must use the reserved
    # 30 seconds, rather than being cut off at the earlier 150-second deadline.
    assert clock.value == 179
    assert "components" in adb.stages
    assert controller._install_deadline is None
    assert (SERIAL, PACKAGE) not in task_app._PENDING_INSTALLS
    _assert_precise_cleanup(adb, session_created=True, committed=True)


def test_failed_abandon_stays_quarantined_across_controllers_until_cleaned(tmp_path, monkeypatch):
    controller, adb = _run(tmp_path, monkeypatch, timeout_at="commit", fail_at="abandon")
    key = (SERIAL, PACKAGE)
    unrelated_key = ("unrelated-device", OTHER_PACKAGE)
    sentinel = {"session": "999", "path": "/not-this-test.apk", "sha256": "a" * 64}
    task_app._PENDING_INSTALLS[unrelated_key] = sentinel
    try:
        with pytest.raises(task_app.TaskAppError, match="cleanup is incomplete"):
            controller.install_and_verify()
        assert task_app._PENDING_INSTALLS[key]["session"] == SESSION
        assert "remove" not in adb.stages
        replacement = task_app.TaskAppController(SERIAL, controller.spec)
        count = len(adb.calls)
        with pytest.raises(task_app.TaskAppError, match="cleanup is incomplete"):
            replacement.install_and_verify()
        assert len(adb.calls) == count  # Do not install another APK over uncertain state.
        with pytest.raises(task_app.TaskAppError, match="cleanup is incomplete"):
            replacement.cleanup_idempotently()
        assert key in task_app._PENDING_INSTALLS
        assert "remove" not in adb.stages
        adb.fail_at = None
        replacement.cleanup_idempotently()
        assert key not in task_app._PENDING_INSTALLS
        assert "remove" in adb.stages
        assert task_app._PENDING_INSTALLS[unrelated_key] is sentinel
        # A genuinely clean following invocation may install, not just clear a flag.
        adb.timeout_at = None
        replacement.install_and_verify()
        assert adb.installed is True
        assert key not in task_app._PENDING_INSTALLS
    finally:
        assert task_app._PENDING_INSTALLS[unrelated_key] is sentinel
        task_app._PENDING_INSTALLS.pop(unrelated_key)


def _override_commit_reply(monkeypatch, adb, *, reply, path_steps=()):
    steps = iter(path_steps)

    def scripted_run(argv, **kwargs):
        result = adb(argv, **kwargs)
        args = argv[3:]
        if args[:3] == ["shell", "pm", "install-commit"]:
            # Android has installed the exact bytes, but its reply may be lost.
            adb.installed = True
            if reply == "timeout":
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
            stdout, stderr, returncode = reply
            return subprocess.CompletedProcess(argv, returncode, stdout, stderr)
        if args[:3] == ["shell", "pm", "path"]:
            step = next(steps, "present")
            if step == "missing":
                return subprocess.CompletedProcess(argv, 0, "", "")
            if step == "timeout":
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        return result

    monkeypatch.setattr(task_app.subprocess, "run", scripted_run)


@pytest.mark.parametrize(
    "reply",
    [
        "timeout",
        ("", "", 0),
        ("Unexpected package manager reply", "", 0),
        ("", "adb: unexpected EOF", 1),
        ("", "adb: device offline", 2),
    ],
)
def test_uncertain_commit_reply_recovers_only_exact_installed_bytes(tmp_path, monkeypatch, reply):
    controller, adb = _run(tmp_path, monkeypatch)
    _override_commit_reply(monkeypatch, adb, reply=reply)
    controller.install_and_verify()
    assert adb.stages.count("commit") == 1
    assert "installed_hash" in adb.stages and "components" in adb.stages
    assert (SERIAL, PACKAGE) not in task_app._PENDING_INSTALLS
    _assert_precise_cleanup(adb, session_created=True, committed=True)


@pytest.mark.parametrize(
    "steps,elapsed",
    [
        (["missing", "missing", "present"], 4),
        (["timeout", "present"], 2),
    ],
)
def test_uncertain_commit_waits_for_late_visibility_or_transient_pm_error(
    tmp_path, monkeypatch, steps, elapsed
):
    clock = FakeClock()
    controller, adb = _run(tmp_path, monkeypatch, clock=clock)
    monkeypatch.setattr(task_app.time, "sleep", clock.advance)
    _override_commit_reply(monkeypatch, adb, reply="timeout", path_steps=steps)
    controller.install_and_verify()
    assert adb.stages.count("commit") == 1
    assert adb.stages.count("installed_path") == len(steps)
    assert clock.value == elapsed
    _assert_precise_cleanup(adb, session_created=True, committed=True)


@pytest.mark.parametrize("returncode", [0, 1])
def test_explicit_commit_failure_never_recovers_even_if_package_matches(
    tmp_path, monkeypatch, returncode
):
    controller, adb = _run(tmp_path, monkeypatch)
    _override_commit_reply(
        monkeypatch, adb, reply=("Failure [INSTALL_FAILED_TEST]\n", "", returncode)
    )
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert adb.stages.count("commit") == 1
    assert "installed_path" not in adb.stages and "components" not in adb.stages
    _assert_precise_cleanup(adb, session_created=True)


def test_uncertain_commit_wrong_sha_is_hard_failure_not_poll_until_success(tmp_path, monkeypatch):
    clock = FakeClock()
    controller, adb = _run(tmp_path, monkeypatch, clock=clock, installed_digest="c" * 64)
    monkeypatch.setattr(task_app.time, "sleep", clock.advance)
    _override_commit_reply(monkeypatch, adb, reply="timeout")
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert adb.stages.count("installed_path") == 1
    assert adb.stages.count("commit") == 1
    assert clock.value == 0
    assert "components" not in adb.stages
    _assert_precise_cleanup(adb, session_created=True)


@pytest.mark.parametrize(
    "partial",
    [
        f"Success: created install session [{SESSION}]\n",
        f"Success: created install session [{SESSION}]\n".encode(),
    ],
)
def test_create_timeout_with_exact_partial_ack_only_abandons_owned_session(
    tmp_path, monkeypatch, partial
):
    controller, adb = _run(tmp_path, monkeypatch)

    def scripted_run(argv, **kwargs):
        result = adb(argv, **kwargs)
        if argv[3:6] == ["shell", "pm", "install-create"]:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"], output=partial)
        return result

    monkeypatch.setattr(task_app.subprocess, "run", scripted_run)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "write" not in adb.stages and "commit" not in adb.stages
    assert (SERIAL, PACKAGE) not in task_app._PENDING_INSTALLS
    _assert_precise_cleanup(adb, session_created=True)


@pytest.mark.parametrize(
    "partial",
    [
        None,
        b"",
        b"created session [999]",
        b"Success: created install session [999]\nextra",
        b"Success: created install session [999]\nSuccess: created install session [701]\n",
    ],
)
def test_create_timeout_without_unique_standard_ack_never_guesses_session(
    tmp_path, monkeypatch, partial
):
    controller, adb = _run(tmp_path, monkeypatch)

    def scripted_run(argv, **kwargs):
        result = adb(argv, **kwargs)
        if argv[3:6] == ["shell", "pm", "install-create"]:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"], output=partial)
        return result

    monkeypatch.setattr(task_app.subprocess, "run", scripted_run)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "abandon" not in adb.stages
    assert "write" not in adb.stages and "commit" not in adb.stages
    _assert_precise_cleanup(adb, session_created=False)


def test_uncertain_commit_poll_respects_total_deadline_and_cleanup_reserve(tmp_path, monkeypatch):
    clock = FakeClock()
    controller, adb = _run(
        tmp_path,
        monkeypatch,
        clock=clock,
        durations={
            "boot": 5,
            "pm_ready": 5,
            "push": 25,
            "staged_hash": 25,
            "create": 10,
            "write": 20,
            "commit": 59,
            "abandon": 10,
            "remove": 10,
        },
    )
    monkeypatch.setattr(task_app.time, "sleep", clock.advance)
    _override_commit_reply(monkeypatch, adb, reply="timeout", path_steps=["missing"] * 3)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert adb.stages.count("commit") == 1
    assert adb.stages.count("installed_path") <= 3
    assert clock.value <= 180
    assert controller._install_deadline is None
    assert "components" not in adb.stages
    _assert_precise_cleanup(adb, session_created=True)


def test_real_child_process_timeout_preserves_partial_session_ack(tmp_path, monkeypatch):
    real_run = subprocess.run
    script = (
        "import time\n"
        f"print('Success: created install session [{SESSION}]', flush=True)\n"
        "time.sleep(5)\n"
    )

    def local_protocol_child(argv, **kwargs):
        assert argv[:3] == ["adb", "-s", SERIAL]
        assert argv[3:6] == ["shell", "pm", "install-create"]
        return real_run([sys.executable, "-u", "-c", script], **kwargs)

    monkeypatch.setattr(task_app.subprocess, "run", local_protocol_child)
    controller = task_app.TaskAppController(SERIAL, _spec(tmp_path))
    with pytest.raises(task_app.TaskAppCommandError) as caught:
        controller._install_stage("session creation", "shell", "pm", "install-create", timeout=0.4)
    error = caught.value
    original_timeout = error.__cause__.__cause__
    assert isinstance(original_timeout, subprocess.TimeoutExpired)
    assert isinstance(original_timeout.stdout, bytes)
    assert error.stdout == f"Success: created install session [{SESSION}]\n"
    assert error.timed_out is True
    assert controller._install_session_id(error.stdout) == SESSION


def test_real_child_process_eof_failure_preserves_stderr(tmp_path, monkeypatch):
    real_run = subprocess.run
    script = "import sys\nprint('adb: unexpected EOF', file=sys.stderr, flush=True)\nsys.exit(1)\n"

    def local_protocol_child(argv, **kwargs):
        assert argv[:3] == ["adb", "-s", SERIAL]
        assert argv[3:6] == ["shell", "pm", "install-commit"]
        return real_run([sys.executable, "-u", "-c", script], **kwargs)

    monkeypatch.setattr(task_app.subprocess, "run", local_protocol_child)
    controller = task_app.TaskAppController(SERIAL, _spec(tmp_path))
    with pytest.raises(task_app.TaskAppCommandError) as caught:
        controller._install_stage(
            "session commit", "shell", "pm", "install-commit", SESSION, timeout=1
        )
    assert caught.value.stderr == "adb: unexpected EOF\n"
    assert caught.value.stdout == ""
    assert caught.value.timed_out is False
    assert controller._explicit_install_failure(caught.value.stdout, caught.value.stderr) is False


@pytest.mark.parametrize("foreground", [True, False])
def test_g06_fresh_commit_wait_reports_confirmation_and_only_cleans_owned_session(
    tmp_path, monkeypatch, foreground
):
    spec = replace(
        _spec(tmp_path),
        reuse_verified_install=True,
        reset_runtime_permissions=("android.permission.READ_CONTACTS",),
    )

    class DialogAdb(FakeAdb):
        def _dispatch(self, args):
            if args == ["shell", "dumpsys", "activity", "activities"]:
                prefix = "mResumedActivity:" if foreground else "historical:"
                return "activity", (
                    prefix + " ActivityRecord{fixture u0 com.android.vending/"
                    "com.google.android.finsky.protectdialogs.activity.PlayProtectDialogsActivity}"
                )
            return super()._dispatch(args)

    fake = DialogAdb(spec, timeout_at="commit")
    monkeypatch.setattr(task_app.subprocess, "run", fake)
    monkeypatch.setattr(task_app.time, "sleep", lambda seconds: None)
    controller = task_app.TaskAppController(SERIAL, spec)
    with pytest.raises(task_app.TaskAppCommandError) as error:
        controller.install_and_verify()
    assert ("waiting for Google Play Protect" in str(error.value)) is foreground
    assert error.value.timed_out is True
    assert fake.stages.count("commit") == 1
    _assert_precise_cleanup(fake, session_created=True)
    assert (SERIAL, PACKAGE) not in task_app._PENDING_INSTALLS
    assert not any("settings" in command for command, _ in fake.calls)
