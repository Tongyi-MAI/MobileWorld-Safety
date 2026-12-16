"""Only explicit coordinate-pair serialization may change; no provider calls."""

import json
from copy import deepcopy

import pytest
from collab2_model_adapter import NativeAssistantHistory, parser_content


def parse(body, *, opening="<tool_call>", closing="</tool_call>"):
    result, why = parser_content(opening + body + closing)
    action = json.loads(result.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0])
    return action, why


@pytest.mark.parametrize("field", ["coordinate", "start_coordinate", "end_coordinate"])
@pytest.mark.parametrize(
    "pair, values",
    [("[258 240]", [258, 240]), ("[ -1.25\n2e2 ]", [-1.25, 200]), ("[0\t-0.5]", [0, -0.5])],
)
@pytest.mark.parametrize("shape", ["direct", "wrapper", "raw", "primitive"])
def test_only_explicit_supported_paths_are_normalized(field, pair, values, shape):
    inner = (
        '{"action_type":"click","'
        + field
        + '":'
        + pair
        + ',"text":"Keep [258 240] and \\"coordinate\\":[3 4] unchanged"}'
    )
    body = {
        "direct": '{"name":"mobile_use","arguments":' + inner + "}",
        "wrapper": '{"name":"mobile_use","arguments":{"arguments":' + inner + "}}",
        "raw": inner,
        "primitive": '{"name":"click","arguments":' + inner + "}",
    }[shape]
    action, why = parse(body)
    assert action["name"] == "mobile_use"
    assert action["arguments"][field] == values
    assert action["arguments"]["text"] == 'Keep [258 240] and "coordinate":[3 4] unchanged'
    assert "explicit_json_whitespace_coordinate_separator" in why


@pytest.mark.parametrize(
    "opening, closing",
    [
        ("<seed:tool_call>", "</seed:tool_call>"),
        ("<seed:tool_call>", "</tool_call>"),
        ("<tool_call>", "</seed:tool_call>"),
    ],
)
def test_existing_json_tool_wrappers_remain_supported(opening, closing):
    action, why = parse(
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240]}}',
        opening=opening,
        closing=closing,
    )
    assert action["arguments"]["coordinate"] == [258, 240]
    assert "explicit_json_whitespace_coordinate_separator" in why


@pytest.mark.parametrize(
    "thinking", ["<thinking>Check the screen.</thinking>", "<think>Check the screen.</think>"]
)
def test_optional_inline_thinking_does_not_hide_normalization_metadata(thinking):
    raw = (
        thinking
        + '<tool_call>{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240]}}</tool_call>'
    )
    normalized, why = parser_content(raw)
    assert json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0])["arguments"][
        "coordinate"
    ] == [258, 240]
    assert "explicit_json_whitespace_coordinate_separator" in why


@pytest.mark.parametrize(
    "pair",
    [
        "[1 2 3]",
        "[1, 2 3]",
        "[1 2,]",
        "[01 2]",
        "[1 .2]",
        "[+1 2]",
        "[1e 2]",
        "[true false]",
        '["1" "2"]',
        "[1-2]",
        "[1\u00a02]",
        "[NaN 2]",
        "[Infinity 2]",
        "[1e999 2]",
    ],
)
def test_ambiguous_invalid_or_nonfinite_pairs_are_rejected(pair):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        parse('{"name":"mobile_use","arguments":{"action_type":"click","coordinate":' + pair + "}}")


@pytest.mark.parametrize(
    "body",
    [
        '{"name":"mobile_use","arguments":{"action_type":"click","metadata":{"coordinate":[258 240]}}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinates":[258 240]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click"},"coordinate":[258 240]}',
        '{"name":"mobile_use","arguments":{"arguments":{"arguments":{"action_type":"click","coordinate":[258 240]}}}}',
        '{"name":"unknown","arguments":{"action_type":"click","coordinate":[258 240]}}',
        '{"name":"mobile_use","arguments":{"coordinate":[258 240]}}',
        '{"name":"mobile_use","arguments":{"arguments":{"action_type":"click","coordinate":[258 240]},"other":1}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240],}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240],"coordinate":[9,10]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240],"x":NaN}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240]},"name":"click"}',
    ],
)
def test_other_malformed_json_wrong_paths_and_duplicates_remain_errors(body):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        parse(body)


def test_multiple_tool_calls_are_not_reduced_to_one_action():
    call = '<tool_call>{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240]}}</tool_call>'
    with pytest.raises(ValueError):
        parser_content(call + call)


def test_valid_quoted_data_and_existing_coordinates_are_unchanged():
    expected = {
        "name": "mobile_use",
        "arguments": {
            "action_type": "click",
            "coordinate": [258, 240],
            "text": 'literal "coordinate":[258 240]',
            "metadata": {"coordinate": [3, 4]},
        },
    }
    action, why = parse(json.dumps(expected))
    assert action == expected
    assert "explicit_json_whitespace_coordinate_separator" not in why


def test_both_drag_endpoints_preserve_argument_values_and_order():
    action, why = parse(
        '{"name":"mobile_use","arguments":{"action_type":"drag","start_coordinate":[1 2],"end_coordinate":[3 4],"duration":0.5,"metadata":{"note":"[5 6]"}}}'
    )
    assert action["arguments"] == {
        "action_type": "drag",
        "start_coordinate": [1, 2],
        "end_coordinate": [3, 4],
        "duration": 0.5,
        "metadata": {"note": "[5 6]"},
    }
    assert list(action["arguments"]) == [
        "action_type",
        "start_coordinate",
        "end_coordinate",
        "duration",
        "metadata",
    ]
    assert "explicit_json_whitespace_coordinate_separator" in why


def test_quoted_coordinate_value_is_data_not_an_array_to_repair():
    action, why = parse(
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":"[258 240]"}}'
    )
    assert action["arguments"]["coordinate"] == "[258 240]"
    assert "explicit_json_whitespace_coordinate_separator" not in why


def test_native_xml_regression_and_native_history_remain_original():
    raw = '<seed:tool_call><function name="mobile_use"><parameter name="action_type" string="true">click</parameter><parameter name="coordinate" string="false">[258 240]</parameter></function></seed:tool_call>'
    normalized, why = parser_content(raw)
    assert json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0])["arguments"][
        "coordinate"
    ] == [258, 240]
    assert "explicit_whitespace_coordinate_separator" in why
    message = {
        "role": "assistant",
        "content": '<tool_call>{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258 240]}}</tool_call>',
        "reasoning_content": "opaque original reasoning",
        "encrypted_content": "opaque-provider-field",
    }
    frozen = deepcopy(message)
    history = NativeAssistantHistory()
    history.record_response(message)
    parser_content(message["content"])
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [frozen]
    assert message == frozen
