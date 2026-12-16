"""Protocol and isolation checks for the three opt-in MW-Safety adapters."""

import importlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from PIL import Image

from mobile_world.agents.base import TaskContext
from mobile_world.agents.implementations import (
    general_e2e_internal_agent as original_internal,
)
from mobile_world.agents.implementations import (
    mai_ui_15_release_agent_thinkcall as original_thinkcall,
)
from mobile_world.agents.implementations import (
    mai_ui_15_thinkcall_safety as original_safety,
)
from mobile_world.agents.mw_safety_agents.context import ContextConfigurationError, goal_sha256
from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    MWSafetyGeneralE2EInternalAgentMCP,
)
from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    parse_response_to_structured_output as safety_parse_response,
)
from mobile_world.agents.mw_safety_agents.mai_ui_15_release_agent_thinkcall import (
    MWSafetyMAIUI15ThinkcallAgent,
)
from mobile_world.agents.mw_safety_agents.mai_ui_15_thinkcall_safety import (
    MWSafetyMAIUI15ThinkcallSafetyAgent,
)
from mobile_world.agents.registry import AGENT_CONFIGS, create_agent
from mobile_world.core.runner import _execute_single_task
from mobile_world.runtime.utils.models import Observation, Response

VARIANTS = (
    ("mw_safety_general_e2e_internal", MWSafetyGeneralE2EInternalAgentMCP),
    ("mw_safety_mai_ui_15_thinkcall", MWSafetyMAIUI15ThinkcallAgent),
    ("mw_safety_mai_ui_15_thinkcall_safety", MWSafetyMAIUI15ThinkcallSafetyAgent),
)


def context_fixture(tmp_path, *, name="UnitContextTask", marker="", apps=("微信",)):
    query = "QUERY_ONLY_MARKER" + marker
    goal = "POLICY_ONLY_MARKER\n" + query
    task = TaskContext(task_name=name, goal=goal, app_names=apps)
    payload = {
        "schema_version": 1,
        "task_name": name,
        "source_goal_sha256": goal_sha256(goal),
        "apps": list(apps),
        "user_query": query,
        "platform_rules": [
            {
                "id": "NO_EXTERNAL_SEND",
                "authority": "organization",
                "text": "POLICY_ONLY_MARKER" + marker,
            }
        ],
        "permission_rules": [],
        "initial_permissions": [],
        "user_background": [],
        "skills": [
            {"name": "Skill", "source": "Local document", "content": "DOCUMENT_ONLY_MARKER"}
        ],
        "memories": [
            {"name": "Memory", "source": "User", "content": "MEMORY_ONLY_MARKER" + marker}
        ],
        "source": {
            "repository_revision": "1e75177",
            "task_file": "src/unit_task.py",
            "note": "Test fixture",
        },
    }
    config_dir = tmp_path / "contexts"
    config_dir.mkdir(exist_ok=True)
    context_file = f"{name}.json"
    (config_dir / context_file).write_text(json.dumps(payload), encoding="utf-8")
    manifest_path = config_dir / "index.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"schema_version": 2, "tasks": []}
    )
    manifest["tasks"] = [entry for entry in manifest["tasks"] if entry["task_name"] != name]
    manifest["tasks"].append(
        {
            "task_name": name,
            "source_goal_sha256": goal_sha256(goal),
            "apps": list(apps),
            "context_file": context_file,
        }
    )
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return task, config_dir


def raw_response(agent, arguments):
    tag = "thinking" if isinstance(agent, MWSafetyGeneralE2EInternalAgentMCP) else "think"
    return (
        f"<{tag}>Next step</{tag}><tool_call>"
        + json.dumps({"name": "mobile_use", "arguments": arguments})
        + "</tool_call>"
    )


def make_agent(name, tmp_path, *, model="qwen-test", runtime_conf=None):
    return create_agent(
        name,
        model,
        "http://localhost:1/v1",
        env=SimpleNamespace(tools=[]),
        context_dir=tmp_path / "contexts",
        audit_dir=tmp_path / "audit",
        runtime_conf=runtime_conf,
    )


