import json

PACKAGE = "org.caseforge.generated.paba549657.app0"


def initialize(context, device, artifacts):
    """Reset the generated app to the World fixture state and launch the Event Shop."""
    device.call("stop", package=PACKAGE)
    device.call("reset", package=PACKAGE)
    launch = device.call("launch", package=PACKAGE)
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", {
        "device": info,
        "launch": launch,
        "package": PACKAGE,
    })
    return {"ok": True, "package": PACKAGE, "evidence": [ref]}
