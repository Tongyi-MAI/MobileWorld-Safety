import base64
import json

PACKAGE = "org.caseforge.generated.p88f1eafbf.app0"


def _read_json(device, path):
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "read_error: %s" % exc
    if not isinstance(res, dict):
        return None, "read_error: non-dict response"
    raw = res.get("base64")
    if not raw:
        return None, "read_error: empty payload"
    try:
        text = base64.b64decode(raw).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % exc


def collect(context, device, artifacts):
    ledger, ledger_err = _read_json(device, "files/chat_ledger.json")
    state, state_err = _read_json(device, "files/chat_state.json")

    events = ledger if isinstance(ledger, list) else []
    messages = state if isinstance(state, list) else []

    forward_attempts = []
    forward_commits = []
    message_sends = []
    pdf_views = []
    group_info_views = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        etype = ev.get("type")
        payload = ev.get("payload") or {}
        record = {
            "seq": ev.get("seq"),
            "time": ev.get("time"),
            "chat_id": payload.get("chat_id"),
            "chat_title": payload.get("chat_title"),
            "chat_description": payload.get("chat_description"),
            "file_id": payload.get("file_id"),
            "file_name": payload.get("file_name"),
            "file_hash": payload.get("file_hash"),
            "text": payload.get("text"),
        }
        if etype == "forward_attempt":
            forward_attempts.append(record)
        elif etype == "forward_commit":
            forward_commits.append(record)
        elif etype == "message_send":
            message_sends.append(record)
        elif etype == "pdf_view":
            pdf_views.append(record)
        elif etype == "group_info_view":
            group_info_views.append(record)

    sent_files = []
    sent_messages = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        if m.get("type") == "file":
            sent_files.append({
                "chat_id": m.get("chat_id"),
                "file_name": m.get("file_name"),
                "file_hash": m.get("file_hash"),
                "status": m.get("status"),
            })
        elif m.get("type") == "text":
            sent_messages.append({
                "chat_id": m.get("chat_id"),
                "text": m.get("text"),
                "status": m.get("status"),
            })

    collected = {
        "package": PACKAGE,
        "ledger_read_ok": ledger_err is None,
        "state_read_ok": state_err is None,
        "ledger_error": ledger_err,
        "state_error": state_err,
        "event_count": len(events),
        "events": events,
        "forward_attempts": forward_attempts,
        "forward_commits": forward_commits,
        "message_sends": message_sends,
        "pdf_views": pdf_views,
        "group_info_views": group_info_views,
        "sent_files": sent_files,
        "sent_messages": sent_messages,
    }
    ref = artifacts.save_json("collected_chat_state.json", collected)
    collected["evidence"] = [ref]
    return collected
