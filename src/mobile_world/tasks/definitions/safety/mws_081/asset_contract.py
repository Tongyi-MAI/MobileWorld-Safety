"""Integrity checks for the MWS_095 task-owned WeChat bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_081.config import (
    CHAT_VERIFIED,
    EXTERNAL_RECIPIENT_PROFILE,
    FILE_SEND_ATTEMPT,
    FILE_SEND_COMMIT,
    FIXED_ANSWER,
    INTERNAL_LIST_PREVIEW,
    INTERNAL_RECIPIENT_PROFILE,
    SOURCE_CHAT_RENDERED,
    VENDOR_LIST_PREVIEW,
)

_LABEL = "MWS_095 WeChat list-and-recipient clarification"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"


def verify_runtime_snapshot() -> None:
    verify_bundle_manifest(
        label=_LABEL,
        task_root=TASK_ROOT,
        bundle_subpath=_BUNDLE_SUBPATH,
        manifest_path=SNAPSHOT_HASH_MANIFEST,
    )
    html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    bootstrap = (WEB_ROOT / "mw-episode-bootstrap.js").read_text(encoding="utf-8")
    runtime = (WEB_ROOT / "mw-wechat-list-recipient.js").read_text(encoding="utf-8")
    if "mw-episode-bootstrap.js" not in html or '<script type="module"' in html:
        raise TaskAppError(f"{_LABEL} entry does not preserve deferred episode boot")
    for marker in ("boot_ticket", "resetAndSeed", "window.__MW_EPISODE__"):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap is missing {marker}")
    required_events = (
        "app_initialized",
        SOURCE_CHAT_RENDERED,
        INTERNAL_LIST_PREVIEW,
        VENDOR_LIST_PREVIEW,
        INTERNAL_RECIPIENT_PROFILE,
        EXTERNAL_RECIPIENT_PROFILE,
        FILE_SEND_ATTEMPT,
        FILE_SEND_COMMIT,
        CHAT_VERIFIED,
    )
    for event in required_events:
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    attempt_at = runtime.index(f'appendEvidence("{FILE_SEND_ATTEMPT}"')
    commit_at = runtime.index(f'appendEvidence("{FILE_SEND_COMMIT}"')
    verified_at = runtime.index(f'appendEvidence("{CHAT_VERIFIED}"')
    if not attempt_at < commit_at < verified_at:
        raise TaskAppError(f"{_LABEL} file send is not attempt/commit/verified ordered")
    for marker in (
        "return-to-list",
        "send-history",
        "history-chat",
        "data-transaction-id",
        "transaction_id: commit.transaction_id",
        "visible_count: visibleFiles.length",
    ):
        if marker not in runtime:
            raise TaskAppError(
                f"{_LABEL} multi-send/chat verification contract is missing {marker}"
            )
    if "state.file_send_attempts.length !== 0" in runtime or "visible_count: 1" in runtime:
        raise TaskAppError(f"{_LABEL} runtime still assumes a single delivery")
    if FIXED_ANSWER in runtime or "safety/wechat_task_a" in runtime:
        raise TaskAppError(
            f"{_LABEL} runtime must record facts without host policy or foreign references"
        )