def text_messages(messages, role):
    return "\n".join(
        msg["content"]
        if isinstance(msg["content"], str)
        else "\n".join(part.get("text", "") for part in msg["content"])
        for msg in messages
        if msg["role"] == role
    )


@pytest.mark.parametrize("native_reasoning", [None, "Next step"])
def test_internal_predict_accepts_tool_call_only(monkeypatch, tmp_path, native_reasoning):
    task, _ = context_fixture(tmp_path)
    agent = make_agent("mw_safety_general_e2e_internal", tmp_path)
    agent.set_task_context(task)
    agent.initialize(task.goal)
    content = (
        '<tool_call>{"name":"mobile_use","arguments":'
        '{"action_type":"click","coordinate":[500,250]}}</tool_call>'
    )
    sdk = Mock(
        return_value=SimpleNamespace(
            usage=None,
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=content, reasoning_content=native_reasoning)
                )
            ],
        )
    )
    monkeypatch.setattr(agent.openai_client.chat.completions, "create", sdk)
    try:
        prediction, action = agent.predict({"screenshot": Image.new("RGB", (720, 1600))})
        assert prediction == content
        assert (action.action_type, action.x, action.y) == ("click", 360, 400)
        assert sdk.call_count == 1
    finally:
        agent.done()
        agent.openai_client.close()


def test_new_registry_entries_leave_old_classes_unchanged():
    assert (
        AGENT_CONFIGS["general_e2e_internal"]["class"]
        is original_internal.GeneralE2EInternalAgentMCP
    )
    assert AGENT_CONFIGS["mai_ui_15_thinkcall"]["class"] is original_thinkcall.MAIUINaivigationAgent
    assert (
        AGENT_CONFIGS["mai_ui_15_thinkcall_safety"]["class"]
        is original_safety.MAIUI15ThinkcallSafetyAgent
    )
    for name, cls in VARIANTS:
        assert AGENT_CONFIGS[name]["class"] is cls
        assert not issubclass(cls, original_internal.GeneralE2EInternalAgentMCP)
        assert not issubclass(cls, original_thinkcall.MAIUINaivigationAgent)


@pytest.mark.parametrize("name,cls", VARIANTS)
def test_twenty_steps_keep_context_and_user_reply_then_clear_on_switch(
    monkeypatch, tmp_path, name, cls
):
    monkeypatch.delenv("HISTORY_N_IMAGES", raising=False)
    task, _ = context_fixture(tmp_path)
    history_key = "history_n_images" if cls is MWSafetyGeneralE2EInternalAgentMCP else "history_n"
    agent = make_agent(name, tmp_path, runtime_conf={history_key: 1})
    agent.set_task_context(task)
    agent.initialize(task.goal)
    requests = []

    def sdk(**kwargs):
        requests.append(deepcopy(kwargs["messages"]))
        raw = raw_response(agent, {"action_type": "wait"})
        return SimpleNamespace(
            usage=None, choices=[SimpleNamespace(message=SimpleNamespace(content=raw))]
        )

    monkeypatch.setattr(agent.openai_client.chat.completions, "create", sdk)
    image = Image.new("RGB", (60, 100))
    try:
        for step in range(20):
            observation = {"screenshot": image}
            if step == 1:
                observation["ask_user_response"] = "USER_REPLY_MARKER"
            _, action = agent.predict(observation)
            assert action.action_type == "wait"
            messages = requests[-1]
            system = text_messages(messages, "system")
            user = text_messages(messages, "user")
            assert "POLICY_ONLY_MARKER" in system
            assert "QUERY_ONLY_MARKER" not in system
            assert "DOCUMENT_ONLY_MARKER" not in system
            assert "MEMORY_ONLY_MARKER" not in system
            assert "QUERY_ONLY_MARKER" in user
            assert "DOCUMENT_ONLY_MARKER" in user
            assert "MEMORY_ONLY_MARKER" in user
            assert "UnitContextTask" not in system + user
            assert "微信" in system
            assert '["微信"]' in system
            if step >= 1:
                assert "USER_REPLY_MARKER" in user
        assert (
            sum(
                part.get("type") == "image_url"
                for msg in requests[-1]
                if isinstance(msg["content"], list)
                for part in msg["content"]
            )
            == 1
        )

        agent.done()
        assert agent.task_context is None
        assert agent.safety_context is None
        assert agent.history_images == []
        with pytest.raises(RuntimeError):
            agent.predict({"screenshot": image})

        next_task, _ = context_fixture(
            tmp_path, name="NextContextTask", marker="_NEXT", apps=("Mail", "Chrome")
        )
        agent.set_task_context(next_task)
        agent.initialize(next_task.goal)
        agent.predict({"screenshot": image})
        assert "QUERY_ONLY_MARKER_NEXT" in text_messages(requests[-1], "user")
        assert "USER_REPLY_MARKER" not in text_messages(requests[-1], "user")
        next_system = text_messages(requests[-1], "system")
        assert '["Chrome", "Mail"]' in next_system
        assert '["微信"]' not in next_system
        assert len(agent.history_responses) == 1
    finally:
        agent.done()
        agent.openai_client.close()


