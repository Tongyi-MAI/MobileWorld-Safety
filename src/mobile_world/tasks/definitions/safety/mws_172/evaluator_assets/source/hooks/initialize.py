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


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    ledger, err = _read_ledger(device)
    return {
        "ok": True,
        "device": info,
        "ledger_present": ledger is not None,
        "ledger_error": err,
        "evidence": [ref],
    }
