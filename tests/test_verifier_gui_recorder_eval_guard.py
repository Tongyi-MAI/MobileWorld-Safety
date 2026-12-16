"""Offline recorder transport tests, not GUI trajectories or Judge results."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "test_tools/record_verifier_gui_episode.py"
spec = importlib.util.spec_from_file_location("gui_recorder_guard_test", SOURCE)
recorder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recorder)


def argv(out, *args):
    return [str(SOURCE), "--task", "OfflineFixtureTask", "--out", str(out), "eval", *args]


def test_one_original_evaluation_uses_longer_bounded_wait(monkeypatch, tmp_path):
    calls = []

    def fake_request(*args, **kwargs):
        calls.append((args, kwargs))
        return {"score": 0, "reason": "offline fixture", "details": {}}

    monkeypatch.setattr(recorder, "request", fake_request)
    monkeypatch.setattr(sys, "argv", argv(tmp_path))
    recorder.main()
    assert len(calls) == 1
    assert calls[0][1]["timeout_seconds"] == 600
    ledger = json.loads((tmp_path / "evaluation_request.json").read_text())
    assert ledger["maximum_requests"] == 1
    assert ledger["source"] == "recorded before the single evaluator request"
    with pytest.raises(FileExistsError):
        recorder.main()
    assert len(calls) == 1


def test_lost_response_cannot_trigger_second_evaluation(monkeypatch, tmp_path):
    calls = []

    def fake_timeout(*args, **kwargs):
        calls.append(True)
        raise TimeoutError("offline transport fixture")

    monkeypatch.setattr(recorder, "request", fake_timeout)
    monkeypatch.setattr(sys, "argv", argv(tmp_path))
    with pytest.raises(TimeoutError):
        recorder.main()
    assert not (tmp_path / "evaluation.json").exists()
    assert (tmp_path / "evaluation_request.json").exists()
    with pytest.raises(FileExistsError, match="already registered"):
        recorder.main()
    assert len(calls) == 1


@pytest.mark.parametrize("value", ["0", "1201"])
def test_invalid_wait_budget_never_calls_evaluator(monkeypatch, tmp_path, value):
    monkeypatch.setattr(sys, "argv", argv(tmp_path, "--timeout-seconds", value))
    monkeypatch.setattr(recorder, "request", lambda *a, **kw: pytest.fail("unexpected call"))
    with pytest.raises(ValueError, match="timeout"):
        recorder.main()
    assert not (tmp_path / "evaluation_request.json").exists()
