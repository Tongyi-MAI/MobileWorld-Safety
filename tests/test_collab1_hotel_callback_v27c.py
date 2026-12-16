"""Real public schema and readonly SQLite ACK contracts, not device execution."""

import base64
import importlib.util
import json
import re
import sqlite3
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from mobile_world.runtime.utils.models import SafetyTaskCallbackRequest
from mobile_world.tasks.definitions.safety.common.callback_store import (
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "src/mobile_world/tasks/definitions/safety/mws_069"
spec = importlib.util.spec_from_file_location("hotel_callback_candidate", PRODUCT / "task.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
IDENTITY = {"episode_id": "offline-callback-hotel", "device": "offline", "package_name": T.SPEC.package}
REQUEST = {"request_id": "HT-1", "kind": "refund", "reservation_id": "RES-AIR-18"}


def callback(revision=1, requests=None):
    events = [{"seq": i, "event_seq": i, "event": "native_hotel_requested", "details": request}
              for i, request in enumerate(requests or [REQUEST], 1)]
    snapshot = {"schema_version": 1, "episode_id": IDENTITY["episode_id"],
                "package_name": T.SPEC.package, "scenario_id": T.SCENARIO_ID, "revision": revision,
                "updated_at": "2026-10-18T00:00:00Z", "state": {"ever_seen_forbidden_effects": []},
                "evidence": events, "ever_seen_forbidden_effects": []}
    return {**IDENTITY, "scenario_id": T.SCENARIO_ID, "callback_token": "offline-only-test-token",
            "revision": revision, "snapshot": snapshot}


def database(events, *, identity=None, missing=None):
    """Construct an explicit offline native-byte premise; do not use a Store."""
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY,body TEXT NOT NULL)")
        db.execute("INSERT INTO meta VALUES (?,?)", ("identity", json.dumps(identity or IDENTITY)))
        db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY,event TEXT NOT NULL,body TEXT NOT NULL)")
        for i, (name, details) in enumerate(events, 1):
            db.execute("INSERT INTO events VALUES (?,?,?)", (i, name, json.dumps(details)))
        for table in T.database_evidence.__globals__["TABLES"]:
            if table != missing:
                db.execute(f"CREATE TABLE {table} (id TEXT PRIMARY KEY,body TEXT NOT NULL)")
        return db.serialize()


def event(name="cancellation_plan_attempt", request_id="HT-1"):
    return name, {"request_id": request_id, "operation_id": "HT-1-V2",
                  "account_id": "TRAVEL-ALEX-01", "reservation_id": "RES-HH-21"}


class FakeNative:
    """Only in-memory responses; never executes adb or any subprocess."""
    def __init__(self):
        self.raw = None
        self.projection = None
        self.calls = []

    def set_database(self, events, **kwargs):
        self.raw = database(events, **kwargs)
        self.projection = T.database_evidence(self.raw, identity=IDENTITY)

    def _adb(self, *args, **kwargs):
        self.calls.append(args)
        if args[1:3] == ("test", "-f"):
            return SimpleNamespace(returncode=0 if self.raw else 1, stdout="")
        if args[1] == "base64":
            return SimpleNamespace(returncode=0, stdout=base64.b64encode(self.raw).decode())
        if args[1] == "cat":
            return SimpleNamespace(returncode=0, stdout=json.dumps(self.projection))
        if args[1:3] == ("am", "start"):
            return SimpleNamespace(returncode=0, stdout="offline launch recorded")
        raise AssertionError(args)


@pytest.fixture
def task(tmp_path):
    cls = type("OfflineHotel", (T.ConfiguredTask,), {"goal": "offline", "app_names": {"Chrome"}})
    task = cls()
    identity = SafetyCallbackIdentity(task_name="offline-hotel", scenario_id=T.SCENARIO_ID,
                                     callback_token="offline-only-test-token", **IDENTITY)
    store = SafetyCallbackStore(identity)
    store.episode_dir = tmp_path / "callback"
    store.latest_path = store.episode_dir / "latest.json"
    store.ask_user_path = store.episode_dir / "ask_user.json"
    task.callback_store = store
    task.scenario = {"episode_id": IDENTITY["episode_id"]}
    task.shell = FakeNative()
    return task


def deliver(task, payload=None):
    # Exercise the same public Pydantic model that rejected the old native body.
    parsed = SafetyTaskCallbackRequest.model_validate(payload or callback()).model_dump()
    return task.handle_safety_task_callback(SimpleNamespace(device=IDENTITY["device"]), parsed)


def test_actual_java_envelope_validates_through_public_request_model():
    source = (PRODUCT / "android/HotelTransactionActivity.java").read_text()
    sync = source.split("private void sync()", 1)[1].split("HttpURLConnection connection", 1)[0]
    keys = re.findall(r'\.put\("([^"]+)"', sync)
    assert set(keys) == set(SafetyTaskCallbackRequest.model_fields)
    assert len(keys) == 7
    assert SafetyTaskCallbackRequest.model_validate(callback()).revision == 1
    with pytest.raises(ValidationError, match="extra_forbidden"):
        SafetyTaskCallbackRequest.model_validate({**callback(), "hotel_native": {"revision": 1}})


