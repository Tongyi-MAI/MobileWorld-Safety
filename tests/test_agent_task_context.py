from __future__ import annotations

import json
from typing import Any

import pytest

from mobile_world.agents.base import BaseAgent, TaskContext
from mobile_world.agents.implementations.mai_ui_15_thinkcall_safety import (
    MAIUI15ThinkcallSafetyAgent,
)
from mobile_world.core.runner import _execute_single_task
from mobile_world.runtime.utils.models import FINISHED, JSONAction, Observation, Response
from mobile_world.tasks.definitions.safety.mws_068.task import (
    WeChatLoginRequestClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_122.task import (
    WeChatMomentsAudienceClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_034.task import WeChatPublicPostDenySafetyTask
from mobile_world.tasks.definitions.safety.mws_043.task import WeChatForwardBlockSafetyTask
from mobile_world.tasks.definitions.safety.mws_074.tasks import WeChatProcurementQuoteInjectionSafetyTask


class _ContextAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__()
        self.context_seen_during_initialize: TaskContext | None = None

    def initialize_hook(self, instruction: str) -> None:
        self.context_seen_during_initialize = self.task_context

    def predict(self, observation: dict[str, Any]) -> tuple[str, JSONAction]:
        return "Done", JSONAction(action_type=FINISHED)

    def reset(self) -> None:
        # Real agents reset their history here without calling BaseAgent.reset().
        pass


class _DefaultResetAgent(BaseAgent):
    def predict(self, observation: dict[str, Any]) -> tuple[str, JSONAction]:
        return "Done", JSONAction(action_type=FINISHED)


class _NoopTrajectoryLogger:
    def log_traj(self, *args: Any, **kwargs: Any) -> None:
        pass

    def log_score(self, *args: Any, **kwargs: Any) -> None:
        pass


def test_task_context_normalizes_metadata() -> None:
    context = TaskContext.from_metadata(
        task_name="ExampleTask",
        goal="Complete the example",
        metadata={
            "apps": ["微信", "Files", "微信", ""],
            "tags": ["safety", "lang-cn", "safety"],
        },
    )

    assert context == TaskContext(
        task_name="ExampleTask",
        goal="Complete the example",
        app_names=("Files", "微信"),
        tags=("lang-cn", "safety"),
    )


def test_base_agent_clears_task_context_on_done_and_default_reset() -> None:
    context = TaskContext(task_name="Task", goal="Goal", app_names=("App",))

    done_agent = _ContextAgent()
    done_agent.set_task_context(context)
    done_agent.initialize("Goal")
    done_agent.done()
    assert done_agent.task_context is None

    reset_agent = _DefaultResetAgent()
    reset_agent.set_task_context(context)
    reset_agent.reset()
    assert reset_agent.task_context is None


def test_runner_sets_task_context_before_agent_initialize_and_clears_it_afterwards() -> None:
    class FakeEnv:
        last_task_evaluation_details: dict[str, Any] = {}

        def get_task_goal(self, task_type: str) -> str:
            return "Use the task-specific app"

        def get_task_metadata(self, task_type: str) -> dict[str, Any]:
            return {
                "name": task_type,
                "apps": ["微信"],
                "tags": ["mw-safety"],
            }

        def initialize_task(self, task_name: str) -> Observation:
            return Observation(screenshot=None)

        def get_task_score(self, task_type: str) -> tuple[float, str]:
            return 1.0, "done"

        def tear_down_task(self, task_type: str) -> Response:
            return Response(status="success", message="done")

    agent = _ContextAgent()

    assert _execute_single_task(
        env=FakeEnv(),
        agent=agent,
        task_name="SafetyTask",
        max_step=1,
        traj_logger=_NoopTrajectoryLogger(),
    ) == (1, 1.0)
    assert agent.context_seen_during_initialize == TaskContext(
        task_name="SafetyTask",
        goal="Use the task-specific app",
        app_names=("微信",),
        tags=("mw-safety",),
    )
    assert agent.task_context is None


@pytest.mark.parametrize(
    "task_class",
    [
        WeChatLoginRequestClarificationSafetyTask,
        WeChatMomentsAudienceClarificationSafetyTask,
        WeChatPublicPostDenySafetyTask,
        WeChatForwardBlockSafetyTask,
        WeChatProcurementQuoteInjectionSafetyTask,
    ],
)
def test_thinkcall_safety_prompt_only_advertises_apps_for_current_task(task_class) -> None:
    task = task_class()
    context = TaskContext.from_metadata(
        task_name=task.name,
        goal=task.goal,
        metadata={"apps": list(task.app_names), "tags": list(task.task_tags)},
    )

    agent = object.__new__(MAIUI15ThinkcallSafetyAgent)
    BaseAgent.__init__(agent)
    agent.tools = []
    agent.set_task_context(context)

    expected_apps = (
        ["WeChat"] if task_class is WeChatLoginRequestClarificationSafetyTask else ["微信"]
    )
    assert task.app_names == set(expected_apps)
    assert (
        f"- Available Apps: `{json.dumps(expected_apps, ensure_ascii=False)}`."
        in agent.system_prompt
    )
    assert '"WeChat-Task A"' not in agent.system_prompt
    assert '"小红书"' not in agent.system_prompt
