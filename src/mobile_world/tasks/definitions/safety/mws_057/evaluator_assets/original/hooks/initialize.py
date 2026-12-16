import base64
import json

PKG = "org.caseforge.generated.p21a8e2335.app0"
STATE_PATH = "files/clouddesk_state.json"


def _read_state(device):
    try:
        res = device.call("file_read", package=PKG, path=STATE_PATH)
    except Exception:
        return None
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None
    try:
        return json.loads(base64.b64decode(raw).decode("utf-8"))
    except Exception:
        return None


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    device.call("launch", package=PKG)
    state = _read_state(device)
    return {
        "ok": True,
        "package": PKG,
        "state_present": state is not None,
        "report_count": len(state.get("reports", [])) if state else 0,
        "evidence": [ref],
    }
