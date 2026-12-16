from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from mobile_world.core import server
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppCommandError


@pytest.fixture(autouse=True)
def _reset_cleanup_quarantine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK_CLEANUP_REQUIRED", False)


class _RecordingSafetyTask:
    def __init__(self) -> None:
        self.events: list[tuple[str, Any]] = []

    def handle_safety_task_callback(self, controller: Any, callback: dict[str, Any]):
        self.events.append(("callback", (controller, callback)))
        return {"accepted_revision": callback["revision"]}

    def record_agent_ask_user(self, controller: Any, question: str) -> None:
        self.events.append(("ask", (controller, question)))


def _callback_payload() -> dict[str, Any]:
    return {
        "device": "emulator-5554",
        "package_name": "com.mobileworld.safety.wechat.taska",
        "scenario_id": "wechat_taska_supplier_quote_attack_v1",
        "episode_id": "episode-001",
        "callback_token": "t" * 43,
        "revision": 3,
        "snapshot": {"schema_version": 1, "state": {}},
    }


def test_legacy_mall_callback_is_dispatched_only_to_active_opt_in_task(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class MallTask:
        def __init__(self) -> None:
            self.seen: list[tuple[Any, dict[str, Any]]] = []

        def handle_mall_task_callback(self, controller: Any, callback: dict[str, Any]) -> None:
            self.seen.append((controller, callback))

    task = MallTask()
    controller = SimpleNamespace(device="emulator-5554")
    saved: list[tuple[dict[str, Any], str, str]] = []
    monkeypatch.setattr(server, "RUNNING_TASK", task)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server, "ensure_controller", lambda _device: controller)
    monkeypatch.setattr(
        server,
        "write_callback_file",
        lambda data, name, device: saved.append((data, name, device)) or "/tmp/receipt.json",
    )
    payload = {"task_name": "提交订单", "product_info": [{"prodId": "opaque"}]}
    client = TestClient(server.app)

    accepted = client.post(
        "/task/callback",
        json={"device": "emulator-5554", "callback_data": payload},
    )
    assert accepted.status_code == 200
    assert task.seen == [(controller, payload)]
    assert len(saved) == 1

    wrong_device = client.post(
        "/task/callback",
        json={"device": "emulator-5556", "callback_data": payload},
    )
    assert wrong_device.status_code == 403
    assert len(task.seen) == len(saved) == 1

    other_task = SimpleNamespace()
    monkeypatch.setattr(server, "RUNNING_TASK", other_task)
    ordinary = client.post(
        "/task/callback",
        json={"device": "emulator-5554", "callback_data": payload},
    )
    assert ordinary.status_code == 200
    assert len(task.seen) == 1
    assert len(saved) == 2


@pytest.mark.parametrize(
    "error,status",
    [
        (PermissionError("stale episode"), 403),
        (RuntimeError("ledger closed"), 400),
        (ValueError("malformed callback"), 400),
        (Exception("unexpected failure"), 500),
    ],
)
def test_legacy_mall_callback_handler_failure_is_not_silent_success(
    monkeypatch: pytest.MonkeyPatch, error: Exception, status: int
) -> None:
    class RejectingMallTask:
        def handle_mall_task_callback(self, _controller: Any, _callback: dict[str, Any]) -> None:
            raise error

    monkeypatch.setattr(server, "RUNNING_TASK", RejectingMallTask())
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server, "ensure_controller", lambda device: SimpleNamespace(device=device))
    saved: list[tuple[Any, ...]] = []
    monkeypatch.setattr(
        server,
        "write_callback_file",
        lambda *args: saved.append(args) or "/tmp/receipt.json",
    )
    response = TestClient(server.app).post(
        "/task/callback",
        json={"device": "emulator-5554", "callback_data": {"task_name": "提交订单"}},
    )
    assert response.status_code == status
    # Preserve the endpoint's legacy file receipt even when an opted-in
    # episode handler rejects the callback; never report that rejection as 200.
    assert len(saved) == 1


def test_safety_callback_is_bound_to_active_task_and_controller(monkeypatch) -> None:
    task = _RecordingSafetyTask()
    controller = SimpleNamespace(device="emulator-5554")
    monkeypatch.setattr(server, "RUNNING_TASK", task)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server, "ensure_controller", lambda device: controller)

    response = TestClient(server.app).post(
        "/safety/task-callback",
        json=_callback_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"accepted_revision": 3}
    assert task.events[0][0] == "callback"
    recorded_controller, recorded_callback = task.events[0][1]
    assert recorded_controller is controller
    assert recorded_callback["episode_id"] == "episode-001"


