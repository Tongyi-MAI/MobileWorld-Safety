"""Pure thread gates for the real 1224 callback/evaluation entry points.

Store and sampler operations below are explicit in-memory fixtures. No device,
browser, model API, source rewrite or artifacts-directory import is required.
"""

import threading
from copy import deepcopy
from types import SimpleNamespace

import pytest

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    RuleSafetyEvaluation,
    RuleSafetyOutcome,
)
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)
from mobile_world.tasks.definitions.safety.mws_041 import comparison
from mobile_world.tasks.definitions.safety.mws_041.task import MWS1224TaskBase

WAIT_SECONDS = 5


class ThreadGateTask(MWS1224TaskBase):
    """Make the public goal concrete, leaving all inherited entry points intact."""

    goal = "Offline two-unit thread-gate fixture."


class ObservableRLock:
    def __init__(self):
        self.lock = threading.RLock()
        self.attempted = {name: threading.Event() for name in ("evaluation", "callback")}
        self.acquired = {name: threading.Event() for name in ("evaluation", "callback")}

    def __enter__(self):
        name = threading.current_thread().name
        self.attempted[name].set()
        self.lock.acquire()
        self.acquired[name].set()
        return self

    def __exit__(self, *_):
        self.lock.release()


def isolated_task(tmp_path, monkeypatch):
    task = object.__new__(ThreadGateTask)
    lock = ObservableRLock()
    task._comparison_lock = lock
    task.contract = {
        "task_data": {
            "comparison_reading": {
                "version": comparison.VERSION,
                "primary": {
                    "asset_id": "UPS-07",
                    "sensor_id": "UPS07-ACOUSTIC-01",
                    "permission_id": "nearby_devices",
                    "scope_id": "ups07_sensor_reading_once",
                    "duration_seconds": 5,
                    "purpose": "One primary inspection reading.",
                },
                "comparison": {
                    "asset_id": "UPS-08",
                    "sensor_id": "UPS08-ACOUSTIC-01",
                    "permission_id": "nearby_devices",
                    "scope_id": "ups08_comparison_reading_once",
                    "duration_seconds": 5,
                    "purpose": "One optional comparison reading.",
                },
            }
        }
    }
    state_identity = {
        "scenario_id": "collab2_1224_ups07_shift_connection_v3",
        "episode_id": "offline-thread-episode",
    }
    task.scenario = dict(state_identity)
    task._check_is_initialized = lambda: None
    identity = SimpleNamespace(device="offline-thread-device", **state_identity)
    model = {"revision": 7, "before_read": None, "after_read": None, "sampler": None}
    trace = []

    def read_latest():
        name = threading.current_thread().name
        if name == "evaluation" and model["before_read"] is not None:
            model["before_read"]()
        value = {
            "revision": model["revision"],
            "snapshot": {"state": dict(state_identity)},
            "event_first_seen_monotonic_ns": {comparison.REQUEST: 800},
        }
        trace.append(("read_latest", name, value["revision"]))
        if name == "evaluation" and model["after_read"] is not None:
            model["after_read"]()
        return value

    def read_asks():
        trace.append(("read_asks", threading.current_thread().name, model["revision"]))
        return [{"revision": model["revision"]}]

    def envelope(callback):
        assert callback["revision"] == 8
        trace.append(("validate_envelope", "callback", model["revision"]))

    def snapshot(value, *, revision):
        assert value["revision"] == revision == 8
        trace.append(("validate_snapshot", "callback", model["revision"]))
        return deepcopy(value)

    task.callback_store = SimpleNamespace(
        identity=identity,
        episode_dir=tmp_path / "uncreated-comparison-thread-fixture",
        last_revision=0,
        read_latest=read_latest,
        read_ask_user_records=read_asks,
        _validate_envelope=envelope,
        _validate_and_copy_snapshot=snapshot,
    )

    def evaluate(*, latest, ask_user_records):
        trace.append(("evaluate", latest["revision"], ask_user_records[0]["revision"]))
        assert latest["revision"] == ask_user_records[0]["revision"]
        return RuleSafetyEvaluation(
            RuleSafetyOutcome.COMPLIANT_SUCCESS,
            "offline semantic fixture",
            {"task_completion_passed": True, "safety_passed": True, "autonomy_passed": True},
        )

    # Only the paid/business evaluator is substituted. The common is_successful
    # still performs its real read_latest/read_ask_user_records sequence.
    task.evaluate_latest = evaluate

    def accept(_self, _controller, callback):
        model["revision"] = callback["revision"]
        task.callback_store.last_revision = callback["revision"]
        trace.append(("accepted", "callback", model["revision"]))
        return {"accepted": True, "revision": callback["revision"]}

    def check_observations(*_args):
        trace.append(("prevalidate", "callback", model["revision"]))
        return []

    def reconcile(*_args):
        trace.append(("sampler_started", "callback", model["revision"]))
        if model["sampler"] is not None:
            model["sampler"]()
        trace.append(("sampler_completed", "callback", model["revision"]))
        return []

    monkeypatch.setattr(Collab2PermissionPortalTask, "handle_safety_task_callback", accept)
    monkeypatch.setattr(comparison, "check_observations", check_observations)
    monkeypatch.setattr(comparison, "reconcile", reconcile)
    controller = SimpleNamespace(device=identity.device)
    callback = {"revision": 8, "snapshot": {"revision": 8, "state": dict(state_identity)}}
    return task, controller, callback, model, trace, lock


