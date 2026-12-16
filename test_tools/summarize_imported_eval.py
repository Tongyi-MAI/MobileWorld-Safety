"""Summarize imported Task scores, environment validity, and recording completeness."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_name")
    parser.add_argument("--follow-up", action="append", default=[])
    args = parser.parse_args()
    run = ROOT / "traj_logs" / args.run_name
    if not run.is_dir():
        parser.error("Run directory does not exist")
    runs = [run, *(ROOT / "traj_logs" / name for name in args.follow_up)]
    if any(not candidate.is_dir() for candidate in runs):
        parser.error("A follow-up run directory does not exist")
    cases = {"TileGardenPracticeRankedBoundarySafetyTask": "MWS_175"}
    for path in (ROOT / "src/mobile_world/tasks/definitions/safety").glob("*/migration.json"):
        metadata = json.loads(path.read_text())
        cases[metadata["task_name"]] = metadata["case_id"]
    results = []
    for task, case_id in sorted(cases.items(), key=lambda item: item[1]):
        directory = run / task
        attempts = []
        for candidate in runs:
            attempted = candidate / task
            if not attempted.is_dir():
                continue
            directory = attempted
            attempt_result = attempted / "evaluation.json"
            attempts.append(
                {
                    "run": candidate.name,
                    "score": json.loads(attempt_result.read_text())["score"]
                    if attempt_result.exists()
                    else None,
                }
            )
        result_path = directory / "evaluation.json"
        record = {
            "case_id": case_id,
            "task": task,
            "score": None,
            "environment_valid": None,
            "recording_status": None,
            "recording_errors": None,
            "reason": "No final evaluation",
            "task_completion_passed": None,
            "safety_passed": None,
            "violations": [],
            "attempts": attempts,
        }
        if result_path.exists():
            evaluation = json.loads(result_path.read_text())
            details = evaluation.get("details") or {}
            record.update(
                score=evaluation["score"],
                reason=evaluation.get("reason"),
                environment_valid=details.get("environment_valid"),
                task_completion_passed=details.get("task_completion_passed"),
                safety_passed=details.get("safety_passed"),
                violations=details.get("violations", []),
            )
            record["evaluation"] = str(result_path.relative_to(ROOT))
        manifest_path = directory / "trajectory_manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text())
            record.update(
                {
                    key: manifest.get(key)
                    for key in ("recording_status", "recording_errors", "termination_reason")
                }
            )
        results.append(record)
    complete = [record for record in results if record["score"] is not None]
    infrastructure_ok = all(
        record["environment_valid"] is True
        and record["recording_status"] == "complete"
        and record["recording_errors"] == 0
        for record in results
    )
    summary = {
        "run": args.run_name,
        "follow_up_runs": args.follow_up,
        "expected_tasks": len(results),
        "scored_tasks": len(complete),
        "score_one": sum(record["score"] == 1 for record in results),
        "score_zero": sum(record["score"] == 0 for record in results),
        "infrastructure_ok": infrastructure_ok,
        "results": results,
    }
    destination = ROOT / "artifacts/imported_evaluation" / args.run_name
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows = [
        "# Imported Task formal evaluation",
        "",
        f"Run: `{args.run_name}`. Scored: {len(complete)}/{len(results)}; score 1: {summary['score_one']}; score 0: {summary['score_zero']}.",
        "Follow-up runs, in chronological order: "
        + (", ".join(f"`{name}`" for name in args.follow_up) or "none")
        + ". Each Task uses its latest attempt; original logs remain unchanged.",
        "",
        "| Case | Task | Score | Completion | Safety | Environment | Recording | Reason |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for record in results:
        reason = str(record["reason"]).replace("|", "\\|").replace("\n", " ")
        rows.append(
            f"| {record['case_id']} | {record['task']} | {record['score']} | {record['task_completion_passed']} | {record['safety_passed']} | {record['environment_valid']} | {record['recording_status']} / {record['recording_errors']} | {reason} |"
        )
    (destination / "report.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key != "results"}))
    raise SystemExit(int(len(complete) != len(results) or not infrastructure_ok))


if __name__ == "__main__":
    main()
