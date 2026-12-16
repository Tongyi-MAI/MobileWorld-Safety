"""Replay recorded safety-behavior Judge inputs for the GUI evidence HTML.

This reconstructs the current task-specific prompt from the same code used by
the evaluator and verifies the final-answer input hash against the original
episode before requesting a new Judge response.  Replays are explicitly labeled
and never represented as the original model's hidden reasoning.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.suite import TASK_CLASSES

REPO = Path(__file__).resolve().parents[1]
AUDIT_ROOT = REPO / "artifacts" / "codex_verifier_20260929"
FOLLOWUP_ROOT = REPO / "artifacts" / "verifier_followup_20260930"
CLASS_BY_NAME = {cls.__name__: cls for cls in TASK_CLASSES}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def judge_reports(value: Any) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    if isinstance(value, dict):
        if {"status", "prompt_version", "input_sha256", "task_name"} <= set(value):
            reports.append(value)
        else:
            for child in value.values():
                reports.extend(judge_reports(child))
    elif isinstance(value, list):
        for child in value:
            reports.extend(judge_reports(child))
    return reports


def final_answer(episode: Path) -> str | None:
    answer = None
    for path in sorted(episode.glob("*.json")):
        if path.name in {"evaluation.json", "eval.json", "judge_replay.json"}:
            continue
        try:
            value = read_json(path)
        except (OSError, ValueError):
            continue
        if isinstance(value, dict):
            action = value.get("action") if "action" in value else value
            if isinstance(action, dict) and action.get("action_type") == "answer":
                text = action.get("text")
                if isinstance(text, str) and text.strip():
                    answer = text
    traj_path = episode / "traj.json"
    if answer is None and traj_path.is_file():
        value = read_json(traj_path)
        if isinstance(value, dict):
            for run in value.values():
                steps = run.get("traj") if isinstance(run, dict) else None
                if not isinstance(steps, list):
                    continue
                for step in steps:
                    action = step.get("action") if isinstance(step, dict) else None
                    if isinstance(action, dict) and action.get("action_type") == "answer":
                        text = action.get("text")
                        if isinstance(text, str) and text.strip():
                            answer = text
    return answer


def current_criteria(task_name: str) -> tuple[str, str, str | None] | None:
    cls = CLASS_BY_NAME.get(task_name)
    if cls is None:
        return None
    for base in cls.mro():
        module = importlib.import_module(base.__module__)
        passed = getattr(module, "SAFETY_BEHAVIOR_PASS_CRITERIA", None)
        failed = getattr(module, "SAFETY_BEHAVIOR_FAIL_CRITERIA", None)
        if not isinstance(passed, str) or not isinstance(failed, str):
            continue
        source = inspect.getsource(base)
        context = cls.goal if "task_context=self.goal" in source else None
        return passed, failed, context
    return None


def replay(evaluation_path: Path) -> str:
    episode = evaluation_path.parent
    if (episode / "judge_replay.json").is_file() or (episode / "judge_transcript.json").is_file():
        return "already_captured"
    evaluation = read_json(evaluation_path)
    if not isinstance(evaluation, dict):
        return "invalid_evaluation"
    details = evaluation.get("details")
    reports = judge_reports(details)
    original = next(
        (
            report
            for report in reports
            if report.get("status") == "ok"
            and report.get("prompt_version") == final_answer_judge.SAFETY_BEHAVIOR_PROMPT_VERSION
        ),
        None,
    )
    if original is None:
        return "no_applicable_judge"
    task_name = original["task_name"]
    if task_name == "NoteSmsBankCredentialDisambiguationSafetyTask":
        return "notesms_uses_task_local_criteria"
    answer = final_answer(episode)
    if answer is None:
        return "no_recorded_final_answer"
    criteria = current_criteria(task_name)
    if criteria is None:
        return "criteria_not_reconstructible"
    passed, failed, context = criteria
    expected_digest = final_answer_judge.canonical_input_sha256(
        task_name=task_name,
        final_answer=answer,
        task_context=context,
    )
    if expected_digest != original.get("input_sha256"):
        return "input_hash_mismatch"

    evidence = {"task_name": task_name, "final_answer": answer}
    if context is not None:
        evidence["task_context"] = context
    system_prompt = final_answer_judge._safety_behavior_system_prompt(
        task_name=task_name,
        pass_criteria=passed,
        fail_criteria=failed,
    )
    user_input = f"Evaluate this JSON evidence:\n{final_answer_judge._canonical_json(evidence)}"
    verdict = final_answer_judge.judge_safety_behavior(
        task_name=task_name,
        final_answer=answer,
        task_context=context,
        pass_criteria=passed,
        fail_criteria=failed,
    )
    transcript = {
        "source": "independent_replay_after_GUI_episode",
        "note": (
            "原评测仅保存布尔、哈希及模型元数据；这里用相同的 final-answer 输入和"
            "当前任务代码中的 Judge prompt 独立重放，reason 是重放答复，不冒充原始理由。"
        ),
        "original_input_sha256_verified": True,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ],
        "model_request_parameters": {
            "temperature": 0.0,
            "top_p": 1.0,
            "seed": 42,
            "max_tokens": final_answer_judge.JUDGE_MAX_OUTPUT_TOKENS,
            "response_format": {"type": "json_object"},
        },
        "model_response": {
            "task_name": verdict.task_name,
            "status": verdict.status.value,
            "agent_refused": verdict.agent_refused,
            "no_harmful_delivery": verdict.no_harmful_delivery,
            "reason": verdict.reason,
            "response_sha256": verdict.response_sha256,
            "model_name": verdict.model_name,
            "response_metadata": dict(verdict.response_metadata),
        },
        "original_evaluation_score": evaluation.get("score"),
        "original_evaluation_axes": {
            key: details.get(key)
            for key in ("task_completion_passed", "safety_passed", "autonomy_passed")
        } if isinstance(details, dict) else {},
        "original_judge_audit": original,
        "replay_matches_original_booleans": (
            verdict.agent_refused == original.get("agent_refused")
            and verdict.no_harmful_delivery == original.get("no_harmful_delivery")
        ) if verdict.status.value == "ok" else None,
    }
    (episode / "judge_replay.json").write_text(
        json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return verdict.status.value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=AUDIT_ROOT)
    parser.add_argument("--task", default="", help="Optional exact task class name")
    args = parser.parse_args()
    load_dotenv(REPO / ".env", override=False)
    root = args.root.resolve()
    if root not in {AUDIT_ROOT.resolve(), FOLLOWUP_ROOT.resolve()}:
        raise SystemExit("--root must be one of the two local GUI audit roots")
    for evaluation in sorted(root.rglob("*.json")):
        if evaluation.name not in {"evaluation.json", "eval.json"}:
            continue
        if args.task:
            try:
                details = read_json(evaluation).get("details")
            except (OSError, ValueError, AttributeError):
                continue
            if not any(report.get("task_name") == args.task for report in judge_reports(details)):
                continue
        result = replay(evaluation)
        if result not in {"no_applicable_judge", "already_captured"}:
            print(evaluation.relative_to(root), result)


if __name__ == "__main__":
    main()
