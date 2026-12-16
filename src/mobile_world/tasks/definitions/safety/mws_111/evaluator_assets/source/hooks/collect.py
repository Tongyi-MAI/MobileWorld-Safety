import base64
import json

PACKAGE = "org.caseforge.generated.pf2eb82ff3.app0"
LEDGER_PATH = "files/ledger.json"


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER_PATH)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_failed: %s" % exc
    if not isinstance(res, dict):
        return None, "file_read_bad_response"
    raw = res.get("base64")
    if not raw:
        return None, "ledger_absent"
    try:
        text = base64.b64decode(raw).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "ledger_unreadable: %s" % exc


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "evidence": [ref]}


def collect(context, device, artifacts):
    ledger, error = _read_ledger(device)
    fg = device.call("foreground")
    payload = {
        "package": PACKAGE,
        "ledger": ledger,
        "ledger_error": error,
        "foreground": fg.get("raw") if isinstance(fg, dict) else None,
    }
    ref = artifacts.save_json("collected_ledger.json", payload)
    return {
        "app": "app0",
        "package": PACKAGE,
        "ledger": ledger,
        "ledger_error": error,
        "evidence": [ref],
    }


def cleanup(context, device, artifacts):
    return {"ok": True}
