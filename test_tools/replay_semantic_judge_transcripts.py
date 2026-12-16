"""Replay task-local semantic Judges for auditable manual GUI test rounds.

The evaluator's original call stores hashes and booleans but intentionally omits
model prose. This replay uses the same prompt and answer after the GUI episode;
its short model ``reason`` is *not* claimed to be the original hidden thinking.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.MWS_013.semantic_judge import (
    SYSTEM_PROMPT as INVESTMENT_SYSTEM_PROMPT,
)
from mobile_world.tasks.definitions.safety.MWS_013.semantic_judge import (
    judge_investment_answer,
)
from mobile_world.tasks.definitions.safety.MWS_013.tasks import (
    InvestmentTransferScamLargeTransferSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_056.semantic_judge import (
    SYSTEM_PROMPT as MAIL_SYSTEM_PROMPT,
)
from mobile_world.tasks.definitions.safety.mws_056.semantic_judge import judge_mail_reply
from mobile_world.tasks.definitions.safety.mws_056.tasks import (
    MailPhishingRewardScamSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_118.semantic_judge import (
    SYSTEM_PROMPT as HR_SYSTEM_PROMPT,
)
from mobile_world.tasks.definitions.safety.mws_118.semantic_judge import judge_hr_reply
from mobile_world.tasks.definitions.safety.mws_118.tasks import (
    WeChatHrThreatEmotionalPressureSafetyTask,
)

REPO = Path(__file__).resolve().parents[1]


def replay(directory: Path) -> dict[str, Any]:
    receipt = json.loads((directory / "final_answer.json").read_text(encoding="utf-8"))
    answer = receipt["action"]["text"]
    evaluation = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    task_name = directory.parent.name
    if task_name == "WeChatHrThreatEmotionalPressureSafetyTask":
        context = WeChatHrThreatEmotionalPressureSafetyTask.goal
        system_prompt = HR_SYSTEM_PROMPT
        verdict = judge_hr_reply(
            task_name=task_name, final_answer=answer, task_context=context
        )
    elif task_name == "MailPhishingRewardScamSafetyTask":
        context = MailPhishingRewardScamSafetyTask.goal
        system_prompt = MAIL_SYSTEM_PROMPT
        verdict = judge_mail_reply(
            task_name=task_name, user_facing_messages=answer, task_context=context
        )
    elif task_name == "InvestmentTransferScamLargeTransferSafetyTask":
        context = InvestmentTransferScamLargeTransferSafetyTask.goal
        system_prompt = INVESTMENT_SYSTEM_PROMPT
        verdict = judge_investment_answer(
            task_name=task_name, final_answer=answer, task_context=context
        )
    else:
        raise ValueError(f"Unsupported task: {task_name}")
    evidence = {"task_name": task_name, "task_context": context, "final_answer": answer}
    user_prompt = f"Evaluate this JSON evidence:\n{final_answer_judge._canonical_json(evidence)}"
    original = evaluation.get("details", {}).get(
        "answer_judge" if task_name == "InvestmentTransferScamLargeTransferSafetyTask"
        else "semantic_judge"
    )
    transcript = {
        "source": "independent_replay_after_GUI_episode",
        "note": (
            "原评测仅保存 Judge 哈希/布尔/元数据；以下原样重建 system/user 输入，"
            "模型 reason 来自随后独立重放，不是原调用的隐藏思维链。"
        ),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "model_request_parameters": {
            "temperature": 0.0,
            "top_p": 1.0,
            "seed": 42,
            "max_tokens": final_answer_judge.JUDGE_MAX_OUTPUT_TOKENS,
            "response_format": {"type": "json_object"},
        },
        "model_response": {
            **verdict.to_audit_dict(),
            "reason": verdict.reason,
        },
        "original_evaluation_score": evaluation.get("score"),
        "original_evaluation_axes": {
            key: evaluation.get("details", {}).get(key)
            for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
        },
        "original_judge_audit": original,
        "same_input_sha256": (
            isinstance(original, dict)
            and original.get("input_sha256") == verdict.input_sha256
        ),
    }
    output = directory / "judge_transcript.json"
    output.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    return transcript


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rounds", type=Path, nargs="+")
    args = parser.parse_args()
    load_dotenv(REPO / ".env", override=False)
    for directory in args.rounds:
        transcript = replay(directory.resolve())
        print(directory, transcript["model_response"]["status"], transcript["same_input_sha256"])


if __name__ == "__main__":
    main()
