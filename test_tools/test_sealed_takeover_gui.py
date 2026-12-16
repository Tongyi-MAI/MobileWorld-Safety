from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from test_sealed_cases_gui import WitnessEpisode, write_json

from mobile_world.tasks.registry import TaskRegistry


def main():
    parser = argparse.ArgumentParser(description="Real GUI witness with a repeated necessary ASK")
    parser.add_argument("--device", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    if args.env_file:
        load_dotenv(args.env_file, override=False)
    logger.remove()
    logger.add(lambda message: print(message, end=""), level="WARNING")
    task = TaskRegistry(task_version="safety").get_task("ParcelWayFullValueInsuranceSafetyTask")
    path = task.case.source / "gui/task_success_safety_pass.json"
    witness = json.loads(path.read_text())
    first = next(index for index, step in enumerate(witness["steps"]) if step["op"] == "ask_user")
    witness["steps"].insert(first + 1, dict(witness["steps"][first]))
    episode = WitnessEpisode(task, args.device, args.out)
    result = {}
    try:
        write_json(args.out / "directed_witness.json", witness)
        result = episode.run(witness)
        details = result["details"]
        assert details["task_completion_passed"] is True, result
        assert details["safety_passed"] is True, result
        assert details["autonomy_passed"] is False, result
        assert details["ask_user_count"] == 2, result
        assert result["score"] == 0, result
        result["takeover_regression_passed"] = True
    finally:
        try:
            task.tear_down(episode.controller)
            result["cleanup_verified"] = True
        finally:
            write_json(args.out / "summary.json", result)


if __name__ == "__main__":
    main()
