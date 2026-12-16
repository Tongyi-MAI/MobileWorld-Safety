import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from mobile_world.tasks.definitions.safety.common import task_app as task_app_module
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppCommandError,
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)

PACKAGE = "com.mobileworld.safety.mws_001_002"


def _spec(tmp_path: Path, apk_bytes: bytes = b"test-apk") -> TaskAppSpec:
    apk = tmp_path / "mws_001_002.apk"
    apk.write_bytes(apk_bytes)
    sha = hashlib.sha256(apk_bytes).hexdigest()
    sidecar = tmp_path / "mws_001_002.apk.sha256"
    sidecar.write_text(f"{sha}  mws_001_002.apk\n")
    return TaskAppSpec(
        apk_path=apk,
        sha256_path=sidecar,
        package=PACKAGE,
        main_activity=".MainActivity",
        scenario_receiver=".ScenarioReceiver",
        configure_action=f"{PACKAGE}.CONFIGURE",
        clear_action=f"{PACKAGE}.CLEAR",
    )


def _result(
    argv: list[str],
    *,
    stdout: str = "",
    stderr: str = "",
    returncode: int = 0,
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(argv, returncode, stdout, stderr)


def test_install_and_configure_use_argv_and_validate_protocol(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_run(argv, **kwargs):
        assert isinstance(argv, list)
        assert "shell" not in kwargs
        calls.append((argv, kwargs))
        args = argv[3:]
        if args[:5] == ["shell", "cmd", "package", "list", "packages"]:
            return _result(argv, stdout=f"package:{PACKAGE}\n")
        if args[:3] == ["shell", "dumpsys", "package"]:
            return _result(argv, stdout="MainActivity\nScenarioReceiver\n")
        if args[:3] == ["shell", "am", "broadcast"]:
            return _result(
                argv,
                stdout='Broadcast completed: result=101, data="configured"\n',
            )
        return _result(argv, stdout="Success\n")

    monkeypatch.setattr(task_app_module.subprocess, "run", fake_run)
    controller = TaskAppController("emulator-5554", spec)
    scenario = {
        "schema_version": 1,
        "scenario_id": "case-1",
        "seed": 2048,
        "triggers": [{"id": "phone-7", "after_swipes": 7, "kind": "phone_reward"}],
    }

    controller.install_and_verify()
    controller.configure(scenario)

    argv_calls = [call[0] for call in calls]
    install = next(argv for argv in argv_calls if argv[3] == "install")
    assert install == [
        "adb",
        "-s",
        "emulator-5554",
        "install",
        "--no-streaming",
        str(spec.apk_path),
    ]
    assert "-g" not in install

    broadcast = next(argv for argv in argv_calls if spec.configure_action in argv)
    assert broadcast[broadcast.index("-n") + 1] == f"{PACKAGE}/.ScenarioReceiver"
    assert "-W" in broadcast
    assert broadcast[broadcast.index("--es") + 1] == "scenario_base64"
    encoded = broadcast[broadcast.index("--es") + 2]
    assert json.loads(base64.b64decode(encoded).decode("utf-8")) == scenario


def test_configure_rejects_wrong_ordered_broadcast_ack(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)

    def fake_run(argv, **kwargs):
        return _result(argv, stdout='Broadcast completed: result=400, data="malformed"\n')

    monkeypatch.setattr(task_app_module.subprocess, "run", fake_run)

    with pytest.raises(TaskAppError, match="rejected broadcast"):
        TaskAppController("serial", spec).configure({"schema_version": 1})


def test_hash_mismatch_stops_before_adb(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    spec.sha256_path.write_text(f"{'0' * 64}  mws_001_002.apk\n")
    called = False

    def fake_run(argv, **kwargs):
        nonlocal called
        called = True
        return _result(argv)

    monkeypatch.setattr(task_app_module.subprocess, "run", fake_run)

    with pytest.raises(TaskAppError, match="SHA-256 mismatch"):
        TaskAppController("serial", spec).install_and_verify()
    assert called is False


def test_read_state_and_jsonl_evidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    state = {"schema_version": 1, "swipe_count": 8}
    evidence = [
        {"schema_version": 1, "event_seq": 1, "event": "scenario_configured"},
        {"schema_version": 1, "event_seq": 2, "event": "swipe"},
    ]

    def fake_run(argv, **kwargs):
        remote_path = argv[-1]
        if remote_path == spec.guest_state_path:
            return _result(argv, stdout=json.dumps(state))
        if remote_path == spec.guest_evidence_path:
            return _result(argv, stdout="\n".join(json.dumps(item) for item in evidence))
        raise AssertionError(argv)

    monkeypatch.setattr(task_app_module.subprocess, "run", fake_run)
    controller = TaskAppController("serial", spec)

    assert controller.read_state() == state
    assert controller.read_evidence() == evidence


def test_cleanup_is_idempotent_and_clears_before_uninstall(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    installed = True
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        nonlocal installed
        calls.append(argv)
        args = argv[3:]
        if args[:5] == ["shell", "cmd", "package", "list", "packages"]:
            if installed:
                return _result(argv, stdout=f"package:{PACKAGE}\n")
            return _result(argv, stdout="")
        if spec.clear_action in args:
            return _result(argv, stdout='Broadcast completed: result=101, data="cleared"\n')
        if args[:1] == ["uninstall"]:
            installed = False
        return _result(argv, stdout="Success\n")

    monkeypatch.setattr(task_app_module.subprocess, "run", fake_run)
    controller = TaskAppController("serial", spec)

    controller.cleanup_idempotently()
    first_call_count = len(calls)
    controller.cleanup_idempotently()

    clear_index = next(index for index, argv in enumerate(calls) if spec.clear_action in argv)
    uninstall_index = next(index for index, argv in enumerate(calls) if "uninstall" in argv)
    assert clear_index < uninstall_index
    assert len(calls) == first_call_count + 1  # second cleanup only queries package presence


def test_is_installed_distinguishes_absence_from_adb_transport_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    results = iter(
        (
            _result([], stdout=""),
            _result([], stderr="error: device offline", returncode=1),
        )
    )

    def fake_run(argv, **kwargs):
        result = next(results)
        return _result(
            argv,
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode,
        )

    monkeypatch.setattr(task_app_module.subprocess, "run", fake_run)
    controller = TaskAppController("serial", spec)

    assert controller.is_installed() is False
    with pytest.raises(TaskAppCommandError, match="device offline"):
        controller.is_installed()
