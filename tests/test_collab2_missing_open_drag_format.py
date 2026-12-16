"""Only the observed, unambiguous missing JSON-drag opening is normalized."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test_tools"))
import collab2_model_adapter as adapter  # noqa: E402 - portable repo-local import

BODY = (
    '{"name": "mobile_use", "arguments": {"action_type": "drag", '
    '"start_coordinate": [500, 800], "end_coordinate": [500, 300]}}'
)
ORIGINAL_ACTION_SUFFIX = "\n" + BODY + "\n</tool_call>"
SUFFIX_SHA256 = "28f95b512141a1d941d4d34a867f6405d9354cc947b486d40a36bd4fcd25bf27"
REASON = "missing_open_canonical_json_drag"


@pytest.fixture(autouse=True)
def no_model_or_network_calls(monkeypatch):
    import socket

    def forbidden(*args, **kwargs):
        pytest.fail("A serialization test must never request a model or device")

    monkeypatch.setattr(socket, "create_connection", forbidden)


def parsed(content):
    normalized, why = adapter.parser_content(content)
    return json.loads(normalized.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0]), why


def test_original_closed_action_suffix_is_pinned_without_copying_thinking():
    assert hashlib.sha256(ORIGINAL_ACTION_SUFFIX.encode()).hexdigest() == SUFFIX_SHA256
    assert parsed(ORIGINAL_ACTION_SUFFIX)[0] == json.loads(BODY)


@pytest.mark.parametrize(
    "prefix",
    [
        "",
        " \n\t",
        "<thinking></thinking>\n",
        " \n<thinking>Opaque original text.\nMore text.</thinking> \n",
    ],
)
def test_only_open_is_inserted_and_all_original_prefix_body_and_values_survive(prefix):
    raw = prefix + ORIGINAL_ACTION_SUFFIX
    normalized, reason = adapter._restore_missing_drag_tool_open(raw)
    position = raw.index("{")
    assert normalized == raw[:position] + "<tool_call>" + raw[position:]
    assert normalized.replace("<tool_call>", "", 1) == raw
    assert reason == REASON
    action, why = parsed(raw)
    assert action == json.loads(BODY)
    assert REASON in why
    assert "006" not in why and "500" not in why


@pytest.mark.parametrize("pair", [[-10, 1.25], [1e2, -0.0], [10**200, 2]])
def test_explicit_finite_values_are_neither_guessed_nor_clamped(pair):
    action = {
        "name": "mobile_use",
        "arguments": {"action_type": "drag", "start_coordinate": pair, "end_coordinate": pair},
    }
    body = json.dumps(action)
    raw = body + "</tool_call>"
    output, reason = adapter._restore_missing_drag_tool_open(raw)
    assert output == "<tool_call>" + raw and reason == REASON
    assert parsed(raw)[0] == action


def test_key_order_and_json_numeric_spelling_are_preserved_by_the_new_normalizer():
    body = '{"arguments":{"end_coordinate":[3e2, -0.0],"start_coordinate":[5e2,8E2],"action_type":"drag"},"name":"mobile_use"}'
    raw = "<thinking>Opaque.</thinking>\n" + body + "\n</tool_call>"
    normalized, reason = adapter.parser_content(raw)
    assert normalized == raw.replace(body, "<tool_call>" + body, 1)
    assert reason == REASON
    assert parsed(raw)[0] == json.loads(body)


@pytest.mark.parametrize(
    "body",
    [
        "{}",
        "[]",
        "null",
        BODY + "{}",
        "[" + BODY + "]",
        BODY.replace('"mobile_use"', '"drag"'),
        BODY.replace('"drag"', '"click"'),
        BODY.replace('"drag"', '"wait"'),
        BODY.replace('"name": "mobile_use", ', ""),
        BODY.replace('"start_coordinate": [500, 800], ', ""),
        BODY.replace(', "end_coordinate": [500, 300]', ""),
        BODY.replace('"start_coordinate"', '"coordinate"'),
        BODY.replace("[500, 800]", "[500 800]"),
        BODY.replace("[500, 800]", "[500]"),
        BODY.replace("[500, 800]", "[500,800,1]"),
        BODY.replace("[500, 800]", '"[500,800]"'),
        BODY.replace("[500, 800]", "[true,800]"),
        BODY.replace("[500, 800]", "[500,false]"),
        BODY.replace("[500, 800]", '["500",800]'),
        BODY.replace("[500, 800]", "[[500],800]"),
        BODY.replace("[500, 800]", "[null,800]"),
        BODY.replace("[500, 800]", "[NaN,800]"),
        BODY.replace("[500, 800]", "[Infinity,800]"),
        BODY.replace("[500, 800]", "[-Infinity,800]"),
        BODY.replace("[500, 800]", "[1e999,800]"),
        BODY.replace("[500, 300]", "[500,true]"),
        BODY.replace('"name": "mobile_use"', '"name":"mobile_use","name":"mobile_use"'),
        BODY.replace('"action_type": "drag"', '"action_type":"drag","action_type":"drag"'),
        BODY.replace(
            '"start_coordinate": [500, 800]',
            '"start_coordinate":[500,800],"start_coordinate":[500,800]',
        ),
        BODY[:-2] + ', "target":"ordinary text"}}',
        BODY[:-2] + ', "actions":[{"action_type":"wait"}]}}',
        BODY[:-1] + ', "action_type":"wait"}',
        '{"name":"mobile_use","arguments":{"arguments":{"action_type":"drag","start_coordinate":[1,2],"end_coordinate":[3,4]}}}',
        '{"action_type":"drag","start_coordinate":[1,2],"end_coordinate":[3,4]}',
        '{"name":"mobile_use","arguments":{"action_type":"drag","start_coordinate":[1,2],"end_coordinate":[3,4],"text":"literal </tool_call>"}}',
        '{"name":"mobile_use","arguments":{"action_type":"drag","start_coordinate":[1,2],"end_coordinate":[3,4],"text":"\\u003ctool_call\\u003e"}}',
    ],
)
def test_bad_json_ambiguous_actions_extra_fields_and_bad_coordinates_are_not_fixed(body):
    raw = body + "</tool_call>"
    assert adapter._restore_missing_drag_tool_open(raw) == (raw, None)
    with pytest.raises((ValueError, json.JSONDecodeError)):
        adapter.parser_content(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "prefix" + BODY + "</tool_call>",
        BODY + "</tool_call>trailing",
        BODY + "</seed:tool_call>",
        BODY + "</tool_call></tool_call>",
        BODY + "</tool_call><tool_call>" + BODY + "</tool_call>",
        "<seed:tool_call>" + BODY + "</tool_call></tool_call>",
        "<thinking>unclosed\n" + BODY + "</tool_call>",
        "</thinking>\n" + BODY + "</tool_call>",
        "<thinking>x</thinking><thinking>y</thinking>" + BODY + "</tool_call>",
        "<thinking>x<thinking>y</thinking></thinking>" + BODY + "</tool_call>",
        "<thinking>x</thinking>prose" + BODY + "</tool_call>",
        "<think>x</think>" + BODY + "</tool_call>",
        "<thinking>literal <tool_call></thinking>" + BODY + "</tool_call>",
        "```json\n" + BODY + "\n```</tool_call>",
        '<function name="mobile_use"><parameter name="action_type">drag</parameter></function></tool_call>',
        BODY,
    ],
)
def test_noncanonical_wrappers_prose_extra_calls_and_xml_remain_rejected(raw):
    assert adapter._restore_missing_drag_tool_open(raw) == (raw, None)
    with pytest.raises((ValueError, json.JSONDecodeError)):
        adapter.parser_content(raw)


def test_existing_well_formed_drag_is_not_newly_normalized():
    raw = "<thinking>Opaque.</thinking>\n<tool_call>" + BODY + "</tool_call>"
    assert adapter._restore_missing_drag_tool_open(raw) == (raw, None)
    assert adapter.parser_content(raw) == (raw, None)


def test_native_history_and_provider_fields_keep_original_missing_open_content():
    content = "<thinking>Opaque original text.</thinking>" + ORIGINAL_ACTION_SUFFIX
    message = {
        "role": "assistant",
        "content": content,
        "reasoning_content": "opaque provider field",
        "encrypted_content": "original bytes",
    }
    original = deepcopy(message)
    history = adapter.NativeAssistantHistory()
    history.record_response(message)
    normalized, why = adapter.parser_content(message["content"])
    history.accept_action()
    assert why == REASON
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [original]
    assert message == original and message["content"] == content
