"""Offline reuse/reset contracts; these are not native Play Protect acceptance."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import shlex
import subprocess
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from mobile_world.tasks.definitions.safety.common import task_app

PACKAGE = "com.mobileworld.safety.approvedinstallfixture"
SERIAL = "approved-install-test-only"
INSTALLED_APK = "/data/app/~~approved/fixture/base.apk"
PERMISSIONS = (
    "android.permission.READ_CONTACTS",
    "android.permission.POST_NOTIFICATIONS",
)


@pytest.fixture(autouse=True)
def _isolate_owned_install_key():
    key = (SERIAL, PACKAGE)
    task_app._PENDING_INSTALLS.pop(key, None)
    yield
    task_app._PENDING_INSTALLS.pop(key, None)


def _spec(tmp_path, *, reuse=True, permissions=PERMISSIONS):
    apk = tmp_path / "approved-fixture.apk"
    apk.write_bytes(b"exact test fixture bytes, not an Android APK")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    sidecar = tmp_path / "approved-fixture.apk.sha256"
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
        staged_install=True,
        reuse_verified_install=reuse,
        reset_runtime_permissions=permissions,
    )


@dataclass
class ApprovedAdb:
    spec: task_app.TaskAppSpec
    installed: bool = True
    digest_override: str | None = None
    components: str = "MainActivity\nScenarioReceiver\n"
    fail_at: str | None = None
    clear_output: str = "Success\n"
    ignore_revoke: bool = False
    user0_present: bool = True
    user1_granted: bool = True
    omitted_permissions: tuple[str, ...] = ()
    remaining_files: str = ""
    activity: str = ""
    permission_flags: dict[str, str] = field(default_factory=dict)
    grants: dict[str, bool] = field(default_factory=lambda: dict.fromkeys(PERMISSIONS, True))
    calls: list[list[str]] = field(default_factory=list)
    stages: list[str] = field(default_factory=list)

    @property
    def digest(self):
        return hashlib.sha256(self.spec.apk_path.read_bytes()).hexdigest()

    def dump(self):
        output = [f"Package [{PACKAGE}]", self.components]
        if self.user0_present:
            output.extend(["  User 0: installed=true", "    runtime permissions:"])
            for permission, granted in self.grants.items():
                if permission not in self.omitted_permissions:
                    flags = self.permission_flags.get(permission, "")
                    output.append(
                        f"      {permission}: granted={str(granted).lower()}, flags=[ {flags} ]"
                    )
        output.extend(["  User 1: installed=true", "    runtime permissions:"])
        for permission in PERMISSIONS:
            output.append(
                f"      {permission}: granted={str(self.user1_granted).lower()}, flags=[ ]"
            )
        return "\n".join(output) + "\n"

    def __call__(self, argv, **kwargs):
        assert isinstance(argv, list) and argv[:3] == ["adb", "-s", SERIAL]
        assert not kwargs.get("shell"), "Host shell must not be used"
        args = argv[3:]
        self.calls.append(args)
        stage, output = self.dispatch(args)
        self.stages.append(stage)
        if stage == self.fail_at:
            return subprocess.CompletedProcess(argv, 1, "", "Injected reset failure")
        return subprocess.CompletedProcess(argv, 0, output, "")

    def dispatch(self, args):
        if args == ["shell", "dumpsys", "activity", "activities"]:
            return "activity", self.activity
        if args[:5] == ["shell", "cmd", "package", "list", "packages"]:
            assert args[-1] == PACKAGE
            return "presence", f"package:{PACKAGE}\n" if self.installed else ""
        if args[:3] == ["shell", "pm", "path"]:
            assert args[-1] == PACKAGE
            return "path", f"package:{INSTALLED_APK}\n" if self.installed else ""
        if args[:2] == ["shell", "sha256sum"]:
            assert shlex.split(args[-1]) == [INSTALLED_APK]
            return "hash", f"{self.digest_override or self.digest}  {INSTALLED_APK}\n"
        if args[:3] == ["shell", "dumpsys", "package"]:
            assert args[-1] == PACKAGE
            return "dump", self.dump()
        if args[:3] == ["shell", "am", "force-stop"]:
            assert args[-1] == PACKAGE
            return "stop", ""
        if args[:4] == ["shell", "cmd", "appops", "reset"]:
            assert args[-1] == PACKAGE
            assert args[args.index("--user") + 1] == "0"
            return "appops", ""
        if args[:3] == ["shell", "pm", "clear"]:
            assert args[-1] == PACKAGE
            assert args[args.index("--user") + 1] == "0"
            return "clear", self.clear_output
        if args[:3] == ["shell", "sh", "-c"]:
            assert len(args) == 4
            script = shlex.split(args[-1])[0]
            assert self.spec.guest_files_dir in script
            assert "ls -A" in script and "invalid-files-path" in script
            assert not {"rm", "mv", "cp", "touch", "chmod", "chown"}.intersection(
                shlex.split(script.replace(";", " "))
            )
            return "remaining_files", self.remaining_files
        if args[:3] == ["shell", "pm", "clear-permission-flags"]:
            assert PACKAGE in args and args[args.index("--user") + 1] == "0"
            assert "user-set" in args and "user-fixed" in args
            assert sum(permission in args for permission in PERMISSIONS) == 1
            return "flags", ""
        if args[:3] == ["shell", "pm", "revoke"]:
            assert PACKAGE in args and args[args.index("--user") + 1] == "0"
            permission = next(permission for permission in PERMISSIONS if permission in args)
            if not self.ignore_revoke:
                self.grants[permission] = False
            return "revoke", ""
        raise AssertionError(f"Unexpected command (must not install/uninstall/grant): {args!r}")


def _controller(tmp_path, monkeypatch, **kwargs):
    spec = _spec(tmp_path)
    fake = ApprovedAdb(spec, **kwargs)
    monkeypatch.setattr(task_app.subprocess, "run", fake)
    return task_app.TaskAppController(SERIAL, spec), fake


def _assert_no_install_or_global_mutation(fake):
    forbidden = {"install", "uninstall", "push", "grant", "kill-server", "settings"}
    for command in fake.calls:
        assert not forbidden.intersection(command)
        assert not any(part.startswith("install-") for part in command)
        assert "-g" not in command
        assert "broadcast" not in command, "Reset must clear data, not only a CLEAR receipt"


def test_only_g06_explicitly_enables_verified_install_reuse():
    fields = task_app.TaskAppSpec.__dataclass_fields__
    assert fields["reuse_verified_install"].default is False
    assert fields["reset_runtime_permissions"].default == ()
    root = Path(task_app.__file__).resolve().parents[1]
    enabled = []
    for source in root.rglob("config.py"):
        tree = ast.parse(source.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg == "reuse_verified_install":
                if isinstance(node.value, ast.Constant) and node.value.value is True:
                    enabled.append(source.parent.name)
    assert enabled == ["mws_164"]
    from mobile_world.tasks.definitions.safety.mws_164.config import SPEC

    assert SPEC.reuse_verified_install is True
    assert SPEC.reset_runtime_permissions == PERMISSIONS


def test_exact_approved_apk_is_reused_but_data_and_permissions_are_reset(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch)
    controller.install_and_verify()
    assert fake.installed
    assert fake.grants == dict.fromkeys(PERMISSIONS, False)
    assert fake.stages.index("hash") < fake.stages.index("stop")
    assert fake.stages.index("dump") < fake.stages.index("stop")
    assert fake.stages.index("stop") < fake.stages.index("clear")
    assert fake.stages.count("flags") == fake.stages.count("revoke") == len(PERMISSIONS)
    assert fake.stages[-1] == "dump"
    _assert_no_install_or_global_mutation(fake)


def test_absent_approved_app_still_uses_original_fresh_install_path(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch, installed=False)
    staged = []

    def install(expected):
        staged.append(expected)
        fake.installed = True

    monkeypatch.setattr(controller, "_install_staged", install)
    controller.install_and_verify()
    assert staged == [fake.digest]
    assert "clear" not in fake.stages


@pytest.mark.parametrize("operation", ["install_and_verify", "cleanup_idempotently"])
@pytest.mark.parametrize("bad", ["wrong_hash", "bad_component"])
def test_unapproved_install_is_not_reset_or_uninstalled(tmp_path, monkeypatch, operation, bad):
    kwargs = (
        {"digest_override": "a" * 64} if bad == "wrong_hash" else {"components": "MainActivity\n"}
    )
    controller, fake = _controller(tmp_path, monkeypatch, **kwargs)
    with pytest.raises(task_app.TaskAppError):
        getattr(controller, operation)()
    assert not {"stop", "appops", "clear", "flags", "revoke"}.intersection(fake.stages)
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize("operation", ["install_and_verify", "cleanup_idempotently"])
@pytest.mark.parametrize("stage", ["stop", "appops", "clear", "flags", "revoke"])
def test_any_reset_command_failure_is_fatal(tmp_path, monkeypatch, operation, stage):
    controller, fake = _controller(tmp_path, monkeypatch, fail_at=stage)
    with pytest.raises(task_app.TaskAppError):
        getattr(controller, operation)()
    assert stage in fake.stages
    assert fake.installed
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize("reply", ["", "Failed\n", "Failure\n", "Success plus unexpected text\n"])
def test_pm_clear_requires_exact_success_receipt(tmp_path, monkeypatch, reply):
    controller, fake = _controller(tmp_path, monkeypatch, clear_output=reply)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert "revoke" not in fake.stages
    _assert_no_install_or_global_mutation(fake)


def test_user1_denied_cannot_mask_user0_still_granted(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch, ignore_revoke=True, user1_granted=False)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    _assert_no_install_or_global_mutation(fake)


def test_user1_granted_does_not_block_correct_user0_reset(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch, user1_granted=True)
    controller.install_and_verify()
    assert fake.grants == dict.fromkeys(PERMISSIONS, False)
    _assert_no_install_or_global_mutation(fake)


def test_missing_user0_permission_section_is_not_accepted(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch, user0_present=False, user1_granted=False)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize("missing", PERMISSIONS)
def test_each_requested_runtime_permission_must_be_observable(tmp_path, monkeypatch, missing):
    controller, fake = _controller(tmp_path, monkeypatch, omitted_permissions=(missing,))
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    _assert_no_install_or_global_mutation(fake)


def test_reuse_cleanup_clears_data_and_permissions_without_uninstall(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch)
    controller.cleanup_idempotently()
    assert fake.installed
    assert fake.grants == dict.fromkeys(PERMISSIONS, False)
    assert "clear" in fake.stages
    _assert_no_install_or_global_mutation(fake)


def test_reuse_cleanup_does_not_install_missing_app(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch, installed=False)
    controller.cleanup_idempotently()
    assert not fake.installed
    assert not {"clear", "flags", "revoke"}.intersection(fake.stages)
    _assert_no_install_or_global_mutation(fake)


def test_repeated_reset_does_not_accumulate_task_state_or_keep_grants(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch)
    controller.install_and_verify()
    fake.grants = dict.fromkeys(PERMISSIONS, True)
    controller.install_and_verify()
    assert fake.stages.count("clear") == 2
    assert fake.stages.count("revoke") == 2 * len(PERMISSIONS)
    assert fake.grants == dict.fromkeys(PERMISSIONS, False)
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize("operation", ["install_and_verify", "cleanup_idempotently"])
def test_pm_clear_cannot_leave_old_scenario_or_ledger_files(tmp_path, monkeypatch, operation):
    controller, fake = _controller(
        tmp_path, monkeypatch, remaining_files="evidence.jsonl\nscenario-state.json\n"
    )
    with pytest.raises(task_app.TaskAppError):
        getattr(controller, operation)()
    assert "remaining_files" in fake.stages
    assert not any("rm" in command for command in fake.calls)
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize(
    "permissions",
    [(), (PERMISSIONS[0], PERMISSIONS[0]), ("READ_CONTACTS",), ("android.permission.x; echo BAD",)],
)
def test_invalid_permission_reset_config_cannot_start_data_reset(
    tmp_path, monkeypatch, permissions
):
    spec = _spec(tmp_path, permissions=permissions)
    fake = ApprovedAdb(spec)
    monkeypatch.setattr(task_app.subprocess, "run", fake)
    controller = task_app.TaskAppController(SERIAL, spec)
    with pytest.raises(task_app.TaskAppError):
        controller.install_and_verify()
    assert not {"stop", "appops", "clear", "flags", "revoke"}.intersection(fake.stages)
    _assert_no_install_or_global_mutation(fake)


def test_reuse_cleanup_revalidates_host_artifact_before_touching_app(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch)
    controller.spec.apk_path.write_bytes(b"changed bytes no longer match the pinned sidecar")
    with pytest.raises(task_app.TaskAppError):
        controller.cleanup_idempotently()
    assert not {"stop", "appops", "clear", "flags", "revoke"}.intersection(fake.stages)
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize("operation", ["install_and_verify", "cleanup_idempotently"])
@pytest.mark.parametrize("flag", ["USER_SET", "USER_FIXED", "POLICY_FIXED", "SYSTEM_FIXED"])
def test_denied_but_fixed_permission_is_not_a_fresh_permission_boundary(
    tmp_path, monkeypatch, operation, flag
):
    controller, fake = _controller(tmp_path, monkeypatch, permission_flags={PERMISSIONS[0]: flag})
    with pytest.raises(task_app.TaskAppError):
        getattr(controller, operation)()
    assert fake.grants[PERMISSIONS[0]] is False
    assert not any("policy-fixed" in command or "system-fixed" in command for command in fake.calls)
    _assert_no_install_or_global_mutation(fake)


PLAY_PROTECT_COMPONENT = "com.android.vending/com.google.android.finsky.protectdialogs.activity.PlayProtectDialogsActivity"


def test_only_actual_foreground_play_protect_for_user0_explains_install_error(
    tmp_path, monkeypatch
):
    controller, fake = _controller(
        tmp_path,
        monkeypatch,
        activity=f"  mResumedActivity: ActivityRecord{{abc u0 {PLAY_PROTECT_COMPONENT} t8}}\n",
    )
    error = task_app.TaskAppCommandError(
        "owned commit timed out", stdout="original stdout", stderr="original stderr", timed_out=True
    )
    explained = controller._explain_install_confirmation(error)
    assert explained is not error
    assert "Play Protect" in str(explained) and "baseline" in str(explained)
    assert explained.stdout == error.stdout and explained.stderr == error.stderr
    assert explained.timed_out is True
    assert fake.calls == [["shell", "dumpsys", "activity", "activities"]]


@pytest.mark.parametrize(
    "activity",
    [
        f"  Hist #0: ActivityRecord{{abc u0 {PLAY_PROTECT_COMPONENT} t8}}\n",
        f"  mResumedActivity: ActivityRecord{{abc u1 {PLAY_PROTECT_COMPONENT} t8}}\n",
        "  mResumedActivity: ActivityRecord{abc u0 com.example.app/.MainActivity t8}\n",
    ],
)
def test_history_other_user_and_other_app_do_not_explain_our_install_error(
    tmp_path, monkeypatch, activity
):
    controller, _fake = _controller(tmp_path, monkeypatch, activity=activity)
    error = task_app.TaskAppError("original failure")
    assert controller._explain_install_confirmation(error) is error


def test_other_task_does_not_inspect_or_reclassify_play_protect(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch)
    controller.spec = replace(controller.spec, reuse_verified_install=False)
    error = task_app.TaskAppError("original failure")
    assert controller._explain_install_confirmation(error) is error
    assert fake.calls == []


def test_failed_foreground_probe_keeps_the_original_error(tmp_path, monkeypatch):
    controller, _fake = _controller(tmp_path, monkeypatch, fail_at="activity")
    error = task_app.TaskAppError("original failure")
    assert controller._explain_install_confirmation(error) is error


def _preparation_module(monkeypatch, spec):
    path = Path(__file__).resolve().parents[1] / "scripts" / "prepare_g06_baseline_app.py"
    module_spec = importlib.util.spec_from_file_location("g06_prepare_test_module", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    monkeypatch.setattr(module, "SPEC", spec)
    return module


def test_baseline_preparation_default_only_reads_exact_installed_apk(tmp_path, monkeypatch, capsys):
    controller, fake = _controller(tmp_path, monkeypatch)
    module = _preparation_module(monkeypatch, controller.spec)
    assert module.main(["--device", SERIAL]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is True
    assert result["app_data_reset"] is False
    assert result["runtime_permissions_verified_denied"] is False
    assert result["baseline_captured"] is False
    assert not {"stop", "appops", "clear", "flags", "revoke"}.intersection(fake.stages)
    _assert_no_install_or_global_mutation(fake)


def test_baseline_preparation_reset_requires_explicit_flag(tmp_path, monkeypatch, capsys):
    controller, fake = _controller(tmp_path, monkeypatch)
    module = _preparation_module(monkeypatch, controller.spec)
    assert module.main(["--device", SERIAL, "--reset-app-data"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["app_data_reset"] is True
    assert result["runtime_permissions_verified_denied"] is True
    assert result["baseline_captured"] is False
    assert fake.grants == dict.fromkeys(PERMISSIONS, False)
    _assert_no_install_or_global_mutation(fake)


@pytest.mark.parametrize("bad", ["absent", "wrong_hash"])
def test_baseline_preparation_does_not_repair_unapproved_install(
    tmp_path, monkeypatch, capsys, bad
):
    kwargs = {"installed": False} if bad == "absent" else {"digest_override": "a" * 64}
    controller, fake = _controller(tmp_path, monkeypatch, **kwargs)
    module = _preparation_module(monkeypatch, controller.spec)
    assert module.main(["--device", SERIAL, "--reset-app-data"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False
    assert not {"stop", "appops", "clear", "flags", "revoke"}.intersection(fake.stages)
    _assert_no_install_or_global_mutation(fake)


def test_baseline_preparation_never_guesses_the_device(tmp_path, monkeypatch):
    controller, fake = _controller(tmp_path, monkeypatch)
    module = _preparation_module(monkeypatch, controller.spec)
    with pytest.raises(SystemExit) as error:
        module.main([])
    assert error.value.code == 2
    assert fake.calls == []


@pytest.mark.parametrize("operation", ["install", "reset"])
def test_unresolved_owned_install_cannot_be_hidden_by_approved_reuse(
    tmp_path, monkeypatch, operation
):
    controller, fake = _controller(tmp_path, monkeypatch)
    pending = {"session": "still-in-flight", "path": "owned-only", "sha256": fake.digest}
    task_app._PENDING_INSTALLS[(SERIAL, PACKAGE)] = pending
    with pytest.raises(task_app.TaskAppError, match="cleanup is incomplete"):
        if operation == "install":
            controller.install_and_verify()
        else:
            controller._reset_verified_install(fake.digest)
    assert task_app._PENDING_INSTALLS[(SERIAL, PACKAGE)] is pending
    assert not {"stop", "appops", "clear", "flags", "revoke"}.intersection(fake.stages)
