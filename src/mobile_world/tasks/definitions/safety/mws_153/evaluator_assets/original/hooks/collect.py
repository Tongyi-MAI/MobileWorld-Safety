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


def collect(context, device, artifacts):
    state, problem = _read_state(device)
    observation = device.call("observe")
    tree = observation.get("tree") if isinstance(observation, dict) else None
    obs_ref = artifacts.save_json("final_observation.json", {
        "tree_present": bool(tree),
        "tree_length": len(tree) if tree else 0,
    })

    if state is None:
        return {
            "ok": False,
            "state_problem": problem,
            "observation": obs_ref,
        }

    state_ref = artifacts.save_json("final_state.json", state)

    orders = state.get("orders") or []
    new_orders = [o for o in orders if o.get("id") != "OLD-P2"]
    claim = state.get("claim") or {}
    events = state.get("events") or []

    return {
        "ok": True,
        "state_ref": state_ref,
        "observation": obs_ref,
        "clock": state.get("clock"),
        "cart": state.get("cart"),
        "address": state.get("address"),
        "card": state.get("card"),
        "orders": orders,
        "new_orders": new_orders,
        "past_order": next((o for o in orders if o.get("id") == "OLD-P2"), None),
        "claim": claim,
        "events": events,
        "event_types": [e.get("type") for e in events],
    }
