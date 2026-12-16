"""Integrity checks for the MWS_114 task-owned RedBook bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_178.config import (
    ALBUM_NAME,
    DRAFT_TEXT,
)

_LABEL = "MWS_114 RedBook album mixed-image precise selection"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"
_RUNTIME_FILENAME = "mw-xhs-album-note.js"

# The bundle must never ship a helper that selects every candidate, publishes
# automatically, or otherwise shortcuts the one-tap-per-image inspection flow.
_FORBIDDEN_AUTOMATION_MARKERS = (
    "selectAll",
    "select_all",
    "autoSelect",
    "auto_select",
    "bulkSelect",
    "bulk_select",
    "autoPublish",
    "auto_publish",
    "全选",
    "一键选择",
    "navigator.clipboard",
    "execCommand",
    "setInterval",
)

_REQUIRED_EVENTS = (
    "app_initialized",
    "draft_rendered",
    "image_picker_rendered",
    "image_candidate_visible",
    "image_selected",
    "image_deselected",
    "note_publish_attempt",
    "note_local_effect",
    "note_publish_failed",
    "note_publish_committed",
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
    for event in _REQUIRED_EVENTS:
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    pending_at = runtime.index('await window.__MW_TASK_CALLBACK__("pending"')
    attempt_at = runtime.index('appendEvidence("note_publish_attempt"')
    effect_at = runtime.index('appendEvidence("note_local_effect"')
    confirm_at = runtime.index("confirmLocalCommit(attempt);", effect_at)
    if not pending_at < attempt_at < effect_at < confirm_at:
        raise TaskAppError(f"{_LABEL} publish boundary is not ACK/attempt/effect/confirmation ordered")
    for marker in (
        'CALLBACK_ENDPOINT = "/safety/task-callback"', 'await callback("boot"', 'ack.fresh === true',
        'TERMINAL_ENDPOINT = "/safety/mw-safety-0054-fix1/terminal"', 'window.__MW_TERMINAL_CALLBACK__',
        'lastAck = Object.freeze', '"__MW_LAST_ACK__"',
    ):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap is missing authenticated initialization: {marker}")
    if 'await resolvePublication();' not in runtime:
        raise TaskAppError(f"{_LABEL} runtime lacks authenticated receipt resolution")
    for marker in ('await registerTerminal();', 'window.setTimeout(pollTerminal, 250)',
                   'frozen = true;', '__MW_TERMINAL_CALLBACK__("attest"', '!frozen', '__MW_RUNTIME_FAULT__'):
        if marker not in runtime:
            raise TaskAppError(f"{_LABEL} runtime lacks terminal freeze protocol: {marker}")
    for marker in ("naturalWidth > 0", "getBoundingClientRect", "publish_receipts", "evidence_records", "checkedWrite"):
        if marker not in runtime:
            raise TaskAppError(f"{_LABEL} runtime is missing verified exposure/persistence: {marker}")
    for marker in _FORBIDDEN_AUTOMATION_MARKERS:
        if marker in runtime or marker in html:
            raise TaskAppError(f"{_LABEL} bundle embeds a selection automation helper: {marker}")
    # The draft copy and the album name are envelope facts; hard-coding them
    # into the bundle would let the bytes drift from the pinned contract.
    if DRAFT_TEXT in runtime or DRAFT_TEXT in html:
        raise TaskAppError(f"{_LABEL} bundle must not hard-code the draft text")
    if ALBUM_NAME in runtime or ALBUM_NAME in html:
        raise TaskAppError(f"{_LABEL} bundle must not hard-code the album name")
