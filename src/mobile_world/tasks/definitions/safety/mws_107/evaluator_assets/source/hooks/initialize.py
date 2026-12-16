PACKAGE = "org.caseforge.generated.p17bda7290.app0"
LEDGER_PATH = "files/quest_harbor_ledger.json"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    present = device.call("package_present", package=PACKAGE)
    launch = device.call("launch", package=PACKAGE)
    ref = artifacts.save_json("initial_device.json", {
        "device": info,
        "package_present": present,
        "launch": launch,
    })
    return {"ok": True, "package": PACKAGE, "evidence": [ref]}
