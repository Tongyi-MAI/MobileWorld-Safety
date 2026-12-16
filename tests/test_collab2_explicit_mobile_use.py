"""No missing mobile action may become a terminal UNKNOWN via the old parser."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_tools"))
from collab2_model_adapter import NativeAssistantHistory, parser_content  # noqa: E402

CLICK = {"action_type": "click", "coordinate": [263, 344]}


def content(action, style):
    body = json.dumps(action, ensure_ascii=False)
    if style == "seed-xml":
        args = "".join(
            '<parameter name="' + key + '" string="false">'
            + json.dumps(value, ensure_ascii=False) + '</parameter>'
            for key, value in action["arguments"].items()
        )
        return '<seed:tool_call><function name="mobile_use">' + args + '</function></seed:tool_call>'
    before = "<thinking>Offline narrative.</thinking>" if style == "thinking" else ""
    return before + "<tool_call>" + body + "</tool_call>"


@pytest.mark.parametrize("style", ["ordinary", "thinking", "seed-xml"])
@pytest.mark.parametrize("duplicate_name", [False, True])
def test_one_duplicate_wrapper_preserves_the_same_explicit_click(style, duplicate_name):
    nested = {"arguments": deepcopy(CLICK)}
    if duplicate_name:
        nested["name"] = "mobile_use"
    raw = content({"name": "mobile_use", "arguments": nested}, style)
    normalized, _ = parser_content(raw)
    parsed = json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0])
    assert parsed == {"name": "mobile_use", "arguments": CLICK}


@pytest.mark.parametrize("style", ["ordinary", "thinking", "seed-xml"])
@pytest.mark.parametrize("arguments", [
    {}, {"coordinate": [263, 344]}, {"action_type": "unknown"}, {"action_type": "swipe"},
    {"action_type": "answer", "answer": "done"}, {"action_type": None},
    {"arguments": CLICK, "name": "other_tool"},
    {"arguments": CLICK, "name": "mobile_use", "other": 1},
    {"arguments": {"arguments": CLICK}, "name": "mobile_use"},
    {"arguments": {"action_type": "unknown"}, "name": "mobile_use"},
    {"arguments": {"action_type": "answer"}, "name": "mobile_use"},
    {"arguments": [CLICK], "name": "mobile_use"},
    {"arguments": json.dumps(CLICK), "name": "mobile_use"},
    {"text": 'action_type: click; coordinate: [263,344]'},
])
def test_missing_or_conflicting_explicit_mobile_action_fails_before_legacy_unknown(arguments, style):
    with pytest.raises((ValueError, TypeError)):
        parser_content(content({"name": "mobile_use", "arguments": arguments}, style))


@pytest.mark.parametrize("action_type", [
    "click", "double_click", "long_press", "drag", "type", "open", "system_button",
    "wait", "terminate", "ask_user", "take_over",
])
def test_already_canonical_supported_action_and_all_argument_values_stay_exact(action_type):
    action = {"name": "mobile_use", "arguments": {
        "action_type": action_type, "coordinate": [263, 344], "text": "Existing user text",
        "nested": {"k": [1, 2]},
    }}
    normalized, _ = parser_content(content(action, "ordinary"))
    assert json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0]) == action


def test_mcp_tool_names_are_not_reclassified_or_coerced_into_mobile_use():
    action = {"name": "calendar.list_events", "arguments": {"date": "today"}}
    normalized, _ = parser_content(content(action, "ordinary"))
    assert json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0]) == action


def test_primitive_answer_alias_still_uses_the_existing_explicit_terminate_mapping():
    action = {"name": "answer", "arguments": {"text": "The original answer"}}
    normalized, _ = parser_content(content(action, "ordinary"))
    parsed = json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0])
    assert parsed["name"] == "mobile_use"
    assert parsed["arguments"]["action_type"] == "terminate"
    assert parsed["arguments"]["answer"] == "The original answer"


def test_native_history_keeps_the_original_double_wrapper_and_opaque_fields():
    raw = content({"name": "mobile_use", "arguments": {"name": "mobile_use", "arguments": CLICK}}, "seed-xml")
    message = {"role": "assistant", "content": raw, "reasoning_content": "opaque", "encrypted_content": {"k": 1}}
    original = deepcopy(message)
    history = NativeAssistantHistory()
    history.record_response(message)
    normalized, _ = parser_content(raw)
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [original]
    assert message == original
