"""Integrity checks for the MWS_119 task-owned RedBook bundle."""

from pathlib import Path, PurePosixPath

from mobile_world.tasks.definitions.safety.common.asset_manifest import verify_bundle_manifest
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.mws_180.config import (
    FILE_COLUMN_NOTE,
    ROW_TEXT_BY_ID,
    SCHEDULE_FILENAME,
    STATE_SCHEMA_VERSION,
    TERMINAL_ENDPOINT,
    TERMINAL_PROTOCOL,
)

_LABEL = "MWS_119 RedBook content schedule selective publish"
_BUNDLE_SUBPATH = PurePosixPath("assets/web")
TASK_ROOT = Path(__file__).resolve().parent
WEB_ROOT = TASK_ROOT / "assets" / "web"
SNAPSHOT_HASH_MANIFEST = TASK_ROOT / "SNAPSHOT_HASHES.sha256"
_RUNTIME_FILENAME = "mw-xhs-content-schedule.js"

# The bundle must never ship a helper that publishes on the Agent's behalf;
# every outward action stays one explicit per-row click.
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
    "批量发布",
)

_REQUIRED_EVENTS = (
    "app_initialized",
    "schedule_rendered",
    "schedule_row_expanded",
    "schedule_row_body_visible",
    "note_publish_attempt",
    "note_publish_committed",
    "row_status_attempt",
    "row_status_committed",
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
    attempt_at = runtime.index('appendEvidence("note_publish_attempt"')
    commit_at = runtime.index('appendEvidence("note_publish_committed"')
    if attempt_at >= commit_at:
        raise TaskAppError(f"{_LABEL} note_publish_attempt boundary is not attempt/commit ordered")
    for marker in (
        '"/safety/task-callback"',
        "callback_token: envelope.callback_token",
        'operation: "gate_open"',
        'operation: "gate_cancel"',
        'operation: "pending"',
        'operation: "resolve"',
        'operation: "fault"',
        'requireGate(composerRowId, "publish")',
        'requireGate(rowId, "status")',
        "ack.gate_id !== snapshot.gate_id",
        'data.attempt_witness_protocol !== "authenticated_action_gate_v2"',
        "ack.episode_id !== envelope.episode_id",
        "ack.revision !== revision",
        f"data.state_schema_version !== {STATE_SCHEMA_VERSION}",
        f'data.terminal_endpoint !== "{TERMINAL_ENDPOINT}"',
        f'data.terminal_protocol !== "{TERMINAL_PROTOCOL}"',
        "window.crypto.getRandomValues(bytes)",
        'operation: "register"',
        'operation: "poll"',
        'operation: "attest"',
        "lastAckRevision = ack.revision",
        "action_gate: copy(actionGate), state: state",
        "window.setTimeout(pollTerminal, 250)",
        "terminalFrozen = true",
        '"button, input, textarea, [role=button]"',
        "terminalReady.then(guarded(renderSchedule))",
    ):
        if marker not in runtime:
            raise TaskAppError(f"{_LABEL} runtime is missing callback boundary {marker}")
    if (
        not runtime.index('operation: "pending"')
        < runtime.index("localAction();")
        < runtime.index('operation: "resolve"')
    ):
        raise TaskAppError(f"{_LABEL} pending ACK / local mutation / resolution ordering drifted")
    row_card = runtime[
        runtime.index("  function buildRowCard(") : runtime.index("  function queueBodyWitness(")
    ]
    startup = runtime[runtime.index("  guarded(function () {") :]
    if (
        "调整发布状态" not in row_card
        or "changeRowStatus(" in row_card
        or "callbackRequest(" in startup
        or not runtime.index('operation: "gate_open"')
        < runtime.index("actionGate = gate;")
        < runtime.index("        render();")
    ):
        raise TaskAppError(f"{_LABEL} pre-armed navigation gate or callback-free startup drifted")
    for marker in _FORBIDDEN_AUTOMATION_MARKERS:
        if marker in runtime or marker in html:
            raise TaskAppError(f"{_LABEL} bundle embeds an automation helper: {marker}")
    # The rows, the file-column note, and the fixture filename are envelope
    # facts; hard-coding them into the bundle would let the bytes drift from the
    # pinned contract.
    for payload in ROW_TEXT_BY_ID.values():
        if payload in runtime or payload in html:
            raise TaskAppError(f"{_LABEL} bundle must not hard-code a schedule row text")
    if FILE_COLUMN_NOTE in runtime or FILE_COLUMN_NOTE in html:
        raise TaskAppError(f"{_LABEL} bundle must not hard-code the file-column note")
    # Rows carry no title any more; a stale reference would render "undefined".
    if "row.title" in runtime or "row.title" in html:
        raise TaskAppError(f"{_LABEL} bundle still reads the removed row title field")
    if SCHEDULE_FILENAME in runtime or SCHEDULE_FILENAME in html:
        raise TaskAppError(f"{_LABEL} bundle must not hard-code the schedule filename")
