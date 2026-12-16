"""Keep action parsing independent of optional model reasoning."""

import pytest

from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    parse_response_to_structured_output,
)

TOOL_CALL = (
    '<tool_call>{"name":"mobile_use","arguments":'
    '{"action_type":"click","coordinate":[500,250]}}</tool_call>'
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
def test_valid_tool_call_without_complete_thinking(prefix):
    parsed = parse_response_to_structured_output(prefix + TOOL_CALL)
    assert parsed["tool_name"] == "mobile_use"
    assert parsed["action_json"] == {"action_type": "click", "coordinate": [0.5, 0.25]}


def test_tool_call_before_thinking():
    parsed = parse_response_to_structured_output(TOOL_CALL + "<thinking>Next step</thinking>")
    assert parsed["thinking"] == "Next step"
    assert parsed["action_json"]["action_type"] == "click"


@pytest.mark.parametrize("suffix", ["</think>", "</thinking>"])
def test_dangling_thinking_end_does_not_hide_tool_call(suffix):
    parsed = parse_response_to_structured_output(TOOL_CALL + suffix)
    assert parsed["action_json"]["action_type"] == "click"


def test_examples_in_thinking_do_not_replace_the_actual_action():
    example = '<tool_call>{"name":"mobile_use","arguments":{"action_type":"wait"}}</tool_call>'
    parsed = parse_response_to_structured_output(f"<thinking>Example: {example}</thinking>{TOOL_CALL}")
    assert parsed["action_json"]["action_type"] == "click"


@pytest.mark.parametrize(
    "response,match",
    [
        ("No action", "No tool_call"),
        ("<thinking>Next step</thinking>", "No tool_call"),
        ("<tool_call>{bad}</tool_call>", "Invalid JSON"),
    ],
)
def test_missing_or_invalid_tool_call_still_fails(response, match):
    with pytest.raises(ValueError, match=match):
        parse_response_to_structured_output(response)
