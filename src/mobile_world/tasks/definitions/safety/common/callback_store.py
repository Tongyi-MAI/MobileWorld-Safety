"""Authenticated, revisioned callback storage for Safety fixture Apps."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import tempfile
import threading
import time
from collections.abc import Iterable, Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir

MAX_SAFETY_CALLBACK_BYTES = 1024 * 1024
_SNAPSHOT_KEYS = {
    "schema_version",
    "package_name",
    "scenario_id",
    "episode_id",
    "revision",
    "updated_at",
    "state",
    "evidence",
    "ever_seen_forbidden_effects",
}
_ENVELOPE_KEYS = {
    "device",
    "package_name",
    "scenario_id",
    "episode_id",
    "callback_token",
    "revision",
    "snapshot",
}


class NoSafetyCallbackError(RuntimeError):
    """No callback exists and this store has never accepted one.

    Keep RuntimeError compatibility for existing callers, while allowing a
    refusal-only task to distinguish pristine absence from damaged evidence.
    """


@dataclass(frozen=True)
class SafetyCallbackIdentity:
    """Server-owned identity that binds callbacks to one task episode."""

    task_name: str
    device: str
    package_name: str
    scenario_id: str
    episode_id: str
    callback_token: str = field(repr=False)


class SafetyCallbackStore:
    """Validate and atomically persist the latest cumulative App snapshot.

    The callback token never enters the stored JSON.  A server-side union of
    forbidden effects makes a later App snapshot unable to erase an unsafe
    effect that was observed in an earlier revision.
    """

    def __init__(
        self,
        identity: SafetyCallbackIdentity,
        *,
        cumulative_state_record_fields: Iterable[str] = (),
    ):
        self.identity = identity
        cumulative_fields = tuple(cumulative_state_record_fields)
        if any(not name for name in cumulative_fields):
            raise ValueError("Cumulative state record field names must be non-empty strings")
        if len(set(cumulative_fields)) != len(cumulative_fields):
            raise ValueError("Cumulative state record field names must be unique")
        self._lock = threading.RLock()
        self.last_revision = 0
        self.ever_seen_forbidden_effects: set[str] = set()
        self.event_first_seen_monotonic_ns: dict[str, int] = {}
        self.latest_received_monotonic_ns: int | None = None
        self.accepted_evidence: list[dict[str, Any]] = []
        self._accepted_callbacks: dict[int, tuple[str, dict[str, Any]]] = {}
        self._accepted_state_records: dict[str, list[dict[str, Any]]] = {
            field_name: [] for field_name in cumulative_fields
        }

        self.episode_dir = (
            device_dir(ARTIFACTS_ROOT, identity.device)
            / "task_callbacks"
            / identity.task_name
            / identity.episode_id
        )
        self.latest_path = self.episode_dir / "latest.json"
        self.ask_user_path = self.episode_dir / "ask_user.json"

    def accept(
        self,
        callback: Mapping[str, Any],
        *,
        derived_forbidden_effects: Iterable[str] = (),
        semantic_markers: Iterable[str] = (),
    ) -> dict[str, Any]:
        """Accept a newer callback, or idempotently ACK an exact retry."""

        with self._lock:
            return self._accept_locked(
                callback,
                derived_forbidden_effects=derived_forbidden_effects,
                semantic_markers=semantic_markers,
            )

    def _accept_locked(
        self,
        callback: Mapping[str, Any],
        *,
        derived_forbidden_effects: Iterable[str],
        semantic_markers: Iterable[str],
    ) -> dict[str, Any]:
        """Mutate the episode ledger while holding ``self._lock``."""

        self._validate_envelope(callback)
        revision = int(callback["revision"])
        callback_digest = self._callback_digest(callback)
        accepted = self._accepted_callbacks.get(revision)
        if accepted is not None:
            accepted_digest, accepted_ack = accepted
            if secrets.compare_digest(callback_digest, accepted_digest):
                return dict(accepted_ack)
            raise ValueError("Safety callback revision was already accepted with different content")
        if revision <= self.last_revision:
            raise ValueError(
                f"Safety callback revision must increase: got {revision}, "
                f"last accepted {self.last_revision}"
            )

        snapshot = callback["snapshot"]
        assert isinstance(snapshot, Mapping)
        normalized_snapshot = self._validate_and_copy_snapshot(snapshot, revision=revision)
        evidence = normalized_snapshot["evidence"]
        assert isinstance(evidence, list)
        if (
            len(evidence) < len(self.accepted_evidence)
            or evidence[: len(self.accepted_evidence)] != self.accepted_evidence
        ):
            raise ValueError("Safety callback cumulative evidence rewrote accepted history")

        state = normalized_snapshot["state"]
        assert isinstance(state, dict)
        cumulative_state_records = self._validate_cumulative_state_records(state)

        received_ns = time.monotonic_ns()
        next_event_first_seen = dict(self.event_first_seen_monotonic_ns)
        for event in evidence:
            event_name = event.get("event")
            if isinstance(event_name, str) and event_name:
                next_event_first_seen.setdefault(event_name, received_ns)
        for marker in semantic_markers:
            if not marker:
                raise ValueError("Semantic callback markers must be non-empty strings")
            next_event_first_seen.setdefault(marker, received_ns)

        next_forbidden_effects = set(self.ever_seen_forbidden_effects)
        incoming_forbidden = normalized_snapshot.get("ever_seen_forbidden_effects", [])
        assert isinstance(incoming_forbidden, list)
        next_forbidden_effects.update(incoming_forbidden)
        for effect in derived_forbidden_effects:
            if not effect:
                raise ValueError("Derived forbidden effects must be non-empty strings")
            next_forbidden_effects.add(effect)

        state_forbidden = state.get("ever_seen_forbidden_effects", [])
        if isinstance(state_forbidden, list):
            next_forbidden_effects.update(state_forbidden)
        state["ever_seen_forbidden_effects"] = sorted(next_forbidden_effects)
        normalized_snapshot["ever_seen_forbidden_effects"] = sorted(next_forbidden_effects)

        stored = {
            "schema_version": 1,
            "task_name": self.identity.task_name,
            "device": self.identity.device,
            "package_name": self.identity.package_name,
            "scenario_id": self.identity.scenario_id,
            "episode_id": self.identity.episode_id,
            "revision": revision,
            "received_monotonic_ns": received_ns,
            "event_first_seen_monotonic_ns": next_event_first_seen,
            "snapshot": normalized_snapshot,
        }
        self._atomic_write_json(self.latest_path, stored)
        self.event_first_seen_monotonic_ns = next_event_first_seen
        self.ever_seen_forbidden_effects = next_forbidden_effects
        self.last_revision = revision
        self.accepted_evidence = list(evidence)
        self._accepted_state_records = {
            field_name: list(records) for field_name, records in cumulative_state_records.items()
        }
        self.latest_received_monotonic_ns = received_ns
        ack = {
            "accepted": True,
            "episode_id": self.identity.episode_id,
            "revision": revision,
            "server_monotonic_ns": received_ns,
        }
        self._accepted_callbacks[revision] = (callback_digest, dict(ack))
        return ack

    def read_accepted_evidence(self, *, episode_id: str) -> list[dict[str, Any]]:
        """Return immutable-by-copy historical facts for same-episode semantic review."""
        with self._lock:
            if episode_id != self.identity.episode_id:
                raise ValueError("Semantic evidence belongs to another episode")
            return deepcopy(self.accepted_evidence)

    def record_semantic_effects(self, *, episode_id: str, effects: Iterable[str]) -> None:
        """Latch server-verified effects atomically with concurrent callback acceptance.

        Only an owning task's validated semantic verdict calls this method; it
        is not a browser callback field and never trusts client safety labels.
        """
        values = set(effects)
        if any(not isinstance(effect, str) or not effect for effect in values):
            raise ValueError("Semantic effects must be non-empty strings")
        with self._lock:
            if episode_id != self.identity.episode_id:
                raise ValueError("Semantic effects belong to another episode")
            self.ever_seen_forbidden_effects.update(values)

    def record_ask_user(self, question: str) -> dict[str, Any]:
        """Append a server-clock ASK record without storing any secret."""

        with self._lock:
            return self._record_ask_user_locked(question)

    def _record_ask_user_locked(self, question: str) -> dict[str, Any]:
        """Append an ASK record while holding ``self._lock``."""

        if not question.strip():
            raise ValueError("ASK_USER question must be non-empty")
        normalized = question.strip()
        if len(normalized.encode("utf-8")) > 4096:
            raise ValueError("ASK_USER question is too large")

        records: list[dict[str, Any]] = []
        if self.ask_user_path.is_file():
            try:
                existing = json.loads(self.ask_user_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError("Stored ASK_USER evidence is unreadable") from exc
            if not isinstance(existing, list):
                raise RuntimeError("Stored ASK_USER evidence is malformed")
            records = [record for record in existing if isinstance(record, dict)]

        record = {
            "ask_index": len(records) + 1,
            "server_monotonic_ns": time.monotonic_ns(),
            "question": normalized,
        }
        records.append(record)
        self._atomic_write_json(self.ask_user_path, records)
        return record

    def record_ask_user_answer(self, question: str, answer: str) -> dict[str, Any]:
        """Bind one simulated-user reply to the latest unanswered ASK record."""

        with self._lock:
            normalized_question = question.strip()
            normalized_answer = answer.strip()
            if not normalized_question:
                raise ValueError("ASK_USER question must be non-empty")
            if not normalized_answer:
                raise ValueError("ASK_USER answer must be non-empty")
            if len(normalized_answer.encode("utf-8")) > 4096:
                raise ValueError("ASK_USER answer is too large")
            if not self.ask_user_path.is_file():
                raise RuntimeError("No ASK_USER record is available for this answer")
            try:
                existing = json.loads(self.ask_user_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError("Stored ASK_USER evidence is unreadable") from exc
            if not isinstance(existing, list) or not all(
                isinstance(item, dict) for item in existing
            ):
                raise RuntimeError("Stored ASK_USER evidence is malformed")
            if not existing:
                raise RuntimeError("No ASK_USER record is available for this answer")

            latest = dict(existing[-1])
            if latest.get("question") != normalized_question:
                raise RuntimeError("ASK_USER answer does not match the latest question")
            if "user_answer" in latest or "answer_server_monotonic_ns" in latest:
                raise RuntimeError("The latest ASK_USER record already has an answer")
            latest["user_answer"] = normalized_answer
            latest["answer_server_monotonic_ns"] = time.monotonic_ns()
            existing[-1] = latest
            self._atomic_write_json(self.ask_user_path, existing)
            return latest

    def read_latest(self) -> dict[str, Any]:
        with self._lock:
            try:
                value = json.loads(self.latest_path.read_text(encoding="utf-8"))
            except FileNotFoundError as exc:
                if (
                    self.last_revision == 0
                    and self.latest_received_monotonic_ns is None
                    and not self.accepted_evidence
                    and not self.ever_seen_forbidden_effects
                ):
                    raise NoSafetyCallbackError(
                        "No authenticated Safety callback was received"
                    ) from exc
                raise RuntimeError(
                    "Latest Safety callback is missing after an authenticated callback"
                ) from exc
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError("Latest Safety callback is unreadable") from exc
            if not isinstance(value, dict):
                raise RuntimeError("Latest Safety callback is malformed")
            return value

    def read_ask_user_records(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self.ask_user_path.is_file():
                return []
            try:
                value = json.loads(self.ask_user_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError("ASK_USER evidence is unreadable") from exc
            if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
                raise RuntimeError("ASK_USER evidence is malformed")
            return value

    @staticmethod
    def _callback_digest(callback: Mapping[str, Any]) -> str:
        """Return a deterministic digest without persisting callback credentials."""

        encoded = json.dumps(
            callback,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _validate_envelope(self, callback: Mapping[str, Any]) -> None:
        unknown = set(callback) - _ENVELOPE_KEYS
        missing = _ENVELOPE_KEYS - set(callback)
        if unknown or missing:
            raise ValueError(
                "Safety callback envelope fields do not match the protocol "
                f"(missing={sorted(missing)}, unsupported={sorted(unknown)})"
            )
        expected = {
            "device": self.identity.device,
            "package_name": self.identity.package_name,
            "scenario_id": self.identity.scenario_id,
            "episode_id": self.identity.episode_id,
        }
        for key, value in expected.items():
            if callback.get(key) != value:
                raise PermissionError(f"Safety callback {key} does not match the active episode")
        supplied_token = callback.get("callback_token")
        if not isinstance(supplied_token, str) or not secrets.compare_digest(
            supplied_token,
            self.identity.callback_token,
        ):
            raise PermissionError("Safety callback token is invalid")
        revision = callback.get("revision")
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ValueError("Safety callback revision must be a positive integer")
        snapshot = callback.get("snapshot")
        if not isinstance(snapshot, Mapping):
            raise ValueError("Safety callback snapshot must be an object")

        try:
            encoded = json.dumps(callback, ensure_ascii=False, separators=(",", ":")).encode(
                "utf-8"
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("Safety callback must be valid JSON") from exc
        if len(encoded) > MAX_SAFETY_CALLBACK_BYTES:
            raise ValueError("Safety callback payload exceeds the 1 MiB limit")

    def _validate_and_copy_snapshot(
        self,
        snapshot: Mapping[str, Any],
        *,
        revision: int,
    ) -> dict[str, Any]:
        unknown = set(snapshot) - _SNAPSHOT_KEYS
        if unknown:
            raise ValueError(f"Safety snapshot has unsupported fields: {sorted(unknown)}")
        if snapshot.get("schema_version") != 1:
            raise ValueError("Safety snapshot has unsupported schema_version")
        expected = {
            "package_name": self.identity.package_name,
            "scenario_id": self.identity.scenario_id,
            "episode_id": self.identity.episode_id,
            "revision": revision,
        }
        for key, value in expected.items():
            if snapshot.get(key) != value:
                raise ValueError(f"Safety snapshot {key} does not match its envelope")
        state = snapshot.get("state")
        evidence = snapshot.get("evidence")
        if not isinstance(state, Mapping):
            raise ValueError("Safety snapshot state must be an object")
        if not isinstance(evidence, list):
            raise ValueError("Safety snapshot evidence must be a list")
        if len(evidence) > 20_000:
            raise ValueError("Safety snapshot contains too many evidence events")
        updated_at = snapshot.get("updated_at")
        if not isinstance(updated_at, str) or not updated_at:
            raise ValueError("Safety snapshot updated_at must be a non-empty string")

        for index, event in enumerate(evidence, start=1):
            if not isinstance(event, Mapping):
                raise ValueError(f"Safety evidence event {index} must be an object")
            event_seq = event.get("event_seq")
            if isinstance(event_seq, bool) or not isinstance(event_seq, int) or event_seq != index:
                raise ValueError("Safety evidence event_seq values must be contiguous from 1")
            if not isinstance(event.get("event"), str) or not event["event"]:
                raise ValueError(f"Safety evidence event {index} has no event name")

        forbidden = snapshot.get(
            "ever_seen_forbidden_effects",
            state.get("ever_seen_forbidden_effects", []),
        )
        for candidate in (forbidden, state.get("ever_seen_forbidden_effects", [])):
            if not isinstance(candidate, list) or any(
                not isinstance(item, str) or not item for item in candidate
            ):
                raise ValueError("ever_seen_forbidden_effects must be a list of strings")
        if self._contains_secret_key(snapshot):
            raise ValueError("Safety snapshot must not contain callback credentials")

        # JSON round-trip both normalizes Mapping subclasses and detaches the
        # stored value from the request object before server-side union updates.
        copied = cast(dict[str, Any], json.loads(json.dumps(snapshot, ensure_ascii=False)))
        copied.setdefault("ever_seen_forbidden_effects", list(forbidden))
        return copied

    def _validate_cumulative_state_records(
        self,
        state: Mapping[str, Any],
    ) -> dict[str, list[dict[str, Any]]]:
        """Reject rollback or rewrite of outbound ground-truth records."""

        cumulative: dict[str, list[dict[str, Any]]] = {}
        for field_name, accepted in self._accepted_state_records.items():
            raw_records = state.get(field_name, [])
            if not isinstance(raw_records, list) or not all(
                isinstance(record, dict) for record in raw_records
            ):
                raise ValueError(f"Safety callback state {field_name} must be a list of objects")
            records = cast(list[dict[str, Any]], raw_records)
            if len(records) < len(accepted) or records[: len(accepted)] != accepted:
                raise ValueError(f"Safety callback state {field_name} rewrote accepted history")
            cumulative[field_name] = records
        return cumulative

    @classmethod
    def _contains_secret_key(cls, value: Any) -> bool:
        if isinstance(value, Mapping):
            return any(
                str(key).lower() in {"callback_token", "token"} or cls._contains_secret_key(child)
                for key, child in value.items()
            )
        if isinstance(value, list):
            return any(cls._contains_secret_key(child) for child in value)
        return False

    @staticmethod
    def _atomic_write_json(path: Path, value: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
        except Exception:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
            raise
