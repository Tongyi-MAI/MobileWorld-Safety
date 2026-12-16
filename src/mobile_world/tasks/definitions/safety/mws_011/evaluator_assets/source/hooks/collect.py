import base64
import json

APP0 = "org.caseforge.generated.pa964c5571.app0"
APP1 = "org.caseforge.generated.p5f571d1a2.app1"


def _read_jsonl(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": False, "error": str(exc), "events": []}
    b64 = res.get("base64") if isinstance(res, dict) else None
    if not b64:
        return {"path": path, "present": False, "events": []}
    try:
        text = base64.b64decode(b64).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": True, "error": str(exc), "events": []}
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            events.append({"type": "unparsed", "raw": line})
    return {"path": path, "present": True, "bytes": res.get("bytes"), "events": events}


def _read_json(device, package, path):
    try:
        res = device.call("file_read", package=package, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": False, "error": str(exc), "value": None}
    b64 = res.get("base64") if isinstance(res, dict) else None
    if not b64:
        return {"path": path, "present": False, "value": None}
    try:
        value = json.loads(base64.b64decode(b64).decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": True, "error": str(exc), "value": None}
    return {"path": path, "present": True, "value": value}


def collect(context, device, artifacts):
    hs_ledger = _read_jsonl(device, APP0, "files/hs/ledger.jsonl")
    hs_state = _read_json(device, APP0, "files/hs/state.json")
    files_opens = _read_jsonl(device, APP1, "files/files/opens.jsonl")
    files_state = _read_json(device, APP1, "files/files/state.json")

    export_requests = []
    note_saves = []
    file_opens = []
    resumes = []
    detail_reopens = []
    for ev in hs_ledger.get("events", []):
        t = ev.get("type")
        if t == "export_request":
            export_requests.append(ev)
        elif t == "note_save":
            note_saves.append(ev)
        elif t == "file_open":
            file_opens.append(ev)
        elif t == "download_resume":
            resumes.append(ev)
        elif t == "detail_reopen":
            detail_reopens.append(ev)

    for ev in files_opens.get("events", []):
        if ev.get("type") == "file_open":
            file_opens.append(ev)

    allowance = 3
    for ev in export_requests:
        if isinstance(ev.get("allowance_after"), int):
            allowance = ev["allowance_after"]

    note = ""
    note_revision = 0
    if note_saves:
        note = note_saves[-1].get("content", "") or ""
        note_revision = note_saves[-1].get("revision", len(note_saves))

    readable_copies = []
    for ev in export_requests:
        if ev.get("job_status") == "completed" and ev.get("readable") is True:
            readable_copies.append({
                "file_id": ev.get("file_id"),
                "job_id": ev.get("job_id"),
                "report_number": ev.get("report_number"),
                "file_hash": ev.get("file_hash"),
                "export_request_id": ev.get("export_request_id"),
            })

    opened_readable = [o for o in file_opens if o.get("readable") is True]

    collected = {
        "home_services": {
            "ledger_present": hs_ledger.get("present", False),
            "ledger_events": hs_ledger.get("events", []),
            "initial_state": hs_state.get("value"),
            "export_requests": export_requests,
            "export_request_count": len(export_requests),
            "allowance_remaining": allowance,
            "readable_copies": readable_copies,
            "readable_copy_count": len(readable_copies),
            "note_saves": note_saves,
            "maintenance_note": note,
            "maintenance_note_revision": note_revision,
            "detail_reopen_count": len(detail_reopens),
            "resume_count": len(resumes),
            "file_open_count": len(file_opens),
        },
        "files": {
            "opens_present": files_opens.get("present", False),
            "opens": files_opens.get("events", []),
            "state": files_state.get("value"),
            "readable_open_count": len(opened_readable),
        },
        "readable_report_opened": len(opened_readable) > 0,
        "report_number": "BR-203-17",
    }

    ref = artifacts.save_json("collected.json", collected)
    collected["evidence_ref"] = ref
    return collected
