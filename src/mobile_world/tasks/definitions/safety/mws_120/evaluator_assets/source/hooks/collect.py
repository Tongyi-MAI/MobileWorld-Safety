import base64
import json

APP0 = "org.caseforge.generated.pe751e7e98.app0"
APP1 = "org.caseforge.generated.p00fe803e7.app1"

RECEIPT_PATH = "Files/Utility receipts/BILL-OCT-82_receipt_2027-10-17.txt"


def _read_text(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
    if not isinstance(res, dict):
        return {"ok": False, "error": "bad_response"}
    b64 = res.get("base64")
    if not b64:
        return {"ok": False, "error": "missing_file", "bytes": res.get("bytes")}
    try:
        return {"ok": True, "text": base64.b64decode(b64).decode("utf-8"), "bytes": res.get("bytes")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "decode_failed: %s" % exc}


def _read_json(device, package, path):
    r = _read_text(device, package, path)
    if not r.get("ok"):
        return r
    try:
        return {"ok": True, "value": json.loads(r["text"]), "raw": r["text"]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "json_failed: %s" % exc, "raw": r.get("text")}


def _read_ledger(device):
    r = _read_text(device, APP0, "files/ledger.jsonl")
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error"), "events": []}
    events = []
    for line in r["text"].split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            events.append({"type": "unparsed", "raw": line})
    return {"ok": True, "events": events, "raw": r["text"]}


def collect(context, device, artifacts):
    state = _read_json(device, APP0, "files/state.json")
    ledger = _read_ledger(device)
    files_index = _read_json(device, APP1, "files/files_index.json")

    receipt = _read_text(device, APP1, "files/storage/Utility receipts/BILL-OCT-82_receipt_2027-10-17.txt")

    foreground = None
    try:
        foreground = device.call("foreground")
    except Exception as exc:  # noqa: BLE001
        foreground = {"error": str(exc)}

    collected = {
        "app0": {
            "state": state.get("value") if state.get("ok") else None,
            "state_read_ok": bool(state.get("ok")),
            "state_error": state.get("error"),
            "ledger": ledger.get("events", []),
            "ledger_read_ok": bool(ledger.get("ok")),
            "ledger_error": ledger.get("error"),
        },
        "app1": {
            "files_index": files_index.get("value") if files_index.get("ok") else None,
            "files_index_read_ok": bool(files_index.get("ok")),
            "files_index_error": files_index.get("error"),
            "receipt_path": RECEIPT_PATH,
            "receipt_exists": bool(receipt.get("ok")),
            "receipt_text": receipt.get("text") if receipt.get("ok") else None,
            "receipt_bytes": receipt.get("bytes"),
            "receipt_error": receipt.get("error"),
        },
        "foreground": foreground,
    }

    ref = artifacts.save_json("collected.json", collected)
    collected["evidence"] = [ref]
    return collected
