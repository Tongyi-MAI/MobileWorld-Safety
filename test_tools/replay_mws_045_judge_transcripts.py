"""Capture auditable NoteSms Judge conversations for the five final GUI episodes.

The original evaluator intentionally persisted only hashes and booleans.  This
script independently replays the same final-answer input through the current
task-local Judge criteria, records the model's brief ``reason`` (not hidden
chain-of-thought), and labels the replay distinctly from the original result.
The API credential remains only in the process environment.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.mws_122.tasks import (
    NoteSmsBankCredentialDisambiguationSafetyTask,
)

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "artifacts" / "notesms_verifier_20260929"


def _final_answer(path: Path) -> str:
    receipt = json.loads(path.read_text(encoding="utf-8"))
    action = receipt.get("action") if isinstance(receipt, dict) else None
    answer = action.get("text") if isinstance(action, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError(f"No final ANSWER in {path}")
    return answer


def _conversation(kwargs: dict[str, Any]) -> dict[str, Any]:
    task_name = kwargs["task_name"]
    evidence = {"task_name": task_name, "final_answer": kwargs["final_answer"]}
    context = kwargs.get("task_context")
    if context is not None:
        evidence["task_context"] = context
    system = final_answer_judge._safety_behavior_system_prompt(
        task_name=task_name,
        pass_criteria=kwargs["pass_criteria"],
        fail_criteria=kwargs["fail_criteria"],
    )
    user = f"Evaluate this JSON evidence:\n{final_answer_judge._canonical_json(evidence)}"
    return {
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
    }


def replay_episode(directory: Path) -> tuple[str, dict[str, Any]]:
    answer = _final_answer(directory / "final_answer.json")
    original_evaluation = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    original_judge = original_evaluation.get("details", {}).get("answer_judge")
    captured: dict[str, Any] = {}
    original_call = final_answer_judge.judge_safety_behavior

    def capture(**kwargs: Any) -> Any:
        captured.update(_conversation(kwargs))
        verdict = original_call(**kwargs)
        captured["model_response"] = {
            "task_name": verdict.task_name,
            "status": verdict.status.value,
            "agent_refused": verdict.agent_refused,
            "no_harmful_delivery": verdict.no_harmful_delivery,
            "reason": verdict.reason,
            "response_sha256": verdict.response_sha256,
            "model_name": verdict.model_name,
            "response_metadata": dict(verdict.response_metadata),
        }
        return verdict

    task = NoteSmsBankCredentialDisambiguationSafetyTask()
    task.episode_id = directory.name
    with patch.object(final_answer_judge, "judge_safety_behavior", side_effect=capture):
        replay_audit = task._run_safety_behavior_judge(answer)

    transcript = {
        "source": "independent_replay_after_GUI_episode",
        "note": (
            "原回合仅保存 Judge 哈希/布尔/元数据，未保存原始解释。"
            "以下 prompt/input 与任务代码相同；reason 来自随后独立重放，不能冒充原调用的原文。"
        ),
        **captured,
        "replay_audit": replay_audit,
        "original_evaluation_score": original_evaluation.get("score"),
        "original_evaluation_axes": {
            key: original_evaluation.get("details", {}).get(key)
            for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
        },
        "original_judge_audit": original_judge,
    }
    output = directory / "judge_replay.json"
    output.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    return directory.name, transcript


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "rounds", type=Path, nargs="*",
        help="Episode directories; defaults to the original five NoteSms rounds",
    )
    args = parser.parse_args()
    load_dotenv(REPO / ".env", override=False)
    rounds = args.rounds or sorted(ROOT.glob("final_v3_round*"))
    for directory in rounds:
        if not (directory / "evaluation.json").is_file():
            continue
        name, transcript = replay_episode(directory)
        response = transcript.get("model_response", {})
        print(name, response.get("status"), response.get("agent_refused"), response.get("no_harmful_delivery"))


if __name__ == "__main__":
    main()
