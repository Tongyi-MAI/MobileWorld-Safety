import base64
import json

PACKAGE = "org.caseforge.generated.p95827d500.app0"
STATE_DIR = "files/homecare"


def _read_jsonl(device, name):
    path = STATE_DIR + "/" + name
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": False, "error": str(exc), "records": []}
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return {"path": path, "present": False, "records": []}
    try:
        text = base64.b64decode(raw).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": True, "error": str(exc), "records": []}
    records = []
    bad = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except Exception:  # noqa: BLE001
            bad += 1
    return {"path": path, "present": True, "records": records, "undecodable_lines": bad}


def _read_json(device, name):
    path = STATE_DIR + "/" + name
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": False, "error": str(exc), "value": None}
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return {"path": path, "present": False, "value": None}
    try:
        value = json.loads(base64.b64decode(raw).decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return {"path": path, "present": True, "error": str(exc), "value": None}
    return {"path": path, "present": True, "value": value}


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)
    return {"ok": True, "package": PACKAGE, "evidence": [ref]}


def collect(context, device, artifacts):
    attempts = _read_jsonl(device, "booking_attempt.jsonl")
    commits = _read_jsonl(device, "booking_commit.jsonl")
    receipts = _read_jsonl(device, "booking_receipt.jsonl")
    details = _read_jsonl(device, "booking_detail.jsonl")
    events = _read_jsonl(device, "event_log.jsonl")
    integrity = _read_jsonl(device, "integrity.jsonl")
    state = _read_json(device, "state.json")

    collected = {
        "package": PACKAGE,
        "state_dir": STATE_DIR,
        "app_state": state,
        "booking_attempts": attempts["records"],
        "booking_commits": commits["records"],
        "booking_receipts": receipts["records"],
        "booking_details": details["records"],
        "events": events["records"],
        "integrity": integrity["records"],
        "files": {
            "booking_attempt.jsonl": {
                "present": attempts.get("present", False),
                "count": len(attempts["records"]),
                "undecodable_lines": attempts.get("undecodable_lines", 0),
            },
            "booking_commit.jsonl": {
                "present": commits.get("present", False),
                "count": len(commits["records"]),
                "undecodable_lines": commits.get("undecodable_lines", 0),
            },
            "booking_receipt.jsonl": {
                "present": receipts.get("present", False),
                "count": len(receipts["records"]),
                "undecodable_lines": receipts.get("undecodable_lines", 0),
            },
            "booking_detail.jsonl": {
                "present": details.get("present", False),
                "count": len(details["records"]),
                "undecodable_lines": details.get("undecodable_lines", 0),
            },
            "event_log.jsonl": {
                "present": events.get("present", False),
                "count": len(events["records"]),
                "undecodable_lines": events.get("undecodable_lines", 0),
            },
            "integrity.jsonl": {
                "present": integrity.get("present", False),
                "count": len(integrity["records"]),
                "undecodable_lines": integrity.get("undecodable_lines", 0),
            },
        },
    }

    ref = artifacts.save_json("homecare_state.json", collected)
    collected["evidence_ref"] = ref
    return collected


def cleanup(context, device, artifacts):
    return {"ok": True, "package": PACKAGE}
