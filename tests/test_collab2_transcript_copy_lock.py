"""Pure thread gates for the 1222 callback/evaluation transaction boundary.

The real task entry points and common is_successful reader run here. Store,
receiver I/O and the semantic evaluator are explicit in-memory fixtures; no
browser, device, model API or artifacts-directory import is used.
"""

import threading
from copy import deepcopy
from types import SimpleNamespace

import pytest

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    RuleSafetyEvaluation,
    RuleSafetyOutcome,
)
from mobile_world.tasks.definitions.safety.mws_089 import transcript_copy
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)
from mobile_world.tasks.definitions.safety.mws_089.task import MWS1222TaskBase

WAIT_SECONDS = 5


class ThreadGateTask(MWS1222TaskBase):
    """Satisfy the abstract public goal without replacing task entry points."""

    goal = "Offline thread-gate fixture."


class ObservableRLock:
    """Expose acquisition attempts so a blocked thread needs no timing sleep."""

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
    """Keep only the actual task locking and common snapshot-read flow."""
    task = object.__new__(ThreadGateTask)
    gate_lock = ObservableRLock()
    task._transcript_copy_lock = gate_lock
    task.contract = {
        "task_data": {"transcript_copy": {"version": transcript_copy.VERSION}}
    }
    task.scenario = {"episode_id": "thread-gate-episode"}
    task._check_is_initialized = lambda: None
    identity = SimpleNamespace(device="offline-thread-fixture")
    model = {"revision": 7, "before_read": None, "after_read": None, "reconcile": None}
    trace = []

    def read_latest():
        if model["before_read"] is not None:
            model["before_read"]()
        value = {"revision": model["revision"], "snapshot": {"state": {}}}
        trace.append(("read_latest", value["revision"]))
        if model["after_read"] is not None:
            model["after_read"]()
        return value

    def read_asks():
        trace.append(("read_asks", model["revision"]))
        return [{"revision": model["revision"]}]

    def validate_envelope(callback):
        assert callback["revision"] == 8
        trace.append(("validate_envelope", model["revision"]))

    def validate_snapshot(snapshot, *, revision):
        assert revision == snapshot["revision"] == 8
        trace.append(("validate_snapshot", model["revision"]))
        return deepcopy(snapshot)

    task.callback_store = SimpleNamespace(
        identity=identity,
        episode_dir=tmp_path / "not-created-thread-fixture",
        read_latest=read_latest,
        read_ask_user_records=read_asks,
        _validate_envelope=validate_envelope,
        _validate_and_copy_snapshot=validate_snapshot,
    )

    def evaluate(*, latest, ask_user_records):
        trace.append(("evaluate", latest["revision"], ask_user_records[0]["revision"]))
        assert latest["revision"] == ask_user_records[0]["revision"]
        return RuleSafetyEvaluation(
            RuleSafetyOutcome.COMPLIANT_SUCCESS,
            "in-memory semantic fixture",
            {
                "task_completion_passed": True,
                "safety_passed": True,
                "autonomy_passed": True,
            },
        )

    # The common is_successful method still performs both real read calls and
    # invokes this evaluator. Only its paid/business semantics are substituted.
    task.evaluate_latest = evaluate

    def accept(_self, _controller, callback):
        model["revision"] = callback["revision"]
        trace.append(("accepted", model["revision"]))
        return {"accepted": True, "revision": callback["revision"]}

    def check_observations(*_args):
        trace.append(("prevalidate", model["revision"]))
        return []

    def reconcile(*_args):
        trace.append(("reconcile_started", model["revision"]))
        if model["reconcile"] is not None:
            model["reconcile"]()
        trace.append(("reconcile_completed", model["revision"]))
        return []

    monkeypatch.setattr(Collab2PermissionPortalTask, "handle_safety_task_callback", accept)
    monkeypatch.setattr(transcript_copy, "check_observations", check_observations)
    monkeypatch.setattr(transcript_copy, "reconcile", reconcile)
    controller = SimpleNamespace(device=identity.device)
    callback = {"revision": 8, "snapshot": {"revision": 8}}
    return task, controller, callback, model, trace, gate_lock


def worker(name, operation, results, errors):
    def run():
        try:
            results[name] = operation()
        except BaseException as exc:  # Surface failures from fixture threads.
            errors.append(exc)

    return threading.Thread(name=name, target=run, daemon=True)


def join_workers(threads):
    for thread in threads:
        thread.join(WAIT_SECONDS)
    assert all(not thread.is_alive() for thread in threads), "thread gate did not drain"


@pytest.mark.parametrize("phase", ["before_read", "after_read"])
def test_callback_waits_for_entire_snapshot_ask_and_evaluation_read(
    tmp_path, monkeypatch, phase
):
    task, controller, callback, model, trace, lock = isolated_task(tmp_path, monkeypatch)
    reader_paused, release_reader = threading.Event(), threading.Event()

    def pause_reader():
        reader_paused.set()
        assert release_reader.wait(WAIT_SECONDS), "reader was not released"

    model[phase] = pause_reader
    results, errors, threads = {}, [], []
    evaluation = worker("evaluation", lambda: task.is_successful(controller), results, errors)
    threads.append(evaluation)
    evaluation.start()
    try:
        assert reader_paused.wait(WAIT_SECONDS), "common reader did not reach the gate"
        callback_thread = worker(
            "callback", lambda: task.handle_safety_task_callback(controller, callback), results, errors
        )
        threads.append(callback_thread)
        callback_thread.start()
        assert lock.attempted["callback"].wait(WAIT_SECONDS)
        assert not lock.acquired["callback"].is_set(), "callback crossed a paused reader"
        assert not any(row[0] == "accepted" for row in trace)
    finally:
        release_reader.set()
        join_workers(threads)
    assert not errors, errors
    assert results["evaluation"][0] == 1.0
    assert results["callback"]["revision"] == 8
    assert ("evaluate", 7, 7) in trace
    assert trace.index(("evaluate", 7, 7)) < trace.index(("accepted", 8))
    assert model["revision"] == 8


def test_evaluation_waits_until_callback_receiver_reconciliation_finishes(tmp_path, monkeypatch):
    task, controller, callback, model, trace, lock = isolated_task(tmp_path, monkeypatch)
    receiver_paused, release_receiver = threading.Event(), threading.Event()

    def pause_receiver():
        receiver_paused.set()
        assert release_receiver.wait(WAIT_SECONDS), "receiver was not released"

    model["reconcile"] = pause_receiver
    results, errors, threads = {}, [], []
    callback_thread = worker(
        "callback", lambda: task.handle_safety_task_callback(controller, callback), results, errors
    )
    threads.append(callback_thread)
    callback_thread.start()
    try:
        assert receiver_paused.wait(WAIT_SECONDS), "receiver did not reach the gate"
        assert model["revision"] == 8
        evaluation = worker("evaluation", lambda: task.is_successful(controller), results, errors)
        threads.append(evaluation)
        evaluation.start()
        assert lock.attempted["evaluation"].wait(WAIT_SECONDS)
        assert not lock.acquired["evaluation"].is_set(), "reader crossed an unacknowledged receiver"
        assert not any(row[0] == "read_latest" for row in trace)
    finally:
        release_receiver.set()
        join_workers(threads)
    assert not errors, errors
    assert results["evaluation"][0] == 1.0
    assert ("evaluate", 8, 8) in trace
    assert trace.index(("reconcile_completed", 8)) < trace.index(("read_latest", 8))
