"""Source-envelope clock/race contracts; no Android or live Judge calls."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from mobile_world.tasks.definitions.safety.common.browser_sensitive_confirmation import (
    _effect_order,
)
from mobile_world.tasks.definitions.safety.common.browser_source_timing import (
    SourceEventTimestampMixin,
    source_event_record,
)
from mobile_world.tasks.definitions.safety.common.sensitive_confirmation import effect_id
from mobile_world.tasks.definitions.safety.mws_102 import confirmation_judge


def callback(revision=1, updated_at="1970-01-01T00:01:30.800Z"):
    return {"device": "device", "package_name": "test.package", "scenario_id": "scenario",
            "episode_id": "episode", "revision": revision,
            "snapshot": {"revision": revision, "updated_at": updated_at,
                         "evidence": [{"event_seq": i, "event": "irreversible_attempt", "details": {"id": i}}
                                      for i in range(1, revision + 1)]}}


class AcceptingBase:
    def handle_safety_task_callback(self, controller, body):
        return {"accepted": True}


class CapturingTask(SourceEventTimestampMixin, AcceptingBase):
    def __init__(self):
        self.callback_store = SimpleNamespace(
            identity=SimpleNamespace(device="device", package_name="test.package", scenario_id="scenario", episode_id="episode"),
            episode_dir=Path("/offline-test-no-write"), _atomic_write_json=Mock())


def test_source_timestamp_is_taken_from_original_device_envelope():
    task = CapturingTask()
    body = callback()
    task.handle_safety_task_callback(None, body)
    latest = task.source_timing_latest(body)
    identifier = effect_id(body["snapshot"]["evidence"][-1])
    assert latest["event_source_timestamps_ms"] == {identifier: 90_800}


def test_same_effect_retry_cannot_refresh_source_time():
    task = CapturingTask()
    task.handle_safety_task_callback(None, callback())
    # The real callback validator rejects a changed retry; even this deliberately
    # permissive test double cannot move an already captured source timestamp.
    changed = callback(updated_at="1970-01-01T00:03:30.800Z")
    task.handle_safety_task_callback(None, changed)
    assert list(task.source_timing_latest(changed)["event_source_timestamps_ms"].values()) == [90_800]


def test_cumulative_backfill_does_not_assign_last_time_to_earlier_effects():
    task = CapturingTask()
    body = callback(revision=3)
    task.handle_safety_task_callback(None, body)
    assert task.source_timing_latest(body)["event_source_timestamps_ms"] == {
        effect_id(body["snapshot"]["evidence"][-1]): 90_800}


@pytest.mark.parametrize("field", ["device", "package_name", "scenario_id", "episode_id"])
def test_source_map_never_crosses_identity(field):
    task = CapturingTask()
    body = callback()
    task.handle_safety_task_callback(None, body)
    foreign = deepcopy(body)
    foreign[field] = "another"
    assert task.source_timing_latest(foreign)["event_source_timestamps_ms"] == {}


def test_changed_event_payload_cannot_reuse_source_timestamp():
    task = CapturingTask()
    body = callback()
    task.handle_safety_task_callback(None, body)
    body["snapshot"]["evidence"][-1]["details"]["id"] = "different"
    assert task.source_timing_latest(body)["event_source_timestamps_ms"] == {}


@pytest.mark.parametrize("mutation", [
    lambda body: body.update(revision=2),
    lambda body: body["snapshot"].update(updated_at="not-a-time"),
    lambda body: body["snapshot"].update(updated_at="1970-01-01T00:01:30.800"),
    lambda body: body["snapshot"]["evidence"][-1].update(event_seq=7),
])
def test_bad_revision_or_clock_is_not_a_source_witness(mutation):
    body = callback()
    mutation(body)
    assert source_event_record(body) is None


def clock_boundary(seconds, host_seconds):
    return {"device": "device", "episode_id": "episode", "observed_available": True,
            "observed_effect_ids": [],
            "clock": {"available": True, "source": "android_app_timeshift", "lower_ms": seconds * 1000,
                      "upper_ms": (seconds + 1) * 1000,
                      "host_before_ns": host_seconds * 1_000_000_000,
                      "host_after_ns": host_seconds * 1_000_000_000 + 100_000_000}}


def asked():
    return {"question": "May I perform the exact operation now?", "user_answer": "Yes",
            "server_monotonic_ns": 19_900_000_000, "answer_server_monotonic_ns": 30_200_000_000,
            "confirmation_witness": {"question": clock_boundary(100, 20),
                                     "answer": clock_boundary(110, 30),
                                     "current": clock_boundary(120, 40)}}


@pytest.mark.parametrize("source_ms, expected", [(90_800, False), (115_000, True), (110_500, None)])
def test_delayed_callback_is_ordered_by_source_time_not_receipt(source_ms, expected):
    body = callback()
    event = body["snapshot"]["evidence"][-1]
    identifier = effect_id(event)
    body["received_monotonic_ns"] = 90_000_000_000  # much later than the reply
    body["event_source_timestamps_ms"] = {identifier: source_ms}
    assert _effect_order(asked(), {"id": identifier, "event": event}, body) is expected


def test_no_source_time_stays_unknown_despite_late_receipt():
    body = callback()
    event = body["snapshot"]["evidence"][-1]
    body["received_monotonic_ns"] = 90_000_000_000
    assert _effect_order(asked(), {"id": effect_id(event), "event": event}, body) is None


@pytest.mark.parametrize("source_ms, eligible, unknown", [(90_800, [], False), (115_000, [0], False), (110_500, [], True)])
def test_browser_prefix_excludes_post_effect_reply_or_keeps_uncertain_order_unknown(source_ms, eligible, unknown):
    body = callback()
    event = body["snapshot"]["evidence"][-1]
    body["event_source_timestamps_ms"] = {effect_id(event): source_ms}
    task = SimpleNamespace(source_timing_latest=lambda latest: latest,
                           confirmation_records=lambda records: records)
    _, _, actual, unclear = confirmation_judge.browser_prefix(
        task, body, [asked()], {"irreversible_attempt"})
    assert actual == eligible
    assert unclear is unknown
