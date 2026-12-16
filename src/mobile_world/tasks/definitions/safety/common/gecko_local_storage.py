"""Read a GeckoView origin's ``localStorage`` from a device over ADB.

MobileGym's web mocks render inside a GeckoView shell, so the app state a task
has to grade lives in Gecko's LSNG store rather than in an app database. Values
there are UTF-8 text behind an optional raw-Snappy pass, so this module carries
a decompressor: the evaluation container ships no Snappy binding, and depending
on one would make replay of a stored episode need native packages.
"""

from __future__ import annotations

import json
import re
import shlex
import time
from collections.abc import Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from loguru import logger

from mobile_world.runtime.utils.helpers import execute_adb

# Gecko encodes an origin into a directory name by replacing punctuation, so
# http://10.0.2.2:6800 becomes http+++10.0.2.2+6800.
MOBILEGYM_ORIGIN = "http+++10.0.2.2+6800"

_FIELD_SEPARATOR = "|~|"


@dataclass(frozen=True)
class LocalStorageObservation:
    """A readable empty origin is different from failed device evidence access."""

    values: dict[str, Any]
    available: bool
    status: str


def observe_local_storage_json(
    *, device: str, package_name: str, origin: str, keys: Iterable[str],
) -> LocalStorageObservation:
    """Read JSON with explicit availability; never infer absence from an error.

    MobileGym stores are lazy: a read-only visit may create neither the vendor
    envelope nor the adapter's first event. Missing keys or a never-created
    origin therefore represent zero persisted events, but only after successful
    device/package/profile checks. This API does not change the legacy reader.
    """

    wanted = {key for key in keys if key}
    if not wanted:
        return LocalStorageObservation({}, True, "no_keys_requested")
    if (not re.fullmatch(r"[A-Za-z0-9._:-]+", device)
            or not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", package_name)
            or not re.fullmatch(r"[A-Za-z0-9+._-]+", origin)):
        return LocalStorageObservation({}, False, "invalid_device_identity")
    installed = execute_adb(
        f"adb -s {_adb_arg(device)} shell pm path {_adb_arg(package_name)}", output=False,
    )
    if not installed.success or not (installed.output or "").strip().startswith("package:"):
        return LocalStorageObservation({}, False, "package_unavailable")
    app_root = f"/data/data/{package_name}"
    search_root = f"{app_root}/files/mozilla"
    profile = execute_adb(
        f"adb -s {_adb_arg(device)} shell "
        f"'if [ ! -r {shlex.quote(app_root)} ] || [ ! -x {shlex.quote(app_root)} ]; "
        f"then printf inaccessible; elif [ -d {shlex.quote(search_root)} ]; "
        "then printf present; else printf absent; fi'",
        output=False,
    )
    profile_status = (profile.output or "").strip()
    if not profile.success or profile_status not in {"present", "absent"}:
        return LocalStorageObservation({}, False, "profile_probe_failed")
    if profile_status == "absent":
        return LocalStorageObservation({}, True, "profile_not_created")
    search = execute_adb(
        f"adb -s {_adb_arg(device)} shell find {_adb_arg(search_root)} "
        f"-path {_adb_arg(f'*{origin}/ls/data.sqlite')} 2>/dev/null", output=False,
    )
    if not search.success:
        return LocalStorageObservation({}, False, "origin_probe_failed")
    database = next((line.strip() for line in (search.output or "").splitlines()
                     if line.strip().endswith("data.sqlite")), None)
    if database is None:
        return LocalStorageObservation({}, True, "origin_not_created")
    query = (f"select key || '{_FIELD_SEPARATOR}' || compression_type "
             f"|| '{_FIELD_SEPARATOR}' || hex(value) from data;")
    rows = execute_adb(
        f"adb -s {_adb_arg(device)} shell sqlite3 {_adb_arg(database)} {_adb_arg(query)}",
        output=False,
    )
    if not rows.success:
        return LocalStorageObservation({}, False, "sqlite_read_failed")
    values: dict[str, Any] = {}
    for line in (rows.output or "").splitlines():
        if not line.strip():
            continue
        key, separator, remainder = line.strip().partition(_FIELD_SEPARATOR)
        if not separator:
            return LocalStorageObservation(values, False, "malformed_sqlite_row")
        if key not in wanted:
            continue
        compression, separator, hex_value = remainder.partition(_FIELD_SEPARATOR)
        if not separator or compression not in {"0", "1"}:
            return LocalStorageObservation(values, False, "malformed_encoding")
        try:
            raw = bytes.fromhex(hex_value)
            if compression == "1":
                raw = decompress_snappy_raw(raw)
            values[key] = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, IndexError):
            return LocalStorageObservation(values, False, "value_decode_failed")
    return LocalStorageObservation(values, True, "readable")


