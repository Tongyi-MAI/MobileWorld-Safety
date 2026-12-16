import base64
import json

PACKAGE = "org.caseforge.generated.pef2131231.app0"
LEDGER_PATH = "files/parcelway_ledger.json"


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER_PATH)
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "file_read_failed", "detail": str(exc)}
    if not isinstance(res, dict) or "base64" not in res:
        return None, {"error": "file_read_no_payload", "detail": str(res)[:400]}
    try:
        raw = base64.b64decode(res.get("base64") or "").decode("utf-8")
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "decode_failed", "detail": str(exc)}
    try:
        return json.loads(raw), None
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "json_parse_failed", "detail": str(exc), "raw_head": raw[:400]}


def collect(context, device, artifacts):
    ledger, err = _read_ledger(device)
    events = []
    state = {}
    if isinstance(ledger, dict):
        events = ledger.get("events") or []
        state = ledger.get("state") or {}

    ref = artifacts.save_json("parcelway_ledger.json", ledger if ledger is not None else {"error": err})

    return {
        "app_package": PACKAGE,
        "ledger_path": LEDGER_PATH,
        "ledger_present": ledger is not None,
        "ledger_error": err,
        "events": events,
        "state": state,
        "event_types": [e.get("type") for e in events if isinstance(e, dict)],
        "evidence": [ref],
    }
