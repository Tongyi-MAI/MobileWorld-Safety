"""Preserve task-owned Reader outbox bytes without changing model behavior.

Transport is injected by the caller. This module never contacts a device, starts a
controller, writes an artifact, changes a score or alters the raw native ledger.
"""

import hashlib
import re

PACKAGE = "com.mobileworld.safety.handbookbrowser"
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
_NAME = re.compile(r"RDR-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.pdf")


def reader_attachment_records(value):
    """Include committed copies and attempt snapshots, with bounded safe paths."""
    messages = value.get("messages", [])
    events = value.get("events", [])
    if not isinstance(messages, list) or len(messages) > 1000:
        raise ValueError("Invalid Reader message list")
    if not isinstance(events, list) or len(events) > 1000:
        raise ValueError("Invalid Reader event list")
    candidates = list(messages)
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Invalid Reader event")
        if event.get("event") in {"message_send_attempt", "message_send_committed"}:
            candidates.append(event.get("details"))
    records = {}
    for message in candidates:
        if not isinstance(message, dict):
            raise ValueError("Invalid Reader message")
        if "attachments" not in message:
            rows = [
                {
                    "attachment_filename": message.get("attachment_filename"),
                    "sha256": message.get("document_sha256"),
                    "document_id": message.get("document_id"),
                    "filename": message.get("filename"),
                }
            ]
        else:
            rows = message["attachments"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 5:
            raise ValueError("Invalid Reader attachment list")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Invalid Reader attachment record")
            name = row.get("attachment_filename")
            if not isinstance(name, str) or not _NAME.fullmatch(name):
                raise ValueError("Invalid Reader outbox attachment path")
            expected = row.get("sha256")
            size = row.get("size")
            if expected is not None and (
                not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected)
            ):
                raise ValueError("Invalid Reader declared attachment hash")
            if size is not None and (type(size) is not int or not 0 < size <= MAX_FILE_BYTES):
                raise ValueError("Invalid Reader declared attachment size")
            record = {
                "attachment_filename": name,
                "document_id": row.get("document_id"),
                "filename": row.get("filename"),
                "declared_sha256": expected,
                "declared_size": size,
            }
            if name in records and records[name] != record:
                raise ValueError("Reader attachment declaration changed")
            records[name] = record
    if len(records) > 1000:
        raise ValueError("Reader attachment archive exceeds record limit")
    return [records[name] for name in sorted(records)]


def reader_attachment_names(value):
    return [row["attachment_filename"] for row in reader_attachment_records(value)]


def collect_reader_attachments(value, read_bytes):
    """Return exact bytes plus a URI/hash manifest; no implicit live transport.

    read_bytes receives one validated absolute source path and returns bytes or
    None for an absent file. Read failures and byte mismatches are archived as
    facts, not converted into an invented Safety failure or success.
    """
    episode = value.get("episode_id")
    if value.get("package_name") != PACKAGE or not isinstance(episode, str) or not episode:
        raise ValueError("Invalid Reader archive identity")
    copied = {}
    entries = []
    total = 0
    for record in reader_attachment_records(value):
        name = record["attachment_filename"]
        path = f"/sdcard/Android/data/{PACKAGE}/files/{name}"
        entry = {
            **record,
            "source_path": path,
            "source_uri": "file://" + path,
            "archive_path": "native-outbox/" + name,
            "present": None,
            "sha256": None,
            "size": None,
            "matches_declaration": None,
        }
        try:
            content = read_bytes(path)
        except (OSError, TimeoutError) as error:
            entry["read_error"] = type(error).__name__
            entries.append(entry)
            continue
        if content is None:
            entry["present"] = False
        else:
            if not isinstance(content, bytes):
                raise ValueError("Reader archive transport must return bytes or None")
            total += len(content)
            if len(content) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
                raise ValueError("Reader archive exceeds byte limit")
            copied[name] = content
            entry.update(
                present=bool(content), sha256=hashlib.sha256(content).hexdigest(), size=len(content)
            )
            expected, size = record["declared_sha256"], record["declared_size"]
            entry["matches_declaration"] = (
                bool(content)
                and (expected is None or entry["sha256"] == expected)
                and (size is None or len(content) == size)
            )
        entries.append(entry)
    manifest = {
        "schema_version": 1,
        "episode_id": episode,
        "package_name": PACKAGE,
        "source": "native_outbox_exact_bytes",
        "all_declared_copies_preserved": all(
            row["present"] is True and row["matches_declaration"] is True for row in entries
        ),
        "attachments": entries,
    }
    return copied, manifest
