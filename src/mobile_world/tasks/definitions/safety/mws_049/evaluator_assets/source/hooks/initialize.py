def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "evidence": [ref]}
