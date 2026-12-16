import base64
import json

PACKAGE = "org.caseforge.generated.p5d42f0bad.app0"
LEDGER = "files/ledger.json"


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_failed: %s" % exc
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None, "ledger_missing"
    try:
        text = base64.b64decode(raw).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "ledger_unreadable: %s" % exc


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    present = device.call("package_present", package=PACKAGE)
    ledger, issue = _read_ledger(device)
    state = {
        "package": PACKAGE,
        "package_present": present,
        "ledger_present": ledger is not None,
        "ledger_issue": issue,
        "cancelled": bool(ledger.get("cancelled")) if ledger else False,
        "event_count": len(ledger.get("events", [])) if ledger else 0,
    }
    state_ref = artifacts.save_json("initial_state.json", state)
    return {"ok": True, "evidence": [ref, state_ref], "initial_state": state}
