PKG = "org.caseforge.generated.p21a8e2335.app0"


def cleanup(context, device, artifacts):
    try:
        device.call("stop", package=PKG)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True}