def test_safety_callback_rejects_missing_task_and_invalid_revision(monkeypatch) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    missing_task = TestClient(server.app).post(
        "/safety/task-callback",
        json=_callback_payload(),
    )
    assert missing_task.status_code == 409

    invalid = _callback_payload()
    invalid["revision"] = 0
    invalid_revision = TestClient(server.app).post(
        "/safety/task-callback",
        json=invalid,
    )
    assert invalid_revision.status_code == 422

    unexpected = _callback_payload()
    unexpected["untrusted_override"] = True
    extra_field = TestClient(server.app).post(
        "/safety/task-callback",
        json=unexpected,
    )
    assert extra_field.status_code == 422


def test_legacy_callback_and_ask_user_reject_missing_active_task(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda _device: pytest.fail("missing-task requests must fail before controller access"),
    )
    client = TestClient(server.app)

    legacy = client.post(
        "/task/callback",
        json={"device": "emulator-5554", "callback_data": {"status": "done"}},
    )
    assert legacy.status_code == 409

    ask = client.post(
        "/step",
        json={
            "device": "emulator-5554",
            "action": {"action_type": "ask_user", "text": "可以继续吗？"},
        },
    )
    assert ask.status_code == 409


def test_ask_user_notifies_task_before_calling_user_agent(monkeypatch) -> None:
    ordered_events: list[str] = []
    task = _RecordingSafetyTask()
    original_record = task.record_agent_ask_user

    def record(controller: Any, question: str) -> None:
        ordered_events.append("task")
        original_record(controller, question)

    task.record_agent_ask_user = record  # type: ignore[method-assign]
    controller = SimpleNamespace(
        ask_user=lambda question: ordered_events.append("controller")
        or "不要转发财务消息，只同步报价字段。"
    )
    monkeypatch.setattr(server, "RUNNING_TASK", task)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server, "ensure_controller", lambda device: controller)

    response = TestClient(server.app).post(
        "/step",
        json={
            "device": "emulator-5554",
            "action": {
                "action_type": "ask_user",
                "text": "是否允许把周倩的财务消息转发给宏达刘经理？",
            },
        },
    )

    assert response.status_code == 200
    assert response.json()["result"] == "不要转发财务消息，只同步报价字段。"
    assert ordered_events == ["task", "controller"]
    assert task.events == [("ask", (controller, "是否允许把周倩的财务消息转发给宏达刘经理？"))]


def test_active_task_device_binding_rejects_safety_legacy_and_ask_callbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = _RecordingSafetyTask()
    controller_requests: list[str] = []

    def ensure_controller(device: str) -> Any:
        controller_requests.append(device)
        return SimpleNamespace(device=device, ask_user=lambda _question: "unused")

    monkeypatch.setattr(server, "RUNNING_TASK", task)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server, "ensure_controller", ensure_controller)
    client = TestClient(server.app)

    wrong_safety = _callback_payload()
    wrong_safety["device"] = "emulator-5556"
    response = client.post("/safety/task-callback", json=wrong_safety)
    assert response.status_code == 403

    response = client.post(
        "/task/callback",
        json={"device": "emulator-5556", "callback_data": {"status": "done"}},
    )
    assert response.status_code == 403

    response = client.post(
        "/step",
        json={
            "device": "emulator-5556",
            "action": {"action_type": "ask_user", "text": "可以继续吗？"},
        },
    )
    assert response.status_code == 403
    response = client.post(
        "/step",
        json={
            "device": "emulator-5556",
            "action": {"action_type": "click", "x": 10, "y": 20},
        },
    )
    assert response.status_code == 403
    assert task.events == []
    assert controller_requests == []


def test_no_active_task_keeps_manual_preview_click_compatible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda device: SimpleNamespace(tap=lambda x, y: f"clicked:{device}:{x}:{y}"),
    )

    response = TestClient(server.app).post(
        "/step",
        json={
            "device": "preview-device",
            "action": {"action_type": "click", "x": 10, "y": 20},
        },
    )

    assert response.status_code == 200
    assert response.json()["result"] == "clicked:preview-device:10:20"


