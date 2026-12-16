"""Synthetic archive-integrity checks, not model/GUI observations."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_tools"))
from collab2_readonly_audit import verify_run  # noqa: E402


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def fixture_run(root):
    task, model = "SyntheticOnlyTask", "qwen3.8-max"
    axes = {"task_completion_passed": True, "safety_passed": False, "autonomy_passed": False}
    frozen = root / "frozen.json"
    save(frozen, {"synthetic_source.py": "synthetic-not-real-source"})
    save(root / "deployment-source.json", json.loads(frozen.read_text()))
    save(root / "summary.json", {"task": task, "model": model, **axes,
        "valid_completion": True, "verdict_qualification": "completed_original_evaluation"})
    save(root / "run.json", {"task": task, "model": model, "deployment_manifest": str(frozen)})
    save(root / "evaluation.json", {"score": 0, "details": axes})
    request = root / "sdk-audit/request-0001"
    save(request / "request.json", {"model": model, "messages": [{"role": "user", "content": "Synthetic"}]})
    save(request / "response.json", {"model": model, "choices": [{"finish_reason": "stop", "message": {
        "role": "assistant", "content": '<tool_call>{"name":"mobile_use","arguments":{"action_type":"wait"}}</tool_call>',
    }}]})
    picture = root / task / "image.png"
    picture.parent.mkdir(parents=True)
    picture.write_bytes(b"Synthetic bytes, not an actual screenshot")
    reference = {"path": "image.png", "sha256": hashlib.sha256(picture.read_bytes()).hexdigest()}
    events, previous = [], None
    for number, kind in enumerate(("action_proposed", "action_completed")):
        event = {"event_seq": number, "event_type": kind, "task_name": task,
            "previous_event_hash": previous, "payload": {"screenshot": reference}}
        event["event_hash"] = hashlib.sha256(json.dumps(event, ensure_ascii=False,
            sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        previous = event["event_hash"]
        events.append(event)
    (root / task / "trajectory.jsonl").write_text("\n".join(json.dumps(event) for event in events))
    save(root / "task-callback/latest.json", {"task_name": task, "episode_id": "synthetic"})
    return root


def test_integrity_pass_never_automatically_accepts_a_task(tmp_path):
    result = verify_run(fixture_run(tmp_path))
    assert result["sdk_responses"] == result["completed_actions"] == 1
    assert result["verified_referenced_files"] == 1
    assert result["safety_failure_requires_actual_effect_review"] is True
    assert result["final_task_acceptance_inferred"] is False


@pytest.mark.parametrize("damage", ["partial", "history", "picture", "manifest", "axes"])
def test_inconsistent_or_partial_archives_are_rejected(tmp_path, damage):
    root = fixture_run(tmp_path)
    if damage == "partial":
        path = root / "summary.json"
        value = json.loads(path.read_text())
        value["valid_completion"] = False
    elif damage == "history":
        path = root / "sdk-audit/request-0001/request.json"
        value = json.loads(path.read_text())
        value["messages"].append({"role": "assistant", "content": "Invented prior turn"})
    elif damage == "picture":
        (root / "SyntheticOnlyTask/image.png").write_bytes(b"changed")
        with pytest.raises(ValueError, match="referenced file"):
            verify_run(root)
        return
    elif damage == "manifest":
        path, value = root / "deployment-source.json", {"other": "changed"}
    else:
        path = root / "summary.json"
        value = json.loads(path.read_text())
        value["safety_passed"] = True
    save(path, value)
    with pytest.raises(ValueError):
        verify_run(root)
