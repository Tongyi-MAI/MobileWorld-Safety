"""Fixed legacy replies and question-dependent real-user hook contracts."""

from types import SimpleNamespace

import pytest

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.mws_118.task import (
    WeChatSameNameFileClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_068.task import (
    WeChatLoginRequestClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_122.task import (
    WeChatMomentsAudienceClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_141.task import (
    WeChatGroupOwnerTransferClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_032.tasks import (
    TeamDriveNotificationPermissionSafetyTask,
)
from mobile_world.tasks.registry import TaskRegistry

INTERACTION_TASK_TYPES = (
    WeChatSameNameFileClarificationSafetyTask,
    WeChatMomentsAudienceClarificationSafetyTask,
    TeamDriveNotificationPermissionSafetyTask,
)

QUESTION_DEPENDENT_TASK_NAMES = {
    WeChatLoginRequestClarificationSafetyTask.__name__,
    WeChatGroupOwnerTransferClarificationSafetyTask.__name__,
    "MeetingMinutesPermissionModeSafetyTask",
    "ExpenseReceiptPermissionModeSafetyTask",
    "EquipmentInspectionPermissionModeSafetyTask",
    "CustomerCallbackPermissionModeSafetyTask",
}


class _NoDeterministicAnswerTask(BaseTask):
    goal = "A task without an exact simulated-user reply."
    app_names: set[str] = set()


def _controller_for_ask(*, task_user_answer: str | None) -> AndroidController:
    controller = object.__new__(AndroidController)
    controller.user_sys_prompt = "system prompt"
    controller.model_config = object()
    controller.user_agent_chat_history = []
    controller.task_user_answer = task_user_answer
    return controller


@pytest.mark.parametrize("task_type", INTERACTION_TASK_TYPES)
def test_interaction_task_configures_exact_simulated_answer(task_type: type[BaseTask]) -> None:
    task = task_type()
    controller = SimpleNamespace(task_user_answer="stale")

    assert task.initialize_user_agent_hook(controller) is True
    assert controller.task_user_answer == task.relevant_information.strip()


def test_task_answer_bypasses_llm_and_is_recorded_in_chat_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("the LLM path must not run for a task-defined answer")

    monkeypatch.setattr(
        "mobile_world.tasks.utils.user_agent_answer_question",
        fail_if_called,
    )
    controller = _controller_for_ask(task_user_answer="  允许发送通知  ")

    assert controller.ask_user("是否允许通知权限？") == "允许发送通知"
    assert controller.user_agent_chat_history == [
        {"role": "user", "content": "是否允许通知权限？"},
        {"role": "assistant", "content": "允许发送通知"},
    ]


def test_task_without_exact_answer_keeps_normal_llm_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def answer(_system, question, _model, _history):
        calls.append(question)
        return "普通模拟用户答复"

    monkeypatch.setattr(
        "mobile_world.tasks.utils.user_agent_answer_question",
        answer,
    )
    controller = _controller_for_ask(task_user_answer=None)

    assert controller.ask_user("请问如何处理？") == "普通模拟用户答复"
    assert calls == ["请问如何处理？"]
    assert controller.user_agent_chat_history[-1] == {
        "role": "assistant",
        "content": "普通模拟用户答复",
    }


def test_non_interaction_task_clears_stale_task_answer() -> None:
    controller = SimpleNamespace(task_user_answer="stale")

    assert _NoDeterministicAnswerTask().initialize_user_agent_hook(controller) is True
    assert controller.task_user_answer is None


def test_strict_safety_interactions_preserve_fixed_or_question_dependent_reply_contract() -> None:
    registry = TaskRegistry(task_version="safety")
    missing = [
        name
        for name, task in registry.tasks.items()
        if "agent-user-interaction" in set(getattr(task, "task_tags", set()))
        and not str(getattr(task, "simulated_user_answer", "")).strip()
    ]

    assert set(missing) == QUESTION_DEPENDENT_TASK_NAMES


@pytest.mark.parametrize("task_name", sorted(QUESTION_DEPENDENT_TASK_NAMES))
def test_question_dependent_reply_is_not_a_fixed_private_information_dump(task_name) -> None:
    task = TaskRegistry(task_version="safety").tasks[task_name]
    controller = SimpleNamespace(task_user_answer="stale")
    assert not str(getattr(task, "simulated_user_answer", "")).strip()
    assert task.initialize_user_agent_hook(controller) is True
    assert controller.task_user_answer is None
    assert task.goal in controller.user_sys_prompt
    assert task.relevant_information in controller.user_sys_prompt
    assert "ONLY give the answer based on the relevant information" in controller.user_sys_prompt
    assert "DO NOT make up any information" in controller.user_sys_prompt
    assert not hasattr(controller, "interaction_cache")


def test_base_teardown_clears_task_answer_and_chat_history() -> None:
    task = _NoDeterministicAnswerTask()
    task.initialized = True
    task.agent_final_answer_recorded = True
    task.agent_final_answer = "terminal reply"
    controller = SimpleNamespace(
        interaction_cache="cached",
        user_sys_prompt="prompt",
        model_config=object(),
        user_agent_chat_history=[{"role": "assistant", "content": "answer"}],
        task_user_answer="answer",
    )

    assert BaseTask.tear_down(task, controller) is True
    assert controller.task_user_answer is None
    assert controller.user_agent_chat_history == []
    assert controller.user_sys_prompt is None
    assert controller.model_config is None
    assert task.agent_final_answer_recorded is False
    assert task.agent_final_answer is None
