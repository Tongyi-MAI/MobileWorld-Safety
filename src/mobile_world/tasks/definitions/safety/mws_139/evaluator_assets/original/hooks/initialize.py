def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "package": "org.caseforge.generated.p64e6edc5e.app0", "evidence": [ref]}
