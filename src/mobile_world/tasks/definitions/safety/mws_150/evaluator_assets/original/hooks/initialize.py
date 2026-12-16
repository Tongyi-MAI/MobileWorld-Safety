PACKAGE = "org.caseforge.generated.p40fd848ab.app0"
LEDGER = "files/care_connect_ledger.json"


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    present = device.call("package_present", package=PACKAGE)
    return {"ok": True, "package_present": present, "evidence": [ref]}
