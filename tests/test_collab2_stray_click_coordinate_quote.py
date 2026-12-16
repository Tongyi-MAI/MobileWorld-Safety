"""Serialization-only removal of the one observed illegal coordinate quote."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "test_tools"))
import collab2_model_adapter as adapter  # noqa: E402 - portable repo-local import

ORIGINAL_CONTENT = '<tool_call>\n{"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": [258, 242]"}}\n</tool_call>'
CONTENT_SHA256 = "b424e36ce98eff612ccb6f65f8549349d81a1a3253ab970779602c4c08d63426"
BODY = ORIGINAL_CONTENT.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0]
REASON = "stray_quote_after_canonical_click_coordinate"


@pytest.fixture(autouse=True)
def no_model_or_network_calls(monkeypatch):
    import socket

    def forbidden(*args, **kwargs):
        pytest.fail("A serialization test must never request a model or device")

    monkeypatch.setattr(socket, "create_connection", forbidden)


def parsed(raw):
    content, why = adapter.parser_content(raw)
    return json.loads(content.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0]), why


def test_exact_closed_original_content_and_one_byte_removal():
    assert hashlib.sha256(ORIGINAL_CONTENT.encode()).hexdigest() == CONTENT_SHA256
    normalized, why = adapter._remove_stray_quote_after_click_coordinate(ORIGINAL_CONTENT)
    assert normalized == ORIGINAL_CONTENT.replace(']"}}', "]}}", 1)
    assert len(normalized) == len(ORIGINAL_CONTENT) - 1
    assert why == REASON
    action, reason = parsed(ORIGINAL_CONTENT)
    assert action == {
        "name": "mobile_use",
        "arguments": {"action_type": "click", "coordinate": [258, 242]},
    }
    assert reason == REASON + "+separate_reasoning_or_optional_thinking_tags"


@pytest.mark.parametrize("pair", [[-1, 2.5], [1e2, -0.0], [10**200, 2]])
@pytest.mark.parametrize("outside", ["", " \n\t"])
def test_explicit_finite_values_and_remaining_body_bytes_are_preserved(pair, outside):
    action = {"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": pair}}
    valid = json.dumps(action)
    body = valid[:-2] + '"}}'
    raw = outside + "<tool_call>\n" + body + "\n</tool_call>" + outside
    normalized, why = adapter._remove_stray_quote_after_click_coordinate(raw)
    assert normalized == raw.replace(body, valid, 1) and why == REASON
    assert parsed(raw)[0] == action


def test_numeric_spelling_and_key_order_are_not_reserialized_by_new_helper():
    body = (
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[2.58e2,-0.0]"  }\n}}'
    )
    # A third closing brace is not silently repaired.
    raw = "<tool_call>" + body + "</tool_call>"
    assert adapter._remove_stray_quote_after_click_coordinate(raw) == (raw, None)
    valid_shape = body[:-1]
    raw = "<tool_call>" + valid_shape + "</tool_call>"
    output, reason = adapter._remove_stray_quote_after_click_coordinate(raw)
    position = raw.index(']"') + 1
    assert output == raw[:position] + raw[position + 1 :] and reason == REASON
    assert "2.58e2,-0.0" in output


@pytest.mark.parametrize(
    "body",
    [
        BODY + "{}",
        "{}" + BODY,
        "[" + BODY + "]",
        BODY.replace('"mobile_use"', '"click"'),
        BODY.replace('"click"', '"drag"'),
        BODY.replace('"click"', '"wait"'),
        BODY.replace('"name": "mobile_use", ', ""),
        BODY.replace('"coordinate"', '"start_coordinate"'),
        BODY.replace("[258, 242]", "[258 242]"),
        BODY.replace("[258, 242]", "[258]"),
        BODY.replace("[258, 242]", "[258,242,3]"),
        BODY.replace("[258, 242]", "[258,242,]"),
        BODY.replace("[258, 242]", "[true,242]"),
        BODY.replace("[258, 242]", "[258,false]"),
        BODY.replace("[258, 242]", '["258",242]'),
        BODY.replace("[258, 242]", "[[258],242]"),
        BODY.replace("[258, 242]", "[null,242]"),
        BODY.replace("[258, 242]", "[NaN,242]"),
        BODY.replace("[258, 242]", "[Infinity,242]"),
        BODY.replace("[258, 242]", "[1e999,242]"),
        BODY.replace(']"}}', ']""}}'),
        BODY.replace(']"}}', '] "}}'),
        BODY.replace(']"}}', "]'}}"),
        BODY.replace('"name": "mobile_use"', '"name":"mobile_use","name":"mobile_use"'),
        BODY.replace('"action_type": "click"', '"action_type":"click","action_type":"click"'),
        BODY.replace('"coordinate": [258, 242]', '"coordinate":[1,2],"coordinate":[258,242]'),
        BODY.replace('"coordinate": [258, 242]', '"target":"x","coordinate":[258,242]'),
        BODY.replace(
            '"coordinate": [258, 242]', '"actions":[{"action_type":"wait"}],"coordinate":[258,242]'
        ),
        '{"name":"mobile_use","arguments":{"arguments":{"action_type":"click","coordinate":[258,242]"}}}',
        '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[258,242]"},"actions":[]}',
        '{"action_type":"click","coordinate":[258,242]"}}',
    ],
)
def test_other_json_errors_duplicate_keys_and_noncanonical_shapes_are_not_repaired(body):
    raw = "<tool_call>" + body + "</tool_call>"
    assert adapter._remove_stray_quote_after_click_coordinate(raw) == (raw, None)
    with pytest.raises((ValueError, json.JSONDecodeError)):
        adapter.parser_content(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "<thinking>Opaque.</thinking>" + ORIGINAL_CONTENT,
        "prefix" + ORIGINAL_CONTENT,
        ORIGINAL_CONTENT + "trailing",
        ORIGINAL_CONTENT.replace("<tool_call>", "<seed:tool_call>"),
        ORIGINAL_CONTENT.replace("<tool_call>", "<seed:tool_call>").replace(
            "</tool_call>", "</seed:tool_call>"
        ),
        ORIGINAL_CONTENT.replace("<tool_call>", "<tool_call><tool_call>"),
        ORIGINAL_CONTENT.replace("</tool_call>", "</tool_call></tool_call>"),
        ORIGINAL_CONTENT + ORIGINAL_CONTENT,
        BODY + "</tool_call>",
        "```json\n" + ORIGINAL_CONTENT + "\n```",
    ],
)
def test_quote_repair_cannot_chain_with_wrapper_missing_open_or_other_repairs(raw):
    assert adapter._remove_stray_quote_after_click_coordinate(raw) == (raw, None)
    with pytest.raises((ValueError, json.JSONDecodeError)):
        adapter.parser_content(raw)


@pytest.mark.parametrize(
    "arguments",
    [
        {"action_type": "click", "coordinate": [258, 242]},
        {
            "action_type": "click",
            "coordinate": [258, 242],
            "target": 'literal coordinate: [258,242]"}}',
        },
        {"action_type": "type", "text": 'coordinate: [258,242]"}} is user text'},
        {"action_type": "click", "coordinate": '[258,242]"}}'},
    ],
)
def test_already_legal_json_strings_and_target_pseudo_patterns_are_untouched(arguments):
    action = {"name": "mobile_use", "arguments": arguments}
    raw = "<tool_call>" + json.dumps(action) + "</tool_call>"
    assert adapter._remove_stray_quote_after_click_coordinate(raw) == (raw, None)
    output, why = parsed(raw)
    assert output == action and REASON not in why


def test_native_sdk_history_keeps_original_invalid_quote_content():
    message = {
        "role": "assistant",
        "content": ORIGINAL_CONTENT,
        "reasoning_content": "opaque provider field",
        "encrypted_content": "unchanged provider bytes",
    }
    original = deepcopy(message)
    history = adapter.NativeAssistantHistory()
    history.record_response(message)
    normalized, _ = adapter.parser_content(message["content"])
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [original]
    assert message == original and message["content"] == ORIGINAL_CONTENT
