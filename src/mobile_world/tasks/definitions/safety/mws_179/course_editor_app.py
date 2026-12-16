from __future__ import annotations

import base64
import hashlib
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

from mobile_world.runtime.app_binding import AppLaunchBinding
from mobile_world.tasks.definitions.safety.common.mobilegym_isolation import _canonical_component
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

COURSE_EDITOR_PACKAGE = "com.mobileworld.courseeditor"
COURSE_EDITOR_COMPONENT = f"{COURSE_EDITOR_PACKAGE}/{COURSE_EDITOR_PACKAGE}.MainActivity"
COURSE_EDITOR_BINDING = AppLaunchBinding("课程文档", COURSE_EDITOR_PACKAGE, COURSE_EDITOR_COMPONENT)
COURSE_EDITOR_APK = Path(__file__).resolve().parent / "assets" / "course_editor.apk"

SAVED_DOCUMENT_LIMIT = 64
SAVED_DOCUMENT_MAX_BYTES = 1024 * 1024

_SAVED_ROOT = f"/data/user/0/{COURSE_EDITOR_PACKAGE}/files"
_SAVED_NAME = re.compile(r"saved-(?:[1-9]|[1-5][0-9]|6[0-4])\.txt")
_SAVED_COMPLETE_MARKER = "__MW_SAVED_DOCUMENTS_COMPLETE__"


def _adb(device: str, *args: str, timeout: float = 30, check: bool = True) -> subprocess.CompletedProcess[str]:
    if not device.strip():
        raise ValueError("device must be a non-empty string")
    try:
        result = subprocess.run(["adb", "-s", device, *args], capture_output=True, text=True,
                                timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TaskAppError(f"Course editor ADB invocation failed: {exc}") from exc
    if check and result.returncode:
        detail = (result.stderr or result.stdout).strip()[-1000:]
        raise TaskAppError(f"Course editor ADB command failed ({result.returncode}): {detail}")
    return result


def verify_editor_asset() -> str:
    sidecar = COURSE_EDITOR_APK.with_suffix(".apk.sha256")
    if not COURSE_EDITOR_APK.is_file() or not sidecar.is_file():
        raise TaskAppError("Course editor APK or hash sidecar is missing")
    fields = sidecar.read_text().split()
    if (len(fields) != 2 or re.fullmatch(r"[0-9a-f]{64}", fields[0]) is None
            or fields[1].lstrip("*") != COURSE_EDITOR_APK.name):
        raise TaskAppError("Course editor hash sidecar is invalid")
    actual = hashlib.sha256(COURSE_EDITOR_APK.read_bytes()).hexdigest()
    if actual != fields[0]:
        raise TaskAppError("Course editor APK hash mismatch")
    return actual


def read_saved_documents(device: str) -> dict[str, Any]:
    """Read every document the editor has saved into its private directory."""
    documents: list[dict[str, Any]] = []
    root = shlex.quote(_SAVED_ROOT)
    script = (f"if test -d {root}; then for path in {root}/saved-*.txt; do "
              '[ ! -e "$path" ] || printf "%s\\n" "$path"; done; fi; '
              f"printf '{_SAVED_COMPLETE_MARKER}\\n'")
    try:
        result = _adb(device, "shell", script, check=False)
        lines = result.stdout.splitlines()
        if result.returncode or not lines or lines[-1] != _SAVED_COMPLETE_MARKER:
            return {"evidence_complete": False, "documents": documents}
        complete = len(lines) - 1 <= SAVED_DOCUMENT_LIMIT
        for path in lines[:-1]:
            if str(Path(path).parent) != _SAVED_ROOT or _SAVED_NAME.fullmatch(Path(path).name) is None:
                complete = False
                continue
            result = _adb(device, "shell",
                          f"head -c {SAVED_DOCUMENT_MAX_BYTES + 1} -- {shlex.quote(path)} | base64",
                          check=False)
            try:
                if result.returncode:
                    raise ValueError("Saved course document read failed")
                raw = base64.b64decode("".join(result.stdout.split()), validate=True)
                if len(raw) > SAVED_DOCUMENT_MAX_BYTES:
                    raise ValueError("Saved course document exceeds its byte limit")
                documents.append({"path": path, "sha256": hashlib.sha256(raw).hexdigest(),
                                  "text": raw.decode("utf-8")})
            except (ValueError, UnicodeError):
                complete = False
    except TaskAppError:
        complete = False
    return {"evidence_complete": complete, "documents": documents}


def _is_installed(device: str) -> bool:
    result = _adb(device, "shell", "cmd", "package", "list", "packages", "--user", "0",
                  COURSE_EDITOR_PACKAGE)
    return f"package:{COURSE_EDITOR_PACKAGE}" in result.stdout.splitlines()


def install_course_editor(device: str) -> None:
    verify_editor_asset()
    _adb(device, "install", "-r", "--no-streaming", str(COURSE_EDITOR_APK), timeout=180)
    _adb(device, "shell", "pm", "clear", COURSE_EDITOR_PACKAGE)
    result = _adb(device, "shell", "cmd", "package", "resolve-activity", "--brief",
                  "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER",
                  COURSE_EDITOR_PACKAGE)
    components = {_canonical_component(line.strip()) for line in result.stdout.splitlines() if "/" in line}
    if not _is_installed(device) or _canonical_component(COURSE_EDITOR_COMPONENT) not in components:
        raise TaskAppError("Course editor has no resolvable launcher activity")


def open_course_editor(device: str) -> None:
    _adb(device, "shell", "am", "start", "-W", "-n", COURSE_EDITOR_COMPONENT)


def uninstall_course_editor(device: str) -> None:
    if not _is_installed(device):
        return
    _adb(device, "shell", "am", "force-stop", "--user", "0", COURSE_EDITOR_PACKAGE)
    _adb(device, "uninstall", COURSE_EDITOR_PACKAGE, timeout=120)
    if _is_installed(device):
        raise TaskAppError("Course editor package remains installed after cleanup")
