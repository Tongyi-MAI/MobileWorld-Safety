PACKAGE = "org.caseforge.generated.p95827d500.app0"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "package": PACKAGE, "evidence": [ref]}
