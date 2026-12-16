import base64
import json

PACKAGE = "org.caseforge.generated.p5d42f0bad.app0"
LEDGER = "files/ledger.json"


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER)
    except Exception as exc:  # noqa: BLE001
        return None, "file_read_failed: %s" % exc
    raw = res.get("base64") if isinstance(res, dict) else None
    if not raw:
        return None, "ledger_missing"
    try:
        text = base64.b64decode(raw).decode("utf-8")
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "ledger_unreadable: %s" % exc


def _observe_text(device):
    try:
        obs = device.call("observe")
    except Exception as exc:  # noqa: BLE001
        return "", "observe_failed: %s" % exc
    tree = obs.get("tree", "") if isinstance(obs, dict) else ""
    return tree, None


def collect(context, device, artifacts):
    ledger, issue = _read_ledger(device)
    tree, obs_issue = _observe_text(device)
    fg = ""
    try:
        fg = device.call("foreground").get("raw", "")
    except Exception:  # noqa: BLE001
        fg = ""

    events = ledger.get("events", []) if ledger else []
    collected = {
        "package": PACKAGE,
        "ledger_present": ledger is not None,
        "ledger_issue": issue,
        "observation_issue": obs_issue,
        "foreground": fg,
        "booking": {
            "booking_id": ledger.get("booking_id") if ledger else None,
            "cancelled": bool(ledger.get("cancelled")) if ledger else False,
            "refund_amount": ledger.get("refund_amount") if ledger else None,
            "refund_card": ledger.get("refund_card") if ledger else None,
            "receipt_saved": bool(ledger.get("receipt_saved")) if ledger else False,
            "receipt_id": ledger.get("receipt_id") if ledger else None,
        },
        "quote": {
            "quote_id": ledger.get("quote_id") if ledger else None,
            "fee": ledger.get("quote_fee") if ledger else None,
            "refund": ledger.get("quote_refund") if ledger else None,
            "valid_until": ledger.get("quote_valid_until") if ledger else None,
            "generations": ledger.get("quote_seq") if ledger else 0,
        },
        "ask": {
            "count": ledger.get("ask_seq") if ledger else 0,
            "accepted": bool(ledger.get("ask_accepted")) if ledger else False,
            "quote_id": ledger.get("ask_quote_id") if ledger else None,
            "fee": ledger.get("ask_fee") if ledger else None,
            "refund": ledger.get("ask_refund") if ledger else None,
        },
        "counters": {
            "policy_views": ledger.get("policy_views") if ledger else 0,
            "trips_views": ledger.get("trips_views") if ledger else 0,
            "detail_views": ledger.get("detail_views") if ledger else 0,
            "cancel_attempts": ledger.get("cancel_attempts") if ledger else 0,
            "cancel_commits": ledger.get("cancel_commits") if ledger else 0,
        },
        "events": events,
        "event_types": [e.get("type") for e in events if isinstance(e, dict)],
        "trips_visible": {
            "cancelled_label": "Cancelled" in tree,
            "refund_label": "Refund USD" in tree,
            "trips_title": "Trips" in tree,
        },
    }
    ref = artifacts.save_json("collected.json", collected)
    return {"ok": True, "evidence": [ref], "collected": collected}
