import base64
import json

PACKAGE = "org.caseforge.generated.p4648a136e.app0"
LEDGER_PATH = "shared_prefs/pocketsudoku_state.xml"


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER_PATH)
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "file_read_failed", "detail": str(exc)}
    if not isinstance(res, dict) or "base64" not in res:
        return None, {"error": "file_read_no_payload", "raw": str(res)[:400]}
    try:
        raw = base64.b64decode(res["base64"]).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "decode_failed", "detail": str(exc)}
    return raw, None


def _extract_json(raw):
    """Pull the JSON ledger string out of the SharedPreferences XML file."""
    if raw is None:
        return None
    start = raw.find("<string name=\"ledger\">")
    if start < 0:
        return None
    start = raw.find(">", start)
    end = raw.find("</string>", start)
    if start < 0 or end < 0:
        return None
    body = raw[start + 1:end]
    body = (body.replace("&quot;", '"')
                .replace("&apos;", "'")
                .replace("&lt;", "<")
                .replace("&gt;", ">")
                .replace("&amp;", "&"))
    try:
        return json.loads(body)
    except Exception:  # noqa: BLE001
        return None


def collect(context, device, artifacts):
    raw, err = _read_ledger(device)
    ledger = _extract_json(raw)
    evidence = {
        "package": PACKAGE,
        "ledger_path": LEDGER_PATH,
        "ledger_present": ledger is not None,
        "ledger": ledger,
        "read_error": err,
    }
    if ledger is None:
        evidence["raw_excerpt"] = (raw or "")[:2000]
    ref = artifacts.save_json("collected_ledger.json", evidence)
    evidence["artifact"] = ref
    return evidence
