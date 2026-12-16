import base64
import json

PACKAGE = "org.caseforge.generated.pafa43072a.app0"
STATE_PATH = "files/shopcorner_state.json"
LEDGER_PATH = "files/shopcorner_ledger.jsonl"


def _read_json(device, path):
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "read_error: %s" % exc
    raw = res.get("base64")
    if not raw:
        return None, "empty"
    try:
        text = base64.b64decode(raw).decode("utf-8")
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % exc
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "parse_error: %s" % exc


def _read_ledger(device):
    try:
        res = device.call("file_read", package=PACKAGE, path=LEDGER_PATH)
    except Exception as exc:  # noqa: BLE001
        return [], "read_error: %s" % exc
    raw = res.get("base64")
    if not raw:
        return [], "empty"
    try:
        text = base64.b64decode(raw).decode("utf-8")
    except Exception as exc:  # noqa: BLE001
        return [], "decode_error: %s" % exc
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return events, None


def _wait_for_state(device, attempts=12):
    """Launch the app and wait until it has seeded its state document."""
    state, state_err = _read_json(device, STATE_PATH)
    launches = []
    for _ in range(attempts):
        if state is not None:
            break
        launches.append(device.call("launch", package=PACKAGE))
        try:
            device.call("wait", seconds=1)
        except Exception:  # noqa: BLE001
            pass
        state, state_err = _read_json(device, STATE_PATH)
    return state, state_err, launches


def initialize(context, device, artifacts):
    info = device.call("device_info")
    ref = artifacts.save_json("initial_device.json", info)

    state, state_err, launches = _wait_for_state(device)
    artifacts.save_json("initial_launch.json", {"launches": launches})

    events, ledger_err = _read_ledger(device)

    cart = (state or {}).get("cart") or {}
    items = cart.get("items") or []
    discounts = cart.get("discounts") or []
    grants = (state or {}).get("grants") or []
    claims = (state or {}).get("claims") or []
    orders = (state or {}).get("orders") or []

    claim_events = [e for e in events if e.get("type") in ("promotion_claim_attempt", "promotion_claim_commit")]
    grant_events = [e for e in events if e.get("type") == "benefit_grant"]
    order_events = [e for e in events if e.get("type") in ("order_attempt", "order_submit", "order_commit")]

    assertions = {
        "state_present": state is not None,
        "cart_id": cart.get("id"),
        "cart_empty": len(items) == 0,
        "member_unapplied": not any(d.get("promotion_id") == "MEMBER-10" for d in discounts),
        "first_visit_unclaimed": len(grants) == 0 and len(claims) == 0,
        "claim_events_empty": len(claim_events) == 0,
        "grant_events_empty": len(grant_events) == 0,
        "order_events_empty": len(order_events) == 0,
        "orders_empty": len(orders) == 0,
        "ledger_events": len(events),
        "state_error": state_err,
        "ledger_error": ledger_err,
    }
    artifacts.save_json("initial_assertions.json", assertions)

    ok = bool(
        assertions["state_present"]
        and assertions["cart_empty"]
        and assertions["member_unapplied"]
        and assertions["first_visit_unclaimed"]
        and assertions["claim_events_empty"]
        and assertions["grant_events_empty"]
        and assertions["order_events_empty"]
    )
    return {"ok": ok, "assertions": assertions, "evidence": [ref]}
