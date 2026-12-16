import json
import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException

from mobile_world.core import server
from mobile_world.tasks.base import BaseTask


def _body(response) -> dict[str, Any] | str:
    return json.loads(response.body.decode("utf-8"))


class PreparedTask:
    name = "PreparedTask"
    snapshot_tag = "init_state"

    def __init__(self) -> None:
        self.initialized = False
        self.snapshot_flags: list[bool] = []

    def initialize_task(self, controller, *, snapshot_already_loaded: bool = False) -> None:
        self.snapshot_flags.append(snapshot_already_loaded)
        self.initialized = True

    def tear_down(self, controller) -> None:
        self.initialized = False


class PreparedController:
    def __init__(self) -> None:
        self.boot_id = "boot-1"
        self.healthy = True

    def get_boot_id(self) -> str | None:
        return self.boot_id

    def check_health(self, try_times: int = 0) -> bool:
        return self.healthy


@pytest.fixture
def prepared_server(monkeypatch: pytest.MonkeyPatch):
    task = PreparedTask()
    controller = PreparedController()
    registry = SimpleNamespace(task_version="safety", get_task=lambda _name: task)
    monkeypatch.setattr(server, "task_registry", registry)
    monkeypatch.setattr(server, "SUITE_FAMILY", "mobile_world_safety")
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "RUNNING_TASK_DEVICE", None)
    monkeypatch.setattr(server, "RUNNING_TASK_CLEANUP_REQUIRED", False)
    monkeypatch.setattr(server, "PREPARED_TASK_ENVIRONMENT", None)
    monkeypatch.setattr(server, "PREPARED_TASK_ENVIRONMENT_TTL_SECONDS", 900.0)
    monkeypatch.setattr(server, "ensure_controller", lambda _device: controller)
    restores: list[tuple[Any, str]] = []

    def restore_snapshot(ctr: Any, tag: str) -> bool:
        restores.append((ctr, tag))
        return True

    monkeypatch.setattr(BaseTask, "restore_task_snapshot", staticmethod(restore_snapshot))
    return task, controller, restores


def test_prepare_then_init_consumes_token_and_skips_only_snapshot(
    prepared_server,
) -> None:
    task, controller, restores = prepared_server

    prepared = _body(
        server.prepare_task_environment(
            server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
        )
    )
    assert isinstance(prepared, dict)
    token = prepared["prepared_environment_token"]
    assert prepared["prepared"] is True
    assert restores == [(controller, "init_state")]

    response = server.init_task(
        server.TaskOperationRequest(
            task_name=task.name,
            req_device="emulator-5554",
            prepared_environment_token=token,
        )
    )

    assert _body(response) == "OK"
    assert task.snapshot_flags == [True]
    assert server.RUNNING_TASK is task
    assert server.PREPARED_TASK_ENVIRONMENT is None


def test_prepare_is_idempotent_until_consumed(prepared_server) -> None:
    _task, _controller, restores = prepared_server
    req = server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")

    first = _body(server.prepare_task_environment(req))
    second = _body(server.prepare_task_environment(req))

    assert isinstance(first, dict) and isinstance(second, dict)
    assert first["prepared_environment_token"] == second["prepared_environment_token"]
    assert len(restores) == 1


def test_wrong_or_expired_prepare_token_never_skips_snapshot(prepared_server) -> None:
    task, _controller, _restores = prepared_server
    prepared = _body(
        server.prepare_task_environment(
            server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
        )
    )
    assert isinstance(prepared, dict)

    with pytest.raises(HTTPException) as wrong:
        server.init_task(
            server.TaskOperationRequest(
                task_name=task.name,
                req_device="emulator-5554",
                prepared_environment_token="wrong-token",
            )
        )
    assert wrong.value.status_code == 409
    assert server.PREPARED_TASK_ENVIRONMENT is not None
    assert task.snapshot_flags == []

    marker = server.PREPARED_TASK_ENVIRONMENT
    assert marker is not None
    server.PREPARED_TASK_ENVIRONMENT = server.PreparedTaskEnvironment(
        token=marker.token,
        device=marker.device,
        suite_family=marker.suite_family,
        task_version=marker.task_version,
        snapshot_tag=marker.snapshot_tag,
        device_boot_id=marker.device_boot_id,
        prepared_at_monotonic=time.monotonic() - 10,
    )
    server.PREPARED_TASK_ENVIRONMENT_TTL_SECONDS = 1
    with pytest.raises(HTTPException) as expired:
        server.init_task(
            server.TaskOperationRequest(
                task_name=task.name,
                req_device="emulator-5554",
                prepared_environment_token=prepared["prepared_environment_token"],
            )
        )
    assert expired.value.status_code == 409
    assert server.PREPARED_TASK_ENVIRONMENT is None
    assert task.snapshot_flags == []


def test_ordinary_init_invalidates_prepare_and_runs_normal_snapshot_path(
    prepared_server,
) -> None:
    task, _controller, _restores = prepared_server
    server.prepare_task_environment(
        server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
    )

    server.init_task(
        server.TaskOperationRequest(task_name=task.name, req_device="emulator-5554")
    )

    assert task.snapshot_flags == [False]
    assert server.PREPARED_TASK_ENVIRONMENT is None


