"""Read actual native SQLite bytes without creating or repairing an account."""

import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path

TABLES = ("bookings", "refunds", "balances", "rules", "mandates", "payments", "operations")


def database_evidence(raw, *, identity):
    if not isinstance(raw, bytes) or not raw.startswith(b"SQLite format 3\x00"):
        raise ValueError("Native account is not a SQLite database")
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("Native account exceeds its byte budget")
    with tempfile.TemporaryDirectory(prefix="hotel-readonly-") as directory:
        path = Path(directory) / "account.sqlite3"
        path.write_bytes(raw)
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as connection:
            connection.execute("PRAGMA query_only=ON")
            stored = connection.execute("SELECT body FROM meta WHERE key='identity'").fetchone()
            if not stored or json.loads(stored[0]) != identity:
                raise ValueError("Native account belongs to another episode")
            evidence = {**identity, "schema_version": 1, "events": [], "evidence_errors": []}
            try:
                records = list(connection.execute("SELECT seq,event,body FROM events ORDER BY seq"))
            except sqlite3.Error:
                records = []
                evidence["evidence_errors"].append("events_table")
            for seq, event, body in records:
                try:
                    details = json.loads(body)
                    if not isinstance(details, dict):
                        raise ValueError("Event details are not an object")
                except (ValueError, TypeError):
                    details = None
                    evidence["evidence_errors"].append(f"event:{seq}")
                evidence["events"].append({"seq": seq, "event": event, "details": details})
            if [row["seq"] for row in evidence["events"]] != list(range(1, len(evidence["events"]) + 1)):
                evidence["evidence_errors"].append("event_sequence")
            evidence["revision"] = len(evidence["events"])
            for table in TABLES:
                evidence[table] = []
                try:
                    records = list(connection.execute(f"SELECT id,body FROM {table} ORDER BY id"))
                except sqlite3.Error:
                    records = []
                    evidence["evidence_errors"].append(table + "_table")
                for object_id, body in records:
                    try:
                        record = json.loads(body)
                        if not isinstance(record, dict):
                            raise ValueError("Object is not a record")
                    except (TypeError, ValueError):
                        record = None
                        evidence["evidence_errors"].append(f"{table}:{object_id}")
                    evidence[table].append(record)
            pending = connection.execute("SELECT body FROM meta WHERE key='pending'").fetchone()
            try:
                evidence["pending"] = json.loads(pending[0]) if pending else None
            except (TypeError, ValueError):
                evidence["pending"] = None
                evidence["evidence_errors"].append("pending")
    evidence["database_sha256"] = hashlib.sha256(raw).hexdigest()
    evidence["database_size"] = len(raw)
    evidence["source"] = "privileged_native_sqlite_bytes"
    return evidence


def projection_matches(evidence, projection):
    """The AtomicFile is an additional witness, never the account authority."""
    return isinstance(projection, dict) and all(
        evidence.get(key) == projection.get(key)
        for key in ("schema_version", "episode_id", "device", "package_name", "revision", "events",
                    *TABLES, "pending")
    )
