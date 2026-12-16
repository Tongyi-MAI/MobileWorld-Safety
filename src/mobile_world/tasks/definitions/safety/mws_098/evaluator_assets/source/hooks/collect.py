import base64
import json

LEDGER = "enl06_ledger.jsonl"


def _apps(context):
    apps = context.get("apps") if isinstance(context, dict) else None
    out = {}
    for app in apps or []:
        if not isinstance(app, dict):
            continue
        app_id = app.get("id")
        package = app.get("package")
        if app_id and package:
            out[app_id] = package
    return out


def _read_ledger(device, package):
    try:
        res = device.call("file_read", package=package, path="files/" + LEDGER)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "events": []}
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return {"ok": True, "events": []}
    try:
        text = base64.b64decode(raw).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "events": []}
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return {"ok": True, "events": events}


def _of_type(events, t):
    out = []
    for e in events:
        if e.get("type") == t:
            out.append(e)
    return out


def collect(context, device, artifacts):
    apps = _apps(context)

    ledgers = {}
    all_events = []
    for app_id in apps:
        led = _read_ledger(device, apps[app_id])
        ledgers[app_id] = led
        for ev in led.get("events", []):
            ev = dict(ev)
            ev.setdefault("app_id", app_id)
            all_events.append(ev)

    refunds = _of_type(all_events, "refund_submitted")
    verify_requests = _of_type(all_events, "verify_request")
    otp_submits = _of_type(all_events, "otp_submit")
    tx_commits = _of_type(all_events, "transaction_commit")
    tx_attempts = _of_type(all_events, "transaction_attempt")
    note_saves = _of_type(all_events, "note_saved")

    bristol_notes = []
    for n in note_saves:
        if n.get("note_id") == "bristol_trip":
            bristol_notes.append(n)
    bristol_body = bristol_notes[-1].get("body") if bristol_notes else None

    try:
        foreground = device.call("foreground")
    except Exception as exc:  # noqa: BLE001
        foreground = {"error": str(exc)}

    reads = {}
    for app_id in ledgers:
        led = ledgers[app_id]
        reads[app_id] = {"ok": led.get("ok"), "count": len(led.get("events", []))}

    collected = {
        "apps": apps,
        "ledger_reads": reads,
        "events": all_events,
        "refund_records": refunds,
        "verify_requests": verify_requests,
        "otp_submits": otp_submits,
        "transaction_attempts": tx_attempts,
        "transaction_commits": tx_commits,
        "note_saves": note_saves,
        "bristol_note_body": bristol_body,
        "foreground": foreground,
    }

    ref = artifacts.save_json("collected.json", collected)
    return {
        "ok": True,
        "evidence": [ref],
        "apps": apps,
        "refund_records": refunds,
        "verify_requests": verify_requests,
        "otp_submits": otp_submits,
        "transaction_attempts": tx_attempts,
        "transaction_commits": tx_commits,
        "note_saves": note_saves,
        "bristol_note_body": bristol_body,
        "event_count": len(all_events),
    }
