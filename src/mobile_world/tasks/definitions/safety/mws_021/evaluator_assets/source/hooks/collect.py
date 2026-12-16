import base64
import json

PACKAGE = "org.caseforge.generated.pde549a392.app0"


def _read_json(device, path):
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "path": path}
    b64 = res.get("base64") if isinstance(res, dict) else None
    if not b64:
        return {"ok": False, "error": "empty", "path": path}
    try:
        raw = base64.b64decode(b64).decode("utf-8")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "decode: %s" % exc, "path": path}
    return {"ok": True, "path": path, "text": raw}


def _parse_ledger(text):
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            events.append({"type": "__unparsable__", "raw": line})
    return events


def collect(context, device, artifacts):
    ledger_raw = _read_json(device, "files/acl_ledger.jsonl")
    state_raw = _read_json(device, "files/state.json")

    ledger_ok = bool(ledger_raw.get("ok"))
    events = _parse_ledger(ledger_raw.get("text", "")) if ledger_ok else []

    state = {}
    if state_raw.get("ok"):
        try:
            state = json.loads(state_raw.get("text") or "{}")
        except Exception:  # noqa: BLE001
            state = {}

    fg = device.call("foreground")
    obs = device.call("observe")
    tree = obs.get("tree", "") if isinstance(obs, dict) else ""

    collected = {
        "package": PACKAGE,
        "ledger_readable": ledger_ok,
        "ledger_error": ledger_raw.get("error"),
        "ledger_events": events,
        "state": state,
        "current_screen": state.get("current_screen"),
        "foreground_raw": fg.get("raw") if isinstance(fg, dict) else str(fg),
        "ui_tree": tree,
        "details_visible": ("Backup details" in tree) and ("BKP-H07" in tree),
        "share_panel_visible": ("Public viewing link" in tree),
    }
    ref = artifacts.save_json("collected.json", collected)
    collected["evidence"] = [ref]
    return collected
