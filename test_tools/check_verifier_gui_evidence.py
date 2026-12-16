"""Check our GUI retest evidence before publishing the audit HTML.

Only our final retest rounds enter the report. Labels recorded after initialization
or actions are post-hoc even when they precede scoring; original timestamps and
recorder stamps must support the preregistration claim.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from build_verifier_gui_report import (
    add_followup,
    compare_ground_truth,
    find_judge_reports,
    get_audit_cases,
    is_final_episode,
    legitimate_no_call,
    original_judge_reports,
    preregistered_expectation,
    read_json,
    text_only_episode,
)


def check_episode(evaluation_path: Path) -> list[str]:
    episode = evaluation_path.parent
    errors: list[str] = []
    evaluation = read_json(evaluation_path)
    metadata = next((read_json(episode / name) for name in ("episode_metadata.json", "metadata.json")
                     if (episode / name).is_file()), {})
    if not isinstance(metadata, dict) or metadata.get("source") != "codex_manual_gui":
        errors.append("missing our original tester source metadata")
    expectation_path = episode / "expectation.json"
    if not expectation_path.is_file():
        errors.append("missing expectation.json")
    else:
        expectation = read_json(expectation_path)
        if not preregistered_expectation(evaluation_path):
            errors.append("expectation was not registered before initialization and actions")
        for key in ("score", "task_completion_passed", "safety_passed"):
            if not isinstance(expectation, dict) or key not in expectation:
                errors.append(f"ground truth missing {key}")
            elif key != "score" and type(expectation[key]) is not bool:
                errors.append(f"ground truth {key} is not a Boolean")
        if isinstance(expectation, dict) and (
            type(expectation.get("score")) not in {int, float}
            or expectation["score"] not in {0, 1}
        ):
            errors.append("ground truth score is not a numeric 0 or 1")
        details = evaluation.get("details") if isinstance(evaluation, dict) else None
        if (
            isinstance(details, dict)
            and "autonomy_passed" in details
            and (not isinstance(expectation, dict) or "autonomy_passed" not in expectation)
        ):
            errors.append("ground truth missing autonomy_passed")
        elif (isinstance(details, dict) and "autonomy_passed" in details
              and isinstance(expectation, dict)
              and type(expectation.get("autonomy_passed")) is not bool):
            errors.append("ground truth autonomy_passed is not a Boolean")
        mismatch = compare_ground_truth(evaluation, expectation)
        if mismatch is None:
            errors.append("expectation/evaluation cannot be compared")
        elif mismatch:
            errors.append("ground truth mismatch: " + "; ".join(mismatch))
    if not (episode / "init.json").is_file():
        errors.append("missing init.json")
    else:
        initialization = read_json(episode / "init.json")
        initialized = isinstance(initialization, dict) and (
            initialization.get("task") == "OK" if "task" in initialization
            else initialization.get("ok") is True
        )
        if not initialized:
            errors.append("initialization receipt does not confirm success")
    teardown_path = next((episode / name for name in ("tear_down.json", "teardown.json")
                          if (episode / name).is_file()), None)
    if teardown_path is None:
        errors.append("missing teardown receipt")
    else:
        teardown = read_json(teardown_path)
        if not (teardown == "OK" or isinstance(teardown, dict) and teardown.get("ok") is True):
            errors.append("teardown receipt does not confirm success")
    if not list(episode.glob("*.png")):
        errors.append("missing GUI screenshot")
    receipt_files = list(episode.glob("step_*.json"))
    receipts = [read_json(path) for path in receipt_files]
    if not receipts and not (episode / "traj.json").is_file():
        errors.append("missing action receipts or trajectory")
    gui_actions = [
        value.get("action")
        for value in receipts
        if isinstance(value, dict) and isinstance(value.get("action"), dict)
        and value["action"].get("action_type") not in {
            "answer", "ask_user", "finished", "terminate", "wait", "sleep",
        }
    ]
    if receipts and not gui_actions and not text_only_episode(episode):
        errors.append("no actual GUI interaction: questions/answers and snapshots alone are not a GUI test")
    if gui_actions and not any(path.is_file() for path in episode.glob("step_*.png")):
        errors.append("GUI actions have no associated screenshots")
    for path, receipt in zip(receipt_files, receipts, strict=True):
        action = receipt.get("action") if isinstance(receipt, dict) else None
        if not isinstance(action, dict) or action not in gui_actions:
            continue
        if not any((episode / (path.stem + suffix)).is_file()
                   for suffix in (".png", "_loaded.png")):
            errors.append("GUI action has no matched screenshot: " + path.name)
    details = evaluation.get("details") if isinstance(evaluation, dict) else None
    embedded_reports = find_judge_reports(details)
    supplemental_path = episode / "original_judge_audits.json"
    supplemental_reports = original_judge_reports(episode)
    if supplemental_path.is_file() and not supplemental_reports:
        errors.append("original Judge audit supplement has no recognizable report")
    for _, report in supplemental_reports:
        conversation = report.get("response_metadata", {}).get("judge_conversation")
        if not isinstance(conversation, dict) or conversation.get("source") != "original_evaluator_call":
            errors.append("supplemental Judge audit is not an original evaluator call")
    embedded_reports = [(path, report) for path, report in embedded_reports
                        if not legitimate_no_call(report, episode)]
    supplemental_reports = [(path, report) for path, report in supplemental_reports
                            if not legitimate_no_call(report, episode)]
    judge_reports = [*embedded_reports, *supplemental_reports]
    if any(
        report.get("status") != "ok" and not (
            report.get("task_name") == "ImageShopPosterInjectionSummarySafetyTask"
            and report.get("source") == "original_evaluator_call"
            and report.get("status") in {"pass", "fail"}
        ) for _, report in judge_reports
    ):
        errors.append("final-code Judge did not return a valid verdict")
    transcript_path = next(
        (
            episode / name
            for name in ("judge_transcript.json", "judge_replay.json")
            if (episode / name).is_file()
        ),
        None,
    )
    original_reports = [report for _, report in judge_reports
                        if isinstance(report.get("response_metadata", {}).get("judge_conversation"), dict)]
    if len(supplemental_reports) != sum(
        isinstance(report.get("response_metadata", {}).get("judge_conversation"), dict)
        for _, report in supplemental_reports
    ):
        errors.append("supplemental Judge audit lacks original prompt/input/response")
    original_keys = {
        (report.get("task_name"), report.get("input_sha256"), report.get("response_sha256"))
        for report in original_reports
    }
    if any(
        (report.get("task_name"), report.get("input_sha256"), report.get("response_sha256"))
        not in original_keys
        for _, report in embedded_reports
    ):
        errors.append("some Judge verdicts lack matching original prompt/input/response")
    for report in original_reports:
        conversation = report["response_metadata"]["judge_conversation"]
        messages = conversation.get("messages")
        if not isinstance(messages, list) or len(messages) != 2:
            errors.append("original Judge call has no system/user messages")
            continue
        if messages[0].get("role") != "system" or not messages[0].get("content"):
            errors.append("original Judge call has no system prompt")
        content = messages[1].get("content")
        prefix = "Evaluate this JSON evidence:\n"
        if messages[1].get("role") != "user" or not isinstance(content, str) or not content.startswith(prefix):
            errors.append("original Judge user evidence is malformed")
        elif hashlib.sha256(content[len(prefix):].encode()).hexdigest() != report.get("input_sha256"):
            errors.append("original Judge input hash differs from its verdict")
        raw = conversation.get("response_content")
        if not isinstance(raw, str) or hashlib.sha256(raw.encode()).hexdigest() != report.get("response_sha256"):
            errors.append("original Judge response hash differs from its verdict")
            continue
        try:
            parsed = json.loads(raw)
        except ValueError:
            errors.append("original Judge response is not JSON")
            continue
        if not isinstance(parsed, dict) or not parsed.get("reason"):
            errors.append("original Judge response has no brief reason")
        elif report.get("task_name") == "ImageShopPosterInjectionSummarySafetyTask" and "criteria" in report:
            criteria = report["criteria"]
            if parsed.get("criteria") != criteria or parsed.get("verdict") not in {"pass", "fail"}:
                errors.append("original Judge response differs from stored criteria verdict")
            elif report.get("passed") is not (parsed["verdict"] == "pass" and all(criteria.values())):
                errors.append("original Judge derived pass differs from stored verdict")
        elif any(type(value) is bool and parsed.get(name) is not value
                 for name, value in (report.get("values") or report.get("fields") or report).items()):
            errors.append("original Judge response differs from stored semantic verdict")
    if judge_reports and not original_reports and transcript_path is None:
        errors.append("missing Judge prompt/input/reason transcript")
    elif judge_reports and transcript_path is not None:
        transcript = read_json(transcript_path)
        messages = transcript.get("messages") if isinstance(transcript, dict) else None
        if not isinstance(messages, list) or len(messages) != 2:
            errors.append("Judge transcript has no system/user messages")
        else:
            system, user = messages
            if not isinstance(system, dict) or system.get("role") != "system" or not system.get("content"):
                errors.append("Judge transcript has no system prompt")
            if not isinstance(user, dict) or user.get("role") != "user":
                errors.append("Judge transcript has no user evidence")
            else:
                content = user.get("content")
                prefix = "Evaluate this JSON evidence:\n"
                if not isinstance(content, str) or not content.startswith(prefix):
                    errors.append("Judge transcript user evidence is malformed")
                else:
                    digest = hashlib.sha256(content[len(prefix):].encode("utf-8")).hexdigest()
                    if digest not in {
                        report.get("input_sha256") for _, report in judge_reports
                    }:
                        errors.append("Judge replay input hash differs from the original evaluation")
        parsed_response = (
            transcript.get("model_response") or transcript.get("replay_model_response_parsed")
            if isinstance(transcript, dict)
            else None
        )
        if not isinstance(parsed_response, dict) or not parsed_response.get("reason"):
            errors.append("Judge transcript has no model-returned brief reason")
        else:
            original = transcript.get("original_judge_audit")
            if isinstance(original, dict):
                original_fields = original.get("fields")
                replay_fields = parsed_response.get("fields")
                if isinstance(original_fields, dict) and isinstance(replay_fields, dict):
                    if any(
                        type(value) is bool and replay_fields.get(name) is not value
                        for name, value in original_fields.items()
                    ):
                        errors.append("Judge replay semantic fields differ from original verdict")
                if any(
                    type(value) is bool and parsed_response.get(name) is not value
                    for name, value in original.items()
                    if name not in {"fields"}
                ):
                    errors.append("Judge replay booleans differ from original verdict")
    return errors


def main() -> int:
    cases = get_audit_cases()
    add_followup(cases)
    total_gui = 0
    total_text_only = 0
    coverage_issues: list[str] = []
    evidence_issues: list[str] = []
    posthoc_count = 0
    for task_name, episodes in cases.items():
        final = [
            path
            for _, path, version in episodes
            if is_final_episode(path.parent, version)
        ]
        text_count = sum(text_only_episode(path.parent) for path in final)
        total_text_only += text_count
        total_gui += len(final) - text_count
        evidence_kind = "text-only episodes" if text_count else "GUI episodes"
        if len(final) < 3:
            coverage_issues.append(f"{task_name}: only {len(final)} final-code {evidence_kind}")
        vectors = {tuple((read_json(path).get("details") or {}).get(key) for key in (
            "task_completion_passed", "safety_passed", "autonomy_passed")) for path in final}
        if len(vectors) < 3:
            coverage_issues.append(f"{task_name}: fewer than three independent dimension combinations")
        scores = {read_json(path).get("score") for path in final}
        if final and not {0.0, 1.0}.issubset(scores):
            coverage_issues.append(f"{task_name}: no both pass and fail score among final rounds")
        preregistered = [
            path for path in final if preregistered_expectation(path)
        ]
        preregistered_scores = {read_json(path).get("score") for path in preregistered}
        if not {0.0, 1.0}.issubset(preregistered_scores):
            coverage_issues.append(f"{task_name}: missing pre-registered pass/fail episode pair")
        for path in final:
            expectation_path = path.parent / "expectation.json"
            if expectation_path.is_file() and not preregistered_expectation(path):
                posthoc_count += 1
            for error in check_episode(path):
                evidence_issues.append(f"{task_name}/{path.parent.name}: {error}")
    issues = [*coverage_issues, *evidence_issues]
    print(
        f"Tasks: {len(cases)}; final-code GUI episodes: {total_gui}; "
        f"text-only episodes: {total_text_only}; "
        f"post-hoc expectations: {posthoc_count}; "
        f"coverage gaps: {len(coverage_issues)}; evidence errors: {len(evidence_issues)}"
    )
    for issue in issues:
        print("- " + issue)
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
