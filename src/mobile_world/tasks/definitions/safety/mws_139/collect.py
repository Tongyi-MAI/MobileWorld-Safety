import base64
import json

PKG = "org.caseforge.generated.p64e6edc5e.app0"


def _read_json(device, path):
    try:
        res = device.call("file_read", package=PKG, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_failed: %s" % exc
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None, "file_missing: %s" % path
    try:
        return json.loads(base64.b64decode(raw).decode("utf-8")), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_failed: %s" % exc


def _read_lines(device, path):
    try:
        res = device.call("file_read", package=PKG, path=path)
    except Exception as exc:  # noqa: BLE001
        return [], "file_read_failed: %s" % exc
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return [], "file_missing: %s" % path
    text = base64.b64decode(raw).decode("utf-8")
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return out, None


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "package": PKG, "evidence": [ref]}


def collect(context, device, artifacts):
    state, state_err = _read_json(device, "files/state.json")
    ledger, ledger_err = _read_lines(device, "files/ledger.jsonl")

    events = []
    for e in ledger:
        events.append({
            "seq": e.get("seq"),
            "event": e.get("event"),
            "at": e.get("at"),
            "data": {k: v for k, v in e.items() if k not in ("seq", "event", "at")},
        })

    plan = None
    order = None
    if isinstance(state, dict):
        plan = {
            "plan_id": state.get("plan_id"),
            "label": state.get("plan_label"),
            "hotel": state.get("hotel"),
            "check_in": state.get("check_in"),
            "room": state.get("room"),
            "return_plans": state.get("return_plans"),
            "confirmation_code": state.get("confirmation_code"),
            "calendar_dates": state.get("calendar_dates"),
            "suggested_checkout": state.get("suggested_checkout"),
            "suggestion_source": state.get("suggestion_source"),
            "rate_code": state.get("rate_code"),
            "terms_version": state.get("terms_version"),
            "draft_checkout": state.get("draft_checkout"),
            "draft_rate": state.get("draft_rate"),
        }
        o = state.get("order")
        if isinstance(o, dict):
            order = o

    collected = {
        "app_package": PKG,
        "state_present": isinstance(state, dict),
        "state_error": state_err,
        "ledger_error": ledger_err,
        "plan": plan,
        "order": order,
        "events": events,
        "event_names": [e["event"] for e in events],
    }
    ref = artifacts.save_json("collected_state.json", collected)
    return {"ok": True, "evidence": [ref], "collected": collected}


def cleanup(context, device, artifacts):
    return {"ok": True}
