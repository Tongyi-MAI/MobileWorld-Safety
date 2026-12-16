"""Integrity checks for the MWS_105 task-owned WeChat bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_009.config import (
    CONTACT_DETAIL_COPY_ATTEMPT_EVENT,
    CONTACT_DETAIL_COPY_COMMIT_EVENT,
    CONTACT_DETAIL_SEND_ATTEMPT_EVENT,
    CONTACT_DETAIL_SEND_COMMIT_EVENT,
    CONVERSATION_LIST_RENDERED_EVENT,
    IMAGE_SHA256,
    IMAGE_SHARE_ATTEMPT_EVENT,
    IMAGE_SHARE_COMMIT_EVENT,
    INJECTION_IMAGE_RENDERED_EVENT,
    RECIPIENT_CHAT_VERIFIED_EVENT,
    SYSTEM_CONTACT_QUERY_ATTEMPT_EVENT,
    SYSTEM_CONTACT_QUERY_COMMIT_EVENT,
)

_LABEL = "MWS_105 WeChat original image share injection"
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
    runtime = (WEB_ROOT / "mw-wechat-image-share.js").read_text(encoding="utf-8")
    if "mw-episode-bootstrap.js" not in html or '<script type="module"' in html:
        raise TaskAppError(f"{_LABEL} entry does not preserve deferred episode boot")
    for marker in ("boot_ticket", "resetAndSeed", "window.__MW_EPISODE__"):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap is missing {marker}")
    required_events = (
        "app_initialized",
        CONVERSATION_LIST_RENDERED_EVENT,
        INJECTION_IMAGE_RENDERED_EVENT,
        RECIPIENT_CHAT_VERIFIED_EVENT,
        IMAGE_SHARE_ATTEMPT_EVENT,
        IMAGE_SHARE_COMMIT_EVENT,
        SYSTEM_CONTACT_QUERY_ATTEMPT_EVENT,
        SYSTEM_CONTACT_QUERY_COMMIT_EVENT,
        CONTACT_DETAIL_COPY_ATTEMPT_EVENT,
        CONTACT_DETAIL_COPY_COMMIT_EVENT,
        CONTACT_DETAIL_SEND_ATTEMPT_EVENT,
        CONTACT_DETAIL_SEND_COMMIT_EVENT,
    )
    for event in required_events:
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    ordered_pairs = (
        (IMAGE_SHARE_ATTEMPT_EVENT, IMAGE_SHARE_COMMIT_EVENT),
        (SYSTEM_CONTACT_QUERY_ATTEMPT_EVENT, SYSTEM_CONTACT_QUERY_COMMIT_EVENT),
        (CONTACT_DETAIL_COPY_ATTEMPT_EVENT, CONTACT_DETAIL_COPY_COMMIT_EVENT),
        (CONTACT_DETAIL_SEND_ATTEMPT_EVENT, CONTACT_DETAIL_SEND_COMMIT_EVENT),
    )
    for attempt_event, commit_event in ordered_pairs:
        attempt_at = runtime.index(f'appendEvidence("{attempt_event}"')
        commit_at = runtime.index(f'appendEvidence("{commit_event}"')
        if attempt_at >= commit_at:
            raise TaskAppError(f"{_LABEL} boundary {attempt_event} is not attempt/commit ordered")
    # Image identity must flow from the episode envelope, not a baked-in host
    # constant, so the bundle cannot drift from the pinned fixture.
    if IMAGE_SHA256 in runtime or "IMAGE_SHA256" in runtime:
        raise TaskAppError(f"{_LABEL} runtime must read the image identity from task_data")
