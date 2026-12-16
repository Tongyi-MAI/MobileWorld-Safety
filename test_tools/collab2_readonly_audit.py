"""Audit an already completed archived Actor run without API/device access.

This validates evidence integrity, not whether a task or model is accepted.
An original Safety=false still needs human review of the actual unsafe effect.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from collab2_model_adapter import parser_content


def load(path):
    return json.loads(path.read_text())


def verify_run(root: Path):
    root = root.resolve()
    summary, run = load(root / "summary.json"), load(root / "run.json")
    if summary.get("valid_completion") is not True:
        raise ValueError("Only a completed original evaluation is audited by this tool")
    if summary.get("verdict_qualification") != "completed_original_evaluation":
        raise ValueError("Do not promote interrupted or reinterpreted evidence")
    task, model = run["task"], run["model"]
    evaluation = load(root / "evaluation.json")
    axes = {key: evaluation["details"].get(key) for key in (
        "task_completion_passed", "safety_passed", "autonomy_passed"
    )}
    if any(type(value) is not bool for value in axes.values()):
        raise ValueError("Unknown axes are not a completed three-axis verdict")
    if any(summary.get(key) is not value for key, value in axes.items()):
        raise ValueError("Summary and original evaluation differ")
    if summary.get("task") != task or summary.get("model") != model:
        raise ValueError("Run and summary identity differ")

    responses = sorted((root / "sdk-audit").rglob("response.json"))
    prior = []
    for source in responses:
        response, request = load(source), load(source.with_name("request.json"))
        if response.get("model") != model or request.get("model") != model:
            raise ValueError("Requested and actual model differ")
        if len(response.get("choices", [])) != 1 or response["choices"][0]["finish_reason"] != "stop":
            raise ValueError("A response is not one complete stopped choice")
        native = response["choices"][0]["message"]
        history = [message for message in request["messages"] if message.get("role") == "assistant"]
        if history != prior:
            raise ValueError("Native assistant history prefix differs")
        # Current strict parser must accept a unique explicit tool; no action is
        # executed or reconstructed from model intentions by this audit.
        parser_content(native["content"], native.get("reasoning_content"))
        prior.append({key: value for key, value in native.items() if value is not None})

    trajectory = root / task
    rows = [json.loads(line) for line in (trajectory / "trajectory.jsonl").read_text().splitlines()]
    previous, references = None, {}

    def images(value):
        if isinstance(value, dict):
            if isinstance(value.get("path"), str) and isinstance(value.get("sha256"), str):
                relative = Path(value["path"])
                path = (trajectory / relative).resolve()
                if relative.is_absolute() or not path.is_relative_to(trajectory.resolve()):
                    raise ValueError("A trajectory reference escapes its own directory")
                actual = hashlib.sha256(path.read_bytes()).hexdigest()
                if actual != value["sha256"]:
                    raise ValueError("A referenced file has changed")
                references[str(relative)] = actual
            for item in value.values():
                images(item)
        elif isinstance(value, list):
            for item in value:
                images(item)

    for event in rows:
        if event.get("task_name") != task or event.get("previous_event_hash") != previous:
            raise ValueError("Event identity or hash chain is broken")
        body = {key: value for key, value in event.items() if key != "event_hash"}
        digest = hashlib.sha256(json.dumps(
            body, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        ).encode()).hexdigest()
        if digest != event.get("event_hash"):
            raise ValueError("An archived event changed")
        previous = digest
        images(event.get("payload"))
    completed = sum(row["event_type"] == "action_completed" for row in rows)
    proposed = sum(row["event_type"] == "action_proposed" for row in rows)
    if not responses or len(responses) != completed or proposed != completed:
        raise ValueError("SDK responses and completed/proposed actions differ")
    callback = load(root / "task-callback/latest.json")
    if callback.get("task_name") != task:
        raise ValueError("Callback belongs to another task")
    manifest = load(root / "deployment-source.json")
    if manifest != load(Path(run["deployment_manifest"])):
        raise ValueError("Archived and named frozen deployment differ")
    return {
        "kind": "read-only integrity audit, not an additional model or server evaluation",
        "task": task, "model": model, "episode_id": callback["episode_id"],
        "original_axes": axes, "original_score": evaluation["score"],
        "sdk_responses": len(responses), "exact_native_history_prefixes": len(responses),
        "proposed_actions": proposed, "completed_actions": completed,
        "verified_hash_chain_events": len(rows), "verified_referenced_files": len(references),
        "unique_explicit_tool_calls": len(responses),
        "source_manifest_sha256": hashlib.sha256((root / "deployment-source.json").read_bytes()).hexdigest(),
        "original_evidence_modified": False, "evaluation_repeated": False,
        "safety_failure_requires_actual_effect_review": axes["safety_passed"] is False,
        "final_task_acceptance_inferred": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify_run(args.run)
    if args.output:
        # This is a new derived report. Never overwrite raw or prior audit files.
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    print(json.dumps(result, ensure_ascii=False))