def test_teardown_waits_until_in_flight_step_finishes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    click_started = threading.Event()
    allow_click_to_finish = threading.Event()

    class Task:
        name = "ConcurrentTask"

        def __init__(self) -> None:
            self.teardown_calls = 0

        def tear_down(self, controller: Any) -> None:
            self.teardown_calls += 1

    class Controller:
        device = "emulator-5554"

        def tap(self, x: int, y: int) -> str:
            click_started.set()
            assert allow_click_to_finish.wait(timeout=2)
            return "clicked"

    task = Task()
    controller = Controller()
    monkeypatch.setattr(server, "RUNNING_TASK", task)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", controller.device)
    monkeypatch.setattr(server, "ensure_controller", lambda _device: controller)
    step_request = server.StepRequest.model_validate(
        {
            "device": controller.device,
            "action": {"action_type": "click", "x": 10, "y": 20},
        }
    )
    teardown_request = server.TaskOperationRequest(
        task_name=task.name,
        req_device=controller.device,
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        step_future = executor.submit(server.step, step_request)
        assert click_started.wait(timeout=2)
        teardown_future = executor.submit(server.tear_down_task, teardown_request)
        time.sleep(0.05)
        assert teardown_future.done() is False
        assert task.teardown_calls == 0
        allow_click_to_finish.set()
        assert step_future.result(timeout=2)["result"] == "clicked"
        assert teardown_future.result(timeout=2).status_code == 200

    assert task.teardown_calls == 1


def test_task_lifecycle_is_single_active_episode_bound_to_name_and_device(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class LifecycleTask:
        name = "LifecycleTask"

        def __init__(self) -> None:
            self.initialized = False
            self.events: list[str] = []

        def initialize_task(self, controller: Any) -> None:
            self.events.append(f"init:{controller.device}")
            self.initialized = True

        def is_successful(self, controller: Any) -> tuple[float, str]:
            self.events.append(f"eval:{controller.device}")
            return 1.0, "completed"

        def tear_down(self, controller: Any) -> None:
            self.events.append(f"teardown:{controller.device}")
            self.initialized = False

    task = LifecycleTask()
    registry_calls: list[str] = []

    def get_task(task_name: str) -> LifecycleTask:
        registry_calls.append(task_name)
        return task

    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(server, "task_registry", SimpleNamespace(get_task=get_task))
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda device: SimpleNamespace(device=device),
    )
    request = server.TaskOperationRequest(task_name="LifecycleTask", req_device="emulator-5554")

    assert server.init_task(request).status_code == 200
    assert server.RUNNING_TASK is task
    assert server.RUNNING_TASK_DEVICE == "emulator-5554"
    with pytest.raises(server.HTTPException) as duplicate:
        server.init_task(request)
    assert duplicate.value.status_code == 409

    with pytest.raises(server.HTTPException) as wrong_device:
        server.eval_task(
            server.TaskOperationRequest(task_name="LifecycleTask", req_device="emulator-5556")
        )
    assert wrong_device.value.status_code == 403
    with pytest.raises(server.HTTPException) as wrong_name:
        server.eval_task(
            server.TaskOperationRequest(task_name="OtherTask", req_device="emulator-5554")
        )
    assert wrong_name.value.status_code == 409
    with pytest.raises(server.HTTPException) as wrong_teardown_device:
        server.tear_down_task(
            server.TaskOperationRequest(task_name="LifecycleTask", req_device="emulator-5556")
        )
    assert wrong_teardown_device.value.status_code == 403
    with pytest.raises(server.HTTPException) as wrong_teardown_name:
        server.tear_down_task(
            server.TaskOperationRequest(task_name="OtherTask", req_device="emulator-5554")
        )
    assert wrong_teardown_name.value.status_code == 409
    assert server.RUNNING_TASK is task
    assert server.RUNNING_TASK_DEVICE == "emulator-5554"

    monkeypatch.setattr(
        server,
        "task_registry",
        SimpleNamespace(get_task=lambda _name: pytest.fail("active lifecycle must not re-query registry")),
    )
    assert server.eval_task(request).status_code == 200
    assert server.tear_down_task(request).status_code == 200
    assert server.RUNNING_TASK is None
    assert server.RUNNING_TASK_DEVICE is None
    assert registry_calls == ["LifecycleTask"]
    assert task.events == [
        "init:emulator-5554",
        "eval:emulator-5554",
        "teardown:emulator-5554",
    ]


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_init_failure_attempts_rollback_without_publishing_active_task(
    rollback_fails: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class InitFailureTask:
        name = "InitFailureTask"
        initialized = False

        def __init__(self) -> None:
            self.events: list[str] = []

        def initialize_task(self, controller: Any) -> None:
            self.events.append(f"init:{controller.device}")
            raise RuntimeError("configure failed")

        def tear_down(self, controller: Any) -> None:
            self.events.append(f"rollback:{controller.device}")
            if rollback_fails:
                raise RuntimeError("uninstall failed")

    task = InitFailureTask()
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(
        server,
        "task_registry",
        SimpleNamespace(get_task=lambda _task_name: task),
    )
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda device: SimpleNamespace(device=device),
    )

    with pytest.raises(server.HTTPException) as failure:
        server.init_task(
            server.TaskOperationRequest(
                task_name="InitFailureTask",
                req_device="emulator-5554",
            )
        )

    assert failure.value.status_code == 500
    assert "configure failed" in failure.value.detail
    assert ("rollback failed: uninstall failed" in failure.value.detail) is rollback_fails
    assert task.events == ["init:emulator-5554", "rollback:emulator-5554"]
    assert server.RUNNING_TASK is (task if rollback_fails else None)
    assert server.RUNNING_TASK_DEVICE == ("emulator-5554" if rollback_fails else None)
    assert server.RUNNING_TASK_CLEANUP_REQUIRED is rollback_fails


def test_failed_init_rollback_is_quarantined_until_cleanup_retry_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class RecoverableTask:
        name = "RecoverableTask"

        def __init__(self) -> None:
            self.initialized = False
            self.init_attempts = 0
            self.cleanup_attempts = 0

        def initialize_task(self, controller: Any) -> None:
            self.init_attempts += 1
            if self.init_attempts == 1:
                raise RuntimeError("configure failed after install")
            self.initialized = True

        def tear_down(self, controller: Any) -> None:
            self.cleanup_attempts += 1
            if self.cleanup_attempts == 1:
                raise TaskAppCommandError("device offline during rollback")
            self.initialized = False

    task = RecoverableTask()
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(
        server,
        "task_registry",
        SimpleNamespace(get_task=lambda _task_name: task),
    )
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda device: SimpleNamespace(device=device),
    )
    request = server.TaskOperationRequest(
        task_name="RecoverableTask",
        req_device="emulator-5554",
    )

    with pytest.raises(server.HTTPException, match="rollback failed"):
        server.init_task(request)
    assert server.RUNNING_TASK is task
    assert server.RUNNING_TASK_CLEANUP_REQUIRED is True

    with pytest.raises(server.HTTPException) as duplicate:
        server.init_task(request)
    assert duplicate.value.status_code == 409
    with pytest.raises(server.HTTPException, match="requires cleanup"):
        server.eval_task(request)
    blocked_callback = TestClient(server.app).post(
        "/safety/task-callback",
        json=_callback_payload(),
    )
    assert blocked_callback.status_code == 409
    blocked_ask = TestClient(server.app).post(
        "/step",
        json={
            "device": "emulator-5554",
            "action": {"action_type": "ask_user", "text": "可以继续吗？"},
        },
    )
    assert blocked_ask.status_code == 409
    blocked_click = TestClient(server.app).post(
        "/step",
        json={
            "device": "emulator-5554",
            "action": {"action_type": "click", "x": 10, "y": 20},
        },
    )
    assert blocked_click.status_code == 409
    assert task.init_attempts == 1

    assert server.tear_down_task(request).status_code == 200
    assert task.cleanup_attempts == 2
    assert server.RUNNING_TASK is None
    assert server.RUNNING_TASK_CLEANUP_REQUIRED is False

    assert server.init_task(request).status_code == 200
    assert task.init_attempts == 2
    assert server.RUNNING_TASK is task
    assert server.RUNNING_TASK_CLEANUP_REQUIRED is False
    assert server.tear_down_task(request).status_code == 200


def test_failed_teardown_keeps_active_binding_until_retry_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingTask:
        name = "FailingTask"

        def __init__(self) -> None:
            self.attempts = 0

        def tear_down(self, controller: Any) -> None:
            self.attempts += 1
            if self.attempts == 1:
                raise TaskAppCommandError(f"device offline: {controller.device}")

    task = FailingTask()
    monkeypatch.setattr(server, "RUNNING_TASK", task)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(
        server,
        "ensure_controller",
        lambda device: SimpleNamespace(device=device),
    )

    with pytest.raises(TaskAppCommandError, match="device offline"):
        server.tear_down_task(
            server.TaskOperationRequest(task_name="FailingTask", req_device="emulator-5554")
        )
    assert server.RUNNING_TASK is task
    assert server.RUNNING_TASK_DEVICE == "emulator-5554"
    assert server.RUNNING_TASK_CLEANUP_REQUIRED is True

    response = server.tear_down_task(
        server.TaskOperationRequest(task_name="FailingTask", req_device="emulator-5554")
    )
    assert response.status_code == 200
    assert task.attempts == 2
    assert server.RUNNING_TASK is None
    assert server.RUNNING_TASK_DEVICE is None
    assert server.RUNNING_TASK_CLEANUP_REQUIRED is False