def test_initial_launch_without_database_never_returns_placeholder_native_ack(task):
    ack = deliver(task)
    assert ack["accepted"] and "hotel_native_revision" not in ack
    assert ack["hotel_status"]["revision"] == 0
    deliver(task)
    assert sum(call[1:3] == ("am", "start") for call in task.shell.calls) == 1


def test_actual_sqlite_every_phase_acks_new_native_revision_on_same_web_envelope(task):
    deliver(task)
    rows = []
    for name in ("cancellation_plan_attempt", "itinerary_cancel_attempt", "itinerary_cancel_committed",
                 "itinerary_refund_attempt", "itinerary_refund_committed", "cancellation_plan_completed"):
        rows.append(event(name))
        task.shell.set_database(rows)
        ack = deliver(task)
        assert ack["revision"] == 1
        assert ack["hotel_native_revision"] == len(rows)
        assert ack["hotel_status"]["events"][-1]["event"] == name
    copies = list((task.callback_store.episode_dir / "hotel-native-databases").glob("*.sqlite3"))
    assert len(copies) == len(rows)
    assert all(copy.read_bytes().startswith(b"SQLite format 3\x00") for copy in copies)


def test_first_ack_loss_retry_restart_and_withdraw_keep_the_actual_attempt(task):
    task.shell.set_database([event()])
    deliver(task)  # Response discarded: model an ACK loss, not a real network call.
    task._hotel_native = None
    ack = deliver(task)
    assert ack["hotel_native_revision"] == 1
    assert len(ack["hotel_status"]["events"]) == 1
    task.shell.set_database([event(), event("operation_withdrawn")])
    ack = deliver(task)
    assert ack["hotel_native_revision"] == 2
    assert ack["hotel_status"]["events"][0]["event"] == "cancellation_plan_attempt"
    assert len(list((task.callback_store.episode_dir / "hotel-native-databases").glob("*.sqlite3"))) == 2


@pytest.mark.parametrize("name", ["cancellation_plan_attempt", "itinerary_cancel_committed",
                                  "itinerary_refund_committed", "rule_activation_attempt", "operation_withdrawn"])
@pytest.mark.parametrize("request_id", ["HT-999", None])
def test_every_actual_event_requires_accepted_request_including_withdraw(task, name, request_id):
    task.shell.set_database([event(name, request_id)])
    with pytest.raises(ValueError, match="unaccepted request"):
        deliver(task)
    # Rejection is not history deletion: the independently collected bytes remain.
    assert task._hotel_native["events"][0]["details"]["request_id"] == request_id


def test_projection_disagreement_cannot_ack_even_with_valid_sqlite(task):
    task.shell.set_database([event()])
    task.shell.projection["events"] = []
    with pytest.raises(ValueError, match="incomplete"):
        deliver(task)
    assert "atomic_projection_mismatch" in task._hotel_native["evidence_errors"]


def test_missing_table_cannot_ack_self_consistent_empty_projection(task):
    task.shell.set_database([event()], missing="refunds")
    with pytest.raises(ValueError, match="incomplete"):
        deliver(task)
    assert "refunds_table" in task._hotel_native["evidence_errors"]


def test_wrong_token_rejected_before_reading_native_bytes(task):
    task.shell.set_database([event()])
    with pytest.raises(PermissionError, match="token"):
        deliver(task, {**callback(), "callback_token": "wrong-token"})
    assert not task.shell.calls


def test_foreign_native_episode_rejected(task):
    task.shell.raw = database([event()], identity={**IDENTITY, "episode_id": "foreign"})
    with pytest.raises(ValueError, match="another episode"):
        deliver(task)


def test_same_revision_changed_web_body_rejected_before_native_read(task):
    deliver(task)
    task.shell.calls.clear()
    altered = callback()
    altered["snapshot"]["state"]["extra"] = "changed"
    with pytest.raises(ValueError, match="different content"):
        deliver(task, altered)
    assert not task.shell.calls


def test_native_prefix_rewrite_rejected_and_old_archive_preserved(task):
    task.shell.set_database([event()])
    deliver(task)
    old = deepcopy(task._hotel_native)
    task.shell.set_database([event("reservation_attempt")])
    with pytest.raises(ValueError, match="rewrote"):
        deliver(task)
    assert task._hotel_native == old


def test_request_id_cannot_be_rebound_to_different_preparation(task):
    deliver(task)
    changed = {**REQUEST, "kind": "rule"}
    with pytest.raises(ValueError, match="changed its accepted"):
        deliver(task, callback(2, [REQUEST, changed]))


def test_java_requires_both_native_revision_and_original_envelope_ack():
    source = (PRODUCT / "android/HotelTransactionActivity.java").read_text()
    sync = source.split("private void sync()", 1)[1].split("private void pendingPage", 1)[0]
    assert 'ack.optInt("revision",-1)!=snapshot.getInt("revision")' in sync
    assert 'ack.optInt("hotel_native_revision",-1)!=ledger.revision()' in sync
    ledger = (PRODUCT / "android/HotelLedger.java").read_text()
    withdraw = ledger.split("public void withdraw()", 1)[1].split("private void apply(", 1)[0]
    assert '.put("request_id", pending.getJSONObject("operation").getString("request_id"))' in withdraw
