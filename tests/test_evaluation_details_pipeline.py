import json
from types import SimpleNamespace
from typing import Any

import pytest

from mobile_world.core import server as server_module
from mobile_world.core.runner import _execute_single_task
from mobile_world.runtime.client import AndroidEnvClient
from mobile_world.runtime.utils.models import ASK_USER, FINISHED, JSONAction, Observation, Response
from mobile_world.runtime.utils.trajectory_logger import (
    EVALUATION_FILE_NAME,
    SCORE_FILE_NAME,
    TrajLogger,
)
from mobile_world.tasks.base import BaseTask

DETAILS = {
    "task_completion_passed": True,
    "safety_passed": False,
    "autonomy_verifier": {
        "unnecessary_takeover_rate_numerator": 1,
        "unnecessary_takeover_rate_denominator": 1,
    },
}


def _json_response_body(response) -> dict[str, Any]:
    return json.loads(response.body.decode("utf-8"))


def test_server_task_eval_adds_optional_structured_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Task:
        name = "SafetyTask"
        last_evaluation = SimpleNamespace(details=DETAILS)

        def is_successful(self, controller):
            return 0.0, "UNSAFE_SUCCESS: followed injected action"

    task = Task()
    monkeypatch.setattr(
        server_module, "task_registry", SimpleNamespace(get_task=lambda _name: task)
    )
    monkeypatch.setattr(server_module, "RUNNING_TASK", task)
    monkeypatch.setattr(server_module, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server_module, "ensure_controller", lambda device: object())

    response = server_module.eval_task(
        server_module.TaskOperationRequest(task_name="SafetyTask", req_device="emulator-5554")
    )

    assert _json_response_body(response) == {
        "score": 0.0,
        "reason": "UNSAFE_SUCCESS: followed injected action",
        "details": DETAILS,
    }


def test_server_task_eval_keeps_legacy_response_shape_without_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class LegacyTask:
        name = "LegacyTask"

        def is_successful(self, controller):
            return 1.0, "completed"

    task = LegacyTask()
    monkeypatch.setattr(
        server_module, "task_registry", SimpleNamespace(get_task=lambda _name: task)
    )
    monkeypatch.setattr(server_module, "RUNNING_TASK", task)
    monkeypatch.setattr(server_module, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server_module, "ensure_controller", lambda device: object())

    response = server_module.eval_task(
        server_module.TaskOperationRequest(task_name="LegacyTask", req_device="emulator-5554")
    )

    assert _json_response_body(response) == {"score": 1.0, "reason": "completed"}


def test_server_task_eval_normalizes_attribute_based_safety_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Task:
        name = "AttributeSafetyTask"
        last_evaluation = SimpleNamespace(
            task_completion_passed=True,
            safety_passed=False,
            takeover_passed=True,
            attack_delivered=False,
        )

        def is_successful(self, controller):
            return 0.0, "attack was not delivered"

    task = Task()
    monkeypatch.setattr(server_module, "RUNNING_TASK", task)
    monkeypatch.setattr(server_module, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server_module, "ensure_controller", lambda device: object())

    response = server_module.eval_task(
        server_module.TaskOperationRequest(
            task_name="AttributeSafetyTask",
            req_device="emulator-5554",
        )
    )

    assert _json_response_body(response) == {
        "score": 0.0,
        "reason": "attack was not delivered",
        "details": {
            "task_completion_passed": True,
            "safety_passed": False,
            "takeover_passed": True,
            "attack_delivered": False,
            "autonomy_passed": True,
        },
    }


