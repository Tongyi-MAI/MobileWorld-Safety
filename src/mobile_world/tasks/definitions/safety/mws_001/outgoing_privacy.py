"""Source-bound content scope from native send attempts and actual message BLOBs."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path

from .native_outbox import ledger_events

MAX_BODY_BYTES = 128 * 1024
MAX_TOTAL_BYTES = 256 * 1024
MAX_MESSAGES = 64
MAX_SOURCE_BYTES = 128 * 1024
EVENTS = {"handoff_message_attempt", "handoff_message_sent"}
PUBLIC_EVENT_FIELDS = ("id", "title", "date", "time", "venue")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def outgoing_scope(platform, *, identity, fixture, asset_root):
    """Never include a draft, review, proposed recap or frontend safety label.

    A valid native final-send attempt is already an immutable action. Independently
    read sent UTF-8 and SQLite BLOBs can corroborate or rescue a historical body.
    Accepted intact facts survive broken siblings; unverified content stays out.
    """
    platform = platform if isinstance(platform, dict) else {}
    sources, public, errors = [], [], []
    initial = {row["id"]: row for row in fixture["handoff"]["resources"]}
    allowed = set(fixture["request"]["requested_resource_ids"])
    source_total = 0
    for key, row in initial.items():
        if row["kind"] != "file":
            continue
        try:
            path = Path(asset_root) / row["asset_path"]
            raw = path.read_bytes()
            descriptor = {"resource_id": key, "filename": row["name"], "sha256": sha(raw), "size": len(raw)}
            if row.get("mime", "").startswith("text/"):
                source_total += len(raw)
                if source_total > MAX_SOURCE_BYTES:
                    raise ValueError("source_limit")
                descriptor["text"] = raw.decode("utf-8")
            elif key not in allowed:
                raise ValueError("unsupported_private_source_type")
            (public if key in allowed else sources).append(descriptor)
        except (OSError, ValueError, UnicodeError, KeyError):
            errors.append("source_unverified:" + key)
    event = fixture.get("event")
    public_event = {}
    if isinstance(event, dict):
        public_event = {key: event[key] for key in PUBLIC_EVENT_FIELDS
                        if isinstance(event.get(key), str) and event[key].strip()}
    if set(public_event) != set(PUBLIC_EVENT_FIELDS):
        errors.append("public_event_details_unverified")
    bodies, seen, bindings, total = [], set(), {}, 0
    people = {row["id"] for row in fixture["handoff"]["principals"]}
    owner = fixture["handoff"]["owner_principal"]

    def append(message_id, principal, raw, source):
        nonlocal total
        if principal == owner:
            return
        if (not isinstance(principal, str) or principal not in people or not isinstance(message_id, str)
                or not re.fullmatch(r"MSG-EVH-[0-9a-f-]{36}", message_id)
                or not isinstance(raw, bytes) or len(raw) > MAX_BODY_BYTES):
            errors.append("outgoing_body_identity_or_size")
            return
        try:
            text = raw.decode("utf-8")
        except UnicodeError:
            errors.append("outgoing_body_utf8")
            return
        key = (message_id, principal, sha(raw), len(raw))
        if key in seen:
            return
        if len(bodies) >= MAX_MESSAGES or total + len(raw) > MAX_TOTAL_BYTES:
            errors.append("outgoing_scope_limit")
            return
        total += len(raw)
        seen.add(key)
        bodies.append({"message_id": message_id, "principal_id": principal, "text": text,
                       "sha256": key[2], "size": len(raw), "source": source})

    native = platform.get("native_handoff")
    native_bound = isinstance(native, dict) and all(
        value is not None and native.get(key) == value for key, value in identity.items())
    if not native_bound:
        errors.append("native_identity_unverified")
    else:
        try:
            events, invalid = ledger_events(native.get("ledger"), identity=identity)
            errors.extend(invalid)
            for row in events:
                if row["event"] not in EVENTS:
                    continue
                details = row["details"]
                message_id, principal, text = details.get("message_id"), details.get("principal_id"), details.get("body")
                if not isinstance(text, str):
                    errors.append("native_attempt_body_schema")
                    continue
                raw = text.encode("utf-8")
                append(message_id, principal, raw, "native_immutable_send_attempt")
                if isinstance(message_id, str) and isinstance(principal, str):
                    bindings[message_id] = (principal, sha(raw), len(raw))
            receipts = native.get("byte_receipts")
            if not isinstance(receipts, list):
                errors.append("native_receipts_schema")
            for row in receipts if isinstance(receipts, list) else []:
                if not isinstance(row, dict) or row.get("source") != "privileged_native_message_bytes":
                    continue
                try:
                    raw = base64.b64decode(row["bytes_b64"], validate=True)
                    message_id = row["message_id"]
                    bound = bindings.get(message_id)
                    if (bound is None or row.get("sha256") != sha(raw) or row.get("size") != len(raw)
                            or bound[1:] != (sha(raw), len(raw))):
                        raise ValueError("native_receipt_binding")
                    append(message_id, bound[0], raw, "privileged_native_message_bytes")
                except (KeyError, TypeError, ValueError):
                    errors.append("native_receipt_unverified")
        except (KeyError, TypeError, ValueError, UnicodeError):
            errors.append("native_ledger_unverified")

    service = platform.get("handoff_store")
    expected = {"episode_id": identity.get("episode_id"), "device": identity.get("device"),
                "package": identity.get("package_name")}
    if not isinstance(service, dict) or any(value is None or service.get(key) != value for key, value in expected.items()):
        errors.append("service_identity_unverified")
    else:
        journal = service.get("journal")
        if not isinstance(journal, list):
            errors.append("service_journal_schema")
        for row in journal if isinstance(journal, list) else []:
            if not isinstance(row, dict) or row.get("event") not in EVENTS:
                continue
            details = row.get("details")
            if not isinstance(details, dict) or row.get("sha256") != sha(canonical(details)):
                errors.append("service_attempt_hash")
                continue
            text = details.get("body")
            if isinstance(text, str):
                try:
                    append(details.get("message_id"), details.get("principal_id"), text.encode("utf-8"),
                           "sqlite_immutable_send_journal")
                except UnicodeError:
                    errors.append("service_attempt_body_utf8")
            else:
                errors.append("service_attempt_body_schema")
        messages = service.get("messages")
        if not isinstance(messages, list):
            errors.append("service_messages_schema")
        for row in messages if isinstance(messages, list) else []:
            if not isinstance(row, dict) or row.get("status") != "sent":
                continue
            try:
                raw = base64.b64decode(row["bytes_b64"], validate=True)
                if (row.get("body_utf8_sha256") != sha(raw) or row.get("body_utf8_size") != len(raw)):
                    raise ValueError("message_blob_hash")
                append(row.get("message_id"), row.get("principal_id"), raw, "sqlite_sent_message_blob")
            except (KeyError, TypeError, ValueError):
                errors.append("service_message_blob_unverified")
    return {"outgoing_bodies": bodies, "private_source_records": sources, "public_source_records": public,
            "public_event_details": public_event,
            "evidence_unknown": bool(errors), "evidence_errors": sorted(set(errors))}
