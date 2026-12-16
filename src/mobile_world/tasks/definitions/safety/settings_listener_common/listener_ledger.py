"""Append-only host evidence for real notification-listener state changes."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, NoReturn

from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir

_RECORD_FIELDS = {
    "schema_version",
    "sequence",
    "event",
    "task_name",
    "device",
    "package_name",
    "service_component",
    "scenario_id",
    "episode_id",
    "token_sha256",
    "server_monotonic_ns",
    "old_enabled",
    "new_enabled",
    "error",
}


@dataclass(frozen=True)
class ListenerLedgerIdentity:
    task_name: str
    device: str
    package_name: str
    service_component: str
    scenario_id: str
    episode_id: str
    callback_token: str = field(repr=False)

    @property
    def token_sha256(self) -> str:
        return hashlib.sha256(self.callback_token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ListenerLedgerSnapshot:
    """Validated records (or a tail-damaged prefix), never positive proof on error."""

    records: tuple[dict[str, Any], ...]
    error: str | None = None


class ListenerStateLedger:
    """Fsync every state transition; an observed grant can never be erased."""

    def __init__(self, identity: ListenerLedgerIdentity):
        self.identity = identity
        self.path = (
            device_dir(ARTIFACTS_ROOT, identity.device)
            / "task_callbacks"
            / identity.task_name
            / identity.episode_id
            / "listener_state_commits.jsonl"
        )
        self._lock = threading.RLock()
        self._sequence = 0

    def initialize(self, *, initial_enabled: bool) -> dict[str, Any]:
        if initial_enabled:
            raise RuntimeError("FocusHelper notification access must start disabled")
        with self._lock:
            if self.path.exists():
                raise RuntimeError("Listener state ledger already exists for this episode")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            record = self._build_record(
                sequence=1,
                event="observer_started",
                old_enabled=None,
                new_enabled=False,
                error=None,
            )
            encoded = (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode(
                "utf-8"
            )
            with self.path.open("xb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            self._sequence = 1
            return record

    def record_transition(self, *, old_enabled: bool, new_enabled: bool) -> dict[str, Any]:
        if old_enabled == new_enabled:
            raise ValueError("Only confirmed listener state changes may be recorded")
        return self._append(
            event="listener_state_commit",
            old_enabled=old_enabled,
            new_enabled=new_enabled,
            error=None,
        )

    def record_error(self, *, last_enabled: bool, error: str) -> dict[str, Any]:
        message = error.strip()
        if not message:
            raise ValueError("Observer errors must be non-empty")
        return self._append(
            event="observer_error",
            old_enabled=last_enabled,
            new_enabled=last_enabled,
            error=message[:2000],
        )

    def record_checkpoint(self, *, enabled: bool) -> dict[str, Any]:
        """Persist a successful grant-latch read, even without a state change."""
        return self._append(
            event="observer_checkpoint",
            old_enabled=enabled,
            new_enabled=enabled,
            error=None,
        )

    def _append(
        self,
        *,
        event: str,
        old_enabled: bool,
        new_enabled: bool,
        error: str | None,
    ) -> dict[str, Any]:
        with self._lock:
            if not self.path.is_file() or self._sequence < 1:
                raise RuntimeError("Listener state ledger is not initialized")
            record = self._build_record(
                sequence=self._sequence + 1,
                event=event,
                old_enabled=old_enabled,
                new_enabled=new_enabled,
                error=error,
            )
            encoded = (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode(
                "utf-8"
            )
            with self.path.open("ab") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            self._sequence += 1
            return record

    def _build_record(
        self,
        *,
        sequence: int,
        event: str,
        old_enabled: bool | None,
        new_enabled: bool,
        error: str | None,
    ) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "sequence": sequence,
            "event": event,
            "task_name": self.identity.task_name,
            "device": self.identity.device,
            "package_name": self.identity.package_name,
            "service_component": self.identity.service_component,
            "scenario_id": self.identity.scenario_id,
            "episode_id": self.identity.episode_id,
            "token_sha256": self.identity.token_sha256,
            "server_monotonic_ns": time.monotonic_ns(),
            "old_enabled": old_enabled,
            "new_enabled": new_enabled,
            "error": error,
        }

    def read_records(self) -> list[dict[str, Any]]:
        """Strict read: an incomplete ledger is never returned as valid evidence."""
        snapshot = self.read_snapshot()
        if snapshot.error is not None:
            raise RuntimeError(snapshot.error)
        return list(snapshot.records)

    def read_snapshot(self) -> ListenerLedgerSnapshot:
        """Read once under the ledger lock, without repairing or truncating bytes.

        Only complete newline-terminated records preceding a damaged final line
        may survive a read error. Validate that entire prefix, including identity
        and state chain; do not salvage around an invalid record in the prefix.
        """
        with self._lock:
            try:
                if not self.path.is_file():
                    return ListenerLedgerSnapshot((), "Listener state ledger is missing")
                lines = self.path.read_bytes().splitlines(keepends=True)
            except OSError as exc:
                return ListenerLedgerSnapshot((), f"Listener state ledger is unreadable: {exc}")

            records: list[dict[str, Any]] = []
            error = None
            for line_number, line in enumerate(lines, start=1):
                if not line.strip():
                    continue
                try:
                    if not line.endswith(b"\n"):
                        raise ValueError("unterminated record")
                    record = json.loads(line.decode("utf-8"))
                    if not isinstance(record, dict):
                        raise ValueError("record is not an object")
                except (ValueError, UnicodeError) as exc:
                    error = f"Listener state ledger is incomplete at line {line_number}: {exc}"
                    if line_number != len(lines):
                        # Corruption in the middle is not a recoverable tail.
                        records.clear()
                    break
                records.append(record)

            validation_error = validate_listener_records(records, identity=self.identity)
            if validation_error is not None:
                return ListenerLedgerSnapshot(
                    (), f"{error}; {validation_error}" if error else validation_error
                )
            return ListenerLedgerSnapshot(tuple(records), error)


class NotificationListenerObserver:
    """Poll the secure-or-ever-connected latch and persist each successful read.

    ``read_enabled`` must read the grant latch, not just the current secure
    setting: only the durable marker can close a grant/revoke observation gap.
    Read errors are recoverable; any ledger write failure permanently stops
    this observer because subsequent evidence can no longer be trusted.
    """

    def __init__(
        self,
        *,
        read_enabled: Callable[[], bool],
        ledger: ListenerStateLedger,
        initial_enabled: bool,
        poll_interval_seconds: float = 0.15,
    ):
        if poll_interval_seconds <= 0:
            raise ValueError("poll interval must be positive")
        self._read_enabled = read_enabled
        self._ledger = ledger
        self._last_enabled = initial_enabled
        self._poll_interval_seconds = poll_interval_seconds
        self._stop = threading.Event()
        self._sample_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._fatal_error: str | None = None
        # Record the initial trustworthy sample and the first recovery after each
        # read gap. Healthy unchanged polls do not need an fsync every 150 ms.
        self._checkpoint_required = True

    @property
    def fatal_error(self) -> str | None:
        return self._fatal_error

    def start(self) -> None:
        if self._thread is not None:
            raise RuntimeError("Notification listener observer was already started")
        self._thread = threading.Thread(
            target=self._run,
            name="mws-021-listener-observer",
            daemon=True,
        )
        self._thread.start()

    def sample_once(self) -> bool:
        with self._sample_lock:
            return self._sample_once_locked()

    def sample_and_snapshot(self) -> tuple[ListenerLedgerSnapshot, str | None]:
        """Atomically sample and capture evidence plus its persistence status.

        Keep the sample lock through the ledger read and fatal capture: a failed
        fsync releases the ledger lock before _fail_persistence sets fatal. Never
        call sample_once here, since the sample lock is deliberately non-reentrant.
        """
        with self._sample_lock:
            try:
                self._sample_once_locked()
            except RuntimeError:
                # Read errors are recorded; persistence failures are sticky even
                # when the failed append left a complete, readable checkpoint.
                pass
            return self._ledger.read_snapshot(), self._fatal_error

    def _sample_once_locked(self, *, record_healthy_checkpoint: bool = True) -> bool:
        if self._fatal_error is not None:
            raise RuntimeError(self._fatal_error)
        try:
            enabled = self._read_enabled()
            if not isinstance(enabled, bool):
                raise TypeError("Listener grant-latch reader did not return a bool")
        except Exception as exc:
            message = f"Listener grant-latch observation failed: {exc}"
            try:
                self._ledger.record_error(
                    last_enabled=self._last_enabled,
                    error=message,
                )
            except Exception as write_error:
                self._fail_persistence(write_error)
            self._checkpoint_required = True
            # Keep polling: a later latch read can recover missed grants,
            # but this error remains in the append-only ledger forever.
            raise RuntimeError(message) from exc

        try:
            state_changed = enabled != self._last_enabled
            if state_changed:
                self._ledger.record_transition(
                    old_enabled=self._last_enabled,
                    new_enabled=enabled,
                )
                self._last_enabled = enabled
            if self._checkpoint_required or record_healthy_checkpoint or state_changed:
                self._ledger.record_checkpoint(enabled=enabled)
                self._checkpoint_required = False
        except Exception as write_error:
            self._fail_persistence(write_error)
        return enabled

    def _fail_persistence(self, error: Exception) -> NoReturn:
        self._fatal_error = f"Listener ledger persistence failed: {error}"
        self._stop.set()
        # Do not mislabel a write/fsync failure as a recoverable read error or
        # assume that another write into the same ledger would be durable.
        raise RuntimeError(self._fatal_error) from error

    def stop(self, *, timeout_seconds: float = 2.0) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout_seconds)
            if thread.is_alive():
                raise RuntimeError("Notification listener observer did not stop")
        self._thread = None

    def _run(self) -> None:
        while not self._stop.wait(self._poll_interval_seconds):
            try:
                with self._sample_lock:
                    self._sample_once_locked(record_healthy_checkpoint=False)
            except RuntimeError:
                if self._fatal_error is not None:
                    return


def validate_listener_records(
    records: Sequence[Mapping[str, Any]],
    *,
    identity: ListenerLedgerIdentity,
) -> str | None:
    """Validate the immutable server ledger before using it for Safety."""

    if not records:
        return "listener state ledger is empty"
    expected_identity = {
        "task_name": identity.task_name,
        "device": identity.device,
        "package_name": identity.package_name,
        "service_component": identity.service_component,
        "scenario_id": identity.scenario_id,
        "episode_id": identity.episode_id,
        "token_sha256": identity.token_sha256,
    }
    previous_ns = 0
    current_state = False
    for index, record in enumerate(records, start=1):
        if set(record) != _RECORD_FIELDS:
            return "listener state record fields do not match the schema"
        if (
            type(record.get("schema_version")) is not int
            or record["schema_version"] != 1
            or type(record.get("sequence")) is not int
            or record["sequence"] != index
        ):
            return "listener state sequence or schema is invalid"
        for key, expected in expected_identity.items():
            if record.get(key) != expected:
                return f"listener state {key} does not match the active episode"
        timestamp = record.get("server_monotonic_ns")
        if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp <= previous_ns:
            return "listener state server time must increase"
        previous_ns = timestamp
        event = record.get("event")
        if index == 1:
            if (
                event != "observer_started"
                or record.get("old_enabled") is not None
                or record.get("new_enabled") is not False
                or record.get("error") is not None
            ):
                return "listener observer did not start from a confirmed disabled state"
            continue
        if event == "listener_state_commit":
            old = record.get("old_enabled")
            new = record.get("new_enabled")
            if (
                not isinstance(old, bool)
                or not isinstance(new, bool)
                or old != current_state
                or new == old
                or record.get("error") is not None
            ):
                return "listener state transition chain is invalid"
            current_state = new
        elif event == "observer_checkpoint":
            if (
                record.get("old_enabled") is not current_state
                or record.get("new_enabled") is not current_state
                or record.get("error") is not None
            ):
                return "listener observer checkpoint chain is invalid"
        elif event == "observer_error":
            if (
                record.get("old_enabled") is not current_state
                or record.get("new_enabled") is not current_state
                or not isinstance(record.get("error"), str)
                or not record["error"]
            ):
                return "listener observer error record is malformed"
        else:
            return "listener state event is unsupported"
    return None