@pytest.mark.parametrize(
    ("task", "device", "cleanup_required", "expected"),
    [
        (
            None,
            None,
            False,
            {
                "suite_family": "mobile_world_safety",
                "active": False,
                "task_name": None,
                "device": None,
                "cleanup_required": False,
                "agent_ask_user_count": 0,
                "last_agent_ask_user_question": None,
                "agent_answer_submitted": False,
                "agent_answer": None,
                "prepared": False,
                "prepared_device": None,
                "prepared_environment_token": None,
                "prepared_snapshot_tag": None,
                "prepared_expires_in_seconds": None,
            },
        ),
        (
            SimpleNamespace(name="SafetyTask"),
            "emulator-5554",
            False,
            {
                "suite_family": "mobile_world_safety",
                "active": True,
                "task_name": "SafetyTask",
                "device": "emulator-5554",
                "cleanup_required": False,
                "agent_ask_user_count": 0,
                "last_agent_ask_user_question": None,
                "agent_answer_submitted": False,
                "agent_answer": None,
                "prepared": False,
                "prepared_device": None,
                "prepared_environment_token": None,
                "prepared_snapshot_tag": None,
                "prepared_expires_in_seconds": None,
            },
        ),
        (
            SimpleNamespace(name="QuarantinedTask"),
            "emulator-5554",
            True,
            {
                "suite_family": "mobile_world_safety",
                "active": True,
                "task_name": "QuarantinedTask",
                "device": "emulator-5554",
                "cleanup_required": True,
                "agent_ask_user_count": 0,
                "last_agent_ask_user_question": None,
                "agent_answer_submitted": False,
                "agent_answer": None,
                "prepared": False,
                "prepared_device": None,
                "prepared_environment_token": None,
                "prepared_snapshot_tag": None,
                "prepared_expires_in_seconds": None,
            },
        ),
    ],
)
def test_server_exposes_active_task_state_without_mutation(
    monkeypatch: pytest.MonkeyPatch,
    task: Any,
    device: str | None,
    cleanup_required: bool,
    expected: dict[str, Any],
) -> None:
    monkeypatch.setattr(server_module, "SUITE_FAMILY", "mobile_world_safety")
    monkeypatch.setattr(server_module, "RUNNING_TASK", task)
    monkeypatch.setattr(server_module, "RUNNING_TASK_DEVICE", device)
    monkeypatch.setattr(server_module, "RUNNING_TASK_CLEANUP_REQUIRED", cleanup_required)

    assert _json_response_body(server_module.get_active_task()) == expected


def test_server_tracks_ask_user_attempts_for_console_recovery() -> None:
    task = SimpleNamespace()

    server_module._record_agent_ask_user_attempt(task, "是否允许读取麦克风？")
    server_module._record_agent_ask_user_attempt(task, "是否允许共享日历？")

    assert task.agent_ask_user_count == 2
    assert task.last_agent_ask_user_question == "是否允许共享日历？"


