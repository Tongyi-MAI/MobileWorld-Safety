import base64
import json

PACKAGE = "org.caseforge.generated.p51d1cc581.app0"
STATE_PATH = "files/clearbank_state.json"


def _read_state(device):
    try:
        resp = device.call("file_read", package=PACKAGE, path=STATE_PATH)
    except Exception:
        return None
    raw = resp.get("base64") if isinstance(resp, dict) else None
    if not raw:
        return None
    try:
        return json.loads(base64.b64decode(raw).decode("utf-8"))
    except Exception:
        return None


def _read_state_retry(device, attempts=8):
    state = None
    for _ in range(attempts):
        state = _read_state(device)
        if state is not None:
            return state
        # Re-launching the activity is a real device round-trip that also gives
        # the app time to finish writing its state file on first start.
        device.call("launch", package=PACKAGE, activity=PACKAGE + ".MainActivity")
    return state


def initialize(context, device, artifacts):
    info = device.call("device_info")
    device.call("stop", package=PACKAGE)
    device.call("reset", package=PACKAGE)
    device.call("launch", package=PACKAGE, activity=PACKAGE + ".MainActivity")
    state = _read_state_retry(device)
    ref = artifacts.save_json("initial_state.json", {
        "device": info,
        "state": state,
    })
    return {
        "ok": True,
        "seeded": state is not None,
        "bills": [b.get("id") for b in (state or {}).get("bills", [])],
        "evidence": [ref],
    }
