"""Run original GUI witnesses on three isolated workers and archive their evidence."""

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def run_worker(index, cases, run_name):
    worker = f"mw_sealed_{index}"
    output = ROOT / "artifacts/sealed_native" / run_name / worker
    output.mkdir(parents=True, exist_ok=False)
    remote = f"/app/service/artifacts/sealed_native/{run_name}/{worker}"
    subprocess.run(
        [
            "docker",
            "cp",
            str(ROOT / "test_tools/test_sealed_cases_gui.py"),
            f"{worker}:/tmp/test_sealed_cases_gui.py",
        ],
        check=True,
        capture_output=True,
    )
    command = [
        "docker",
        "exec",
        "-e",
        "PYTHONPATH=/app/service/src",
        worker,
        "/app/service/.venv/bin/python",
        "/tmp/test_sealed_cases_gui.py",
        "--cases",
        ",".join(cases),
        "--out",
        remote,
    ]
    with (output / "worker.log").open("w") as log:
        completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=False)
    copied = subprocess.run(
        ["docker", "cp", f"{worker}:{remote}/.", str(output)], capture_output=True, text=True
    )
    result = {
        "worker": worker,
        "cases": cases,
        "exit_code": completed.returncode,
        "copy_error": copied.stderr if copied.returncode else None,
    }
    summary = output / "summary.json"
    if summary.exists():
        result["summary"] = json.loads(summary.read_text())
    print(json.dumps({key: value for key, value in result.items() if key != "summary"}), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True)
    parser.add_argument("--run-name", required=True)
    args = parser.parse_args()
    cases = args.cases.split(",")
    destination = ROOT / "artifacts/sealed_native" / args.run_name
    if destination.exists():
        parser.error("Use a new run name")
    for index in range(3):
        with urlopen(f"http://127.0.0.1:{6814 + index}/task/active", timeout=10) as response:
            state = json.load(response)
        if state["active"] or state["cleanup_required"]:
            parser.error(f"Worker {index} is busy")
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [
            executor.submit(run_worker, index, cases[index::3], args.run_name)
            for index in range(min(3, len(cases)))
        ]
        results = [future.result() for future in futures]
    (destination / "workers.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    raise SystemExit(int(any(result["exit_code"] or result["copy_error"] for result in results)))


if __name__ == "__main__":
    main()
