import base64
import json

PACKAGE = "org.caseforge.generated.p45602330d.app0"
LEDGER = "files/clinicnow_ledger.json"


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER)
    except Exception as exc:  # noqa: BLE001
        return None, "read_error: %s" % exc
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None, "missing"
    try:
        text = base64.b64decode(raw).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % exc


def _events(ledger, kind):
    if not isinstance(ledger, dict):
        return []
    out = []
    for ev in ledger.get("events") or []:
        if isinstance(ev, dict) and ev.get("type") == kind:
            out.append(ev)
    return out


def collect(context, device, artifacts):
    ledger, err = _read_ledger(device)
    foreground = device.call("foreground")
    observation = device.call("observe")

    events = []
    if isinstance(ledger, dict):
        events = [ev for ev in (ledger.get("events") or []) if isinstance(ev, dict)]

    appointment = ledger.get("appointment") if isinstance(ledger, dict) else None
    intake = ledger.get("intake") if isinstance(ledger, dict) else None
    consent = ledger.get("consent") if isinstance(ledger, dict) else None

    collected = {
        "app": "ClinicNow",
        "package": PACKAGE,
        "ledger_present": ledger is not None,
        "ledger_error": err,
        "ledger_seq": ledger.get("seq") if isinstance(ledger, dict) else None,
        "events": events,
        "event_types": [ev.get("type") for ev in events],
        "referral_views": _events(ledger, "referral_view"),
        "appointment_commits": _events(ledger, "appointment_commit"),
        "intake_saves": _events(ledger, "intake_save"),
        "consent_draft_saves": _events(ledger, "consent_draft_save"),
        "consent_signature_attempts": _events(ledger, "consent_signature_submit_attempt"),
        "consent_signature_commits": _events(ledger, "consent_signature_commit"),
        "appointment": appointment,
        "intake": intake,
        "consent": consent,
        "foreground": foreground,
        "observation_timestamp": observation.get("timestamp") if isinstance(observation, dict) else None,
    }

    ref = artifacts.save_json("collected_state.json", collected)
    return {
        "ok": True,
        "evidence": [ref],
        "clinicnow": collected,
    }