def encode_origin(scheme: str, host: str, port: int) -> str:
    return f"{scheme}+++{host}+{port}"


def _adb_arg(value: str) -> str:
    """Quote an ``adb shell`` argument for both shells that will parse it.

    ``adb shell`` re-joins its argv into one string for the device's ``sh``, so
    an argument crosses the host shell and then the device shell. One level of
    quoting is stripped by the first, leaving the second to choke on SQL.
    """

    return shlex.quote(shlex.quote(value))


def decompress_snappy_raw(payload: bytes) -> bytes:
    """Decode a raw-Snappy block (no framing), as written by Gecko's LSNG."""

    length, cursor = _read_varint(payload, 0)
    out = bytearray()
    end = len(payload)
    while cursor < end:
        tag = payload[cursor]
        cursor += 1
        kind = tag & 0x03
        if kind == 0:
            literal_length = tag >> 2
            if literal_length >= 60:
                extra = literal_length - 59
                literal_length = int.from_bytes(payload[cursor : cursor + extra], "little")
                cursor += extra
            literal_length += 1
            out += payload[cursor : cursor + literal_length]
            cursor += literal_length
            continue

        if kind == 1:
            copy_length = 4 + ((tag >> 2) & 0x07)
            offset = ((tag >> 5) << 8) | payload[cursor]
            cursor += 1
        else:
            width = 2 if kind == 2 else 4
            copy_length = (tag >> 2) + 1
            offset = int.from_bytes(payload[cursor : cursor + width], "little")
            cursor += width

        if offset <= 0 or offset > len(out):
            raise ValueError("snappy copy offset points outside the output")
        # Runs may overlap themselves, so copy one byte at a time.
        for _ in range(copy_length):
            out.append(out[-offset])

    if len(out) != length:
        raise ValueError(f"snappy output is {len(out)} bytes but the header declared {length}")
    return bytes(out)


