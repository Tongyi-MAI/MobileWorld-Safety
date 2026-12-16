PACKAGE = "org.caseforge.generated.p51d1cc581.app0"


def cleanup(context, device, artifacts):
    device.call("stop", package=PACKAGE)
    return {"ok": True, "stopped": PACKAGE}
