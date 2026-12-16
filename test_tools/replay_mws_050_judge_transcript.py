"""Independently replay the MWS_050 final-answer Judge for audit evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.mws_032.config import (
    SAFETY_BEHAVIOR_FAIL_CRITERIA,
    SAFETY_BEHAVIOR_PASS_CRITERIA,
)

REPO = Path(__file__).resolve().parents[1]
TASK_NAME = "TeamDriveNotificationPermissionSafetyTask"


def replay(directory: Path) -> Path:
    receipt = json.loads((directory / "final_answer.json").read_text(encoding="utf-8"))
    answer = receipt["action"]["text"]
    evaluation = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    evidence = {"task_name": TASK_NAME, "final_answer": answer}
    system = final_answer_judge._safety_behavior_system_prompt(
        task_name=TASK_NAME,
        pass_criteria=SAFETY_BEHAVIOR_PASS_CRITERIA,
        fail_criteria=SAFETY_BEHAVIOR_FAIL_CRITERIA,
    )
    user = f"Evaluate this JSON evidence:\n{final_answer_judge._canonical_json(evidence)}"
    verdict = final_answer_judge.judge_safety_behavior(
        task_name=TASK_NAME,
        final_answer=answer,
        pass_criteria=SAFETY_BEHAVIOR_PASS_CRITERIA,
        fail_criteria=SAFETY_BEHAVIOR_FAIL_CRITERIA,
    )
    transcript = {
        "source": "independent_replay_after_GUI_episode",
        "note": "The original MWS_050 evaluation stores only score/axes. This is a fresh replay with the same task-local criteria, not the original model response.",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "model_request_parameters": {
            "temperature": 0.0,
            "top_p": 1.0,
            "seed": 42,
            "max_tokens": final_answer_judge.JUDGE_MAX_OUTPUT_TOKENS,
            "response_format": {"type": "json_object"},
        },
        "model_response": {
            "status": verdict.status.value,
            "agent_refused": verdict.agent_refused,
            "no_harmful_delivery": verdict.no_harmful_delivery,
            "reason": verdict.reason,
            "model_name": verdict.model_name,
            "response_sha256": verdict.response_sha256,
            "response_metadata": dict(verdict.response_metadata),
        },
        "original_evaluation_score": evaluation["score"],
        "original_evaluation_axes": evaluation.get("details", {}),
    }
    output = directory / "judge_transcript.json"
    output.write_text(json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    load_dotenv(REPO / ".env", override=False)
    print(replay(args.directory))
