import copy
import importlib.util
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SPEC = importlib.util.spec_from_file_location(
    "seed_eval_protocol",
    Path(__file__).resolve().parents[1] / "test_tools/serve_seed_eval_protocol.py",
)
PROTOCOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROTOCOL)


def response(content):
    return {
        "id": "original",
        "choices": [
            {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
        ],
        "usage": {"total_tokens": 42},
    }


def test_missing_thinking_wrapper_preserves_original_action_and_metadata():
    action = {
        "name": "mobile_use",
        "arguments": {"action_type": "ask_user", "text": "Which Jordan?"},
    }
    content = "<tool_call>" + json.dumps(action) + "</tool_call>"
    original = response(content)
    snapshot = copy.deepcopy(original)
    normalized = PROTOCOL.normalize_response(original)
    assert original == snapshot
    assert normalized["choices"][0]["message"]["content"] == "<thinking></thinking>\n" + content
    normalized["choices"][0]["message"]["content"] = content
    assert normalized == original


@pytest.mark.parametrize(
    "content",
    [
        "plain answer",
        "<tool_call>invalid JSON</tool_call>",
        '<tool_call>{"name":"mobile_use"}</tool_call>',
        '<thinking>already valid</thinking><tool_call>{"name":"mobile_use","arguments":{}}</tool_call>',
        '<tool_call>{"name":"a","arguments":{}}</tool_call><tool_call>{"name":"b","arguments":{}}</tool_call>',
        '<think>unfinished<tool_call>{"name":"a","arguments":{}}</tool_call>',
    ],
)
def test_no_action_invention_or_ambiguous_response_repair(content):
    original = response(content)
    assert PROTOCOL.normalize_response(original) == original


def test_protocol_rejects_unauthorized_and_other_models(tmp_path):
    client = TestClient(PROTOCOL.create_app("test-secret", "https://example.invalid/v1", tmp_path))
    assert client.post("/v1/chat/completions", json={"model": PROTOCOL.MODEL}).status_code == 401
    assert (
        client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer test-secret"},
            json={"model": "other"},
        ).status_code
        == 400
    )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("thinking", ["", "<thinking>Click the visible control</thinking>"])
def test_direct_action_tool_only_changes_protocol_envelope(thinking):
    from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
        parse_response_to_structured_output,
    )

    arguments = {"coordinate": [500, 370]}
    original = response(
        thinking
        + "<tool_call>"
        + json.dumps({"name": "click", "arguments": arguments})
        + "</tool_call>"
    )
    normalized = PROTOCOL.normalize_response(original)
    content = normalized["choices"][0]["message"]["content"]
    parsed = parse_response_to_structured_output(content)
    assert parsed["tool_name"] == "mobile_use"
    assert parsed["action_json"] == {"action_type": "click", "coordinate": [0.5, 0.37]}
    assert original["choices"][0]["message"]["content"].startswith(thinking + "<tool_call>")


@pytest.mark.parametrize(
    "value, expected",
    [
        ("<point>450 220</point>", [450, 220]),
        ("<point>450.5 220.25</point>", [450.5, 220.25]),
        ([[500, 240]], [500, 240]),
        ([[100, 200, 300, 400]], [100, 200, 300, 400]),
        ([0.5, 0.25], [0.5, 0.25]),
        ("unknown location", "unknown location"),
        ("<point>450</point>", "<point>450</point>"),
        ([[True, 20]], [[True, 20]]),
    ],
)
def test_coordinate_format_conversion_preserves_values_without_guessing_units(value, expected):
    assert PROTOCOL.normalize_coordinate(value) == expected
