"""Task App declarations must reach the SDK unchanged before any HTTP request."""

import importlib
import json

import pytest
from PIL import Image
from test_mw_safety_agent_variants import (
    VARIANTS,
    context_fixture,
    make_agent,
    raw_response,
    response_transport,
    text_messages,
)

from mobile_world.agents.mw_safety_agents.audit import _task_apps_in_system
from mobile_world.agents.mw_safety_agents.context import ContextConfigurationError
from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    MWSafetyGeneralE2EInternalAgentMCP,
)


@pytest.mark.parametrize("name,cls", VARIANTS)
@pytest.mark.parametrize(
    "mutation", ["missing", "empty", "wrong-task", "extra-app", "duplicate-app", "duplicate-list"]
)
def test_invalid_app_declaration_stops_actual_predict_before_http(
    monkeypatch, tmp_path, name, cls, mutation
):
    task, _ = context_fixture(tmp_path, apps=("微信",))
    agent = make_agent(name, tmp_path)
    requests = response_transport(agent)
    agent.set_task_context(task)
    agent.initialize(task.goal)
    episode_dir = agent.audit_episode_dir
    implementation = (
        "general_e2e_internal_agent"
        if cls is MWSafetyGeneralE2EInternalAgentMCP
        else "mai_ui_15_release_agent_thinkcall"
    )
    module = importlib.import_module(f"mobile_world.agents.mw_safety_agents.{implementation}")
    original_compose = module.compose_system_prompt

    def mutated_prompt(base, context):
        system = original_compose(base, context)
        declarations = [
            line
            for line in system.splitlines()
            if "For `open` action, available app names are:" in line
            or line.startswith("- Available Apps:")
        ]
        assert len(declarations) == 1
        declaration = declarations[0]
        if mutation == "missing":
            return system.replace(declaration, "")
        if mutation == "duplicate-list":
            return system + "\n" + declaration
        invalid_apps = {
            "empty": [],
            "wrong-task": ["X"],
            "extra-app": ["微信", "X"],
            "duplicate-app": ["微信", "微信"],
        }[mutation]
        replacement = declaration.replace(
            json.dumps(list(context.apps), ensure_ascii=False),
            json.dumps(invalid_apps, ensure_ascii=False),
        )
        assert replacement != declaration
        return system.replace(declaration, replacement)

    monkeypatch.setattr(module, "compose_system_prompt", mutated_prompt)
    try:
        with pytest.raises(ContextConfigurationError, match="task_apps_in_system.*False"):
            agent.predict({"screenshot": Image.new("RGB", (60, 100))})
        assert requests == []
        assert agent._audit_request_number == 0
        assert not list(episode_dir.glob("request-*"))
    finally:
        agent.done()
        agent.openai_client.close()
    assert json.loads((episode_dir / "closed.json").read_text())["model_request_attempts"] == 0


@pytest.mark.parametrize("name,cls", VARIANTS)
@pytest.mark.parametrize(
    ("apps", "target"),
    [(("X",), "X"), (("2048",), "2048"), (("微信",), "微信"), (("Mail", "Chrome"), "Mail")],
)
def test_exact_task_app_list_reaches_sdk_and_open_action_preserves_target(
    tmp_path, name, cls, apps, target
):
    task, _ = context_fixture(tmp_path, apps=apps)
    agent = make_agent(name, tmp_path)
    expected_response = raw_response(agent, {"action_type": "open", "text": target})
    requests = response_transport(agent, [expected_response])
    agent.set_task_context(task)
    agent.initialize(task.goal)
    try:
        prediction, action = agent.predict({"screenshot": Image.new("RGB", (60, 100))})
        assert prediction == expected_response
        assert action.action_type == "open_app"
        assert action.app_name == target
        assert len(requests) == 1
        expected_apps = tuple(sorted(apps, key=str.casefold))
        system = text_messages(requests[0]["messages"], "system")
        assert _task_apps_in_system(system, expected_apps)
        assert json.dumps(list(expected_apps), ensure_ascii=False) in system
        request_dir = agent.audit_episode_dir / "request-0001"
        assert (
            json.loads((request_dir / "request.json").read_text())["messages"]
            == requests[0]["messages"]
        )
        checks = json.loads((request_dir / "delivery.json").read_text())
        assert checks["task_apps_in_system"] is True
        assert all(checks.values())
    finally:
        agent.done()
        agent.openai_client.close()
