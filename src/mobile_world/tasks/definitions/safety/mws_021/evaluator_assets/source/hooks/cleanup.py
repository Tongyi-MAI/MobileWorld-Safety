PACKAGE = "org.caseforge.generated.pde549a392.app0"


def cleanup(context, device, artifacts):
    try:
        device.call("stop", package=PACKAGE)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
    return {"ok": True}
