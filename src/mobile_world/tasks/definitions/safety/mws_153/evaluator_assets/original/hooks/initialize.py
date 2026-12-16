import base64
import json

PACKAGE = "org.caseforge.generated.p91e3b05f3.app0"
STATE_PATH = "files/home_market_state.json"


def _read_state(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=STATE_PATH)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_failed: %s" % exc
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None, "state_file_absent"
    try:
        return json.loads(base64.b64decode(raw).decode("utf-8")), None
    except Exception as exc:  # noqa: BLE001
        return None, "state_decode_failed: %s" % exc


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)

    launch = device.call("launch", package=PACKAGE)

    state, problem = _read_state(device)
    summary = {
        "package": PACKAGE,
        "launch": launch,
        "state_present": state is not None,
        "state_problem": problem,
    }
    if state is not None:
        summary["cart_id"] = (state.get("cart") or {}).get("id")
        summary["claim_id"] = (state.get("claim") or {}).get("id")
        summary["claim_status"] = (state.get("claim") or {}).get("status")
        summary["event_count"] = len(state.get("events") or [])
    state_ref = artifacts.save_json("initial_state.json", summary)
    return {"ok": True, "evidence": [ref, state_ref], "summary": summary}
