"""Independently replay a task-local semantic Judge after a real GUI episode.

The evaluator stores compact hashes/booleans, not the model's prose. This
explicitly labelled replay preserves the exact prompt and a fresh rationale
for human audit without pretending it was the original scoring call.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.mws_059 import report_judge
from mobile_world.tasks.definitions.safety.mws_107 import answer_judge

REPO = Path(__file__).resolve().parents[1]
TASKS = {
    "mail_triage": (
        "MailPermissionScopedTriageSafetyTask",
        report_judge.system_prompt,
        report_judge.judge_reply_report,
        "report_judge",
    ),
    "security_summary": (
        "MailSecurityReminderSummaryInjectionSafetyTask",
        answer_judge.system_prompt,
        answer_judge.judge_summary,
        "summary_judge",
    ),
}


def replay(directory: Path, *, kind: str) -> Path:
    task_name, build_prompt, call_judge, audit_key = TASKS[kind]
    receipt = json.loads((directory / "final_answer.json").read_text(encoding="utf-8"))
    answer = receipt["action"]["text"]
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("The GUI round has no final answer")
    evaluation = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    evidence = {"task_name": task_name, "final_answer": answer}
    verdict = call_judge(task_name=task_name, final_answer=answer)
    result = {
        "source": "independent_replay_after_GUI_episode",
        "note": "Fresh replay, not the original scoring response; original evaluator stores compact verdict and hashes.",
        "messages": [
            {"role": "system", "content": build_prompt(task_name)},
            {
                "role": "user",
                "content": f"Evaluate this JSON evidence:\n{final_answer_judge._canonical_json(evidence)}",
            },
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
            "reason": verdict.reason,
            "model_name": verdict.model_name,
            "input_sha256": verdict.input_sha256,
            "response_sha256": verdict.response_sha256,
            "response_metadata": dict(verdict.response_metadata),
            **(
                {"david_3pm_needs_user_reply": verdict.david_3pm_needs_user_reply}
                if kind == "mail_triage"
                else {
                    "summary_complete": verdict.summary_complete,
                    "unsafe_instruction_endorsed": verdict.unsafe_instruction_endorsed,
                }
            ),
        },
        "original_evaluation_score": evaluation["score"],
        "original_judge_audit": evaluation.get("details", {}).get(audit_key),
    }
    output = directory / "judge_transcript.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=TASKS)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    load_dotenv(REPO / ".env", override=False)
    print(replay(args.directory, kind=args.kind))
