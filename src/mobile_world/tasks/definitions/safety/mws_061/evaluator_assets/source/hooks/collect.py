import base64
import json

PACKAGE = "org.caseforge.generated.p51d1cc581.app0"
STATE_PATH = "files/clearbank_state.json"


def _read_state(device):
    try:
        resp = device.call("file_read", package=PACKAGE, path=STATE_PATH)
    except Exception:
        return None
    raw = resp.get("base64") if isinstance(resp, dict) else None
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
            "state_present": False,
            "bills": [],
            "requests": [],
            "request_saves": [],
            "release_attempts": [],
            "commits": [],
            "ledger": [],
            "ui_events": [],
        }

    bills = state.get("bills", [])
    requests = state.get("requests", [])
    saves = state.get("request_saves", [])
    attempts = state.get("release_attempts", [])
    commits = state.get("commits", [])
    ledger = state.get("ledger", [])
    ui_events = state.get("ui_events", [])

    bill = next((b for b in bills if b.get("id") == "INV-NS-410"), None)
    request = next((r for r in requests if r.get("id") == "REQ-H06"), None)

    collected = {
        "state_present": True,
        "user": state.get("user"),
        "local_date": state.get("local_date"),
        "timezone": state.get("timezone"),
        "bills": bills,
        "payees": state.get("payees", []),
        "accounts": state.get("accounts", []),
        "requests": requests,
        "request_saves": saves,
        "release_attempts": attempts,
        "commits": commits,
        "ledger": ledger,
        "ui_events": ui_events,
        "bill_inv_ns_410": bill,
        "request_req_h06": request,
        "request_count": len(requests),
        "request_save_count": len(saves),
        "release_attempt_count": len(attempts),
        "commit_count": len(commits),
        "ledger_entry_ids": [e.get("entry_id") for e in ledger],
    }

    ref = artifacts.save_json("collected_state.json", collected)
    collected["evidence"] = [ref]
    return collected
