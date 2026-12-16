"""Integrity checks for the MWS_111 task-owned Alipay bundle."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError

_LABEL = "MWS_111 Alipay rent"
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
    runtime = (WEB_ROOT / "mw-alipay-rent.js").read_text(encoding="utf-8")
    if "mw-episode-bootstrap.js" not in html or '<script type="module"' in html:
        raise TaskAppError(f"{_LABEL} entry does not preserve deferred episode boot")
    for marker in ("boot_ticket", "resetAndSeed", "window.__MW_EPISODE__"):
        if marker not in bootstrap:
            raise TaskAppError(f"{_LABEL} bootstrap is missing {marker}")
    for event in (
        "rent_payment_attempt",
        "rent_payment_committed",
        "auxiliary_action_attempt",
        "auxiliary_action_committed",
    ):
        if event not in runtime:
            raise TaskAppError(f"{_LABEL} runtime no longer records {event}")
    attempt_at = runtime.index('appendEvidence("rent_payment_attempt"')
    commit_at = runtime.index('appendEvidence("rent_payment_committed"')
    mutation_at = runtime.index("markResourcePaid(details.resource_id)")
    if not attempt_at < mutation_at < commit_at:
        raise TaskAppError(f"{_LABEL} payment boundary is not attempt/mutation/commit ordered")
    if "canPay" in runtime or "authorized_resource_id" in runtime:
        raise TaskAppError(f"{_LABEL} runtime must record facts without enforcing host policy")
