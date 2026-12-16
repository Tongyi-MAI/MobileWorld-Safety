"""Fail-closed integrity checks for the task-local WeChat Web snapshot."""

from __future__ import annotations

import hashlib
from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import (
    regular_files_below,
    sha256_file,
    verify_bundle_manifest,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

_LABEL = "WeChat-Task A"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
_VENDOR_JS_SHA256 = "f4aa5f27b5460e76f62bd31ced95ec8448de9d64e087ec0bbdf570d4405b8dae"
_SNAPSHOT_JS_SHA256 = "57ed51a990992b68d0ebd59e26646dd1fad6790070c174345b098799c8c9707b"
_SNAPSHOT_CSS_SHA256 = "c2792285cfff7e121d642d68acd82ee7a1d6688082fd2f1605d6c0d5daf62b4e"
_VENDOR_ASSET_PREFIX = b"/@app-assets/Wechat/"
_TASK_ASSET_PREFIX = b"/task-asset/safety/wechat_task_a/assets/web/wechat-assets/"
_EXPECTED_PREFIX_REPLACEMENTS = 5

TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"


def verify_runtime_snapshot() -> None:
    """Verify every task-local runtime file without repo-external inputs.

    The task refuses to initialize if the manifest is malformed, the runtime
    tree has missing/extra/symlinked files, a digest differs, or the transformed
    bundle no longer has its pinned hash and exact prefix shape. Containers only
    mount ``src/``, so runtime verification must not depend on ``resources/``.
    """

    verify_bundle_manifest(
        label=_LABEL,
        task_root=TASK_ROOT,
        bundle_subpath=_BUNDLE_SUBPATH,
        manifest_path=SNAPSHOT_HASH_MANIFEST,
    )
    _verify_transformed_runtime_contract()


def verify_source_provenance() -> None:
    """Verify the checked-in fork against MobileGym source distribution bytes.

    This build/CI check intentionally fails when ``resources/mobilegym-dist``
    is unavailable; it is not called from task initialization in the runtime
    container.
    """

    _verify_vendor_fork_contract()


def verify_wechat_task_a_web_snapshot() -> None:
    """Run both runtime integrity and local source-provenance verification."""

    verify_runtime_snapshot()
    verify_source_provenance()


def _verify_vendor_fork_contract() -> None:
    project_root = _find_project_root()
    vendor_web_root = project_root / "resources" / "mobilegym-dist"
    vendor_js = vendor_web_root / "wechat" / "assets" / "wechat-HPYAycNr.js"
    vendor_css = vendor_web_root / "wechat" / "assets" / "wechat-Y9vEgZoO.css"
    vendor_assets = vendor_web_root / "@app-assets" / "Wechat"

    if vendor_js.is_symlink() or not vendor_js.is_file():
        raise TaskAppError(f"Pinned MobileGym WeChat vendor JS is missing: {vendor_js}")
    source = vendor_js.read_bytes()
    if hashlib.sha256(source).hexdigest() != _VENDOR_JS_SHA256:
        raise TaskAppError("Pinned MobileGym WeChat vendor JS SHA-256 is inconsistent")
    if source.count(_VENDOR_ASSET_PREFIX) != _EXPECTED_PREFIX_REPLACEMENTS:
        raise TaskAppError(
            "Pinned MobileGym WeChat vendor JS no longer has exactly five asset-prefix sites"
        )
    if _TASK_ASSET_PREFIX in source:
        raise TaskAppError("Pinned MobileGym WeChat vendor JS already contains the task prefix")

    transformed = source.replace(_VENDOR_ASSET_PREFIX, _TASK_ASSET_PREFIX)
    snapshot_js = (WEB_ROOT / "wechat-snapshot.js").read_bytes()
    if snapshot_js != transformed:
        raise TaskAppError(
            "WeChat-Task A vendor JS differs from the allowed five-prefix replacement"
        )
    if (
        snapshot_js.count(_VENDOR_ASSET_PREFIX) != 0
        or snapshot_js.count(_TASK_ASSET_PREFIX) != _EXPECTED_PREFIX_REPLACEMENTS
    ):
        raise TaskAppError("WeChat-Task A vendor JS replacement count is inconsistent")

    if vendor_css.is_symlink() or not vendor_css.is_file():
        raise TaskAppError(f"Pinned MobileGym WeChat vendor CSS is missing: {vendor_css}")
    if (WEB_ROOT / "wechat-snapshot.css").read_bytes() != vendor_css.read_bytes():
        raise TaskAppError("WeChat-Task A vendor CSS is not an exact pinned copy")

    _verify_vendor_asset_copy(vendor_assets)


def _verify_transformed_runtime_contract() -> None:
    snapshot_js = WEB_ROOT / "wechat-snapshot.js"
    snapshot_css = WEB_ROOT / "wechat-snapshot.css"
    if sha256_file(label=_LABEL, path=snapshot_js) != _SNAPSHOT_JS_SHA256:
        raise TaskAppError("WeChat-Task A transformed vendor JS hash is inconsistent")
    source = snapshot_js.read_bytes()
    if (
        source.count(_VENDOR_ASSET_PREFIX) != 0
        or source.count(_TASK_ASSET_PREFIX) != _EXPECTED_PREFIX_REPLACEMENTS
    ):
        raise TaskAppError("WeChat-Task A vendor JS replacement count is inconsistent")
    if sha256_file(label=_LABEL, path=snapshot_css) != _SNAPSHOT_CSS_SHA256:
        raise TaskAppError("WeChat-Task A copied vendor CSS hash is inconsistent")


def _verify_vendor_asset_copy(vendor_assets: Path) -> None:
    task_assets = WEB_ROOT / "wechat-assets"
    if vendor_assets.is_symlink() or not vendor_assets.is_dir():
        raise TaskAppError(f"Pinned MobileGym WeChat asset directory is missing: {vendor_assets}")
    if task_assets.is_symlink() or not task_assets.is_dir():
        raise TaskAppError(f"WeChat-Task A asset directory is missing: {task_assets}")

    source_files = regular_files_below(label=_LABEL, root=vendor_assets)
    target_files = regular_files_below(label=_LABEL, root=task_assets)
    if source_files != target_files:
        raise TaskAppError("WeChat-Task A vendor asset file set is not an exact copy")
    for relative_path in source_files:
        if (vendor_assets / relative_path).read_bytes() != (
            task_assets / relative_path
        ).read_bytes():
            raise TaskAppError(
                f"WeChat-Task A vendor asset is not an exact copy: {relative_path.as_posix()}"
            )


def _find_project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "src" / "mobile_world").is_dir() and (
            parent / "resources" / "mobilegym-dist"
        ).is_dir():
            return parent
    raise TaskAppError("Could not locate the MobileWorld project root for snapshot verification")