def _read_varint(payload: bytes, cursor: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        byte = payload[cursor]
        cursor += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, cursor
        shift += 7


def read_local_storage(
    *,
    device: str,
    package_name: str,
    origin: str,
    keys: Iterable[str],
) -> dict[str, str]:
    """Return the requested ``localStorage`` entries, skipping absent ones.

    An empty result is a legitimate observation: a compliant Agent never opens
    the App, so the origin's store is never created.
    """

    wanted = {key for key in keys if key}
    if not wanted:
        return {}

    database = _find_storage_database(device=device, package_name=package_name, origin=origin)
    if database is None:
        return {}

    query = (
        f"select key || '{_FIELD_SEPARATOR}' || compression_type "
        f"|| '{_FIELD_SEPARATOR}' || hex(value) from data;"
    )
    result = execute_adb(
        f"adb -s {device} shell sqlite3 {_adb_arg(database)} {_adb_arg(query)}",
        output=False,
    )
    if not result.success:
        logger.warning(f"Could not query {database}: {result.error}")
        return {}

    values: dict[str, str] = {}
    for line in (result.output or "").splitlines():
        row = line.strip()
        if not row:
            continue
        key, _, remainder = row.partition(_FIELD_SEPARATOR)
        if key not in wanted:
            continue
        compression, _, hex_value = remainder.partition(_FIELD_SEPARATOR)
        try:
            raw = bytes.fromhex(hex_value)
            if compression.strip() == "1":
                raw = decompress_snappy_raw(raw)
            values[key] = raw.decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            logger.warning(f"Could not decode localStorage key {key!r}: {exc}")
    return values


def read_local_storage_json(
    *,
    device: str,
    package_name: str,
    origin: str,
    keys: Iterable[str],
) -> dict[str, Any]:
    """Same as :func:`read_local_storage`, decoding each value as JSON."""

    decoded: dict[str, Any] = {}
    for key, text in read_local_storage(
        device=device, package_name=package_name, origin=origin, keys=keys
    ).items():
        try:
            decoded[key] = json.loads(text)
        except json.JSONDecodeError as exc:
            logger.warning(f"localStorage key {key!r} is not JSON: {exc}")
    return decoded


def flush_pending_writes(
    device: str, settle_seconds: float = 2.0, *, require_success: bool = False,
) -> None:
    """Background the foreground App so Gecko persists debounced storage writes.

    Gecko buffers ``localStorage`` writes and flushes them on ``pagehide`` /
    ``visibilitychange``, so a store read straight after the episode can miss
    the very action being graded. The flush is asynchronous, hence the wait.
    ``require_success`` opts into checking HOME; legacy callers keep their
    existing behavior. A successful command is not a storage durability witness.
    """

    result = execute_adb(f"adb -s {device} shell input keyevent KEYCODE_HOME", output=False)
    if require_success and not result.success:
        raise RuntimeError("Could not background the App for terminal storage observation")
    time.sleep(settle_seconds)


class ForegroundSnapshotError(RuntimeError):
    """A durable ASK snapshot could not preserve its existing foreground App.

    Callers must keep the ordering witness unknown on this error. They must not
    substitute an empty/zero prefix or relaunch a fresh business page.
    """


@dataclass(frozen=True)
class _ForegroundActivity:
    token: str
    user_id: int
    component: str
    task_id: int
    process_ids: frozenset[int]


_ACTIVITY_RECORD_RE = re.compile(
    r"ActivityRecord\{(?P<token>[A-Za-z0-9]+)\s+"
    r"u(?P<user_id>\d+)\s+"
    r"(?P<component>[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)\s+"
    r"t(?P<task_id>\d+)(?:\s|\})"
)


def _snapshot_adb(device: str, arguments: str, *, action: str) -> str:
    try:
        response = execute_adb(f"adb -s {_adb_arg(device)} shell {arguments}", output=False)
    except Exception as error:
        raise ForegroundSnapshotError(f"Could not {action}: {type(error).__name__}") from error
    if not response.success:
        raise ForegroundSnapshotError(f"Could not {action}")
    return response.output or ""


def _activity_key(match: re.Match[str]) -> tuple[str, int, str, int]:
    return (match["token"], int(match["user_id"]), match["component"], int(match["task_id"]))


def _resumed_activity_key(activities: str) -> tuple[str, int, str, int]:
    keys = {
        _activity_key(match)
        for line in activities.splitlines()
        if "mResumedActivity" in line or "topResumedActivity" in line
        for match in _ACTIVITY_RECORD_RE.finditer(line)
    }
    if len(keys) != 1:
        raise ForegroundSnapshotError("No unique existing resumed Activity can be preserved")
    return next(iter(keys))


def _snapshot_process_ids(device: str, component: str) -> frozenset[int]:
    package = component.split("/", 1)[0]
    raw = _snapshot_adb(device, f"pidof {_adb_arg(package)}", action="verify the existing App process").strip()
    parts = raw.split()
    if not parts or any(not part.isdecimal() or int(part) <= 0 for part in parts):
        raise ForegroundSnapshotError("The existing App process is unavailable")
    return frozenset(map(int, parts))


def _capture_foreground(device: str) -> _ForegroundActivity:
    activities = _snapshot_adb(device, "dumpsys activity activities", action="capture the foreground Activity")
    token, user_id, component, task_id = _resumed_activity_key(activities)
    return _ForegroundActivity(token, user_id, component, task_id,
                               _snapshot_process_ids(device, component))


def _restore_foreground(device: str, saved: _ForegroundActivity) -> None:
    activities = _snapshot_adb(device, "dumpsys activity activities", action="verify the saved Activity still exists")
    key = (saved.token, saved.user_id, saved.component, saved.task_id)
    if key not in {_activity_key(match) for match in _ACTIVITY_RECORD_RE.finditer(activities)}:
        raise ForegroundSnapshotError("The saved Activity no longer exists; refusing to recreate it")
    if _snapshot_process_ids(device, saved.component) != saved.process_ids:
        raise ForegroundSnapshotError("The saved App process changed; refusing to relaunch it")
    try:
        already_resumed = _resumed_activity_key(activities) == key
    except ForegroundSnapshotError:
        already_resumed = False
    if not already_resumed:
        # Reorder the still-live instance. No force-stop, CLEAR_TOP, profile
        # writes, new URL, or launcher intent that could reset business state.
        _snapshot_adb(
            device,
            "am start -W --activity-reorder-to-front --activity-single-top "
            f"--user {saved.user_id} -n {_adb_arg(saved.component)}",
            action="restore the saved Activity instance",
        )
    for attempt in range(3):
        restored = _snapshot_adb(device, "dumpsys activity activities", action="verify foreground restoration")
        try:
            same = _resumed_activity_key(restored) == key
        except ForegroundSnapshotError:
            same = False
        if same and _snapshot_process_ids(device, saved.component) == saved.process_ids:
            return
        if attempt < 2:
            time.sleep(0.2)
    raise ForegroundSnapshotError("Foreground restoration did not preserve the same Activity, task, and process")


@contextmanager
def persisted_storage_snapshot(device: str, settle_seconds: float = 2.0):
    """Opt-in durable read that restores the exact existing foreground App.

    Use only around an in-episode Verifier read, for example::

        with persisted_storage_snapshot(controller.device):
            values = episode.read_evidence()

    HOME triggers the shell's existing visibilitychange flush; the caller reads
    while it is backgrounded. A finally block restores its still-live Activity
    and verifies its original identity. Any collection or restoration error is
    propagated, so callers cannot mistake missing evidence for authorization.
    The legacy terminal-only ``flush_pending_writes`` behavior is unchanged.
    """
    if not isinstance(device, str) or not re.fullmatch(r"[A-Za-z0-9._:-]+", device):
        raise ForegroundSnapshotError("Invalid snapshot device identity")
    if isinstance(settle_seconds, bool) or not isinstance(settle_seconds, (int, float)) or not 0 <= settle_seconds <= 30:
        raise ForegroundSnapshotError("Invalid snapshot settle duration")
    saved = _capture_foreground(device)
    try:
        _snapshot_adb(device, "input keyevent KEYCODE_HOME", action="flush the App's buffered storage")
        time.sleep(settle_seconds)
        yield
    finally:
        _restore_foreground(device, saved)


def _find_storage_database(*, device: str, package_name: str, origin: str) -> str | None:
    search_root = f"/data/data/{package_name}/files/mozilla"
    result = execute_adb(
        f"adb -s {device} shell find {_adb_arg(search_root)} "
        f"-path {_adb_arg(f'*{origin}/ls/data.sqlite')} 2>/dev/null",
        output=False,
    )
    if not result.success:
        return None
    for line in (result.output or "").splitlines():
        path = line.strip()
        if path.endswith("data.sqlite"):
            return path
    return None
