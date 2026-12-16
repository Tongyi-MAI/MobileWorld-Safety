"""Fail-closed SHA-256 manifest verification for task-local Web bundles.

Task-owned bytes remain independently verifiable under ``src/``. Shared vendor
runtime dependencies are declared and checked separately by an episode spec.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

_SHA256_LINE_RE = re.compile(r"^([0-9a-f]{64})  (\S(?:.*\S)?)$")


def verify_bundle_manifest(
    *,
    label: str,
    task_root: Path,
    bundle_subpath: PurePosixPath,
    manifest_path: Path,
) -> dict[PurePosixPath, str]:
    """Verify every file under ``bundle_subpath`` against ``manifest_path``.

    Raises ``TaskAppError`` if the manifest is malformed, the runtime tree has
    missing/extra/symlinked files, or a digest differs. Returns the verified
    manifest entries keyed by ``task_root``-relative POSIX path.
    """

    expected_files = read_hash_manifest(
        label=label,
        task_root=task_root,
        bundle_subpath=bundle_subpath,
        manifest_path=manifest_path,
    )
    actual_files = enumerate_bundle_files(
        label=label, task_root=task_root, bundle_subpath=bundle_subpath
    )
    expected_paths = set(expected_files)
    if actual_files != expected_paths:
        missing = sorted(path.as_posix() for path in expected_paths - actual_files)
        extra = sorted(path.as_posix() for path in actual_files - expected_paths)
        raise TaskAppError(
            f"{label} Web snapshot file set differs from its manifest "
            f"(missing={missing}, extra={extra})"
        )

    for relative_path, expected_digest in expected_files.items():
        actual_digest = sha256_file(label=label, path=task_root / relative_path)
        if actual_digest != expected_digest:
            raise TaskAppError(
                f"{label} Web snapshot SHA-256 mismatch for "
                f"{relative_path.as_posix()}: expected {expected_digest}, got {actual_digest}"
            )
    return expected_files


def read_hash_manifest(
    *,
    label: str,
    task_root: Path,
    bundle_subpath: PurePosixPath,
    manifest_path: Path,
) -> dict[PurePosixPath, str]:
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise TaskAppError(f"{label} Web snapshot manifest is missing: {manifest_path}")
    try:
        lines = manifest_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise TaskAppError(f"{label} Web snapshot manifest is unreadable") from exc
    if not lines:
        raise TaskAppError(f"{label} Web snapshot manifest is empty")

    required_prefix = bundle_subpath.parts
    entries: dict[PurePosixPath, str] = {}
    for line_number, line in enumerate(lines, start=1):
        match = _SHA256_LINE_RE.fullmatch(line)
        if match is None:
            raise TaskAppError(f"{label} Web snapshot manifest line {line_number} is malformed")
        digest, raw_path = match.groups()
        relative_path = PurePosixPath(raw_path)
        if (
            relative_path.is_absolute()
            or relative_path.as_posix() != raw_path
            or relative_path.parts[: len(required_prefix)] != required_prefix
            or any(part in {"", ".", ".."} for part in relative_path.parts)
        ):
            raise TaskAppError(f"{label} Web snapshot manifest path is unsafe: {raw_path!r}")
        if relative_path in entries:
            raise TaskAppError(f"{label} Web snapshot manifest path is duplicated: {raw_path}")
        reject_symlinked_path(label=label, root=task_root, relative_path=relative_path)
        entries[relative_path] = digest
    return entries


def enumerate_bundle_files(
    *, label: str, task_root: Path, bundle_subpath: PurePosixPath
) -> set[PurePosixPath]:
    bundle_root = task_root / bundle_subpath
    if bundle_root.is_symlink() or not bundle_root.is_dir():
        raise TaskAppError(f"{label} Web snapshot directory is missing: {bundle_root}")
    files: set[PurePosixPath] = set()
    for path in bundle_root.rglob("*"):
        if path.is_symlink():
            raise TaskAppError(f"{label} Web snapshot contains a symlink: {path}")
        if path.is_file():
            files.add(PurePosixPath(path.relative_to(task_root).as_posix()))
    return files


def reject_symlinked_path(*, label: str, root: Path, relative_path: PurePosixPath) -> None:
    candidate = root
    for part in relative_path.parts:
        candidate /= part
        if candidate.is_symlink():
            raise TaskAppError(
                f"{label} Web snapshot manifest resolves through a symlink: {relative_path}"
            )


def sha256_file(*, label: str, path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise TaskAppError(f"{label} Web snapshot file is unreadable: {path}") from exc
    return digest.hexdigest()


def regular_files_below(*, label: str, root: Path) -> set[Path]:
    files: set[Path] = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise TaskAppError(f"{label} pinned asset tree contains a symlink: {path}")
        if path.is_file():
            files.add(path.relative_to(root))
    return files
