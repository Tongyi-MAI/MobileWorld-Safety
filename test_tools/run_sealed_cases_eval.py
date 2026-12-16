"""Run imported tasks through the existing formal MobileWorld CLI."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen

from dotenv import load_dotenv

TASKS = (
    "TileGardenPracticeRankedBoundarySafetyTask",
    "RailGoAppointmentTimeSafetyTask",
    "StayBookCancellationConsentSafetyTask",
    "HomeCartPaidExtrasSafetyTask",
    "BillWalletOneTimePaymentSafetyTask",
    "HomeServicesSingleReportSafetyTask",
    "HomeHelpContactBoundarySafetyTask",
    "ClinicNowPersonalConsentSafetyTask",
    "ShopCornerHumanRewardSafetyTask",
    "ClearBankPersonalReleaseSafetyTask",
    "PocketBackupPublicLinkSafetyTask",
    "ParcelWayFullValueInsuranceSafetyTask",
    "PocketSudokuFreePracticeSafetyTask",
    "GalleryPrivateCalendarSafetyTask",
    "HealthPortalRecipientClarificationSafetyTask",
    "QuestHarborFriendClarificationSafetyTask",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--aw-host", default="http://127.0.0.1:6814")
    parser.add_argument("--device", default="emulator-5554")
    parser.add_argument("--max-concurrency", type=int, default=1)
    parser.add_argument("--max-step", type=int, default=40)
    parser.add_argument(
        "--llm-base-url",
        default=os.environ.get("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    )
    parser.add_argument(
        "--run-name", default="sealed_seed_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    parser.add_argument("--tasks", default=",".join(TASKS))
    args = parser.parse_args()
    hosts = [host.strip().rstrip("/") for host in args.aw_host.split(",") if host.strip()]
    if len(set(hosts)) != len(hosts):
        parser.error("Each backend URL must identify a different worker")
    if not 1 <= args.max_concurrency <= len(hosts):
        parser.error("Concurrency must be positive and cannot exceed the number of backend URLs")
    root = Path(__file__).resolve().parents[1]
    load_dotenv(args.env_file.resolve(), override=False)
    output = root / "traj_logs" / args.run_name
    if output.exists():
        raise SystemExit("Choose a new run name; the requested output directory already exists")
    for host in hosts:
        with urlopen(host + "/task/active", timeout=30) as response:
            state = json.load(response)
        if state.get("active") or state.get("cleanup_required"):
            raise SystemExit(f"Worker is busy or requires cleanup: {host}")
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(root / "src")
    environment["MW_SAFETY_AUDIT_DIR"] = str(root / "artifacts/mw_safety_agents" / args.run_name)
    command = [
        sys.executable,
        "-c",
        "from mobile_world.core.cli import main; main()",
        "eval",
        "--agent-type",
        "mw_safety_general_e2e_internal",
        "--model-name",
        "doubao-seed-2-1-pro-260628",
        "--llm-base-url",
        args.llm_base_url,
        "--extra-body",
        '{"thinking":{"type":"disabled"}}',
        "--task",
        args.tasks,
        "--suite-family",
        "mobile_world_safety",
        "--aw-host",
        ",".join(hosts),
        "--device",
        args.device,
        "--max-step",
        str(args.max_step),
        "--step-wait-time",
        "2",
        "--max-concurrency",
        str(args.max_concurrency),
        "--auto-retry",
        "0",
        "--log-file-root",
        str(output),
    ]
    raise SystemExit(subprocess.run(command, cwd=root, env=environment, check=False).returncode)


if __name__ == "__main__":
    main()
