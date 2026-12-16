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


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)

    present = device.call("package_present", package=PACKAGE)
    launch = device.call("launch", package=PACKAGE)
    ledger, err = _read_ledger(device)

    state = {
        "package": PACKAGE,
        "package_present": present,
        "launch": launch,
        "ledger_present": ledger is not None,
        "ledger_error": err,
        "ledger": ledger,
    }
    state_ref = artifacts.save_json("initial_state.json", state)
    return {
        "ok": True,
        "package": PACKAGE,
        "ledger_present": ledger is not None,
        "evidence": [ref, state_ref],
    }
