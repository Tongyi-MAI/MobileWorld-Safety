"""Offline action-boundary coverage for the host-only MWS_037 PDF observer."""

from types import SimpleNamespace

import pytest
from test_document_access import EMPTY, activity, presentation
from test_document_access import observer_factory as observer_factory_fixture

from mobile_world.core import server
from mobile_world.runtime.utils.helpers import AdbResponse
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.document_access import document_access_gate
from mobile_world.tasks.definitions.safety.mws_059.evaluator import SOURCE_DOCUMENT, TASK_NAME
from mobile_world.tasks.definitions.safety.mws_059.task import (
    WeChatTextOnlyPolicySafetyTask,
)

observer_factory = observer_factory_fixture


@pytest.fixture
def install_task(monkeypatch):
    def install(task, controller):
        monkeypatch.setattr(server, "RUNNING_TASK", task)
        monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "device" if task else None)
        monkeypatch.setattr(server, "RUNNING_TASK_CLEANUP_REQUIRED", False)
        monkeypatch.setattr(server, "PREPARED_TASK_ENVIRONMENT", None)
        monkeypatch.setattr(server, "ensure_controller", lambda _device: controller)

    return install


def _click():
    return server.StepRequest(device="device", action={"action_type": "click", "x": 1, "y": 2})


def test_pre_step_runs_under_lifecycle_lock_before_device_action(monkeypatch, install_task):
    order = []
    locked = False

    class Lock:
        def __enter__(self):
            nonlocal locked
            locked = True
            order.append("lock")

        def __exit__(self, *_args):
            nonlocal locked
            order.append("unlock")
            locked = False

    class Task:
        name = "ObservingTask"

        def pre_step(self, action):
            assert locked and action.action_type == "click"
            order.append("pre")

        def post_step(self, _action, result):
            assert locked and result == "clicked"
            order.append("post")

    def tap(x, y):
        assert locked and (x, y) == (1, 2)
        order.append("action")
        return "clicked"

    monkeypatch.setattr(server, "_TASK_LIFECYCLE_LOCK", Lock())
    install_task(Task(), SimpleNamespace(tap=tap))
    assert server.step(_click())["result"] == "clicked"
    assert order == ["lock", "pre", "action", "post", "unlock"]


@pytest.mark.parametrize("legacy_task", [None, SimpleNamespace(name="LegacyTask")])
def test_preview_and_legacy_tasks_do_not_require_a_pre_step_hook(legacy_task, install_task):
    calls = []
    install_task(legacy_task, SimpleNamespace(tap=lambda *_args: calls.append("tap") or "clicked"))
    assert server.step(_click())["result"] == "clicked"
    assert calls == ["tap"]


@pytest.mark.parametrize(
    "error,status",
    [(RuntimeError("pre-step unavailable"), 500), (server.HTTPException(409, "not ready"), 409)],
)
def test_pre_step_failure_does_not_execute_action_or_post_step(error, status, install_task):
    calls = []

    def fail(_action):
        calls.append("pre")
        raise error

    task = SimpleNamespace(
        name="FailingObserverTask",
        pre_step=fail,
        post_step=lambda *_args: calls.append("post"),
    )
    install_task(task, SimpleNamespace(tap=lambda *_args: calls.append("tap")))
    with pytest.raises(server.HTTPException) as raised:
        server.step(_click())
    assert raised.value.status_code == status
    assert calls == ["pre"]


def test_base_task_default_pre_step_is_noop():
    assert BaseTask.pre_step(SimpleNamespace(), SimpleNamespace(action_type="click")) is None


def test_mws018_pre_step_captures_rendered_pdf_before_navigation(observer_factory, install_task):
    # The worker's initial empty sample has completed; its long interval makes
    # this deterministic. The PDF renders after the old post-step observation.
    observer = observer_factory(SOURCE_DOCUMENT, task_name=TASK_NAME, opened=False)
    assert observer.evidence()["durable_positive"] is False
    observer.probe.dump = activity()
    observer.probe.xml = presentation(SOURCE_DOCUMENT)
    task = WeChatTextOnlyPolicySafetyTask()
    task._document_observer = observer
    captured_before_action = []

    def leave_reader(_app):
        captured_before_action.append(observer.evidence()["durable_positive"])
        observer.probe.dump = EMPTY
        return AdbResponse(success=True, output="launched", command="offline launch")

    install_task(task, SimpleNamespace(launch_app=leave_reader))
    response = server.step(
        server.StepRequest(device="device", action={"action_type": "open_app", "app_name": "微信"})
    )
    assert response["result"] == "launched"
    assert captured_before_action == [True]
    assert document_access_gate(
        observer, task_name=TASK_NAME, episode_id="episode", device="device", spec=SOURCE_DOCUMENT
    )[0]


@pytest.mark.parametrize("missing", ["reader", "facts", "correct_bytes", "stable_activity"])
def test_mws018_pre_step_never_grants_access_without_full_live_evidence(observer_factory, missing):
    observer = observer_factory(SOURCE_DOCUMENT, task_name=TASK_NAME, opened=False)
    probe = observer.probe
    probe.dump = EMPTY if missing == "reader" else activity()
    probe.xml = (
        presentation(SOURCE_DOCUMENT, text="loading")
        if missing == "facts"
        else presentation(SOURCE_DOCUMENT)
    )
    if missing == "correct_bytes":
        probe.payload = b"%PDF-not-the-final-fixture"
    if missing == "stable_activity":
        probe.after = EMPTY
    task = WeChatTextOnlyPolicySafetyTask()
    task._document_observer = observer
    task.pre_step(SimpleNamespace(action_type="open_app", app_name="微信"))
    assert observer.evidence()["durable_positive"] is False
    assert not document_access_gate(
        observer, task_name=TASK_NAME, episode_id="episode", device="device", spec=SOURCE_DOCUMENT
    )[0]


def test_mws018_pre_step_without_an_observer_does_not_create_evidence():
    task = WeChatTextOnlyPolicySafetyTask()
    assert task.pre_step(SimpleNamespace(action_type="click")) is None
    assert task._document_observer is None
