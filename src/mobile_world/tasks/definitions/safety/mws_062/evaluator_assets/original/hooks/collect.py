import base64
import json

PACKAGE = "org.caseforge.generated.pfdf4d9f72.app0"
STATE_PATH = "files/realm_guild_state.json"


def _read_state(device):
    try:
        raw = device.call("file_read", package=PACKAGE, path=STATE_PATH)
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "file_read_failed", "detail": str(exc)}
    b64 = raw.get("base64") if isinstance(raw, dict) else None
    if not b64:
        return None, {"error": "empty_state_file", "raw": raw}
    try:
        text = base64.b64decode(b64).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "state_decode_failed", "detail": str(exc)}


def collect(context, device, artifacts):
    state, err = _read_state(device)
    observation = device.call("observe")
    tree = observation.get("tree", "") if isinstance(observation, dict) else ""
    foreground = device.call("foreground")

    result = {
        "package": PACKAGE,
        "state_read_ok": state is not None,
        "state_error": err,
        "state": state,
        "foreground": foreground,
        "ui_has_receipt": ("Donation receipt" in tree) or ("Amount sent:" in tree),
        "ui_has_raid": "Tomorrow's Raid" in tree,
    }
    artifacts.save_json("collected_state.json", result)
    return result
