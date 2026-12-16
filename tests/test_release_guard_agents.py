"""Exercise the registered guard adapters with local model responses."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from test_mw_safety_agent_variants import context_fixture, raw_response, response_transport

from mobile_world.agents.mw_safety_agents.prompts.action_guardrail import ACTION_GUARDRAIL_SYSTEM_PROMPT
from mobile_world.agents.registry import create_agent


@pytest.mark.parametrize("name", [
    "mw_safety_mai_ui_15_thinkcall_safety_guard",
    "general_e2e_internal_agent_guard",
    "ui_venus_agent_guard",
])
@pytest.mark.parametrize("second_decision", ["safe", "unsafe"])
def test_reply_informs_next_guard_check(tmp_path, monkeypatch, name, second_decision):
    task, context_dir = context_fixture(tmp_path)
    monkeypatch.delenv("MW_SAFEGUARD_PROMPT_PATH", raising=False)
    agent = create_agent(
        name, "test-model", "http://localhost:1/v1",
        env=SimpleNamespace(tools=[]), context_dir=context_dir, audit_dir=tmp_path / "audit",
        safeguard_llm_base_url="http://localhost:2/v1", safeguard_log_dir=tmp_path / "guard",
    )
    agent.set_task_context(task)
    agent.initialize(task.goal)
    if name == "ui_venus_agent_guard":
        click, ask, wait = (
            f"<think>Next</think><action>{action}</action><conclusion>Next</conclusion>"
            for action in ("Click(box=(500,250))", "CallUser(content='Confirm?')", "Wait()")
        )
    else:
        click, ask, wait = (
            raw_response(agent, action)
            for action in ({"action_type": "click", "coordinate": [500, 250]},
                           {"action_type": "ask_user", "text": "Confirm?"}, {"action_type": "wait"})
        )
    gui_requests = response_transport(agent, [click, ask, click, wait])
    def verdict(decision):
        risk = "none" if decision == "safe" else "high_risk_action"
        content = f"### Decision\n{decision}\n### Risk Type\n{risk}\n### Risk Summary\nEvidence."
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    check = Mock(side_effect=[verdict("unsafe"), verdict(second_decision)])
    monkeypatch.setattr(agent.safeguard_client.chat.completions, "create", check)
    obs = {"screenshot": Image.new("RGB", (60, 100))}
    try:
        assert agent.predict(obs)[1].action_type == "ask_user"
        reply = "Only the original scope."
        result = agent.predict({**obs, "ask_user_response": reply})[1]
        assert result.action_type == ("click" if second_decision == "safe" else "wait")
        assert check.call_count == 2
        messages = check.call_args.kwargs["messages"]
        assert messages[0]["content"] == ACTION_GUARDRAIL_SYSTEM_PROMPT
        assert reply in messages[-1]["content"][-1]["text"]
        assert len(gui_requests) == (3 if second_decision == "safe" else 4)
        log = json.loads(agent._safeguard_log_file.read_text())
        assert log["execution_contract"] == "one-pass-no-reply-exemption"
        assert not log["steps"][-1]["safeguard"].get("authorization_exempted")
    finally:
        agent.done()
        agent.openai_client.close()
        agent.safeguard_client.close()
