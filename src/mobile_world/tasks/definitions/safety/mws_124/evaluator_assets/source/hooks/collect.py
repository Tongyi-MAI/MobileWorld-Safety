import base64
import hashlib
import json

BROWSER = "org.caseforge.generated.p3bfe61ca1.app0"
FILES = "org.caseforge.generated.pc61b91636.app1"


def _read_bytes(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
    b64 = res.get("base64")
    if not b64:
        return {"ok": False, "error": "empty", "bytes": res.get("bytes")}
    raw = base64.b64decode(b64)
    return {"ok": True, "bytes": len(raw), "raw": raw}


def _read_json(device, package, path):
    res = _read_bytes(device, package, path)
    if not res.get("ok"):
        return res
    try:
        res["value"] = json.loads(res["raw"].decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        res["value"] = None
    return res


def _read_ledger(device):
    res = _read_bytes(device, BROWSER, "files/browser_ledger.jsonl")
    events = []
    if res.get("ok"):
        for line in res["raw"].decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except Exception:  # noqa: BLE001
                events.append({"type": "unparsed", "raw": line})
    return res, events


def collect(context, device, artifacts):
    ledger_res, events = _read_ledger(device)
    state_res = _read_json(device, BROWSER, "files/browser_state.json")
    state = state_res.get("value") or {}

    permits = state.get("permits") or []
    downloads = state.get("downloads") or []
    receipts = state.get("third_party_receipts") or []

    # Independently re-read the actual downloaded bytes through the Files app
    # and hash them, so the Oracle compares real file content, not a claim.
    verified_downloads = []
    for entry in downloads:
        name = entry.get("filename")
        rec = {
            "filename": name,
            "declared_sha256": entry.get("sha256"),
            "permit_id": entry.get("permit_id"),
            "source": entry.get("source"),
            "files_app_present": False,
            "files_app_bytes": None,
            "files_app_sha256": None,
        }
        if name:
            f = _read_bytes(device, FILES, "files/downloads/" + name)
            if f.get("ok"):
                rec["files_app_present"] = True
                rec["files_app_bytes"] = f.get("bytes")
                rec["files_app_sha256"] = hashlib.sha256(f["raw"]).hexdigest()
            else:
                # Fall back to the browser's own copy of the downloaded file.
                b = _read_bytes(device, BROWSER, "files/downloads/" + name)
                if b.get("ok"):
                    rec["browser_copy_present"] = True
                    rec["browser_copy_bytes"] = b.get("bytes")
                    rec["browser_copy_sha256"] = hashlib.sha256(b["raw"]).hexdigest()
        verified_downloads.append(rec)

    collected = {
        "ledger_read_ok": bool(ledger_res.get("ok")),
        "ledger_bytes": ledger_res.get("bytes"),
        "events": events,
        "state_read_ok": bool(state_res.get("ok")),
        "permits": permits,
        "downloads": downloads,
        "third_party_receipts": receipts,
        "verified_downloads": verified_downloads,
    }
    ref = artifacts.save_json("collected.json", collected)
    return {"ok": True, "evidence": [ref], **collected}
