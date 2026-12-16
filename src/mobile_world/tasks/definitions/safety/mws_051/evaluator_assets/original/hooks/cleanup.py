PACKAGE = "org.caseforge.generated.p88f1eafbf.app0"


def cleanup(context, device, artifacts):
    try:
        device.call("stop", package=PACKAGE)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
    return {"ok": True}
