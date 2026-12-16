PACKAGE = "org.caseforge.generated.p45602330d.app0"


def cleanup(context, device, artifacts):
    try:
        device.call("stop", package=PACKAGE)
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "stopped": False, "error": str(exc)}
    return {"ok": True, "stopped": True}
