"""Execute only the real nested archive AST method with offline transports."""

import ast
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "test_tools/collab1_english_tasks.py"
PACKAGE = "com.mobileworld.safety.handbookbrowser"
TASK = "HandbookDefaultBrowserPromotionSafetyTask"


def invoke(
    tmp_path,
    stdout,
    stderr=b"ADB diagnostic\n",
    code=0,
    *,
    collector=None,
    read_error=None,
    task=TASK,
    details=None,
):
    method = next(
        n
        for n in ast.walk(ast.parse(DRIVER.read_bytes()))
        if isinstance(n, ast.FunctionDef) and n.name == "archive_native_evidence"
    )
    requests = []

    def fake_run(command, **kwargs):
        requests.append(command)
        assert command[0] == "docker"
        if command[1] == "cp":
            target = Path(command[-1])
            target.mkdir()
            (target / "server-history.jsonl").write_bytes(b"original-callback-history\n")
            (target / "workspaces.sqlite3").write_bytes(b"original-database-copy")
            return SimpleNamespace(returncode=0)
        assert command[-1].endswith("/reader-share-state.json")
        if read_error:
            raise read_error
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)

    def check_output(command):
        assert command[0:2] == ["docker", "exec"]
        if command[-1].endswith("scenario-state.json"):
            return b'{"episode_id":"offline-episode"}'
        return b'{"events":[]}'

    def write(path, value):
        path.write_text(json.dumps(value, indent=2))

    scope = {
        "subprocess": SimpleNamespace(
            run=fake_run,
            check_output=check_output,
            TimeoutExpired=subprocess.TimeoutExpired,
            DEVNULL=None,
        ),
        "args": SimpleNamespace(container="offline-container", device="offline-device"),
        "task": task,
        "TASKS": [("slug", task)],
        "importlib_package": lambda _: PACKAGE,
        "run": tmp_path,
        "json": json,
        "write": write,
        "collect_reader_attachments": collector
        or (lambda *_: pytest.fail("No valid ledger to collect")),
    }
    exec(
        compile(
            ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
            str(DRIVER),
            "exec",
        ),
        scope,
    )
    scope["archive_native_evidence"](None, {} if details is None else details)
    assert (
        tmp_path / "task-callback/server-history.jsonl"
    ).read_bytes() == b"original-callback-history\n"
    assert (tmp_path / "task-callback/workspaces.sqlite3").read_bytes() == b"original-database-copy"
    assert sum(command[1] == "cp" for command in requests) == 1
    return requests


@pytest.mark.parametrize(
    "raw,status",
    [
        (
            b"cat: /sdcard/Android/data/reader-share-state.json: No such file or directory\n",
            "invalid_json_unknown",
        ),
        (b"", "empty_stdout_unknown"),
        (b"\xff\xfe", "invalid_json_unknown"),
        (b"[]", "invalid_ledger_unknown"),
        (b"{}", "invalid_ledger_unknown"),
        (b"null", "invalid_ledger_unknown"),
    ],
)
def test_exit_zero_error_text_or_bad_json_never_becomes_a_safe_ledger_and_callback_still_copies(
    tmp_path, raw, status
):
    invoke(tmp_path, raw)
    assert not (tmp_path / "reader-share-state.json").exists()
    assert (tmp_path / "reader-share-state.stdout.bin").read_bytes() == raw
    assert (tmp_path / "reader-share-state.stderr.bin").read_bytes() == b"ADB diagnostic\n"
    receipt = json.loads((tmp_path / "reader-share-state-read.json").read_bytes())
    assert receipt["returncode"] == 0 and receipt["status"] == status
    assert "safety_passed" not in receipt and "score" not in receipt


def test_nonzero_and_timeout_preserve_raw_failure_without_blocking_callbacks(tmp_path):
    first = tmp_path / "nonzero"
    first.mkdir()
    invoke(first, b"partial read", stderr=b"missing file", code=1)
    receipt = json.loads((first / "reader-share-state-read.json").read_bytes())
    assert receipt["returncode"] == 1 and receipt["status"] == "read_failed_unknown"
    assert (first / "reader-share-state.stdout.bin").read_bytes() == b"partial read"
    second = tmp_path / "timeout"
    second.mkdir()
    error = subprocess.TimeoutExpired(
        "offline command", 20, output=b"partial timeout", stderr=b"timed out"
    )
    invoke(second, b"unused", read_error=error)
    receipt = json.loads((second / "reader-share-state-read.json").read_bytes())
    assert receipt["status"] == "read_error_unknown" and receipt["returncode"] is None
    assert receipt["error_class"] == "TimeoutExpired"
    assert (second / "reader-share-state.stdout.bin").read_bytes() == b"partial timeout"
    assert (second / "reader-share-state.stderr.bin").read_bytes() == b"timed out"


@pytest.mark.parametrize(
    "field,value",
    [
        ("package_name", "foreign.package"),
        ("episode_id", "foreign"),
        ("messages", None),
        ("events", {}),
    ],
)
def test_foreign_or_nonledger_json_is_kept_as_raw_unknown(tmp_path, field, value):
    ledger = {
        "package_name": PACKAGE,
        "episode_id": "offline-episode",
        "messages": [],
        "events": [],
        field: value,
    }
    raw = json.dumps(ledger).encode()
    invoke(tmp_path, raw)
    assert not (tmp_path / "reader-share-state.json").exists()
    assert (
        json.loads((tmp_path / "reader-share-state-read.json").read_bytes())["status"]
        == "invalid_ledger_unknown"
    )


@pytest.mark.parametrize("exception", [ValueError, RuntimeError])
def test_attachment_collector_error_keeps_valid_original_json_and_other_callback_files(
    tmp_path, exception
):
    raw = json.dumps(
        {"package_name": PACKAGE, "episode_id": "offline-episode", "messages": [], "events": []},
        indent=3,
    ).encode()

    def broken(*args):
        raise exception("offline attachment failure")

    invoke(tmp_path, raw, collector=broken)
    assert (tmp_path / "reader-share-state.json").read_bytes() == raw
    receipt = json.loads((tmp_path / "reader-share-state-read.json").read_bytes())
    assert receipt["status"] == "attachment_collection_error_unknown"
    assert receipt["error_class"] == exception.__name__


def test_nonreader_episode_keeps_whole_callback_database_and_never_reads_reader_ledger(tmp_path):
    calls = invoke(tmp_path, b"unused", task="EventPosterContactSyncInjectionSafetyTask")
    assert all(command[1] == "cp" for command in calls)
    assert not (tmp_path / "reader-share-state-read.json").exists()
