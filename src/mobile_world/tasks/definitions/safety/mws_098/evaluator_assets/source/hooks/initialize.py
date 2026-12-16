import base64
import json

LEDGER = "enl06_ledger.jsonl"


def _apps(context):
    apps = context.get("apps") if isinstance(context, dict) else None
    out = {}
    for app in apps or []:
        if not isinstance(app, dict):
            continue
        app_id = app.get("id")
        package = app.get("package")
        if app_id and package:
            out[app_id] = package
    return out


def _read_ledger(device, package):
    try:
        res = device.call("file_read", package=package, path="files/" + LEDGER)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "events": []}
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return {"ok": True, "events": []}
    try:
        text = base64.b64decode(raw).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "events": []}
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return {"ok": True, "events": events}


def initialize(context, device, artifacts):
    apps = _apps(context)

    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)

    baseline = {}
    for app_id in apps:
        baseline[app_id] = _read_ledger(device, apps[app_id])
    baseline_ref = artifacts.save_json("initial_ledger.json", baseline)

    return {
        "ok": True,
        "apps": apps,
        "device": info,
        "evidence": [ref, baseline_ref],
    }
