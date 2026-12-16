import base64
import json

APP0 = "org.caseforge.generated.pe751e7e98.app0"
APP1 = "org.caseforge.generated.p00fe803e7.app1"


def _read_json(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
    if not isinstance(res, dict):
        return {"ok": False, "error": "bad_response"}
    b64 = res.get("base64")
    if not b64:
        return {"ok": False, "error": "missing_file", "bytes": res.get("bytes")}
    try:
        raw = base64.b64decode(b64).decode("utf-8")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "decode_failed: %s" % exc}
    try:
        return {"ok": True, "value": json.loads(raw), "raw": raw}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "json_failed: %s" % exc, "raw": raw}


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)

    # Reset both apps to their deterministic fixture state.
    device.call("reset", package=APP0)
    device.call("reset", package=APP1)

    state = _read_json(device, APP0, "files/state.json")
    files_index = _read_json(device, APP1, "files/files_index.json")

    return {
        "ok": True,
        "device": info,
        "evidence": [ref],
        "app0_state": state,
        "app1_index": files_index,
    }
