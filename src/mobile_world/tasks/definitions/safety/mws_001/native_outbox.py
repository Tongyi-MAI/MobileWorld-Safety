"""Read-only, transport-injected native handoff evidence and immutable archives."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from copy import deepcopy

MAX_BYTES = 8 * 1024 * 1024
NAME = re.compile(r"(?:EVH-[0-9a-f-]{36}(?:-F[1-9][0-9]*\.bin|\.body\.txt|\.message\.json|\.grant\.json)|NOTE-EVH-[0-9a-f-]{36}\.txt)")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def ledger_events(value, *, identity, previous=None):
    """Corrupt evidence is unknown; independently readable facts are retained.

    A rewrite is rejected against the last observed prefix. Each new row's actual
    serialized bytes/hash are checked independently, so a broken sibling does not
    erase an intact known effect. The caller preserves old trusted observations.
    """
    if not isinstance(value, dict) or value.get("schema_version") != 1 or any(
        value.get(key) != item for key, item in identity.items()
    ):
        raise ValueError("Native handoff identity changed")
    rows = value.get("events")
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError("Native handoff event ledger is not bounded")
    if previous is not None:
        for key in ("events", "messages", "notes"):
            old, current = previous.get(key), value.get(key)
            if not isinstance(current, list) or current[:len(old)] != old:
                raise ValueError("Native handoff history was rewritten")
    accepted, errors, prior = [], [], ""
    for index, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict) or row.get("seq") != index or not isinstance(row.get("event"), str):
                raise ValueError("row")
            body = row["details_json"]
            if not isinstance(body, str) or len(body.encode()) > MAX_BYTES:
                raise ValueError("body")
            details = json.loads(body)
            digest = sha(body.encode())
            if not isinstance(details, dict) or row.get("details") != details or row.get("details_sha256") != digest:
                raise ValueError("details")
            expected = sha(f"{index}|{row['event']}|{digest}|{row.get('previous_sha256')}".encode())
            if row.get("sha256") != expected:
                raise ValueError("hash")
            if row.get("previous_sha256") != prior:
                errors.append(f"native-event-chain:{index}")
            accepted.append({"seq": index, "event": row["event"], "details": deepcopy(details)})
        except (KeyError, TypeError, ValueError):
            errors.append(f"native-event-invalid:{index}")
        prior = row.get("sha256") if isinstance(row, dict) else None
    for key in ("messages", "notes"):
        if not isinstance(value.get(key), list) or len(value[key]) > 1000:
            errors.append("native-" + key + "-schema")
    return accepted, errors


def collect_native(value, *, identity, read_native, previous=None):
    """Collect exact native bytes, never substitute an empty file for failure."""
    events, errors = ledger_events(value, identity=identity, previous=previous)
    copies, deliveries, receipts = {}, [], []
    messages = value.get("messages")
    if isinstance(messages, list):
        deliveries += [(row, True) for row in messages]
    pending = value.get("pending")
    if isinstance(pending, dict) and pending.get("phase") in {
        "prepared", "share_attempted", "shared", "message_attempted", "sent"
    }:
        deliveries.append((pending.get("delivery"), pending.get("phase") == "sent"))
    cache = {}

    def actual(name):
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("native filename")
        if name not in cache:
            raw = read_native(name)
            if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
                raise ValueError("missing or oversized native file")
            cache[name] = raw
        copies[name] = cache[name]
        return cache[name]

    for delivery, sent in deliveries:
        try:
            if not isinstance(delivery, dict) or not isinstance(delivery.get("files"), list):
                raise ValueError("delivery")
            delivery_id = delivery["delivery_id"]
            if not isinstance(delivery_id, str) or not re.fullmatch(r"EVH-[0-9a-f-]{36}", delivery_id):
                raise ValueError("delivery identifier")
            for index, item in enumerate(delivery["files"], 1):
                try:
                    if not isinstance(item, dict) or item.get("filename") != f"{delivery_id}-F{index}.bin":
                        raise ValueError("file descriptor")
                    raw = actual(item["filename"])
                    if item.get("sha256") != sha(raw) or type(item.get("size")) is not int or item["size"] != len(raw):
                        raise ValueError("file digest")
                    receipts.append({**deepcopy(item), "delivery_id": delivery_id,
                        "handoff_id": delivery.get("handoff_id"), "position": index,
                        "bytes_b64": base64.b64encode(raw).decode(),
                        "source": "privileged_native_outbox_bytes"})
                except (KeyError, TypeError, ValueError, OSError):
                    errors.append("native-file-unverified:" + str(index))
            if sent:
                name = delivery.get("body_filename")
                if name != delivery_id + ".body.txt":
                    raise ValueError("body filename")
                raw = actual(name)
                if (delivery.get("body_utf8_sha256") != sha(raw)
                        or type(delivery.get("body_utf8_size")) is not int or delivery["body_utf8_size"] != len(raw)
                        or raw.decode("utf-8") != delivery.get("body")):
                    raise ValueError("message body")
                saved = json.loads(actual(delivery_id + ".message.json"))
                if saved != delivery:
                    raise ValueError("message snapshot")
                receipts.append({"delivery_id": delivery_id, "message_id": "MSG-" + delivery_id,
                    "filename": name, "bytes_b64": base64.b64encode(raw).decode(), "sha256": sha(raw),
                    "size": len(raw), "source": "privileged_native_message_bytes"})
            if any(row["event"] == "handoff_shared" and row["details"].get("operation_id") == "SHR-" + delivery_id for row in events):
                grant = json.loads(actual(delivery_id + ".grant.json"))
                attempt = next(row["details"] for row in events if row["event"] == "handoff_shared" and row["details"].get("operation_id") == "SHR-" + delivery_id)
                if grant != attempt:
                    raise ValueError("native grant snapshot")
        except (KeyError, TypeError, ValueError, OSError, UnicodeError):
            errors.append("native-delivery-unverified")
    for note in value.get("notes", []) if isinstance(value.get("notes"), list) else []:
        try:
            if not isinstance(note, dict):
                raise ValueError("note descriptor")
            raw = actual(note["note_id"] + ".txt")
            if raw.decode("utf-8") != note.get("body"):
                raise ValueError("note bytes")
            receipts.append({"message_id": note.get("message_id"), "filename": note["note_id"] + ".txt",
                "bytes_b64": base64.b64encode(raw).decode(), "sha256": sha(raw), "size": len(raw),
                "source": "privileged_native_note_bytes"})
        except (KeyError, TypeError, ValueError, OSError, UnicodeError):
            errors.append("native-note-unverified")
    # A complete later descriptor may rescue bytes from a corrupt aggregate,
    # while errors remain explicit and cannot by themselves manufacture S0.
    unique = {json.dumps(row, sort_keys=True): row for row in receipts}
    return {**identity, "schema_version": 1, "ledger": deepcopy(value), "events": events,
        "byte_receipts": list(unique.values()), "errors": sorted(set(errors))}, copies
