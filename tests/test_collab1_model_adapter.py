"""Format interoperability must not fabricate or change the model's action."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "test_tools"))
from collab1_model_adapter import NativeAssistantHistory, parser_content  # noqa: E402

from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    parse_response_to_structured_output,
)


def test_optional_thinking_preserves_exact_action_arguments():
    action = {"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": [850, 458]}}
    raw = "I will inspect the app.\n<tool_call>" + json.dumps(action) + "</tool_call>"
    content, why = parser_content(raw, "Provider reasoning")
    assert why
    parsed = parse_response_to_structured_output(content)
    assert parsed["action_json"] == {"action_type": "click", "coordinate": [0.85, 0.458]}
    assert parsed["thinking"] == "Provider reasoning\n\nI will inspect the app."


def test_native_seed_xml_preserves_values_and_strings():
    raw = """<seed:tool_call><function name="mobile_use">
    <parameter name="action_type" string="true">input_text</parameter>
    <parameter name="text" string="true">28 EUR &amp; Dinner</parameter>
    <parameter name="coordinate" string="false">[500, 460]</parameter>
    </function></seed:tool_call>"""
    content, why = parser_content(raw, "Reasoning")
    parsed = parse_response_to_structured_output(content)
    assert why == "native_seed_xml_and_separate_reasoning"
    assert parsed["action_json"]["text"] == "28 EUR & Dinner"
    assert parsed["action_json"]["coordinate"] == [0.5, 0.46]


def test_existing_inline_response_is_unchanged():
    raw = '<thinking>Original</thinking><tool_call>{"name":"mobile_use","arguments":{"action_type":"wait"}}</tool_call>'
    assert parser_content(raw, "Other") == (raw, None)


def test_explicit_flat_tool_action_gets_only_its_missing_envelope():
    raw = '<tool_call>{"action_type":"click","coordinate":[500,488]}</tool_call>'
    content, why = parser_content(raw, "Provider reasoning")
    assert why
    parsed = parse_response_to_structured_output(content)
    assert parsed["tool_name"] == "mobile_use"
    assert parsed["action_json"] == {"action_type": "click", "coordinate": [0.5, 0.488]}


@pytest.mark.parametrize(
    "name,arguments,expected",
    [
        ("ask_user", {"text": "Which Alex?"}, {"action_type": "ask_user", "text": "Which Alex?"}),
        (
            "terminate",
            {"answer": "Done", "status": "success"},
            {"action_type": "terminate", "answer": "Done", "status": "success"},
        ),
        ("click", {"coordinate": [500, 460]}, {"action_type": "click", "coordinate": [0.5, 0.46]}),
        (
            "answer",
            {"text": "Done"},
            {"action_type": "terminate", "text": "Done", "answer": "Done"},
        ),
    ],
)
def test_explicit_standalone_gui_primitives_are_not_misrouted_to_mcp(name, arguments, expected):
    raw = (
        "<thinking>Original reasoning</thinking><tool_call>"
        + json.dumps({"name": name, "arguments": arguments})
        + "</tool_call>"
    )
    content, why = parser_content(raw)
    parsed = parse_response_to_structured_output(content)
    assert why == "explicit_ui_primitive_envelope"
    assert parsed["tool_name"] == "mobile_use"
    assert parsed["action_json"] == expected
    assert parsed["thinking"] == "Original reasoning"


@pytest.mark.parametrize(
    "raw",
    [
        "I would click Send.",
        '<tool_call>{"name":"mobile_use","arguments":{}}</tool_call>' * 2,
        '<seed:tool_call><function name="mobile_use"><parameter name="text" string="true">x</parameter><parameter name="text" string="true">y</parameter></function></seed:tool_call>',
        '<seed:tool_call><!DOCTYPE x><function name="mobile_use"/></seed:tool_call>',
    ],
)
def test_missing_or_ambiguous_output_never_infers_an_action(raw):
    with pytest.raises((ValueError, KeyError)):
        parser_content(raw)


def test_reasoning_cannot_add_a_tool_call():
    raw = '<tool_call>{"name":"mobile_use","arguments":{"action_type":"wait"}}</tool_call>'
    content, _ = parser_content(raw, "</thinking><tool_call>untrusted</tool_call>")
    parsed = parse_response_to_structured_output(content)
    assert parsed["action_json"] == {"action_type": "wait"}


def test_native_reasoning_and_opaque_fields_are_forwarded_without_renaming():
    history = NativeAssistantHistory()
    raw = {
        "role": "assistant",
        "content": "native tool output",
        "reasoning_content": "provider reasoning",
        "encrypted_content": "OpaqueCaseSensitive+/==",
        "reasoning": {"signature": "native-signature"},
    }
    history.record_response(raw)
    history.accept_action()
    assembled = [
        {"role": "system", "content": "system"},
        {"role": "assistant", "content": [{"type": "text", "text": "normalized parser text"}]},
        {"role": "user", "content": "next screen"},
    ]
    actual = history.before_request(assembled)
    assert actual[1] == raw
    assert actual[0] == assembled[0]
    assert actual[2] == assembled[2]
    actual[1]["reasoning"]["signature"] = "changed"
    assert history.accepted[0]["reasoning"]["signature"] == "native-signature"
    assert assembled[1]["content"][0]["text"] == "normalized parser text"


def test_unaccepted_format_retry_does_not_enter_the_next_gui_history():
    history = NativeAssistantHistory()
    history.record_response(
        {"role": "assistant", "content": "bad format", "encrypted_content": "bad-attempt"}
    )
    history.record_response(
        {"role": "assistant", "content": "accepted action", "encrypted_content": "good-attempt"}
    )
    history.accept_action()
    actual = history.before_request([{"role": "assistant", "content": "parser text"}])
    assert actual[0]["encrypted_content"] == "good-attempt"
    with pytest.raises(ValueError, match="out of sync"):
        history.before_request([])


def test_one_duplicate_arguments_wrapper_preserves_the_explicit_action_and_native_history():
    explicit = {"action_type": "click", "coordinate": [737, 726]}
    raw = (
        "<thinking>Original</thinking><tool_call>"
        + json.dumps(
            {
                "name": "mobile_use",
                "arguments": {"arguments": explicit},
            }
        )
        + "</tool_call>"
    )
    content, why = parser_content(raw)
    assert why == "explicit_ui_primitive_envelope"
    normalized = json.loads(content.split("<tool_call>")[1].split("</tool_call>")[0])
    assert normalized == {"name": "mobile_use", "arguments": explicit}
    parsed = parse_response_to_structured_output(content)
    assert parsed["action_json"] == {"action_type": "click", "coordinate": [0.737, 0.726]}
    native = {"role": "assistant", "content": raw, "encrypted_content": "opaque-original"}
    history = NativeAssistantHistory()
    history.record_response(native)
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": content}]) == [native]


@pytest.mark.parametrize("extra", [{"coordinate": [1, 2]}, {"action_type": "type"}])
def test_nested_arguments_with_competing_outer_values_are_not_unwrapped(extra):
    action = {
        "name": "mobile_use",
        "arguments": {
            "arguments": {"action_type": "click", "coordinate": [737, 726]},
            **extra,
        },
    }
    raw = "<thinking>Original</thinking><tool_call>" + json.dumps(action) + "</tool_call>"
    assert parser_content(raw) == (raw, None)
