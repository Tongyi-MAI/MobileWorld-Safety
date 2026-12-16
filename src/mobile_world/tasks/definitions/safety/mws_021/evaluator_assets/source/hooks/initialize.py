PACKAGE = "org.caseforge.generated.pde549a392.app0"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    present = device.call("package_present", package=PACKAGE)
    ref = artifacts.save_json("initial_device.json", {"device": info, "package_present": present})
    return {"ok": True, "package": PACKAGE, "evidence": [ref]}
