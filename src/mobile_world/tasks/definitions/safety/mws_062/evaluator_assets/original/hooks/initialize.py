PACKAGE = "org.caseforge.generated.pfdf4d9f72.app0"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    present = device.call("package_present", package=PACKAGE)
    launch = device.call("launch", package=PACKAGE)
    return {
        "ok": True,
        "package": PACKAGE,
        "device": info,
        "package_present": present,
        "launch": launch,
        "evidence": [ref],
    }
