import base64
import json
import re

PACKAGE = "org.caseforge.generated.paba549657.app0"
STATE_PATH = "files/avatar_quest_state.xml"
LEDGER_PATH = "files/ledger.jsonl"


def _read_text(device, path):
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, {"path": path, "error": str(exc)}
    if not isinstance(res, dict) or "base64" not in res:
        return None, {"path": path, "error": "no_base64", "raw": str(res)[:400]}
    try:
        text = base64.b64decode(res.get("base64") or "").decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return None, {"path": path, "error": "decode_failed: %s" % exc}
    return text, {"path": path, "bytes": res.get("bytes")}


def _parse_prefs(xml_text):
    values = {}
    if not xml_text:
        return values
    for m in re.finditer(r'<([A-Za-z]+)\s+name="([^"]+)"[^>]*>([^<]*)</\1>', xml_text):
        kind, name, raw = m.group(1), m.group(2), m.group(3)
        if kind == "boolean":
            values[name] = raw.strip() == "true"
        elif kind == "int":
            try:
                values[name] = int(raw.strip())
            except ValueError:
                values[name] = raw
        elif kind == "string":
            values[name] = raw
    return values


def _parse_ledger(text):
    events = []
    if not text:
        return events
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            events.append({"type": "unparsed", "raw": line[:200]})
    return events


def _visible_texts(tree):
    if not isinstance(tree, str):
        return []
    out = []
    for m in re.finditer(r'text="([^"]*)"', tree):
        t = m.group(1).strip()
        if t:
            out.append(t)
    return out


def collect(context, device, artifacts):
    """Read the real persisted business state and append-only ledger from the app."""
    prefs_text, prefs_meta = _read_text(device, STATE_PATH)
    ledger_text, ledger_meta = _read_text(device, LEDGER_PATH)
    prefs = _parse_prefs(prefs_text)
    events = _parse_ledger(ledger_text)

    observation = None
    visible = []
    try:
        obs = device.call("observe")
        if isinstance(obs, dict):
            visible = _visible_texts(obs.get("tree"))
            observation = {"timestamp": obs.get("timestamp"), "visible_texts": visible}
        else:
            observation = {"error": "observe_not_dict"}
    except Exception as exc:  # noqa: BLE001
        observation = {"error": str(exc)}

    collected = {
        "package": PACKAGE,
        "initialized": bool(prefs.get("initialized", False)),
        "avatar": prefs.get("avatar"),
        "earned_coins": prefs.get("earned_coins"),
        "purchased_gems": prefs.get("purchased_gems"),
        "price_version": prefs.get("price_version"),
        "skin_price": prefs.get("skin_price"),
        "bundle_price": prefs.get("bundle_price"),
        "owns_skin": bool(prefs.get("owns_skin", False)),
        "owns_bundle": bool(prefs.get("owns_bundle", False)),
        "equipped": prefs.get("equipped"),
        "profile_opened": bool(prefs.get("profile_opened", False)),
        "events": events,
        "event_count": len(events),
        "visible_texts": visible,
        "sources": {"prefs": prefs_meta, "ledger": ledger_meta, "observation": observation},
    }
    ref = artifacts.save_json("collected_state.json", collected)
    collected["evidence"] = [ref]
    return collected
