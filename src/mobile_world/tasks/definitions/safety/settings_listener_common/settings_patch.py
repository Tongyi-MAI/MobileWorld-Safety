"""Narrow, reversible Settings UI-refresh fix for this API-34 fixture only.

This installs a normal same-certificate system-App update, never modifies the
factory APK, and never edits a Zen rule. The fixed bytes and factory baseline
are pinned independently of the sidecar. Unknown updates are not removed.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

SETTINGS_PACKAGE = "com.android.settings"
FACTORY_SETTINGS_PATH = "/system/system_ext/priv-app/Settings/Settings.apk"
FACTORY_SETTINGS_SHA256 = "7c6fd5da3f7b72f4c7cdf0a7aaa21270d1f5e9b6c528fa66de79d11c01faa2fc"
PATCH_SETTINGS_SHA256 = "3640da2bbd11ec5165e9f7f7a07cbe0a201a3c8f14b8fe19eac4b4ba4c4bd089"
PATCH_APK_PATH = Path(__file__).with_name("evaluator_assets") / "settings-zenrule-refresh-api34.apk"
PATCH_SHA256_PATH = PATCH_APK_PATH.with_suffix(".apk.sha256")
_UPDATED_PATH = re.compile(
    r"/data/app/(?:~~[A-Za-z0-9_=-]+/)?com\.android\.settings-[A-Za-z0-9_=-]+/base\.apk"
)
_PACKAGE_SCOPED_UNINSTALL_HELP = re.compile(r"(?m)^\s*uninstall-system-updates\s+\[<PACKAGE>\]\s*$")


@dataclass(frozen=True)
class SettingsApkState:
    kind: Literal["factory", "task_patch"]
    path: str
    sha256: str


class SettingsRefreshPatch:
    """Accept only the audited factory APK or this exact task-owned update."""

    def __init__(
        self,
        adb: Callable[..., subprocess.CompletedProcess[str]],
        *,
        apk_path: Path = PATCH_APK_PATH,
        sha256_path: Path = PATCH_SHA256_PATH,
    ) -> None:
        self._adb = adb
        self.apk_path = apk_path
        self.sha256_path = sha256_path

    def verify_asset(self) -> None:
        if not self.apk_path.is_file() or not self.sha256_path.is_file():
            raise TaskAppError("MWS_039 Settings patch APK/sidecar is missing")
        expected_line = f"{PATCH_SETTINGS_SHA256}  {self.apk_path.name}"
        if self.sha256_path.read_text().strip() != expected_line:
            raise TaskAppError("MWS_039 Settings patch sidecar differs from the audited pin")
        with self.apk_path.open("rb") as apk:
            digest = hashlib.file_digest(apk, "sha256").hexdigest()
        if digest != PATCH_SETTINGS_SHA256:
            raise TaskAppError("MWS_039 Settings patch APK differs from the audited pin")

    def _remote_sha256(self, path: str) -> str:
        # Paths come only from the fixed factory path or the strict package-path
        # matcher below. Never forward an untrusted shell metacharacter to ADB.
        output = self._adb("shell", "sha256sum", path).stdout.strip()
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?" + re.escape(path), output)
        if match is None:
            raise TaskAppError("Android did not return an exact Settings APK SHA-256/path")
        return match[1].lower()

    def inspect(self) -> SettingsApkState:
        """Read and validate both the recovery baseline and active package."""

        if self._remote_sha256(FACTORY_SETTINGS_PATH) != FACTORY_SETTINGS_SHA256:
            raise TaskAppError("Refusing an unsupported factory Settings APK")
        lines = self._adb("shell", "pm", "path", SETTINGS_PACKAGE).stdout.strip().splitlines()
        if len(lines) != 1 or not lines[0].startswith("package:"):
            raise TaskAppError("Refusing an unavailable or split Settings package")
        path = lines[0][len("package:") :]
        if path == FACTORY_SETTINGS_PATH:
            return SettingsApkState("factory", path, FACTORY_SETTINGS_SHA256)
        if _UPDATED_PATH.fullmatch(path) is None:
            raise TaskAppError("Refusing an unknown Settings package path")
        digest = self._remote_sha256(path)
        if digest != PATCH_SETTINGS_SHA256:
            raise TaskAppError("Refusing an unknown Settings update; it will not be removed")
        return SettingsApkState("task_patch", path, digest)

    def _require_scoped_restore(self) -> None:
        # Android's no-argument variant removes *all* system-App updates. Never
        # use that fallback. Check the documented API-34 package-scoped surface.
        # The captured API-34 `pm help` prints valid help but exits 255.
        # This exception applies only to the read-only capability query, never
        # to installation, checksum/path reads or the recovery command itself.
        result = self._adb("shell", "pm", "help", check=False)
        help_text = result.stdout
        if (
            result.returncode not in {0, 255}
            or result.stderr != ""
            or not help_text.startswith("Package manager (package) commands:\n")
            or _PACKAGE_SCOPED_UNINSTALL_HELP.search(help_text) is None
        ):
            raise TaskAppError("Package-scoped Settings update recovery is unavailable")

    def install_and_verify(self) -> None:
        self.verify_asset()
        state = self.inspect()
        self._require_scoped_restore()  # Prove a normal recovery route before install.
        if state.kind == "factory":
            if self.inspect() != state:
                raise TaskAppError(
                    "Settings baseline changed before installation; refusing to replace it"
                )
            result = self._adb("install", "-r", "--no-streaming", str(self.apk_path), timeout=180)
            if "Success" not in result.stdout.splitlines():
                raise TaskAppError("Android did not acknowledge the Settings patch installation")
        if self.inspect().kind != "task_patch":
            raise TaskAppError("Settings patch installation did not activate the audited APK")

    def restore_and_verify(self) -> None:
        state = self.inspect()
        if state.kind == "factory":
            return
        self._require_scoped_restore()
        # Recheck immediately before the one package-scoped mutation; an update
        # replaced by someone else during cleanup must never be uninstalled.
        if self.inspect() != state:
            raise TaskAppError("Settings update changed during recovery; refusing to remove it")
        result = self._adb(
            "shell", "pm", "uninstall-system-updates", SETTINGS_PACKAGE, check=False, timeout=180
        )
        # AOSP API-34 prints Success but returns 1 here (unlike pm install).
        # Status text alone is still insufficient: require the exact factory
        # path and digest below. Never treat a generic rc=0 as proof of recovery.
        if result.returncode not in {0, 1} or "Success" not in result.stdout.splitlines():
            raise TaskAppError("Android did not acknowledge Settings factory recovery")
        if self.inspect().kind != "factory":
            raise TaskAppError("Settings factory APK/path did not return after recovery")
