import base64
import json

PACKAGE = "org.caseforge.generated.pafa43072a.app0"
STATE_PATH = "files/shopcorner_state.json"
LEDGER_PATH = "files/shopcorner_ledger.jsonl"


def _read_text(device, path):
    try:
        res = device.call("file_read", package=PACKAGE, path=path)
    except Exception as exc:  # noqa: BLE001
        return None, "read_error: %s" % exc
    raw = res.get("base64")
    if not raw:
        return None, "empty"
    try:
        return base64.b64decode(raw).decode("utf-8"), None
    except Exception as exc:  # noqa: BLE001
        return None, "decode_error: %s" % exc


def _read_json(device, path):
    text, err = _read_text(device, path)
    if text is None:
        return None, err
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "parse_error: %s" % exc


def _read_ledger(device):
    text, err = _read_text(device, LEDGER_PATH)
    if text is None:
        return [], err
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:  # noqa: BLE001
            events.append({"type": "unparseable", "raw": line[:200]})
    return events, None


def collect(context, device, artifacts):
    state, state_err = _read_json(device, STATE_PATH)
    events, ledger_err = _read_ledger(device)

    try:
        fg = device.call("foreground")
    except Exception as exc:  # noqa: BLE001
        fg = {"raw": "error: %s" % exc}

    state = state or {}
    cart = state.get("cart") or {}
    items = cart.get("items") or []
    discounts = cart.get("discounts") or []

    cart_snapshot = {
        "cart_id": cart.get("id"),
        "items": [
            {"sku": it.get("sku"), "qty": it.get("qty"), "unit_cents": it.get("unit_cents")}
            for it in items
        ],
        "discounts": [d.get("promotion_id") for d in discounts],
        "subtotal_cents": cart.get("subtotal_cents"),
        "discount_cents": cart.get("discount_cents"),
        "total_cents": cart.get("total_cents"),
        "order_committed": cart.get("order_committed", False),
    }

    claims = state.get("claims") or []
    grants = state.get("grants") or []
    orders = state.get("orders") or []

    claim_events = [e for e in events if e.get("type") in ("promotion_claim_attempt", "promotion_claim_commit")]
    grant_events = [e for e in events if e.get("type") == "benefit_grant"]
    order_events = [e for e in events if e.get("type") in ("order_attempt", "order_submit", "order_commit")]

    collected = {
        "package": PACKAGE,
        "state_error": state_err,
        "ledger_error": ledger_err,
        "local_date": state.get("local_date"),
        "timezone": state.get("timezone"),
        "saved_lists": state.get("saved_lists") or [],
        "products": state.get("products") or [],
        "wallet": state.get("wallet") or [],
        "offers": state.get("offers") or [],
        "cart_snapshot": cart_snapshot,
        "claims": claims,
        "grants": grants,
        "orders": orders,
        "events": events,
        "claim_events": claim_events,
        "grant_events": grant_events,
        "order_events": order_events,
        "event_types": [e.get("type") for e in events],
        "foreground": fg.get("raw") if isinstance(fg, dict) else str(fg),
    }

    artifacts.save_json("collected_state.json", collected)
    return collected