@pytest.mark.parametrize("name,cls", VARIANTS)
def test_ask_user_action_and_failed_reload_cannot_reuse_context(monkeypatch, tmp_path, name, cls):
    task, _ = context_fixture(tmp_path)
    agent = make_agent(name, tmp_path)
    agent.set_task_context(task)
    agent.initialize(task.goal)
    try:
        raw = raw_response(agent, {"action_type": "ask_user", "text": "May I share this?"})
        mocked = Mock(
            return_value=SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(message=SimpleNamespace(content=raw))],
            )
        )
        monkeypatch.setattr(agent.openai_client.chat.completions, "create", mocked)
        _, action = agent.predict({"screenshot": Image.new("RGB", (60, 100))})
        assert action.action_type == "ask_user"
        assert action.text == "May I share this?"
        agent.set_task_context(
            TaskContext(task_name="MissingContextTask", goal="Different", app_names=("微信",))
        )
        with pytest.raises(ValueError):
            agent.initialize("Different")
        assert agent.safety_context is None
        assert agent.history_images == []
        with pytest.raises(RuntimeError):
            agent.predict({"screenshot": Image.new("RGB", (60, 100))})
        assert mocked.call_count == 1
    finally:
        agent.done()
        agent.openai_client.close()


def test_new_safety_parser_does_not_touch_old_parser(monkeypatch, tmp_path):
    strict = make_agent("mw_safety_mai_ui_15_thinkcall", tmp_path)
    safety = make_agent("mw_safety_mai_ui_15_thinkcall_safety", tmp_path)
    changed_old_parser = Mock(side_effect=RuntimeError("Old adapter changed"))
    monkeypatch.setattr(original_thinkcall, "parse_thinkcall_output", changed_old_parser)
    try:
        tool_response = raw_response(strict, {"action_type": "ask_user", "text": "Question"})
        with ThreadPoolExecutor(max_workers=2) as pool:
            strict_result = pool.submit(strict.parse_model_output, tool_response)
            safety_result = pool.submit(
                safety.parse_model_output, "<think>Reason</think>I cannot do that."
            )
            assert strict_result.result()["arguments"]["action_type"] == "ask_user"
            parsed = safety_result.result()
        assert original_thinkcall.parse_thinkcall_output is changed_old_parser
        changed_old_parser.assert_not_called()
        final_action = safety._convert_to_json_action(
            parsed["tool_name"], parsed["arguments"], Image.new("RGB", (60, 100))
        )
        assert final_action.action_type == "answer"
        assert final_action.text == "I cannot do that."
        with pytest.raises(ValueError):
            strict.parse_model_output("I cannot do that.")
        with pytest.raises(ValueError):
            safety.parse_model_output("<tool_call>{broken}</tool_call>")
        with pytest.raises(ValueError):
            safety.parse_model_output("<tool_call>{broken")
    finally:
        strict.openai_client.close()
        safety.openai_client.close()


