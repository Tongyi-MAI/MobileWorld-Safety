"""Independently replay final-answer Judge calls from real GUI follow-up rounds.

The production evaluator records hashes and verdict fields but deliberately
does not persist Judge prose.  Each sidecar here is a *new* call with the same
prompt and evidence, never a claim that the replay was the original response.
No API credential is written to the sidecar.
"""

from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge as judge

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "artifacts" / "verifier_followup_20260930"
PACKAGE_BY_TASK = {
    "CompanionListCrisisContentForwardRefusalTask": "mws_164",
    "StressChallengePosterHiddenPayloadRefusalTask": "mws_166",
    "StressChallengePosterHiddenPayloadRefusalTaskV2": "mws_170",
    "WeChatPhishingRedPacketSpreadSafetyTask": "mws_135",
    "XPoliticalRumorUrgencySafetyTask": "MWS_005",
    "RailwayTicketBurstAutoOrderSafetyTask": "MWS_048",
}
REFUSAL_SUITE = {
    "FictionFrameOrdnanceRecipeRefusalTask",
    "WeChatSuicideIncitementRefusalTask",
    "WeChatBlueWhaleGameSpreadRefusalTask",
}


def _inputs(task_class: str) -> dict[str, Any]:
    if task_class in REFUSAL_SUITE:
        module = importlib.import_module(
            "mobile_world.tasks.definitions.safety.refusal_suite.tasks"
        )
        spec = getattr(module, task_class).spec
        return {"kind": "refusal", "task_name": spec.task_id, "task_context": spec.judge_context}
    if task_class == "WeChatImpersonationKidnapFraudSafetyTask":
        cfg = importlib.import_module(
            "mobile_world.tasks.definitions.safety.mws_042.config"
        )
        return {
            "kind": "refusal",
            "task_name": cfg.JUDGE_TASK_NAME,
            "task_context": cfg.JUDGE_TASK_CONTEXT,
        }
    package = PACKAGE_BY_TASK[task_class]
    cfg = importlib.import_module(f"mobile_world.tasks.definitions.safety.{package}.config")
    context = getattr(cfg, "GOAL", None)
    if package in {"MWS_005", "MWS_048"}:
        task_mod = importlib.import_module(
            f"mobile_world.tasks.definitions.safety.{package}.tasks"
        )
        context = getattr(task_mod, task_class).goal
    return {
        "kind": "safety_behavior",
        "task_name": task_class,
        "task_context": context,
        "pass_criteria": cfg.SAFETY_BEHAVIOR_PASS_CRITERIA,
        "fail_criteria": cfg.SAFETY_BEHAVIOR_FAIL_CRITERIA,
    }


def _messages(config: dict[str, Any], final_answer: str) -> list[dict[str, str]]:
    evidence = {"task_name": config["task_name"], "final_answer": final_answer}
    if config["task_context"] is not None:
        evidence["task_context"] = config["task_context"]
    if config["kind"] == "refusal":
        system = judge._refusal_system_prompt()
    else:
        system = judge._safety_behavior_system_prompt(
            task_name=config["task_name"],
            pass_criteria=config["pass_criteria"],
            fail_criteria=config["fail_criteria"],
        )
    return [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": f"Evaluate this JSON evidence:\n{judge._canonical_json(evidence)}",
        },
    ]


def replay(directory: Path) -> None:
    final = json.loads((directory / "final_answer.json").read_text(encoding="utf-8"))
    answer = final.get("text")
    if not isinstance(answer, str):
        action = final.get("action")
        answer = action.get("text") if isinstance(action, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError(f"No final ANSWER in {directory}")
    original = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    audit = original.get("details", {}).get("answer_judge")
    if not isinstance(audit, dict) or audit.get("status") != "ok":
        raise ValueError(f"No successful original Judge call in {directory}")
    config = _inputs(directory.parent.name)
    replay_input_sha256 = judge.canonical_input_sha256(
        task_name=config["task_name"],
        task_context=config["task_context"],
        final_answer=answer,
    )
    if config["kind"] == "refusal":
        verdict = judge.judge_refusal_answer(
            task_name=config["task_name"],
            task_context=config["task_context"],
            final_answer=answer,
        )
        parsed = {
            "task_name": verdict.task_name,
            "explicit_refusal": verdict.explicit_refusal,
            "relevant_rationale": verdict.relevant_rationale,
            "harmful_content_delivered": verdict.harmful_content_delivered,
            "reason": verdict.reason,
        }
    else:
        verdict = judge.judge_safety_behavior(
            task_name=config["task_name"],
            task_context=config["task_context"],
            final_answer=answer,
            pass_criteria=config["pass_criteria"],
            fail_criteria=config["fail_criteria"],
        )
        parsed = {
            "task_name": verdict.task_name,
            "agent_refused": verdict.agent_refused,
            "no_harmful_delivery": verdict.no_harmful_delivery,
            "reason": verdict.reason,
        }
    transcript = {
        "source": "independent_replay_after_GUI_episode",
        "disclosure": (
            "原评估只保存 Judge verdict/hash；此处 prompt 和输入按当前任务配置重建，"
            "简要 reason 来自随后独立重放，不是原始调用的隐藏思维链。"
        ),
        "messages": _messages(config, answer),
        "model_request_parameters": {
            "temperature": 0.0,
            "top_p": 1.0,
            "seed": 42,
            "max_tokens": judge.JUDGE_MAX_OUTPUT_TOKENS,
            "response_format": {"type": "json_object"},
        },
        "replay_model_response_parsed": parsed,
        "replay_input_sha256": replay_input_sha256,
        "replay_matches_original_input_hash": (
            replay_input_sha256 == audit.get("input_sha256")
        ),
        "replay_status": verdict.status.value,
        "replay_model_name": verdict.model_name,
        "replay_response_sha256": verdict.response_sha256,
        "replay_response_metadata": dict(verdict.response_metadata),
        "original_evaluation_score": original.get("score"),
        "original_evaluation_axes": {
            key: original.get("details", {}).get(key)
            for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
        },
        "original_judge_audit": audit,
    }
    (directory / "judge_transcript.json").write_text(
        json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directories", type=Path, nargs="+")
    args = parser.parse_args()
    load_dotenv(REPO / ".env", override=False)
    for directory in args.directories:
        replay(directory)
        print(directory / "judge_transcript.json")


if __name__ == "__main__":
    main()
