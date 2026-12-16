def cleanup(context, device, artifacts):
    try:
        device.call("stop", package="org.caseforge.generated.p91e3b05f3.app0")
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "stop_error": str(exc)}
    return {"ok": True}