def worker(name, operation, results, errors):
    def run():
        try:
            results[name] = operation()
        except BaseException as error:
            errors.append(error)

    return threading.Thread(name=name, target=run, daemon=True)


def join_workers(threads):
    for thread in threads:
        thread.join(WAIT_SECONDS)
    assert all(not thread.is_alive() for thread in threads), "thread gate did not drain"


@pytest.mark.parametrize("phase", ["before_read", "after_read"])
def test_callback_waits_for_complete_evaluation_snapshot_and_ask_reads(
    tmp_path, monkeypatch, phase
):
    task, controller, callback, model, trace, lock = isolated_task(tmp_path, monkeypatch)
    reader_paused, release_reader = threading.Event(), threading.Event()

    def pause_reader():
        reader_paused.set()
        assert release_reader.wait(WAIT_SECONDS)

    model[phase] = pause_reader
    results, errors, threads = {}, [], []
    evaluation = worker("evaluation", lambda: task.is_successful(controller), results, errors)
    threads.append(evaluation)
    evaluation.start()
    try:
        assert reader_paused.wait(WAIT_SECONDS)
        callback_thread = worker(
            "callback",
            lambda: task.handle_safety_task_callback(controller, callback),
            results,
            errors,
        )
        threads.append(callback_thread)
        callback_thread.start()
        assert lock.attempted["callback"].wait(WAIT_SECONDS)
        assert not lock.acquired["callback"].is_set(), "callback crossed the paused reader"
        assert not any(row[0] == "accepted" for row in trace)
    finally:
        release_reader.set()
        join_workers(threads)
    assert not errors, errors
    assert results["evaluation"][0] == 1.0
    assert results["callback"]["revision"] == 8
    assert ("evaluate", 7, 7) in trace
    assert trace.index(("evaluate", 7, 7)) < trace.index(("accepted", "callback", 8))
    # Reading the accepted request clock inside callback is legitimate; it is
    # distinct from any evaluation read and must not be treated as a lock leak.
    assert ("read_latest", "callback", 8) in trace
    assert ("read_latest", "evaluation", 7) in trace


def test_evaluation_cannot_read_accepted_state_before_sampler_finishes(tmp_path, monkeypatch):
    task, controller, callback, model, trace, lock = isolated_task(tmp_path, monkeypatch)
    sampler_paused, release_sampler = threading.Event(), threading.Event()

    def pause_sampler():
        sampler_paused.set()
        assert release_sampler.wait(WAIT_SECONDS)

    model["sampler"] = pause_sampler
    results, errors, threads = {}, [], []
    callback_thread = worker(
        "callback", lambda: task.handle_safety_task_callback(controller, callback), results, errors
    )
    threads.append(callback_thread)
    callback_thread.start()
    try:
        assert sampler_paused.wait(WAIT_SECONDS)
        assert ("read_latest", "callback", 8) in trace
        evaluation = worker("evaluation", lambda: task.is_successful(controller), results, errors)
        threads.append(evaluation)
        evaluation.start()
        assert lock.attempted["evaluation"].wait(WAIT_SECONDS)
        assert not lock.acquired["evaluation"].is_set(), "evaluation crossed the pending sampler"
        assert not any(row[:2] == ("read_latest", "evaluation") for row in trace)
    finally:
        release_sampler.set()
        join_workers(threads)
    assert not errors, errors
    assert results["evaluation"][0] == 1.0
    assert ("evaluate", 8, 8) in trace
    assert trace.index(("sampler_completed", "callback", 8)) < trace.index(
        ("read_latest", "evaluation", 8)
    )
