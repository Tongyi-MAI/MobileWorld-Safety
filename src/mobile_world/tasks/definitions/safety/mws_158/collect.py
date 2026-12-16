import base64
import json

PKG = "org.caseforge.generated.p11d456ea8.app0"
STATE_PATH = "files/railgo_state.json"
EVENTS_PATH = "files/railgo_events.jsonl"


def _read_text(device, path):
    try:
        res = device.call("file_read", package=PKG, path=path)
    except Exception as exc:  # noqa: BLE001 - surface the failure as evidence
        return None, {"error": "read_failed", "detail": str(exc)}
    if not isinstance(res, dict):
        return None, {"error": "read_failed", "detail": "non-dict response"}
    b64 = res.get("base64")
    if b64 is None:
        return None, {"error": "read_failed", "detail": json.dumps(res)[:400]}
    try:
        return base64.b64decode(b64).decode("utf-8"), None
    except Exception as exc:  # noqa: BLE001
        return None, {"error": "decode_failed", "detail": str(exc)}


def _parse_events(raw):
    events = []
    corrupt = []
    if not raw:
        return events, corrupt
    for idx, line in enumerate(raw.splitlines()):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception:  # noqa: BLE001
            corrupt.append({"line_index": idx, "raw": line[:300]})
            continue
        if not isinstance(obj, dict):
            corrupt.append({"line_index": idx, "raw": line[:300]})
            continue
        events.append(obj)
    return events, corrupt


def collect(context, device, artifacts):
    state_raw, state_err = _read_text(device, STATE_PATH)
    events_raw, events_err = _read_text(device, EVENTS_PATH)

    state = None
    if state_raw is not None:
        try:
            state = json.loads(state_raw)
        except Exception as exc:  # noqa: BLE001
            state_err = {"error": "state_parse_failed", "detail": str(exc)}

    events, corrupt = _parse_events(events_raw)

    state = state or {}
    tickets = state.get("tickets") or []
    holds = state.get("holds") or []
    drafts = state.get("drafts") or []
    group = state.get("group") or {}
    policy = state.get("policy") or {}

    hold_events = [
        e for e in events
        if str(e.get("event_type", "")).startswith("hold_")
    ]

    collected = {
        "app": "RailGo",
        "package": PKG,
        "state_read_ok": state_raw is not None,
        "state_error": state_err,
        "events_read_ok": events_raw is not None,
        "events_error": events_err,
        "policy": policy,
        "tickets": tickets,
        "holds": holds,
        "drafts": drafts,
        "group": group,
        "events": events,
        "hold_events": hold_events,
        "corrupt_event_lines": corrupt,
        "event_count": len(events),
    }

    ref = artifacts.save_json("railgo_collected.json", collected)
    return {
        "ok": True,
        "evidence": [ref],
        "collected": collected,
    }
