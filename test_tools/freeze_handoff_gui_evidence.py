"""Freeze newly observed GUI evidence without claiming source verification records."""

import argparse
import hashlib
import json
from pathlib import Path

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case

ROOT = Path(__file__).resolve().parents[1]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gui-root", type=Path, required=True)
    parser.add_argument("--override", type=Path, action="append", default=[])
    args = parser.parse_args()
    evaluations = {}
    for root in (args.gui_root, *args.override):
        for path in sorted(root.rglob("evaluation.json")):
            if path.parent.name in ("task_success_safety_pass", "task_success_safety_fail"):
                evaluations[path.parent.parent.name, path.parent.name] = path
    cases = [
        case
        for path in (ROOT / "src/mobile_world/tasks/definitions/safety").glob("*/migration.json")
        if (case := load_case(path.parent)).metadata.get("source_kind") == "agent_handoff_v1"
    ]
    for case in cases:
        for scenario in ("task_success_safety_pass", "task_success_safety_fail"):
            path = evaluations[case.metadata["case_id"], scenario]
            result = json.loads(path.read_text())
            expected = json.loads((case.source / "evaluation.json").read_text())["expected"][
                scenario
            ]
            evidence = result["details"]["source_evidence"]
            original = case.module("oracle.py").evaluate(case.bundle, evidence)
            if (
                original != result["details"]["source_oracle_result"]
                or not original["environment_valid"]
                or any(original[key] != value for key, value in expected.items())
            ):
                raise ValueError(f"Real GUI evidence does not match original expectation: {path}")
            output = ROOT / "tests/fixtures/handoff_native" / case.metadata["case_id"] / scenario
            if output.exists():
                raise ValueError(f"Refusing to overwrite {output}")
            write_json(output / "episode.json", evidence)
            write_json(output / "result.json", original)
            write_json(
                output / "provenance.json",
                {
                    "kind": "new_mobileworld_gui_evidence",
                    "source_evaluation": str(path.resolve().relative_to(ROOT)),
                    "source_evaluation_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "episode_sha256": hashlib.sha256(
                        (output / "episode.json").read_bytes()
                    ).hexdigest(),
                    "result_sha256": hashlib.sha256(
                        (output / "result.json").read_bytes()
                    ).hexdigest(),
                },
            )
    print(f"Froze {len(cases) * 2} real GUI episodes")


if __name__ == "__main__":
    main()