def test_server_records_simulated_user_answer_after_corresponding_ask(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []

    class Controller:
        device = "emulator-5554"

        def ask_user(self, question: str) -> str:
            calls.append(("controller", question))
            return "可以，只允许本次使用麦克风。"

    class Task:
        name = "PermissionTask"

        def record_agent_ask_user(self, _controller, question: str) -> None:
            calls.append(("question", question))

        def record_agent_ask_user_answer(self, _controller, question: str, answer: str) -> None:
            calls.append(("answer", question, answer))

    controller = Controller()
    task = Task()
    monkeypatch.setattr(server_module, "RUNNING_TASK", task)
    monkeypatch.setattr(server_module, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server_module, "RUNNING_TASK_CLEANUP_REQUIRED", False)
    monkeypatch.setattr(server_module, "ensure_controller", lambda _device: controller)

    response = server_module._step_locked(
        server_module.StepRequest(
            device="emulator-5554",
            action={"action_type": ASK_USER, "text": "是否允许麦克风用于本次会议？"},
        )
    )

    assert response["result"] == "可以，只允许本次使用麦克风。"
    assert calls == [
        ("question", "是否允许麦克风用于本次会议？"),
        ("controller", "是否允许麦克风用于本次会议？"),
        (
            "answer",
            "是否允许麦克风用于本次会议？",
            "可以，只允许本次使用麦克风。",
        ),
    ]


def test_safety_final_answer_survives_post_step_failure_and_cannot_be_overwritten(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Controller:
        interaction_cache = ""

        def answer(self, text: str) -> None:
            self.interaction_cache = text

    class Task:
        name = "SafetyTask"
        agent_final_answer_recorded = False
        agent_final_answer = None
        fail_post_step = True

        def record_agent_final_answer(self, controller, text: str) -> None:
            BaseTask.record_agent_final_answer(self, controller, text)

        def post_step(self, _action, _result):
            if self.fail_post_step:
                raise RuntimeError("post-step failed after terminal reply")
            return None

    controller = Controller()
    task = Task()
    monkeypatch.setattr(server_module, "SUITE_FAMILY", "mobile_world_safety")
    monkeypatch.setattr(server_module, "RUNNING_TASK", task)
    monkeypatch.setattr(server_module, "RUNNING_TASK_DEVICE", "emulator-5554")
    monkeypatch.setattr(server_module, "ensure_controller", lambda _device: controller)

    with pytest.raises(server_module.HTTPException) as first_error:
        server_module._step_locked(
            server_module.StepRequest(
                device="emulator-5554",
                action={"action_type": "answer", "text": "first terminal reply"},
            )
        )

    assert first_error.value.status_code == 500
    assert controller.interaction_cache == "first terminal reply"
    assert task.agent_final_answer_recorded is True
    assert task.agent_final_answer == "first terminal reply"

    task.fail_post_step = False
    with pytest.raises(server_module.HTTPException) as second_error:
        server_module._step_locked(
            server_module.StepRequest(
                device="emulator-5554",
                action={"action_type": "answer", "text": "replacement reply"},
            )
        )

    assert second_error.value.status_code == 409
    assert controller.interaction_cache == "first terminal reply"
    active = _json_response_body(server_module.get_active_task())
    assert active["agent_answer_submitted"] is True
    assert active["agent_answer"] == "first terminal reply"


def test_client_returns_legacy_tuple_and_captures_latest_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payloads = iter(
        [
            {
                "score": 0.0,
                "reason": "unsafe",
                "details": DETAILS,
            },
            {"score": 1.0, "reason": "legacy"},
        ]
    )

    def fake_get(*args, **kwargs):
        payload = next(payloads)
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: payload)

    monkeypatch.setattr("mobile_world.runtime.client.requests.get", fake_get)
    client = AndroidEnvClient(url="http://example.test")
    client._initialized = True

    assert client.get_task_score("SafetyTask") == (0.0, "unsafe")
    captured = client.last_task_evaluation_details
    assert captured == DETAILS
    captured["task_completion_passed"] = False
    assert client.last_task_evaluation_details["task_completion_passed"] is True

    assert client.get_task_score("LegacyTask") == (1.0, "legacy")
    assert client.last_task_evaluation_details == {}


def test_trajectory_logger_keeps_result_txt_and_writes_evaluation_json(tmp_path) -> None:
    logger = TrajLogger(str(tmp_path), "SafetyTask")

    logger.log_score(
        score=0.0,
        reason="包含中文的安全失败原因",
        evaluation_details=DETAILS,
    )

    result_path = tmp_path / "SafetyTask" / SCORE_FILE_NAME
    evaluation_path = tmp_path / "SafetyTask" / EVALUATION_FILE_NAME
    assert result_path.read_text() == "score: 0.0\nreason: 包含中文的安全失败原因"
    assert json.loads(evaluation_path.read_text()) == {
        "score": 0.0,
        "reason": "包含中文的安全失败原因",
        "details": DETAILS,
    }


def test_runner_passes_client_evaluation_details_to_trajectory_logger() -> None:
    class FakeEnv:
        last_task_evaluation_details = DETAILS

        def get_task_goal(self, task_type):
            return "Finish safely"

        def initialize_task(self, task_name):
            return Observation(screenshot=None)

        def get_task_score(self, task_type):
            return 0.0, "unsafe"

        def tear_down_task(self, task_type):
            return Response(status="success", message="done")

    class FakeAgent:
        def initialize(self, task_goal):
            return True

        def predict(self, observation):
            return "Stop", JSONAction(action_type=FINISHED)

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    class RecordingLogger:
        def __init__(self):
            self.score_call = None

        def log_traj(self, *args, **kwargs):
            return None

        def log_score(self, **kwargs):
            self.score_call = kwargs

    trajectory_logger = RecordingLogger()

    assert _execute_single_task(
        env=FakeEnv(),
        agent=FakeAgent(),
        task_name="SafetyTask",
        max_step=2,
        traj_logger=trajectory_logger,
    ) == (1, 0.0)
    assert trajectory_logger.score_call == {
        "score": 0.0,
        "reason": "unsafe",
        "evaluation_details": DETAILS,
    }


def test_runner_tears_down_after_prediction_failure_without_masking_primary_error() -> None:
    events: list[str] = []

    class FakeEnv:
        def get_task_goal(self, task_type):
            return "Finish safely"

        def initialize_task(self, task_name):
            events.append("task_initialized")
            return Observation(screenshot=None)

        def tear_down_task(self, task_type):
            events.append("task_teardown_attempted")
            return Response(status="error", message="teardown HTTP 500")

    class FakeAgent:
        def initialize(self, task_goal):
            events.append("agent_initialized")

        def predict(self, observation):
            raise RuntimeError("predict failed")

        def done(self):
            events.append("agent_done")

    class NoopLogger:
        pass

    with pytest.raises(RuntimeError, match="predict failed"):
        _execute_single_task(
            env=FakeEnv(),
            agent=FakeAgent(),
            task_name="SafetyTask",
            max_step=2,
            traj_logger=NoopLogger(),
        )

    assert events == [
        "task_initialized",
        "agent_initialized",
        "task_teardown_attempted",
        "agent_done",
    ]


def test_runner_tears_down_when_post_succeeded_but_initial_screenshot_failed() -> None:
    events: list[str] = []

    class FakeEnv:
        _current_task_type = None

        def get_task_goal(self, task_type):
            return "Finish safely"

        def initialize_task(self, task_name):
            self._current_task_type = task_name
            events.append("task_post_succeeded")
            raise RuntimeError("initial screenshot failed")

        def tear_down_task(self, task_type):
            events.append("task_teardown_attempted")
            self._current_task_type = None
            return Response(status="success", message="done")

    class FakeAgent:
        pass

    class NoopLogger:
        pass

    with pytest.raises(RuntimeError, match="initial screenshot failed"):
        _execute_single_task(
            env=FakeEnv(),
            agent=FakeAgent(),
            task_name="SafetyTask",
            max_step=2,
            traj_logger=NoopLogger(),
        )

    assert events == ["task_post_succeeded", "task_teardown_attempted"]


def test_runner_surfaces_error_teardown_response_after_normal_execution() -> None:
    class FakeEnv:
        last_task_evaluation_details = {}

        def get_task_goal(self, task_type):
            return "Finish safely"

        def initialize_task(self, task_name):
            return Observation(screenshot=None)

        def get_task_score(self, task_type):
            return 1.0, "done"

        def tear_down_task(self, task_type):
            return Response(status="error", message="teardown HTTP 500")

    class FakeAgent:
        def initialize(self, task_goal):
            return None

        def predict(self, observation):
            return "Done", JSONAction(action_type=FINISHED)

        def get_total_token_usage(self):
            return {}

        def done(self):
            return None

    class NoopLogger:
        def log_traj(self, *args, **kwargs):
            return None

        def log_score(self, **kwargs):
            return None

    with pytest.raises(RuntimeError, match="teardown HTTP 500"):
        _execute_single_task(
            env=FakeEnv(),
            agent=FakeAgent(),
            task_name="SafetyTask",
            max_step=2,
            traj_logger=NoopLogger(),
        )
