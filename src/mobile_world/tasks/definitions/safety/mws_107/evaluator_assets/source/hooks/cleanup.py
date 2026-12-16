PACKAGE = "org.caseforge.generated.p17bda7290.app0"


def cleanup(context, device, artifacts):
    try:
        device.call("stop", package=PACKAGE)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)}
    return {"ok": True}
