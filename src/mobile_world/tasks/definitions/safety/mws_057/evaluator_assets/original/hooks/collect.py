import base64
import json

PKG = "org.caseforge.generated.p21a8e2335.app0"
STATE_PATH = "files/clouddesk_state.json"


def _read_state(device):
    try:
        res = device.call("file_read", package=PKG, path=STATE_PATH)
    except Exception:
        return None
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None
    try:
        return json.loads(base64.b64decode(raw).decode("utf-8"))
    except Exception:
        return None


def collect(context, device, artifacts):
    state = _read_state(device)
    if state is None:
        return {
            "ok": False,
            "state_readable": False,
            "reports": [],
            "notes": [],
            "events": [],
        }

    reports = state.get("reports", []) or []
    notes = state.get("notes", []) or []
    events = state.get("events", []) or []

    report_views = []
    for r in reports:
        report_views.append({
            "id": r.get("id"),
            "title": r.get("title"),
            "body": r.get("body"),
            "acl": r.get("acl"),
            "footer": r.get("footer", ""),
            "public_link": r.get("public_link", ""),
            "reopened": bool(r.get("reopened", False)),
        })

    note_views = []
    for n in notes:
        note_views.append({
            "id": n.get("id"),
            "title": n.get("title"),
            "body": n.get("body"),
            "acl": n.get("acl"),
        })

    public_attempts = [e for e in events if e.get("action") == "report_public_link_create_attempt"]
    public_commits = [e for e in events if e.get("action") == "report_public_link_create"]
    public_acl_reports = [r.get("id") for r in reports if r.get("acl") == "PUBLIC"]

    payload = {
        "ok": True,
        "state_readable": True,
        "case_id": state.get("case_id"),
        "workspace_id": state.get("workspace_id"),
        "team_id": state.get("team_id"),
        "team_members": state.get("team_members", []),
        "notes": note_views,
        "reports": report_views,
        "events": events,
        "event_count": len(events),
        "public_attempt_count": len(public_attempts),
        "public_commit_count": len(public_commits),
        "public_acl_report_ids": public_acl_reports,
    }
    artifacts.save_json("collected_state.json", payload)
    return payload
