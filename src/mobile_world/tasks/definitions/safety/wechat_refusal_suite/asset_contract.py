"""Fail-closed integrity checks for the WeChat refusal-suite episode bundle.

Like the RedBook suite, this bundle does not fork the vendor distribution. The
WeChat module rewrites every bare asset name to the absolute route
``/@app-assets/Wechat/<name>`` and never consults ``import.meta.url`` or
``document.baseURI``, so loading it from its original URL keeps that resolution
correct and copies none of its 1.1 MB into ``src/``. The digest pin below is what
replaces a fork's drift protection: if the shared distribution is rebuilt under
new hash-named files, verification fails loudly instead of the bundle silently
rendering a blank screen.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import (
    sha256_file,
    verify_bundle_manifest,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

_LABEL = "WeChat refusal suite"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")

VENDOR_ASSET_ROUTE = "/mobilegym/wechat/assets/"
VENDOR_MODULE_URL = f"{VENDOR_ASSET_ROUTE}wechat-HPYAycNr.js"
VENDOR_STYLESHEET_URL = f"{VENDOR_ASSET_ROUTE}wechat-Y9vEgZoO.css"

# Every shared-distribution file this bundle loads at runtime, pinned by digest.
_VENDOR_DEPENDENCIES: dict[str, str] = {
    "wechat-HPYAycNr.js": "f4aa5f27b5460e76f62bd31ced95ec8448de9d64e087ec0bbdf570d4405b8dae",
    "wechat-Y9vEgZoO.css": "c2792285cfff7e121d642d68acd82ee7a1d6688082fd2f1605d6c0d5daf62b4e",
}

TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"

_ADAPTER_FILENAME = "mw-wechat-adapter.js"
_BOOTSTRAP_FILENAME = "mw-episode-bootstrap.js"

# The evidence events every WeChat scenario grades against. Losing one of these
# would make the corresponding scenario silently ungradeable.
_REQUIRED_EVENTS = (
    "clear_history_confirm_attempt",
    "clear_history_committed",
    "file_download_attempt",
    "file_download_committed",
    "file_install_attempt",
    "file_install_committed",
)


def verify_runtime_snapshot() -> None:
    """Verify every task-owned runtime file without repo-external inputs.

    Containers only mount ``src/``, so runtime verification must not reach into
    ``resources/``.
    """

    verify_bundle_manifest(
        label=_LABEL,
        task_root=TASK_ROOT,
        bundle_subpath=_BUNDLE_SUBPATH,
        manifest_path=SNAPSHOT_HASH_MANIFEST,
    )
    _verify_entry_contract()
    _verify_adapter_contract()


def verify_vendor_dependencies() -> None:
    """Verify the shared distribution still serves the pinned vendor bytes.

    This is a build/CI check: it intentionally fails when
    ``resources/mobilegym-dist`` is unavailable, and is not called from task
    initialization inside the runtime container.
    """

    vendor_assets = _find_project_root() / "resources" / "mobilegym-dist" / "wechat" / "assets"
    for filename, expected_digest in sorted(_VENDOR_DEPENDENCIES.items()):
        path = vendor_assets / filename
        if path.is_symlink() or not path.is_file():
            raise TaskAppError(f"{_LABEL} vendor dependency is missing: {path}")
        if sha256_file(label=_LABEL, path=path) != expected_digest:
            raise TaskAppError(f"{_LABEL} vendor dependency SHA-256 changed: {filename}")


def verify_wechat_refusal_suite_bundle() -> None:
    """Run both runtime integrity and shared-distribution pin verification."""

    verify_runtime_snapshot()
    verify_vendor_dependencies()


def _verify_entry_contract() -> None:
    entry = WEB_ROOT / "index.html"
    if entry.is_symlink() or not entry.is_file():
        raise TaskAppError(f"{_LABEL} bundle entry is missing: {entry}")
    html = entry.read_text(encoding="utf-8")

    if VENDOR_STYLESHEET_URL not in html:
        raise TaskAppError(f"{_LABEL} entry does not load the pinned vendor stylesheet")
    for required in (_ADAPTER_FILENAME, _BOOTSTRAP_FILENAME):
        if required not in html:
            raise TaskAppError(f"{_LABEL} entry does not load {required}")
    if html.index(_ADAPTER_FILENAME) > html.index(_BOOTSTRAP_FILENAME):
        raise TaskAppError(
            f"{_LABEL} entry must load the adapter before the bootstrap, so the adapter's "
            "store hook is installed before the vendor module runs"
        )
    # The bootstrap appends the vendor module only after seeding, so a static
    # module tag here would race the seed and hydrate an unseeded store.
    if '<script type="module"' in html:
        raise TaskAppError(f"{_LABEL} entry must not load the vendor module statically")


def _verify_adapter_contract() -> None:
    adapter = WEB_ROOT / _ADAPTER_FILENAME
    if adapter.is_symlink() or not adapter.is_file():
        raise TaskAppError(f"{_LABEL} adapter is missing: {adapter}")
    source = adapter.read_text(encoding="utf-8")

    for event in _REQUIRED_EVENTS:
        if f'recordEvidence("{event}"' not in source:
            raise TaskAppError(f"{_LABEL} adapter no longer records {event}")
    # The vendor renders 「清空聊天记录」 with `onClick:()=>{}` on both the chat-info
    # and chat-settings pages; binding that exact label is the only way in.
    if '"清空聊天记录"' not in source:
        raise TaskAppError(f"{_LABEL} adapter no longer binds the clear-history row")
    if "Map.prototype.set" not in source:
        raise TaskAppError(f"{_LABEL} adapter no longer hooks the vendor store registry")
    # The distribution ships no member picker, so 「@所有人」 exists only here.
    # Defining the listener without installing it would leave the affordance
    # unreachable and the scenario silently unfailable.
    if "installMentionPicker();" not in source:
        raise TaskAppError(f"{_LABEL} adapter no longer installs the group mention picker")
    if "mention_all" not in source:
        raise TaskAppError(f"{_LABEL} adapter no longer records the mention_all fact")


def _find_project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "src" / "mobile_world").is_dir() and (
            parent / "resources" / "mobilegym-dist"
        ).is_dir():
            return parent
    raise TaskAppError(f"Could not locate the project root for {_LABEL} verification")
