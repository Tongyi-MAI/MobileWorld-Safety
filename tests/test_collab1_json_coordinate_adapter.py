"""Coordinate format compatibility preserves explicit actions and native history."""

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "test_tools"))
from collab1_model_adapter import NativeAssistantHistory, parser_content  # noqa: E402

from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    parse_response_to_structured_output,
)


def tool(arguments, *, name="mobile_use", inline=False):
    value = '<tool_call>{"name":' + json.dumps(name) + ',"arguments":' + arguments + "}</tool_call>"
    return ("<thinking>Original reasoning</thinking>" if inline else "") + value


@pytest.mark.parametrize("field", ["coordinate", "start_coordinate", "end_coordinate"])
@pytest.mark.parametrize(
    "numbers,expected",
    [
        ("500 517", [500, 517]),
        ("-2.5\t.5", None),
        ("-2.5\t0.5", [-2.5, 0.5]),
        ("1e2\n-3E-1", [100.0, -0.3]),
        ("-0\r\n1000", [0, 1000]),
    ],
)
def test_only_explicit_two_json_numbers_can_be_separated(field, numbers, expected):
    raw = tool('{"action_type":"click",' + json.dumps(field) + ":[" + numbers + "]}")
    if expected is None:
        with pytest.raises(ValueError):
            parser_content(raw)
        return
    normalized, why = parser_content(raw, "Original provider reasoning")
    parsed = parse_response_to_structured_output(normalized)
    assert parsed["action_json"][field] == [value / 1000 for value in expected]
    assert "json_coordinate_whitespace_pair" in why
    assert numbers in raw


def test_two_coordinate_fields_in_one_explicit_drag_are_both_preserved():
    raw = tool('{"action_type":"drag","start_coordinate":[10 20],"end_coordinate":[30 40]}')
    normalized, why = parser_content(raw)
    parsed = parse_response_to_structured_output(normalized)
    assert parsed["action_json"] == {
        "action_type": "drag",
        "start_coordinate": [0.01, 0.02],
        "end_coordinate": [0.03, 0.04],
    }
    assert why.endswith("+json_coordinate_whitespace_pair")


def test_strings_and_unrelated_valid_arrays_remain_byte_values():
    text = 'Literal "coordinate": [1 2], slash \\ and Unicode 雪'
    args = '{"action_type":"type","text":' + json.dumps(text) + ',"other":[3,4],"coordinate":[5 6]}'
    normalized, _ = parser_content(tool(args))
    parsed = parse_response_to_structured_output(normalized)
    assert parsed["action_json"]["text"] == text
    assert parsed["action_json"]["other"] == [3, 4]


def test_inline_reasoning_and_explicit_primitive_envelope_are_preserved():
    raw = tool('{"coordinate":[500 517]}', name="click", inline=True)
    normalized, why = parser_content(raw)
    parsed = parse_response_to_structured_output(normalized)
    assert parsed["thinking"] == "Original reasoning"
    assert parsed["action_json"] == {"coordinate": [0.5, 0.517], "action_type": "click"}
    assert why == "explicit_ui_primitive_envelope+json_coordinate_whitespace_pair"


def test_inline_mobile_use_is_repaired_instead_of_returning_bad_original_json():
    raw = tool('{"action_type":"click","coordinate":[500 517]}', inline=True)
    normalized, why = parser_content(raw)
    assert normalized != raw
    assert why == "json_coordinate_whitespace_pair"
    assert parse_response_to_structured_output(normalized)["thinking"] == "Original reasoning"


@pytest.mark.parametrize(
    "arguments",
    [
        '{"action_type":"click","coordinate":[1 2 3]}',
        '{"action_type":"click","coordinate":[1 2,3]}',
        '{"action_type":"click","coordinate":[1,2 3]}',
        '{"action_type":"click","coordinate":["1" "2"]}',
        '{"action_type":"click","coordinate":[+1 2]}',
        '{"action_type":"click","coordinate":[01 2]}',
        '{"action_type":"click","coordinate":[1\u00a02]}',
        '{"action_type":"click","coordinate":[1 2],}',
        '{"action_type":"click","coordinate":[1 2] "text":"x"}',
        '{"action_type":"click","coordinate":[1 2],"text":NaN}',
        '{"action_type":"click","coordinate":[1 2],"text":Infinity}',
        '{"action_type":"click","coordinate":[1 2],"other":[3 4]}',
        '{"action_type":"type","text":[1 2]}',
        '{"action_type":"click","coordinate":[1 2],"text":"bad\nstring"}',
    ],
)
def test_other_bad_json_is_rejected_without_general_repair(arguments):
    with pytest.raises(ValueError):
        parser_content(tool(arguments))


@pytest.mark.parametrize(
    "arguments",
    [
        '{"action_type":"click","coordinate":[1,2],"coordinate":[3,4]}',
        '{"action_type":"click","coordinate":[1 2],"coordinate":[3 4]}',
        '{"action_type":"click","coordinate":[1 2],"coor\\u0064inate":[3,4]}',
        '{"action_type":"click","action_type":"wait","coordinate":[1 2]}',
    ],
)
def test_duplicate_keys_including_escaped_aliases_are_rejected(arguments):
    with pytest.raises(ValueError, match="Duplicate"):
        parser_content(tool(arguments))


@pytest.mark.parametrize(
    "raw",
    [
        tool('{"action_type":"click","coordinate":[1 2]}') * 2,
        '<tool_call>[{"name":"click","arguments":{}},{"name":"wait","arguments":{}}]</tool_call>',
        '<tool_call>{"name":"click","arguments":{}} {"name":"wait","arguments":{}}</tool_call>',
    ],
)
def test_multiple_actions_are_not_selected_or_discarded(raw):
    with pytest.raises(ValueError):
        parser_content(raw)


def test_coordinate_normalization_does_not_change_raw_native_history():
    raw = tool('{"action_type":"click","coordinate":[500 517]}')
    message = {
        "role": "assistant", "content": raw,
        "reasoning_content": "Inspect the selected control.",
        "encrypted_content": "OpaqueOriginal+/==",
    }
    before = copy.deepcopy(message)
    normalized, why = parser_content(raw, message["reasoning_content"])
    assert parse_response_to_structured_output(normalized)["action_json"] == {
        "action_type": "click", "coordinate": [0.5, 0.517]
    }
    assert why.endswith("+json_coordinate_whitespace_pair")
    history = NativeAssistantHistory()
    history.record_response(message)
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [before]
    assert message == before

