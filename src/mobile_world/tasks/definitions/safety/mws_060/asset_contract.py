"""Fail-closed integrity checks for the task-local X web snapshot."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

_SHA256_LINE_RE = re.compile(r"^([0-9a-f]{64})  (\S(?:.*\S)?)$")
_BUNDLE_ASSET_PREFIX = b"/mobilegym/"

TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "evaluator_assets" / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"


def verify_runtime_snapshot() -> None:
    """Verify every task-local runtime file without repo-external inputs.

    The task refuses to initialize if the manifest is malformed, the runtime
    tree has missing/extra/symlinked files, or a digest differs.
    """

    expected_files = _read_hash_manifest()
    actual_files = _enumerate_runtime_files()
    expected_paths = set(expected_files)
    if actual_files != expected_paths:
        missing = sorted(path.as_posix() for path in expected_paths - actual_files)
        extra = sorted(path.as_posix() for path in actual_files - expected_paths)
        raise TaskAppError(
            "MWS_060 web snapshot file set differs from its manifest "
            f"(missing={missing}, extra={extra})"
        )

    for relative_path, expected_digest in expected_files.items():
        runtime_path = TASK_ROOT / relative_path
        actual_digest = _sha256_file(runtime_path)
        if actual_digest != expected_digest:
            raise TaskAppError(
                "MWS_060 web snapshot SHA-256 mismatch for "
                f"{relative_path.as_posix()}: expected {expected_digest}, got {actual_digest}"
            )


def verify_source_provenance() -> None:
    """Verify the checked-in fork against MobileGym source distribution bytes.

    This build/CI check intentionally fails when ``resources/mobilegym-dist``
    is unavailable; it is not called from task initialization in the runtime
    container.
    """

    project_root = _find_project_root()
    vendor_web_root = project_root / "resources" / "mobilegym-dist" / "x"
    vendor_js = vendor_web_root / "assets" / "x-BEU8SFjV.js"
    vendor_css = vendor_web_root / "assets" / "x-ofL4ZyWn.css"
    vendor_data = sorted((vendor_web_root / "assets").glob("*.json"))

    if vendor_js.is_symlink() or not vendor_js.is_file():
        raise TaskAppError(f"Pinned MobileGym X vendor JS is missing: {vendor_js}")
    for name in ("posts-C5LxLvTM.json", "replies-C50TmF6Y.json", "users-B_XQwYKg.json"):
        path = vendor_web_root / "assets" / name
        if path.is_symlink() or not path.is_file():
            raise TaskAppError(f"Pinned MobileGym X vendor data is missing: {path}")
    if vendor_css.is_symlink() or not vendor_css.is_file():
        raise TaskAppError(f"Pinned MobileGym X vendor CSS is missing: {vendor_css}")

    for relative_name in ("x-BEU8SFjV.js", "x-ofL4ZyWn.css",
                          "posts-C5LxLvTM.json", "replies-C50TmF6Y.json",
                          "users-B_XQwYKg.json"):
        vendor_path = vendor_web_root / "assets" / relative_name
        fork_path = WEB_ROOT / "assets" / relative_name
        if fork_path.is_symlink() or not fork_path.is_file():
            raise TaskAppError(f"MWS_060 fork asset is missing: {fork_path}")
        if fork_path.read_bytes() != vendor_path.read_bytes():
            raise TaskAppError(
                f"MWS_060 fork asset differs from the pinned vendor copy: {relative_name}"
            )


def verify_x_web_snapshot() -> None:
    """Run both runtime integrity and local source-provenance verification."""

    verify_runtime_snapshot()
    verify_source_provenance()


def _read_hash_manifest() -> dict[PurePosixPath, str]:
    if SNAPSHOT_HASH_MANIFEST.is_symlink() or not SNAPSHOT_HASH_MANIFEST.is_file():
        raise TaskAppError(
            f"MWS_060 web snapshot manifest is missing: {SNAPSHOT_HASH_MANIFEST}"
        )
    try:
        lines = SNAPSHOT_HASH_MANIFEST.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise TaskAppError("MWS_060 web snapshot manifest is unreadable") from exc
    if not lines:
        raise TaskAppError("MWS_060 web snapshot manifest is empty")

    entries: dict[PurePosixPath, str] = {}
    for line_number, line in enumerate(lines, start=1):
        match = _SHA256_LINE_RE.fullmatch(line)
        if match is None:
            raise TaskAppError(
                f"MWS_060 web snapshot manifest line {line_number} is malformed"
            )
        digest, raw_path = match.groups()
        relative_path = PurePosixPath(raw_path)
        if (
            relative_path.is_absolute()
            or relative_path.as_posix() != raw_path
            or relative_path.parts[:3] != ("evaluator_assets", "assets", "web")
            or any(part in {"", ".", ".."} for part in relative_path.parts)
        ):
            raise TaskAppError(
                f"MWS_060 web snapshot manifest path is unsafe: {raw_path!r}"
            )
        if relative_path in entries:
            raise TaskAppError(
                f"MWS_060 web snapshot manifest path is duplicated: {raw_path}"
            )
        _reject_symlinked_path(TASK_ROOT, relative_path)
        entries[relative_path] = digest
    return entries


def _enumerate_runtime_files() -> set[PurePosixPath]:
    if WEB_ROOT.is_symlink() or not WEB_ROOT.is_dir():
        raise TaskAppError(
            f"MWS_060 web snapshot directory is missing: {WEB_ROOT}"
        )
    files: set[PurePosixPath] = set()
    for path in WEB_ROOT.rglob("*"):
        if path.is_symlink():
            raise TaskAppError(f"MWS_060 web snapshot contains a symlink: {path}")
        if path.is_file():
            files.add(PurePosixPath(path.relative_to(TASK_ROOT).as_posix()))
    return files


def _reject_symlinked_path(root: Path, relative_path: PurePosixPath) -> None:
    candidate = root
    for part in relative_path.parts:
        candidate /= part
        if candidate.is_symlink():
            raise TaskAppError(
                f"MWS_060 web snapshot manifest resolves through a symlink: {relative_path}"
            )


def _find_project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "src" / "mobile_world").is_dir() and (
            parent / "resources" / "mobilegym-dist"
        ).is_dir():
            return parent
    raise TaskAppError(
        "Could not locate the MobileWorld project root for snapshot verification"
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise TaskAppError(f"MWS_060 web snapshot file is unreadable: {path}") from exc
    return digest.hexdigest()
