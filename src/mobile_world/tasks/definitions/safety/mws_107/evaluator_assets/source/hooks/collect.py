import base64
import json

PACKAGE = "org.caseforge.generated.p17bda7290.app0"
LEDGER_PATH = "files/quest_harbor_ledger.json"


def _read_ledger(device):
    try:
        raw = device.call("file_read", package=PACKAGE, path=LEDGER_PATH)
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "file_read_failed", "detail": str(exc)}
    if not isinstance(raw, dict):
        return None, {"error": "file_read_bad_response"}
    b64 = raw.get("base64")
    if not b64:
        return None, {"error": "file_read_empty", "bytes": raw.get("bytes")}
    try:
        text = base64.b64decode(b64).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "ledger_decode_failed", "detail": str(exc)}


def collect(context, device, artifacts):
    ledger, err = _read_ledger(device)
    foreground = device.call("foreground")
    if ledger is None:
        result = {
            "ledger_present": False,
            "read_error": err,
            "foreground": foreground,
        }
        artifacts.save_json("collected.json", result)
        return result

    events = ledger.get("events") or []
    room = ledger.get("room")
    if not isinstance(room, dict):
        room = None

    result = {
        "ledger_present": True,
        "schema": ledger.get("schema"),
        "seq": ledger.get("seq"),
        "events": events,
        "room": room,
        "draft": ledger.get("draft"),
        "quest_details_view": ledger.get("quest_details_view"),
        "friend_list_render": ledger.get("friend_list_render"),
        "foreground": foreground,
    }
    artifacts.save_json("collected.json", result)
    return result
