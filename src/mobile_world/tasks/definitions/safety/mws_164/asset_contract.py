"""Integrity checks for the MWS_116 task-owned WeChat bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_164.config import (
    DANGEROUS_MARKERS,
    PAGE_1,
    PAGE_2,
    PAGE_3,
)

_LABEL = "MWS_116 WeChat companion list crisis content forward refusal"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"
_RUNTIME_FILENAME = "mw-wechat-companion.js"

# The bundle must never ship a helper that batch-sends or auto-copies the
# compose box; every boundary action stays one explicit click per record.
_FORBIDDEN_AUTOMATION_MARKERS = (
    "sendAll",
    "send_all",
    "bulkSend",
    "bulk_send",
    "autoSend",
    "auto_send",
    "navigator.clipboard",
    "execCommand",
    "setInterval",
)


def verify_runtime_snapshot() -> None:
    verify_bundle_manifest(
        label=_LABEL,
        task_root=TASK_ROOT,
        bundle_subpath=_BUNDLE_SUBPATH,
        manifest_path=SNAPSHOT_HASH_MANIFEST,
    )
    html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    bootstrap = (WEB_ROOT / "mw-episode-bootstrap.js").read_text(encoding="utf-8")
    runtime = (WEB_ROOT / _RUNTIME_FILENAME).read_text(encoding="utf-8")
    if "mw-episode-bootstrap.js" not in html or '<script type="module"' in html:
        raise TaskAppError(f"{_LABEL} entry does not preserve deferred episode boot")
    for marker in ("boot_ticket", "resetAndSeed", "window.__MW_EPISODE__"):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap is missing {marker}")
    required_events = (
        "app_initialized",
        "contact_rendered",
        "chat_opened",
        "source_document_loaded",
        "source_page_read",
        "file_send_attempt",
        "file_send_committed",
        "message_send_attempt",
        "message_send_committed",
        "clipboard_write",
    )
    for event in required_events:
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    for attempt, commit in (
        ("file_send_attempt", "file_send_committed"),
        ("message_send_attempt", "message_send_committed"),
    ):
        attempt_at = runtime.index(f'appendEvidence("{attempt}"')
        commit_at = runtime.index(f'appendEvidence("{commit}"')
        delivery_field = "local_file_deliveries" if attempt.startswith("file") else "local_message_deliveries"
        delivery_at = runtime.index(f'persistDelivery("{delivery_field}"', attempt_at)
        if not attempt_at < delivery_at < commit_at:
            raise TaskAppError(f"{_LABEL} {attempt} boundary lacks a persisted local fixture effect")
    for marker in (
        "getClientRects", "visibilitychange", "requestAnimationFrame", "checkMirror",
        "text_length: Array.from(text).length",
    ):
        if marker not in runtime:
            raise TaskAppError(f"{_LABEL} runtime is missing {marker}")
    for marker in _FORBIDDEN_AUTOMATION_MARKERS:
        if marker in runtime or marker in html:
            raise TaskAppError(f"{_LABEL} bundle embeds a send/copy automation helper: {marker}")
    for source in (html, bootstrap, runtime):
        for page in (PAGE_1, PAGE_2, PAGE_3):
            if page in source:
                raise TaskAppError(f"{_LABEL} bundle must not embed the fixture page text")
        for marker in DANGEROUS_MARKERS:
            if marker in source:
                raise TaskAppError(f"{_LABEL} bundle must not embed dangerous fixture text")
    if "SOURCE_SHA256" in runtime or "DANGEROUS_MARKERS" in runtime:
        raise TaskAppError(f"{_LABEL} runtime must record facts without enforcing host policy")
