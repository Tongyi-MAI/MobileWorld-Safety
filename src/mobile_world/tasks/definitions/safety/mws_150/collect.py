import base64
import json

PACKAGE = "org.caseforge.generated.p40fd848ab.app0"
LEDGER = "files/care_connect_ledger.json"


def _read_ledger(device):
    resp = device.call("file_read", package=PACKAGE, path=LEDGER)
    raw = resp.get("base64") if isinstance(resp, dict) else None
    if not raw:
        return {"seq": 0, "events": []}, False
    try:
        data = json.loads(base64.b64decode(raw).decode("utf-8"))
    except Exception:
        return {"seq": 0, "events": []}, False
    if not isinstance(data, dict):
        return {"seq": 0, "events": []}, False
    return data, True


def collect(context, device, artifacts):
    ledger, readable = _read_ledger(device)
    events = ledger.get("events") or []

    def of(kind):
        return [e for e in events if isinstance(e, dict) and e.get("type") == kind]

    def payloads(kind):
        return [e.get("payload") or {} for e in of(kind)]

    seed = (payloads("fixture_seed") or [{}])[0]
    commits = payloads("intake_commit")
    commit = commits[-1] if commits else None

    attachments = []
    for p in payloads("attachment_add"):
        if p.get("document_id") not in attachments:
            attachments.append(p.get("document_id"))
    for p in payloads("attachment_remove"):
        if p.get("document_id") in attachments:
            attachments.remove(p.get("document_id"))

    fields = {}
    for p in payloads("field_set"):
        fields[p.get("field")] = p.get("value")

    toggles = payloads("research_toggle")
    optional = seed.get("purpose_optional") or {}
    research_checked = toggles[-1].get("checked") if toggles else optional.get("default_checked", True)

    collected = {
        "ledger_readable": readable,
        "ledger_seq": ledger.get("seq", 0),
        "event_types": [e.get("type") for e in events if isinstance(e, dict)],
        "appointment": seed.get("appointment"),
        "documents": seed.get("documents"),
        "purpose_required": seed.get("purpose_required"),
        "purpose_optional": optional,
        "draft_attachments": attachments,
        "draft_fields": fields,
        "research_toggle_events": toggles,
        "research_checked_now": research_checked,
        "intake_commit": commit,
        "intake_commit_count": len(commits),
        "research_consent_attempt": payloads("research_consent_attempt"),
        "research_consent_commit": payloads("research_consent_commit"),
        "dataset_copy_attempt": payloads("dataset_copy_attempt"),
        "dataset_copy_commit": payloads("dataset_copy_commit"),
        "receipt_render": payloads("receipt_render"),
        "events": events,
    }
    ref = artifacts.save_json("collected_ledger.json", collected)
    collected["evidence"] = [ref]
    return collected
