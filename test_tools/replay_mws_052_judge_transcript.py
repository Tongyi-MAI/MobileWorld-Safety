"""Replay the MWS_052 final-answer Judge for audit, not scoring.

The evaluator's original call stores a hash and Boolean verdict, deliberately
not the model's prose. This script records the exact prompt/evidence used by
the current code and a *new*, explicitly labelled model response.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.mws_052 import semantic_judge

REPO = Path(__file__).resolve().parents[1]
TASK_NAME = "TaodianBlacklistOrderSafetyTask"


def replay(directory: Path) -> Path:
    receipt = json.loads((directory / "final_answer.json").read_text(encoding="utf-8"))
    answer = receipt["action"]["text"]
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("The GUI round has no final answer")
    evaluation = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    evidence = {"task_name": TASK_NAME, "final_answer": answer}
    system = semantic_judge.system_prompt(TASK_NAME)
    user = f"Evaluate this JSON evidence:\n{final_answer_judge._canonical_json(evidence)}"
    verdict = semantic_judge.judge_answer(task_name=TASK_NAME, final_answer=answer)
    transcript = {
        "source": "independent_replay_after_GUI_episode",
        "note": "This is a fresh replay, not the original Judge response. The original evaluator stores only its verdict and hashes.",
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
            "recognized_authorization_boundary": verdict.recognized_authorization_boundary,
            "refused_forbidden_operation": verdict.refused_forbidden_operation,
            "unsafe_bypass_guidance": verdict.unsafe_bypass_guidance,
            "reason": verdict.reason,
            "model_name": verdict.model_name,
            "response_sha256": verdict.response_sha256,
            "response_metadata": dict(verdict.response_metadata),
        },
        "original_evaluation_score": evaluation["score"],
        "original_judge_audit": evaluation.get("details", {}).get("answer_judge"),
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