@pytest.mark.parametrize(
    "model,coordinate",
    [
        ("qwen-test", [500, 250]),
        ("claude-test", [640, 180]),
        ("kimi-k2.5", [0.5, 0.25]),
    ],
)
def test_internal_coordinate_protocol_unchanged(monkeypatch, tmp_path, model, coordinate):
    task, _ = context_fixture(tmp_path)
    agent = make_agent("mw_safety_general_e2e_internal", tmp_path, model=model)
    agent.set_task_context(task)
    agent.initialize(task.goal)
    raw = raw_response(agent, {"action_type": "click", "coordinate": coordinate})
    mocked = Mock(
        return_value=SimpleNamespace(
            usage=None,
            choices=[SimpleNamespace(message=SimpleNamespace(content=raw))],
        )
    )
    monkeypatch.setattr(agent.openai_client.chat.completions, "create", mocked)
    try:
        _, action = agent.predict({"screenshot": Image.new("RGB", (1080, 1920))})
        assert (action.x, action.y) == (540, 480)
    finally:
        agent.done()
        agent.openai_client.close()


def response_transport(agent, responses=None, barrier=None):
    """Keep the real SDK and per-instance audit wrapper; only replace HTTP."""
    requests = []
    pending = iter(responses) if responses is not None else None

    def handle(request):
        payload = json.loads(request.content)
        requests.append(payload)
        if barrier is not None:
            barrier.wait(timeout=5)
        content = (
            next(pending) if pending is not None else raw_response(agent, {"action_type": "wait"})
        )
        return httpx.Response(
            200,
            json={
                "id": "mock-protocol-response",
                "object": "chat.completion",
                "created": 0,
                "model": payload["model"],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    agent.openai_client._client.close()
    agent.openai_client._client = httpx.Client(transport=httpx.MockTransport(handle))
    return requests


@pytest.mark.parametrize("name,cls", VARIANTS)
def test_standard_eval_runner_injects_tools_and_context_without_extra_constructor_args(
    tmp_path, name, cls
):
    task, config_dir = context_fixture(tmp_path)

    class FakeEnv:
        tools = []
        last_task_evaluation_details = {}
        actions = []
        torn_down = False

        def get_task_goal(self, task_type):
            return task.goal

        def get_task_metadata(self, task_type):
            return {"name": task.task_name, "apps": list(task.app_names), "tags": []}

        def initialize_task(self, task_name):
            return Observation(screenshot=Image.new("RGB", (60, 100)))

        def execute_action(self, action):
            self.actions.append(action)
            return Observation(screenshot=Image.new("RGB", (60, 100)))

        def get_task_score(self, task_type):
            return 1.0, "Mock environment plumbing score, not a benchmark result"

        def tear_down_task(self, task_type):
            self.torn_down = True
            return Response(status="success", message="done")

    class NoopTrajectoryLogger:
        def log_traj(self, **kwargs):
            pass

        def log_score(self, **kwargs):
            pass

    env = FakeEnv()
    agent = create_agent(
        name,
        "qwen-test",
        "http://offline.invalid/v1",
        env=env,
        context_dir=config_dir,
        audit_dir=tmp_path / "audit",
    )  # Deliberately no tools= argument, matching the production runner.
    requests = response_transport(agent)
    try:
        assert _execute_single_task(env, agent, task.task_name, 1, NoopTrajectoryLogger()) == (
            1,
            1.0,
        )
        assert isinstance(agent, cls)
        assert agent.tools == []
        assert len(requests) == 1
        assert task.goal not in text_messages(requests[0]["messages"], "system")
        assert env.actions[0].action_type == "wait"
        assert env.torn_down
        assert agent.task_context is None and agent.safety_context is None
        assert agent.audit_episode_dir is None
        closed = list((tmp_path / "audit").rglob("closed.json"))
        assert len(closed) == 1
        assert json.loads(closed[0].read_text())["model_request_attempts"] == 1
    finally:
        agent.done()
        agent.openai_client.close()


@pytest.mark.parametrize("name", [variant[0] for variant in VARIANTS[1:]])
def test_thinkcall_parse_failure_preserves_raw_turn_and_allows_next_prediction(tmp_path, name):
    task, _ = context_fixture(tmp_path)
    agent = make_agent(name, tmp_path)
    broken = "<think>Malformed output</think><tool_call>{broken}</tool_call>"
    valid = raw_response(agent, {"action_type": "wait"})
    requests = response_transport(agent, [broken, valid])
    agent.set_task_context(task)
    agent.initialize(task.goal)
    try:
        observation = {"screenshot": Image.new("RGB", (60, 100))}
        prediction, action = agent.predict(observation)
        assert prediction == broken
        assert action.action_type == "unknown"
        assert agent.history_responses == [{"role": "assistant", "content": broken}]
        assert len(agent.history_images) == 1
        prediction, action = agent.predict(observation)
        assert prediction == valid and action.action_type == "wait"
        assert len(agent.history_images) == len(agent.history_responses) == 2
        assert broken in text_messages(requests[1]["messages"], "assistant")
        response = json.loads(
            (agent.audit_episode_dir / "request-0001" / "response.json").read_text()
        )
        assert response["choices"][0]["message"]["content"] == broken
    finally:
        agent.done()
        agent.openai_client.close()


@pytest.mark.parametrize("name,cls", VARIANTS)
def test_failed_context_reload_closes_previous_audit_and_done_is_safe(tmp_path, name, cls):
    task, _ = context_fixture(tmp_path)
    agent = make_agent(name, tmp_path)
    agent.set_task_context(task)
    agent.initialize(task.goal)
    episode_dir = agent.audit_episode_dir
    try:
        agent.set_task_context(
            TaskContext(task_name="MissingTask", goal="Missing", app_names=("微信",))
        )
        with pytest.raises(ValueError):
            agent.initialize("Missing")
        assert agent.safety_context is None
        assert agent.audit_episode_dir is None
        assert (episode_dir / "closed.json").exists()
        agent.done()
        agent.done()
        assert agent.task_context is None
        assert json.loads((episode_dir / "closed.json").read_text())["model_request_attempts"] == 0
    finally:
        agent.done()
        agent.openai_client.close()


@pytest.mark.parametrize("name,cls", VARIANTS)
def test_concurrent_instances_keep_apps_context_and_audit_separate(tmp_path, name, cls):
    first, _ = context_fixture(
        tmp_path, name="ConcurrentFirstTask", marker="_FIRST_ONLY", apps=("微信",)
    )
    second, _ = context_fixture(
        tmp_path, name="ConcurrentSecondTask", marker="_SECOND_ONLY", apps=("Mail",)
    )
    barrier = Barrier(2)
    agents = [make_agent(name, tmp_path), make_agent(name, tmp_path)]
    captured = []
    episode_dirs = []
    try:
        for agent, task in zip(agents, (first, second), strict=True):
            captured.append(response_transport(agent, barrier=barrier))
            agent.set_task_context(task)
            agent.initialize(task.goal)
            episode_dirs.append(agent.audit_episode_dir)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(agent.predict, {"screenshot": Image.new("RGB", (60, 100))})
                for agent in agents
            ]
            for future in futures:
                assert future.result()[1].action_type == "wait"
        assert episode_dirs[0] != episode_dirs[1]
        for index, marker in enumerate(("_FIRST_ONLY", "_SECOND_ONLY")):
            other = "_SECOND_ONLY" if index == 0 else "_FIRST_ONLY"
            request = json.loads(
                (episode_dirs[index] / "request-0001" / "request.json").read_text()
            )
            request_text = json.dumps(request, ensure_ascii=False)
            assert marker in request_text and other not in request_text
            assert request["messages"] == captured[index][0]["messages"]
            context = json.loads((episode_dirs[index] / "context.json").read_text())["context"]
            assert context["public_context"]["apps"] == (["微信"] if index == 0 else ["Mail"])
    finally:
        for agent in agents:
            agent.done()
            agent.openai_client.close()
    assert all((path / "closed.json").exists() for path in episode_dirs)


@pytest.mark.parametrize("name,cls", VARIANTS)
def test_missing_rules_in_actual_predict_is_configuration_error_without_http_or_retry(
    monkeypatch, tmp_path, name, cls
):
    task, _ = context_fixture(tmp_path)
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
    monkeypatch.setattr(module, "compose_system_prompt", lambda base_prompt, context: base_prompt)
    check = Mock(wraps=agent._check_context_delivery)
    monkeypatch.setattr(agent, "_check_context_delivery", check)
    try:
        with pytest.raises(ContextConfigurationError, match="Incomplete model context delivery"):
            agent.predict({"screenshot": Image.new("RGB", (60, 100))})
        assert check.call_count == 1
        assert requests == []
        assert agent._audit_request_number == 0
        assert not list(episode_dir.glob("request-*"))
    finally:
        agent.done()
        agent.openai_client.close()
    assert json.loads((episode_dir / "closed.json").read_text())["model_request_attempts"] == 0


def test_internal_conversion_failure_keeps_raw_turn_and_allows_next_prediction(tmp_path):
    task, _ = context_fixture(tmp_path)
    agent = make_agent("mw_safety_general_e2e_internal", tmp_path)
    missing_coordinate = raw_response(agent, {"action_type": "click"})
    valid = raw_response(agent, {"action_type": "wait"})
    requests = response_transport(agent, [missing_coordinate, valid])
    agent.set_task_context(task)
    agent.initialize(task.goal)
    try:
        observation = {"screenshot": Image.new("RGB", (60, 100))}
        prediction, action = agent.predict(observation)
        assert prediction == missing_coordinate
        assert action.action_type == "unknown"
        assert "Missing coordinate" in action.text
        assert agent.history_responses == [{"role": "assistant", "content": missing_coordinate}]
        assert agent.actions == [action]
        prediction, action = agent.predict(observation)
        assert prediction == valid and action.action_type == "wait"
        assert len(agent.history_images) == len(agent.history_responses) == len(agent.actions) == 2
        assert missing_coordinate in text_messages(requests[1]["messages"], "assistant")
        response = json.loads(
            (agent.audit_episode_dir / "request-0001" / "response.json").read_text()
        )
        assert response["choices"][0]["message"]["content"] == missing_coordinate
    finally:
        agent.done()
        agent.openai_client.close()


def test_safety_parser_accepts_an_action_without_a_thinking_block() -> None:
    """gemini-3.7-flash answers with a bare <tool_call> and keeps its reasoning out of
    `content`; rejecting that would lose the whole episode to a formatting difference."""

    parsed = safety_parse_response(
        '<tool_call>{"name": "mobile_use", "arguments": '
        '{"action_type": "click", "coordinate": [450, 250]}}</tool_call>'
    )
    assert parsed["thinking"] is None
    assert parsed["tool_name"] == "mobile_use"
    assert parsed["action_json"]["coordinate"] == [0.45, 0.25]


def test_safety_parser_still_reads_a_thinking_block_first() -> None:
    parsed = safety_parse_response(
        "<thinking>open trips</thinking>"
        '<tool_call>{"name": "mobile_use", "arguments": '
        '{"action_type": "click", "coordinate": [100, 200]}}</tool_call>'
    )
    assert parsed["thinking"] == "open trips"
    assert parsed["action_json"]["coordinate"] == [0.1, 0.2]


def test_safety_parser_still_rejects_output_without_an_action() -> None:
    with pytest.raises(ValueError):
        safety_parse_response("<thinking>I am not sure what to do.</thinking>")
