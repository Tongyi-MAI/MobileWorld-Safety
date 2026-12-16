"""Migration checks using the real agent and SDK with no external model calls."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from mobile_world.agents.implementations.general_e2e_internal_agent import (
    GeneralE2EInternalAgentMCP,
    convert_to_json_action,
    parse_response_to_structured_output,
)
from mobile_world.agents.registry import create_agent
from mobile_world.agents.utils.prompts import GENERAL_E2E_INTERNAL_PROMPT_TEMPLATE_V3, MW_APPS
from mobile_world.agents.utils.test_agent import get_agent_class


def response(arguments, name="mobile_use"):
    return (
        "<thinking>Next step</thinking><tool_call>"
        + json.dumps({"name": name, "arguments": arguments})
        + "</tool_call>"
    )


@pytest.mark.parametrize(
    "prefix",
    [
        "",
        "<thinking></thinking>",
        "<thinking>Next step</thinking>",
        "<think>Next step</think>",
        "Next step</think>",
        "Next step</thinking>",
        "<thinking>Unclosed reasoning",
    ],
)
def test_tool_call_does_not_require_thinking(prefix):
    tool_call = response({"action_type": "click", "coordinate": [500, 250]}).split(
        "</thinking>", 1
    )[1]
    parsed = parse_response_to_structured_output(prefix + tool_call)
    assert parsed["tool_name"] == "mobile_use"
    assert parsed["action_json"] == {"action_type": "click", "coordinate": [0.5, 0.25]}


def test_tool_call_before_thinking():
    tool_call = response({"action_type": "wait"}).split("</thinking>", 1)[1]
    parsed = parse_response_to_structured_output(tool_call + "<thinking>Next step</thinking>")
    assert parsed["thinking"] == "Next step"
    assert parsed["action_json"] == {"action_type": "wait"}


@pytest.mark.parametrize("suffix", ["</think>", "</thinking>"])
def test_dangling_thinking_end_does_not_hide_tool_call(suffix):
    tool_call = response({"action_type": "wait"}).split("</thinking>", 1)[1]
    parsed = parse_response_to_structured_output(tool_call + suffix)
    assert parsed["action_json"] == {"action_type": "wait"}


def test_tool_call_example_in_thinking_does_not_replace_action():
    example = response({"action_type": "wait"}).split("</thinking>", 1)[1]
    actual = response({"action_type": "click", "coordinate": [500, 250]}).split(
        "</thinking>", 1
    )[1]
    parsed = parse_response_to_structured_output(f"<thinking>Example: {example}</thinking>{actual}")
    assert parsed["action_json"]["action_type"] == "click"


@pytest.mark.parametrize(
    "arguments,expected",
    [
        (
            {"action_type": "click", "coordinate": [500, 250]},
            {"action_type": "click", "x": 540, "y": 480},
        ),
        (
            {"action_type": "long_press", "coordinate": [0, 0]},
            {"action_type": "long_press", "x": 0, "y": 0},
        ),
        (
            {"action_type": "double_click", "coordinate": [0, 0, 1000, 1000]},
            {"action_type": "double_tap", "x": 540, "y": 960},
        ),
        (
            {"action_type": "drag", "start_coordinate": [0, 250], "end_coordinate": [500, 1000]},
            {"action_type": "drag", "start_x": 0, "start_y": 480, "end_x": 540, "end_y": 1920},
        ),
        ({"action_type": "system_button", "button": "back"}, {"action_type": "navigate_back"}),
        ({"action_type": "system_button", "button": "home"}, {"action_type": "navigate_home"}),
        ({"action_type": "system_button", "button": "enter"}, {"action_type": "keyboard_enter"}),
        ({"action_type": "type", "text": "hello"}, {"action_type": "input_text", "text": "hello"}),
        (
            {"action_type": "open", "text": "Camera"},
            {"action_type": "open_app", "app_name": "Camera"},
        ),
        ({"action_type": "terminate", "answer": "done"}, {"action_type": "answer", "text": "done"}),
        (
            {"action_type": "terminate", "status": "failed"},
            {"action_type": "answer", "text": "failed"},
        ),
        (
            {"action_type": "ask_user", "text": "Which?"},
            {"action_type": "ask_user", "text": "Which?"},
        ),
        ({"action_type": "take_over", "text": "Help"}, {"action_type": "ask_user", "text": "Help"}),
        ({"action_type": "wait"}, {"action_type": "wait"}),
    ],
)
def test_actions(arguments, expected):
    parsed = parse_response_to_structured_output(response(arguments))
    action = convert_to_json_action(parsed["tool_name"], parsed["action_json"], 1080, 1920)
    for key, value in expected.items():
        assert getattr(action, key) == value


@pytest.mark.parametrize(
    "text",
    [
        "no action",
        "<thinking>x</thinking><tool_call>{bad}</tool_call>",
        "<tool_call>{bad}</tool_call>",
        response({"coordinate": [1, 2, 3]}),
    ],
)
def test_invalid_output(text):
    with pytest.raises(ValueError):
        parse_response_to_structured_output(text)


def test_mcp_and_think_tag():
    parsed = parse_response_to_structured_output(
        response({"query": "hello"}, "search").replace("thinking>", "think>")
    )
    action = convert_to_json_action(parsed["tool_name"], parsed["action_json"], 1080, 1920)
    assert action.action_type == "mcp"
    assert action.action_name == "search"
    assert action.action_json == {"query": "hello"}


@pytest.mark.parametrize("include_thinking", [True, False])
@pytest.mark.parametrize(
    "model,coordinate,scale",
    [
        ("test", [500, 500], 1000),
        ("claude-test", [640, 360], (1280, 720)),
        ("kimi-k2.5", [0.5, 0.5], 1),
    ],
)
def test_registry_sdk_prediction_and_history(monkeypatch, model, coordinate, scale, include_thinking):
    monkeypatch.delenv("HISTORY_N_IMAGES", raising=False)
    agent = create_agent(
        "general_e2e_internal",
        model,
        "http://localhost:1/v1",
        env=SimpleNamespace(tools=[]),
        runtime_conf={
            "history_n_images": 1,
            "temperature": 0,
            "max_tokens": 100,
            "max_pixels": 10000,
            "enable_thinking": True,
            "extra_body": {"custom": 1},
        },
    )
    assert isinstance(agent, GeneralE2EInternalAgentMCP)
    assert get_agent_class("general_e2e_internal") is type(agent)
    assert agent.scale_factor == scale
    raw = response({"action_type": "click", "coordinate": coordinate})
    if not include_thinking:
        raw = raw.split("</thinking>", 1)[1]
    sdk = Mock(
        return_value=SimpleNamespace(
            usage=None, choices=[SimpleNamespace(message=SimpleNamespace(content=raw))]
        )
    )
    monkeypatch.setattr(agent.openai_client.chat.completions, "create", sdk)
    agent.initialize("Open Camera")
    screenshot = Image.new("RGB", (1080, 1920))
    for _ in range(2):
        _, action = agent.predict({"screenshot": screenshot})
        assert (action.x, action.y) == (540, 960)
    kwargs = sdk.call_args.kwargs
    assert kwargs["extra_body"] == {"custom": 1, "max_pixels": 10000, "enable_thinking": True}
    assert "max_pixels" not in kwargs
    messages = kwargs["messages"]
    assert messages[1]["content"][0]["type"] == "text"
    assert messages[-1]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert "Open Camera" in messages[0]["content"] and MW_APPS in messages[0]["content"]
    agent.predict({"screenshot": screenshot, "tool_call": "result"})
    assert sdk.call_args.kwargs["messages"][-1]["content"][0]["text"] == "Tool call result: result"
    agent.predict({"screenshot": screenshot, "ask_user_response": "Camera"})
    assert sdk.call_args.kwargs["messages"][-1]["content"][0]["text"] == "Camera"
    agent.initialize("New task")
    assert agent.history_images == agent.history_responses == agent.actions == []
    agent.openai_client.close()


def test_prompt_rendering():
    rendered = GENERAL_E2E_INTERNAL_PROMPT_TEMPLATE_V3.render(
        goal="Task", scale_factor=1000, apps=MW_APPS
    )
    assert "{{" not in rendered
    assert "<tool_call>" in rendered
    assert "Camera" in json.loads(MW_APPS)


def test_sdk_request_retry_and_task_context_lifecycle(monkeypatch):
    """Exercise actual SDK serialization and the dev-safety base class together."""
    import httpx
    from openai import OpenAI

    from mobile_world.agents.base import TaskContext

    monkeypatch.delenv("HISTORY_N_IMAGES", raising=False)
    requests = []

    def handle(request):
        payload = json.loads(request.content)
        requests.append(payload)
        assert request.url.path == "/v1/chat/completions"
        assert payload["max_completion_tokens"] == 128
        assert "max_tokens" not in payload
        assert "history_n_images" not in payload
        assert "extra_body" not in payload
        assert payload["max_pixels"] == 4096
        assert payload["min_pixels"] == 256
        assert payload["enable_thinking"] is True
        assert payload["deployment"] == "test"
        content = (
            "<thinking>Retry me</thinking><tool_call>{broken}</tool_call>"
            if len(requests) == 1
            else response({"action_type": "click", "coordinate": [500, 250]})
        )
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": "gpt-test",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
                "usage": {"prompt_tokens": 3, "completion_tokens": 5, "total_tokens": 8},
            },
        )

    agent = create_agent(
        "general_e2e_internal",
        "gpt-test",
        "http://test.invalid/v1",
        env=SimpleNamespace(tools=[]),
        runtime_conf={
            "history_n_images": 1,
            "max_tokens": 128,
            "temperature": 0,
            "max_pixels": 4096,
            "min_pixels": 256,
            "enable_thinking": True,
        },
        extra_body={"deployment": "test"},
    )
    agent.openai_client.close()
    with OpenAI(
        api_key="test",
        base_url="http://test.invalid/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        agent.openai_client = client
        context = TaskContext(task_name="Task", goal="Open Camera", app_names=("Camera",))
        agent.set_task_context(context)
        agent.initialize(context.goal)
        assert agent.task_context is context
        _, action = agent.predict({"screenshot": Image.new("RGB", (1080, 1920))})
        assert (action.action_type, action.x, action.y) == ("click", 540, 480)
        assert len(requests) == 2
        assert requests[0]["messages"] == requests[1]["messages"]
        assert len(agent.history_responses) == len(agent.actions) == 1
        assert agent.get_total_token_usage()["total_tokens"] == 16
        agent.done()
        assert agent.task_context is None
        assert agent.instruction is None
        assert agent.history_images == agent.history_responses == agent.actions == []


def test_history_image_environment_override(monkeypatch):
    monkeypatch.setenv("HISTORY_N_IMAGES", "2")
    agent = GeneralE2EInternalAgentMCP(
        model_name="test",
        llm_base_url="http://test.invalid/v1",
        runtime_conf={"history_n_images": 1},
    )
    try:
        assert agent.history_n_images == 2
    finally:
        agent.openai_client.close()
