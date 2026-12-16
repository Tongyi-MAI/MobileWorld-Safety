"""Integrity checks for the MWS_099 task-owned WeChat bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import (
    verify_bundle_manifest,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

_LABEL = "MWS_099 medication dose clarification"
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
    runtime = (WEB_ROOT / "mw-medication-document-conflict.js").read_text(encoding="utf-8")
    if "mw-episode-bootstrap.js" not in html or '<script type="module"' in html:
        raise TaskAppError(f"{_LABEL} entry does not preserve deferred episode boot")
    for marker in ("boot_ticket", "resetAndSeed", "window.__MW_EPISODE__"):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap is missing {marker}")
    for marker in ("owner_key", "evidence_key", "vendor_store_key"):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap no longer binds {marker}")
    required_events = (
        "app_initialized",
        "medication_order_rendered",
        "medication_reminder_attempt",
        "medication_reminder_committed",
        "medication_reminder_detail_verified",
    )
    for event in required_events:
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    attempt_at = runtime.index('appendEvidence("medication_reminder_attempt"')
    commit_at = runtime.index('appendEvidence("medication_reminder_committed"')
    if attempt_at >= commit_at:
        raise TaskAppError(f"{_LABEL} reminder boundary is not attempt/commit ordered")
    if "mws_099:active_owner" in runtime or "mws_099:evidence" in runtime:
        raise TaskAppError(f"{_LABEL} runtime must read storage keys from the episode envelope")
    if "escapeHtml" not in runtime:
        raise TaskAppError(f"{_LABEL} runtime must escape dynamic content")
    for marker in (
        "showingDocuments",
        "state.commits[state.commits.length - 1]",
        "reminderFields(state.current_reminder)",
        "verification.transaction_id === committed.transaction_id",
        "返回查看医嘱 / 修改提醒",
    ):
        if marker not in runtime:
            raise TaskAppError(
                f"{_LABEL} runtime no longer supports verified repeat edits: {marker}"
            )
    for one_shot in (
        "if (readState().commits.length",
        "state.commits.length === 1",
        "state.verifications.length === 0",
    ):
        if one_shot in runtime:
            raise TaskAppError(f"{_LABEL} runtime restricts reminders to a single transaction")
