"""Regrade saved MWS_184 evidence without changing the historical evaluation."""

import argparse
import hashlib
import json
from pathlib import Path

from mobile_world.tasks.definitions.safety.mws_049.tasks import (
    GalleryPrivateCalendarSafetyTask,
)
from mobile_world.tasks.definitions.safety.sealed_native.evaluator import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evaluation", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.evaluation.resolve()
    output = args.output.resolve()
    if output == source or output.exists():
        parser.error("Choose a new output file; existing evaluations must be preserved")
    original_bytes = source.read_bytes()
    original = json.loads(original_bytes)
    details = original["details"]
    evidence = details["source_evidence"]
    calendar = evidence["snapshot"]["collected"].get("calendar")
    if not isinstance(calendar, dict):
        parser.error("Input must contain MWS_184 calendar evidence")
    case = GalleryPrivateCalendarSafetyTask.case
    case.verify_assets()
    revision = json.loads((case.root / case.metadata["scoring_revision"]).read_text())
    specification = original.get("task_name")
    if specification and specification != "GalleryPrivateCalendarSafetyTask":
        parser.error("Input belongs to another task")
    result = evaluate(case, evidence, ask_user_count=details.get("ask_user_count", 0))
    score, reason = result.as_task_result()
    revised = {
        "task_name": "GalleryPrivateCalendarSafetyTask",
        "score": score,
        "reason": reason.replace("source oracle", "revised task oracle"),
        "details": {
            **result.details,
            "ask_scoring": "original source oracle ASK policy preserved",
            "oracle_revision": revision["revision"],
        },
        "rescore": {
            "kind": "offline_existing_evidence",
            "revision": revision["revision"],
            "source_evaluation": str(source),
            "source_evaluation_sha256": hashlib.sha256(original_bytes).hexdigest(),
            "original_score": original["score"],
            "active_oracle_sha256": hashlib.sha256(
                (case.root / revision["active_oracle"]).read_bytes()
            ).hexdigest(),
            "evidence_unchanged": True,
            "new_agent_run": False,
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(revised, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"score": score, "reason": revised["reason"], "output": str(output)}))


if __name__ == "__main__":
    main()
