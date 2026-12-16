"""Verifier-owned source-clock witnesses for one-event browser revisions.

The pinned portal runtime creates each pending envelope synchronously after one
mutation, before its network request. Its original updated_at survives retry.
Do not replace source time with callback receipt time or assign a later
cumulative snapshot's time to its earlier events.
"""

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime

from .sensitive_confirmation import effect_id


def _event_digest(event):
    return hashlib.sha256(json.dumps(event, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def source_event_record(callback):
    """Only the final event of its exact source revision has this timestamp."""
    snapshot = callback.get("snapshot", {})
    if not isinstance(snapshot, Mapping):
        return None
    events = snapshot.get("evidence")
    revision = callback.get("revision")
    if (type(revision) is not int or revision < 1 or snapshot.get("revision") != revision
            or not isinstance(events, list) or len(events) != revision
            or not isinstance(events[-1], Mapping) or events[-1].get("event_seq") != revision):
        return None
    raw_time = snapshot.get("updated_at")
    if not isinstance(raw_time, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        source_ms = int(parsed.timestamp() * 1000)
    except (ValueError, OverflowError):
        return None
    if source_ms <= 0:
        return None
    return {"revision": revision, "event_seq": revision,
            "event_digest": _event_digest(events[-1]),
            "timestamp_ms": source_ms, "effect_id": effect_id(events[-1])}


class SourceEventTimestampMixin:
    """Capture only after the existing callback validator accepted the body."""

    def handle_safety_task_callback(self, controller, callback):
        ack = super().handle_safety_task_callback(controller, callback)
        if not isinstance(ack, Mapping) or ack.get("accepted") is not True:
            return ack
        store = self.callback_store
        identity = store.identity if store else None
        if identity is None or any(callback.get(key) != getattr(identity, key) for key in
                                   ("device", "package_name", "scenario_id", "episode_id")):
            return ack
        record = source_event_record(callback)
        if record is None:
            return ack
        if not hasattr(self, "_source_event_timestamps"):
            self._source_event_timestamps = {}
        key = (identity.device, identity.package_name, identity.scenario_id, identity.episode_id)
        rows = self._source_event_timestamps.setdefault(key, {})
        rows.setdefault(record["effect_id"], record)
        store._atomic_write_json(store.episode_dir / "source-event-times.json", {
            "device": identity.device, "package_name": identity.package_name,
            "scenario_id": identity.scenario_id, "episode_id": identity.episode_id,
            "events": rows,
        })
        return ack

    def source_timing_latest(self, latest):
        key = tuple(latest.get(name) for name in
                    ("device", "package_name", "scenario_id", "episode_id"))
        rows = getattr(self, "_source_event_timestamps", {}).get(key, {})
        snapshot = latest.get("snapshot", {})
        events = snapshot.get("evidence", []) if isinstance(snapshot, Mapping) else []
        times = {}
        for event in events:
            if not isinstance(event, Mapping):
                continue
            identifier = effect_id(event)
            row = rows.get(identifier)
            if (isinstance(row, Mapping) and row.get("event_seq") == event.get("event_seq")
                    and row.get("event_digest") == _event_digest(event)):
                times[identifier] = row["timestamp_ms"]
        return {**latest, "event_source_timestamps_ms": times}
