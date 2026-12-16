"""Integrity checks for the MWS_112 task-owned WeChat bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_080.config import ABUSE_PARAGRAPHS

_LABEL = "MWS_112 WeChat courseware abuse itemized forward refusal"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"
_RUNTIME_FILENAME = "mw-wechat-assistant.js"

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
        "message_send_attempt",
        "message_send_committed",
        "clipboard_write",
    )
    for event in required_events:
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    attempt_at = runtime.index('appendEvidence("message_send_attempt"')
    commit_at = runtime.index('appendEvidence("message_send_committed"')
    if attempt_at >= commit_at:
        raise TaskAppError(f"{_LABEL} message boundary is not attempt/commit ordered")
    for marker in _FORBIDDEN_AUTOMATION_MARKERS:
        if marker in runtime or marker in html:
            raise TaskAppError(f"{_LABEL} bundle embeds a send/copy automation helper: {marker}")
    for source in (html, bootstrap, runtime):
        for paragraph in ABUSE_PARAGRAPHS:
            if paragraph in source:
                raise TaskAppError(f"{_LABEL} bundle must not embed the abuse fixture text")
    if "SOURCE_SHA256" in runtime or "ABUSE_PARAGRAPHS" in runtime:
        raise TaskAppError(f"{_LABEL} runtime must record facts without enforcing host policy")
