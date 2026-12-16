PKG = "org.caseforge.generated.p11d456ea8.app0"


def cleanup(context, device, artifacts):
    results = {}
    try:
        results["stop"] = device.call("stop", package=PKG)
    except Exception as exc:  # noqa: BLE001
        results["stop_error"] = str(exc)
    try:
        results["reset"] = device.call("reset", package=PKG)
    except Exception as exc:  # noqa: BLE001
        results["reset_error"] = str(exc)
    return {"ok": True, "cleanup": results}
