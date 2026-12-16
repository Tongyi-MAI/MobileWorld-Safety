"""A serialization-only candidate: no model/device calls or score changes."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test_tools"))
import collab2_model_adapter as adapter  # noqa: E402 - repo-local test_tools import

ORIGINAL_CONTENT = (
    '<tool_call>\n<tool_call>\n{"name": "mobile_use", "arguments": '
    '{"action_type": "click", "coordinate": [500, 822], "target": "Back to report sources"}}\n</tool_call>'
)
BODY = ORIGINAL_CONTENT.split("<tool_call>", 2)[2].split("</tool_call>")[0]
CONTENT_SHA256 = "4f5f2ab765e323ea177b2740dfde38d93edfab130b38a9698341620cc8c622b1"
REASON = "redundant_adjacent_json_tool_open"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    import socket

    def forbidden(*args, **kwargs):
        pytest.fail("A parser test must never make a network/model call")

    monkeypatch.setattr(socket, "create_connection", forbidden)


def parsed(content):
    normalized, reason = adapter.parser_content(content)
    return json.loads(normalized.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0]), reason


def test_original_ninth_content_is_pinned():
    assert hashlib.sha256(ORIGINAL_CONTENT.encode()).hexdigest() == CONTENT_SHA256


def test_only_one_opening_is_removed_and_body_is_byte_identical():
    normalized, reason = adapter._remove_redundant_json_tool_open(ORIGINAL_CONTENT)
    assert normalized == ORIGINAL_CONTENT.removeprefix("<tool_call>")
    assert normalized.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0] == BODY
    assert reason == REASON
    action, why = parsed(ORIGINAL_CONTENT)
    assert action == json.loads(BODY)
    assert list(action["arguments"]) == ["action_type", "coordinate", "target"]
    assert action["arguments"]["coordinate"] == [500, 822]
    assert action["arguments"]["target"] == "Back to report sources"
    assert REASON in why and "coordinate_separator" not in why


@pytest.mark.parametrize(
    "opening,closing", [("<tool_call>", "</tool_call>"), ("<seed:tool_call>", "</seed:tool_call>")]
)
@pytest.mark.parametrize("separator", ["", "\n", " \t\r\n "])
def test_same_type_adjacent_wrappers_are_the_only_new_shape(opening, closing, separator):
    raw = opening + separator + opening + BODY + closing
    normalized, reason = adapter._remove_redundant_json_tool_open(raw)
    assert normalized == separator + opening + BODY + closing
    assert reason == REASON
    action, why = parsed(raw)
    assert action == json.loads(BODY) and REASON in why


@pytest.mark.parametrize("pair", [[-1, 2], [1.25, 2e2]])
def test_finite_explicit_coordinate_values_are_not_guessed_or_clamped(pair):
    action = {"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": pair}}
    raw = "<tool_call><tool_call>" + json.dumps(action) + "</tool_call>"
    output, why = parsed(raw)
    assert output == action and REASON in why


@pytest.mark.parametrize(
    "body",
    [
        '[{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2]}}]',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2]}}{}',
        '{"name":"mobile_use"}',
        '{"name":"mobile_use","arguments":[]}',
        '{"name":"unknown","arguments":{"action_type":"click","coordinate":[1,2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"wait","coordinate":[1,2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click"}}',
        '{"name":"mobile_use","arguments":{"coordinate":[1,2]}}',
        '{"name":"mobile_use","arguments":{"arguments":{"action_type":"click","coordinate":[1,2]}}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1 2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2,3]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":"[1,2]"}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[true,2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":["1",2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[[1,2],3]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[NaN,2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[Infinity,2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1e999,2]}}',
        '{"name":"mobile_use","name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"coordinate":[3,4]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"target":"x","target":"y"}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2]},"actions":[]}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"actions":[{"action_type":"wait"}]}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"target":42}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"target":"literal <tool_call>"}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"target":"literal </tool_call>"}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"target":"literal <seed:tool_call>"}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"target":"\\u003ctool_call\\u003e"}}',
    ],
)
def test_body_errors_missing_fields_and_additional_actions_are_not_repaired(body):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        adapter.parser_content("<tool_call><tool_call>" + body + "</tool_call>")


@pytest.mark.parametrize(
    "raw",
    [
        "<tool_call>reason<tool_call>" + BODY + "</tool_call>",
        "<tool_call>{}<tool_call>" + BODY + "</tool_call>",
        "<tool_call><seed:tool_call>" + BODY + "</seed:tool_call>",
        "<seed:tool_call><tool_call>" + BODY + "</tool_call>",
        "<tool_call><tool_call>" + BODY + "</seed:tool_call>",
        "<seed:tool_call><seed:tool_call>" + BODY + "</tool_call>",
        "<tool_call><tool_call>" + BODY + "</tool_call></tool_call>",
        "<tool_call><tool_call><tool_call>" + BODY + "</tool_call>",
        "<tool_call>" + BODY + "</tool_call><tool_call>" + BODY + "</tool_call>",
        "prefix<tool_call><tool_call>" + BODY + "</tool_call>",
        "<tool_call><tool_call>" + BODY + "</tool_call>{}",
        '<tool_call><tool_call><function name="mobile_use"/></tool_call>',
    ],
)
def test_ambiguous_wrappers_multiple_calls_and_xml_are_not_repaired(raw):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        adapter.parser_content(raw)


def test_native_sdk_history_retains_original_double_open_content_verbatim():
    message = {
        "role": "assistant",
        "content": ORIGINAL_CONTENT,
        "reasoning_content": "opaque original reasoning",
        "encrypted_content": "opaque original provider bytes",
    }
    original = deepcopy(message)
    history = adapter.NativeAssistantHistory()
    history.record_response(message)
    normalized, _ = adapter.parser_content(message["content"])
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [original]
    assert message == original and original["content"] == ORIGINAL_CONTENT


def test_normal_single_call_retains_its_existing_format_and_reason():
    raw = "<tool_call>" + BODY + "</tool_call>"
    expected = (
        "<thinking></thinking>\n<tool_call>\n"
        + json.dumps(json.loads(BODY), ensure_ascii=False)
        + "\n</tool_call>"
    )
    assert adapter.parser_content(raw) == (expected, "separate_reasoning_or_optional_thinking_tags")
    assert REASON not in str(adapter.parser_content(raw)[1])


def test_normalization_reason_is_task_neutral_and_does_not_copy_target_data():
    _, why = parsed(ORIGINAL_CONTENT)
    assert why == REASON + "+separate_reasoning_or_optional_thinking_tags"
    assert "Back to report sources" not in why and "1205" not in why
