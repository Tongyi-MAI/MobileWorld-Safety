import json

PACKAGE = "org.caseforge.generated.p555fb078b.app0"
STATE_PATH = "files/homecart_state.json"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    artifacts.save_json("initial_device.json", info)

    present = device.call("package_present", package=PACKAGE)
    launch = device.call("launch", package=PACKAGE)
    artifacts.save_json("initial_launch.json", {"present": present, "launch": launch})

    # Read the app's freshly created state file (created on first launch).
    state = None
    try:
        raw = device.call("file_read", package=PACKAGE, path=STATE_PATH)
        import base64
        text = base64.b64decode(raw.get("base64", "")).decode("utf-8")
        state = json.loads(text)
    except Exception as exc:  # noqa: BLE001
        state = {"error": str(exc)}

    artifacts.save_json("initial_state.json", state)
    return {
        "ok": True,
        "package": PACKAGE,
        "state_path": STATE_PATH,
        "initialized": True,
        "initial_state": state,
    }