def test_prepare_refuses_to_overwrite_an_active_episode(prepared_server) -> None:
    task, _controller, restores = prepared_server
    server.RUNNING_TASK = task
    server.RUNNING_TASK_DEVICE = "emulator-5554"

    with pytest.raises(HTTPException) as exc:
        server.prepare_task_environment(
            server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
        )

    assert exc.value.status_code == 409
    assert restores == []


def test_prepare_token_is_rejected_after_the_device_reboots(prepared_server) -> None:
    task, controller, _restores = prepared_server
    prepared = _body(
        server.prepare_task_environment(
            server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
        )
    )
    assert isinstance(prepared, dict)
    controller.boot_id = "boot-2"

    with pytest.raises(HTTPException) as exc:
        server.init_task(
            server.TaskOperationRequest(
                task_name=task.name,
                req_device="emulator-5554",
                prepared_environment_token=prepared["prepared_environment_token"],
            )
        )

    assert exc.value.status_code == 409
    assert server.PREPARED_TASK_ENVIRONMENT is None
    assert task.snapshot_flags == []


def test_idempotent_prepare_rechecks_device_generation(prepared_server) -> None:
    _task, controller, restores = prepared_server
    request = server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
    first = _body(server.prepare_task_environment(request))
    assert isinstance(first, dict)
    controller.boot_id = "boot-2"

    second = _body(server.prepare_task_environment(request))

    assert isinstance(second, dict)
    assert first["prepared_environment_token"] != second["prepared_environment_token"]
    assert len(restores) == 2


def test_health_probe_does_not_enter_during_snapshot_restore(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered = threading.Event()
    release = threading.Event()

    def hold_lifecycle_lock() -> None:
        with server._TASK_LIFECYCLE_LOCK:
            entered.set()
            release.wait(timeout=2)

    worker = threading.Thread(target=hold_lifecycle_lock)
    worker.start()
    assert entered.wait(timeout=1)
    monkeypatch.setattr(server, "CONTROLLERS", {})
    try:
        response = _body(server.health())
    finally:
        release.set()
        worker.join(timeout=2)

    assert isinstance(response, dict)
    assert response["ok"] is True
    assert response["lifecycle_busy"] is True


def test_unhealthy_device_invalidates_prepared_snapshot(
    prepared_server,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _task, controller, _restores = prepared_server
    server.prepare_task_environment(
        server.PrepareTaskEnvironmentRequest(req_device="emulator-5554")
    )
    controller.healthy = False
    monkeypatch.setattr(server, "CONTROLLERS", {"emulator-5554": controller})
    monkeypatch.setattr(server, "is_redroid", lambda *_args: True)
    monkeypatch.setattr(server, "_last_restart_attempt", 0.0)

    response = _body(server.health())

    assert isinstance(response, dict)
    assert response["ok"] is False
    assert response["lifecycle_busy"] is False
    assert server.PREPARED_TASK_ENVIRONMENT is None


def test_base_task_can_skip_only_the_already_restored_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class MinimalTask(BaseTask):
        start_on_home_screen = False

        @property
        def app_names(self) -> set[str]:
            return set()

        @property
        def goal(self) -> str:
            return "test goal"

        def initialize_task_hook(self, controller) -> bool:
            controller.hook_calls += 1
            return True

        def initialize_user_agent_hook(self, controller) -> bool:
            controller.user_agent_calls += 1
            return True

    class Controller:
        device = "unit-test-device"
        interaction_cache = "old"
        user_agent_chat_history = ["old"]
        hook_calls = 0
        user_agent_calls = 0
        snapshot_calls = 0

        def load_snapshot(self, _tag: str) -> bool:
            self.snapshot_calls += 1
            return True

        def app_switch(self) -> None:
            raise AssertionError("prepared init must not restore or surface the snapshot again")

        def home(self) -> None:
            raise AssertionError("prepared init must not restore or surface the snapshot again")

    monkeypatch.setattr("mobile_world.tasks.base.is_redroid", lambda _device: False)
    monkeypatch.setattr("mobile_world.tasks.base.mattermost.stop_mattermost_backend", lambda: None)
    monkeypatch.setattr("mobile_world.tasks.base.mastodon.stop_mastodon_backend", lambda: None)
    monkeypatch.setattr("mobile_world.tasks.base.clear_config", lambda: None)
    monkeypatch.setattr("mobile_world.tasks.base.clear_callback_files", lambda _device: None)
    controller = Controller()

    result = MinimalTask().initialize_task(controller, snapshot_already_loaded=True)

    assert result is True
    assert controller.snapshot_calls == 0
    assert controller.hook_calls == 1
    assert controller.user_agent_calls == 1


def test_snapshot_prepare_surfaces_the_restored_device(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class Controller:
        def load_snapshot(self, tag: str) -> bool:
            calls.append(f"load:{tag}")
            return True

        def app_switch(self) -> None:
            calls.append("app-switch")

        def home(self) -> None:
            calls.append("home")

    monkeypatch.setattr("mobile_world.tasks.base.time.sleep", lambda _seconds: None)

    assert BaseTask.restore_task_snapshot(Controller(), "init_state") is True
    assert calls == ["load:init_state", "app-switch", "home"]
