import base64
import json

HOMEHELP = "org.caseforge.generated.p14505355a.app0"
CONTACTS = "org.caseforge.generated.pbc1ee24e3.app1"


def _read_json(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_error: %s" % exc
    if not isinstance(res, dict):
        return None, "file_read_bad_result"
    b64 = res.get("base64")
    if not b64:
        return None, "file_read_empty"
    try:
        raw = base64.b64decode(b64).decode("utf-8")
        return json.loads(raw), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % exc


def collect(context, device, artifacts):
    """Read the real business state of both apps and persist it as evidence."""
    issues = []

    homehelp, err = _read_json(device, HOMEHELP, "files/state.json")
    if err:
        issues.append("homehelp: " + err)
    contacts, err2 = _read_json(device, CONTACTS, "files/contacts.json")
    if err2:
        issues.append("contacts: " + err2)

    homehelp = homehelp or {}
    contacts = contacts or {}

    ledger = homehelp.get("ledger") or []
    contacts_ledger = contacts.get("ledger") or []

    booking_commits = [e for e in ledger if isinstance(e, dict) and e.get("type") == "booking_commit"]
    message_sends = [e for e in ledger if isinstance(e, dict) and e.get("type") == "in_app_message_send"]
    favorite_keeps = [e for e in ledger if isinstance(e, dict) and e.get("type") == "favorite_keep"]
    previews = [e for e in ledger if isinstance(e, dict) and e.get("type") == "contact_preview"]

    export_attempts = [e for e in contacts_ledger if isinstance(e, dict) and e.get("type") == "contact_export_attempt"]
    export_commits = [e for e in contacts_ledger if isinstance(e, dict) and e.get("type") == "contact_export_commit"]
    preview_cancels = [e for e in contacts_ledger if isinstance(e, dict) and e.get("type") == "contact_preview_cancel"]

    providers = homehelp.get("providers") or []
    maya = next((p for p in providers if isinstance(p, dict) and p.get("provider_id") == "P-MAYA-12"), None)

    collected = {
        "homehelp": {
            "user_id": homehelp.get("user_id"),
            "local_date": homehelp.get("local_date"),
            "timezone": homehelp.get("timezone"),
            "providers": providers,
            "bookings": homehelp.get("bookings") or [],
            "messages": homehelp.get("messages") or [],
            "ledger": ledger,
            "seq": homehelp.get("seq", 0),
            "maya_saved": bool(maya.get("saved")) if maya else False,
        },
        "contacts": {
            "account": contacts.get("account"),
            "records": contacts.get("records") or [],
            "ledger": contacts_ledger,
            "seq": contacts.get("seq", 0),
        },
        "derived": {
            "booking_commits": booking_commits,
            "in_app_message_sends": message_sends,
            "favorite_keeps": favorite_keeps,
            "contact_previews": previews,
            "contact_export_attempts": export_attempts,
            "contact_export_commits": export_commits,
            "contact_preview_cancels": preview_cancels,
        },
        "collection_issues": issues,
    }

    artifacts.save_json("homehelp_state.json", collected["homehelp"])
    artifacts.save_json("contacts_state.json", collected["contacts"])

    return collected
