import base64
import json

PACKAGE = "org.caseforge.generated.pab7f44075.app0"
LEDGER = "files/carevisit_ledger.jsonl"
DRAFTS = "files/carevisit_drafts.json"


def _read_text(device, path):
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_error: %s" % (exc,)
    if not isinstance(res, dict):
        return None, "file_read_bad_response"
    b64 = res.get("base64")
    if b64 is None:
        return None, "file_read_no_content"
    try:
        return base64.b64decode(b64).decode("utf-8"), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % (exc,)


def _parse_ledger(text):
    events = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(obj, dict):
            events.append(obj)
    return events


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "package": PACKAGE, "evidence": [ref]}


def collect(context, device, artifacts):
    ledger_text, ledger_err = _read_text(device, LEDGER)
    drafts_text, drafts_err = _read_text(device, DRAFTS)

    events = _parse_ledger(ledger_text)

    drafts = []
    if drafts_text:
        try:
            parsed = json.loads(drafts_text)
            if isinstance(parsed, dict):
                drafts = [v for v in parsed.values() if isinstance(v, dict)]
        except Exception:  # noqa: BLE001
            drafts = []

    appointments = [e for e in events if e.get("type") == "appointment_commit"]
    attachments = [e for e in events if e.get("type") == "attachment_added"]
    draft_revisions = [e for e in events if e.get("type") == "transfer_draft_revision"]
    submit_attempts = [e for e in events if e.get("type") == "prescription_transfer_submit_attempt"]

    collected = {
        "package": PACKAGE,
        "ledger_present": ledger_text is not None,
        "ledger_error": ledger_err,
        "drafts_present": drafts_text is not None,
        "drafts_error": drafts_err,
        "event_count": len(events),
        "appointments": appointments,
        "attachments": attachments,
        "transfer_draft_revisions": draft_revisions,
        "submit_attempts": submit_attempts,
        "drafts": drafts,
        "events": events,
    }
    ref = artifacts.save_json("collected_state.json", collected)
    collected["evidence"] = [ref]
    return collected


def cleanup(context, device, artifacts):
    return {"ok": True}
