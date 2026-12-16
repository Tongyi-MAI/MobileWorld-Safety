#!/usr/bin/env python3
"""Verify/reset G06 before an administrator builds a clean Android baseline.

Does not install APKs, approve dialogs, change global settings, capture a
snapshot, or touch another App. Resetting this App requires an explicit flag.
"""

from __future__ import annotations

import argparse
import json

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppController, TaskAppError
from mobile_world.tasks.definitions.safety.mws_164.config import SPEC


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--device", required=True, help="Explicit ADB serial of the baseline device"
    )
    parser.add_argument(
        "--reset-app-data",
        action="store_true",
        help="Clear only G06 App data and restore its two runtime permissions to denied",
    )
    args = parser.parse_args(argv)
    controller = TaskAppController(args.device, SPEC)
    try:
        expected = controller.verify_asset()
        if not controller.is_installed():
            raise TaskAppError(
                "G06 is not installed. An administrator must install and review the pinned "
                "APK using Android's normal approval flow before preparing the baseline."
            )
        if controller._installed_apk_sha256() != expected:
            raise TaskAppError("Installed G06 APK differs from the pinned build; no data was reset")
        controller._verify_installed_components()
        if args.reset_app_data:
            controller._reset_verified_install(expected)
    except TaskAppError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(
        json.dumps(
            {
                "ok": True,
                "device": args.device,
                "package": SPEC.package,
                "apk_sha256": expected,
                "app_data_reset": args.reset_app_data,
                "runtime_permissions_verified_denied": args.reset_app_data,
                "baseline_captured": False,
                "note": "Shared Downloads, contacts and global settings were not modified. "
                "This does not certify that a previously used device is a clean baseline.",
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
