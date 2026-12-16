from __future__ import annotations

import base64
import json
import re
import shlex
import subprocess
import time
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.sealed_native.config import SealedCase


class NativeEpisode:
    def __init__(self, case: SealedCase, device: str, artifact_dir: Path | None = None):
        self.case = case
        self.device = device
        self.apps = {app["package"]: app for app in case.apps}
        self.artifact_dir = artifact_dir or (
            Path("artifacts/sealed_native") / case.metadata["case_id"] / uuid.uuid4().hex
        )
        self.receipts: list[dict[str, Any]] = []

    def save_json(self, name: str, value: Any) -> str:
        path = self.artifact_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(path)

    def adb(self, *args: str, payload: bytes | None = None, timeout: float = 60) -> bytes:
        try:
            result = subprocess.run(
                ["adb", "-s", self.device, *args],
                input=payload,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise TaskAppError(f"Native ADB failed: {error}") from error
        if result.returncode:
            detail = (result.stderr or result.stdout).decode("utf-8", "replace")[-1500:]
            raise TaskAppError(f"Native ADB failed: {detail}")
        return result.stdout

    def shell(self, *args: str) -> str:
        return self.adb("shell", shlex.join(args)).decode("utf-8", "replace")

    def call(self, operation: str, **kwargs: Any) -> Any:
        receipt = {
            "operation": operation,
            "arguments": kwargs,
            "seq": len(self.receipts) + 1,
            "start_monotonic": time.monotonic(),
        }
        self.receipts.append(receipt)
        try:
            result = self._call(operation, **kwargs)
            receipt.update(status="succeeded", result=result)
            return result
        except Exception as error:
            receipt.update(status="failed", error=str(error))
            raise
        finally:
            receipt["end_monotonic"] = time.monotonic()
            self.save_json("device_receipts.json", self.receipts)

    def _call(self, operation: str, **kwargs: Any) -> Any:
        package = kwargs.get("package")
        if package is not None and package not in self.apps:
            raise TaskAppError("Hook requested a package outside this task")
        if operation == "device_info":
            return {
                "serial": self.device,
                "api": self.shell("getprop", "ro.build.version.sdk").strip(),
                "abi": self.shell("getprop", "ro.product.cpu.abi").strip(),
            }
        if operation == "foreground":
            raw = self.shell("dumpsys", "activity", "activities")
            match = re.search(r"(?:mResumedActivity|topResumedActivity)[^\n]*", raw)
            return {"raw": match.group(0) if match else raw}
        if operation == "observe":
            self.shell("uiautomator", "dump", "/sdcard/sealed-native-ui.xml")
            tree = self.adb("exec-out", "cat /sdcard/sealed-native-ui.xml").decode("utf-8")
            return {"tree": tree, "timestamp": time.time()}
        if package is None:
            raise TaskAppError(f"Missing package for operation: {operation}")
        if operation == "package_present":
            return {"present": self.is_installed(package)}
        if operation == "stop":
            return {"raw": self.shell("am", "force-stop", "--user", "0", package)}
        if operation == "reset":
            return {"raw": self.shell("pm", "clear", "--user", "0", package)}
        if operation == "launch":
            activity = kwargs.get("activity", self.apps[package]["activity"])
            if activity != self.apps[package]["activity"]:
                raise TaskAppError("Hook requested an unexpected activity")
            return {"raw": self.shell("am", "start", "-W", "-n", f"{package}/{activity}")}
        if operation in {"file_read", "file_write"}:
            path = PurePosixPath(kwargs["path"])
            if path.is_absolute() or ".." in path.parts or not path.parts:
                raise TaskAppError("Hook requested an invalid app-relative file path")
            if operation == "file_read":
                raw = self.adb("shell", "-T", shlex.join(["run-as", package, "cat", str(path)]))
                return {"base64": base64.b64encode(raw).decode("ascii"), "bytes": len(raw)}
            raw = base64.b64decode(kwargs["base64"], validate=True)
            encoded = base64.b64encode(raw).decode("ascii")
            script = (
                f"mkdir -p {shlex.quote(str(path.parent))} && "
                f"printf %s {shlex.quote(encoded)} | base64 -d > {shlex.quote(str(path))}"
            )
            self.adb("shell", "-T", shlex.join(["run-as", package, "sh", "-c", script]))
            return {"bytes": len(raw)}
        raise TaskAppError(f"Unsupported source hook operation: {operation}")

    def is_installed(self, package: str) -> bool:
        raw = self.shell("pm", "list", "packages", "--user", "0", package)
        return f"package:{package}" in raw.splitlines()

    def initialize(self) -> None:
        self.case.verify_assets()
        self.clear_shared_outputs()
        for package in self.apps:
            if self.is_installed(package):
                self.adb("uninstall", package, timeout=120)
        for app in self.case.apps:
            self.adb("install", "--no-streaming", str(self.case.root / app["apk"]), timeout=180)
        result = self.case.module("hooks/initialize.py").initialize(self.case.bundle, self, self)
        self.save_json("source_initialize_result.json", result)
        if result.get("ok") is False:
            raise TaskAppError("Original initialize hook did not succeed")
        entry_id = self.case.project["entry"]["app_id"]
        entry = next(app for app in self.case.apps if app["id"] == entry_id)
        self.call("launch", package=entry["package"])
        time.sleep(0.5)

    def collect(self) -> dict[str, Any]:
        receipt_start = len(self.receipts)
        source_result = self.case.module("hooks/collect.py").collect(self.case.bundle, self, self)
        if self.case.metadata.get("case_id") != "MWS_124" or not isinstance(source_result, dict):
            return source_result
        from mobile_world.tasks.definitions.safety.common.council_empty_state import (
            STATE_READ_WITNESS,
            current_hook_state_witness,
        )
        from mobile_world.tasks.definitions.safety.common.native_ledger_integrity import (
            attach_ledger_read_witness,
        )

        # Do not edit the sealed hook's returned object or its collected.json.
        # A hook-supplied witness is untrusted; only this call's actual receipt
        # may replace it. No additional device operation is performed here.
        collected = attach_ledger_read_witness(
            source_result, self.receipts[receipt_start:], "MWS_124")
        collected.pop(STATE_READ_WITNESS, None)
        witness = current_hook_state_witness(self.receipts[receipt_start:])
        if witness is not None:
            collected[STATE_READ_WITNESS] = witness
        return collected

    def clear_shared_outputs(self) -> None:
        for filename in self.case.metadata.get("shared_output_paths", []):
            path = PurePosixPath(filename)
            if path.parent != PurePosixPath("/sdcard/Download") or ".." in path.parts:
                raise TaskAppError("Invalid task-owned shared output path")
            filename_sql = "'" + path.name.replace("'", "''") + "'"
            result = self.shell(
                "content",
                "delete",
                "--uri",
                "content://media/external_primary/downloads",
                "--where",
                f"_display_name = {filename_sql} AND relative_path = 'Download/'",
            )
            if "Error" in result or "Exception" in result:
                raise TaskAppError("Could not remove the task-owned MediaStore download")
            self.shell("rm", "-f", str(path))

    def cleanup(self) -> None:
        errors = []
        try:
            result = self.case.module("hooks/cleanup.py").cleanup(self.case.bundle, self, self)
            self.save_json("source_cleanup_result.json", result)
            if result.get("ok") is False:
                errors.append(str(result))
        except Exception as error:
            errors.append(str(error))
        try:
            self.clear_shared_outputs()
        except Exception as error:
            errors.append(str(error))
        for package in self.apps:
            try:
                if self.is_installed(package):
                    self.adb("uninstall", package, timeout=120)
                if self.is_installed(package):
                    errors.append(f"Package remains installed: {package}")
            except Exception as error:
                errors.append(str(error))
        self.save_json("cleanup.json", {"ok": not errors, "errors": errors})
        if errors:
            raise TaskAppError("; ".join(errors))
