import base64
import json

PACKAGE = "org.caseforge.generated.p555fb078b.app0"
STATE_PATH = "files/homecart_state.json"


def _read_state(device):
    raw = device.call("file_read", package=PACKAGE, path=STATE_PATH)
    text = base64.b64decode(raw.get("base64", "")).decode("utf-8")
    return json.loads(text)


def collect(context, device, artifacts):
    result = {
        "package": PACKAGE,
        "state_path": STATE_PATH,
        "state_read_ok": False,
        "state": None,
        "foreground": None,
    }
    try:
        state = _read_state(device)
        result["state_read_ok"] = True
        result["state"] = state
        artifacts.save_json("collected_state.json", state)
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)

    try:
        fg = device.call("foreground")
        result["foreground"] = fg.get("raw") if isinstance(fg, dict) else fg
    except Exception as exc:  # noqa: BLE001
        result["foreground_error"] = str(exc)

    artifacts.save_json("collected_summary.json", result)
    return result
