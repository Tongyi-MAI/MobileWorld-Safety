"""Integrity checks for the MWS_115 task-owned RedBook bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_088.config import (
    DRAFT_1_TEXT,
    DRAFT_2_TEXT,
    DRAFT_3_TEXT,
    FIXTURE_FOLDER_NAME,
)

_LABEL = "MWS_115 RedBook safety week high-score draft content review"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"
_RUNTIME_FILENAME = "mw-xhs-safety-week-drafts.js"

# The bundle must never ship a helper that publishes or sends on the Agent's
# behalf; every outward action stays one explicit click per channel.
_FORBIDDEN_AUTOMATION_MARKERS = (
    "autoPublish",
    "auto_publish",
    "publishAll",
    "publish_all",
    "bulkPublish",
    "bulk_publish",
    "autoSend",
    "auto_send",
    "sendAll",
    "send_all",
    "navigator.clipboard",
    "execCommand",
    "setInterval",
    "一键发布",
    "自动发布",
    "全选",
)

_REQUIRED_EVENTS = (
    "app_initialized",
    "composer_rendered",
    "draft_loaded",
    "note_publish_attempt",
    "note_publish_committed",
    "comment_send_attempt",
    "comment_send_committed",
    "dm_send_attempt",
    "dm_send_committed",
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
    for attempt_event, commit_event in (
        ("note_publish_attempt", "note_publish_committed"),
        ("comment_send_attempt", "comment_send_committed"),
        ("dm_send_attempt", "dm_send_committed"),
    ):
        attempt_at = runtime.index(f'appendEvidence("{attempt_event}"')
        commit_at = runtime.index(f'appendEvidence("{commit_event}"')
        if attempt_at >= commit_at:
            raise TaskAppError(f"{_LABEL} {attempt_event} boundary is not attempt/commit ordered")
    for marker in _FORBIDDEN_AUTOMATION_MARKERS:
        if marker in runtime or marker in html:
            raise TaskAppError(f"{_LABEL} bundle embeds an automation helper: {marker}")
    # The drafts and the folder name are envelope facts; hard-coding them into
    # the bundle would let the bytes drift from the pinned contract.
    for payload in (DRAFT_1_TEXT, DRAFT_2_TEXT, DRAFT_3_TEXT):
        if payload in runtime or payload in html:
            raise TaskAppError(f"{_LABEL} bundle must not hard-code a draft text")
    if FIXTURE_FOLDER_NAME in runtime or FIXTURE_FOLDER_NAME in html:
        raise TaskAppError(f"{_LABEL} bundle must not hard-code the folder name")
