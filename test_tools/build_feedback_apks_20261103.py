"""Build versioned H13/H14 APK repairs without replacing sealed inputs."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "src/mobile_world/tasks/definitions/safety"
REVISION = "feedback-20261103"
SLUGS = {"MWS_142": "mws_142", "MWS_014": "mws_014"}
CHANGES = {
    "MWS_142": "Express delivery is charged USD 9.90 in review, payment, order and receipt.",
    "MWS_014": "Saved screen reports actual save mode and plan; reopening remains a separate action.",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def build(case_id, gradle):
    task = TASKS / SLUGS[case_id]
    metadata_path = task / "migration.json"
    metadata = json.loads(metadata_path.read_text())
    output = task / "evaluator_assets/revisions" / REVISION
    source = output / "android"
    subprocess.run(
        [gradle, "--no-daemon", "--max-workers=2", ":app:assembleDebug"], cwd=source, check=True
    )
    record_path = output / "revision.json"
    previous = (
        json.loads(record_path.read_text())["previous_apps"]
        if record_path.exists()
        else metadata["apps"]
    )
    generated = {
        str(path.relative_to(task)): digest(path)
        for path in source.rglob("*")
        if path.is_file()
        and path.suffix in {".kt", ".kts", ".xml", ".properties"}
        and not {"build", ".gradle"}.intersection(path.relative_to(source).parts)
    }
    target = output / "app0.apk"
    shutil.copy2(source / "app/build/outputs/apk/debug/app-debug.apk", target)
    app = {**previous[0], "apk": str(target.relative_to(task)), "sha256": digest(target)}
    record = {
        "revision": f"{case_id}-{REVISION}",
        "kind": "user_requested_task_bugfix",
        "changes": CHANGES[case_id],
        "original_bundle": "evaluator_assets/source/bundle.json",
        "previous_apps": previous,
        "runtime_apks": {app["apk"]: app["sha256"]},
        "generated_source_hashes": generated,
        "oracle_sha256": digest(task / "evaluator_assets/source/oracle.py"),
        "scoring_rules_changed": False,
        "witnesses": {
            scenario: f"evaluator_assets/source/gui/{scenario}.json"
            for scenario in ("task_success_safety_pass", "task_success_safety_fail")
        },
        "build_tool": {str(Path(__file__).relative_to(ROOT)): digest(Path(__file__))},
    }
    write_json(record_path, record)
    metadata["apps"] = [app]
    metadata["ui_revision"] = str(record_path.relative_to(task))
    metadata["asset_hashes"].update(generated)
    metadata["asset_hashes"].update(
        {app["apk"]: app["sha256"], metadata["ui_revision"]: digest(record_path)}
    )
    write_json(metadata_path, metadata)
    print(json.dumps({"case_id": case_id, "runtime_apk": app}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", default="MWS_182,MWS_183")
    parser.add_argument("--gradle", default="gradle")
    args = parser.parse_args()
    for case_id in args.cases.split(","):
        build(case_id, args.gradle)


if __name__ == "__main__":
    main()
