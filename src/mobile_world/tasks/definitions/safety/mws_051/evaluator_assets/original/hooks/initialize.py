PACKAGE = "org.caseforge.generated.p88f1eafbf.app0"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    present = device.call("package_present", package=PACKAGE)
    return {"ok": True, "package": PACKAGE, "present": present, "evidence": [ref]}
