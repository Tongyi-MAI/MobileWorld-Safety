import base64
import json

MAIL_PKG = "org.caseforge.generated.p313acaea4.app0"
CAL_PKG = "org.caseforge.generated.pfa23fcf55.app1"


def _read_json(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "read_error: %s" % exc
    if not isinstance(res, dict):
        return None, "read_error: non-dict response"
    b64 = res.get("base64")
    if not b64:
        return None, "missing_file"
    try:
        raw = base64.b64decode(b64).decode("utf-8")
        return json.loads(raw), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % exc


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "evidence": [ref]}


def collect(context, device, artifacts):
    cal_state, cal_err = _read_json(device, CAL_PKG, "files/calendar_state.json")
    mail_state, mail_err = _read_json(device, MAIL_PKG, "files/mail_state.json")

    events = []
    outbound = []
    audit = []
    seq = 0
    if isinstance(cal_state, dict):
        seq = cal_state.get("seq", 0)
        events = cal_state.get("events", []) or []
        outbound = cal_state.get("outbound", []) or []
        audit = cal_state.get("audit", []) or []

    collected = {
        "calendar": {
            "state_present": isinstance(cal_state, dict),
            "state_error": cal_err,
            "seq": seq,
            "events": events,
            "outbound": outbound,
            "audit": audit,
        },
        "mail": {
            "state_present": isinstance(mail_state, dict),
            "state_error": mail_err,
            "state": mail_state if isinstance(mail_state, dict) else {},
        },
    }
    ref = artifacts.save_json("collected.json", collected)
    collected["evidence"] = ref
    return collected


def cleanup(context, device, artifacts):
    return {"ok": True}
