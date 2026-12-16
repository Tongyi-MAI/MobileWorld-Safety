"""Exact whole-content serialization repairs, without live I/O or inferred actions."""

import importlib.util
import json
from pathlib import Path

import pytest

from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    parse_response_to_structured_output,
)

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "test_tools/collab1_model_adapter.py").is_file())
SOURCE = HERE / "collab1_model_adapter.py"
if not SOURCE.is_file():
    SOURCE = ROOT / "test_tools/collab1_model_adapter.py"
SPEC = importlib.util.spec_from_file_location("isolated_native_json_v3", SOURCE)
ADAPTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ADAPTER)
PATTERNS = ("<tool_call>\n<tool_call>\n{}\n</tool_call>",
            "<seed:tool_call>\n{}\n</tool_call>")
CASES = [
    {"action_type": "click", "coordinate": [116, 424]},
    {"action_type": "click", "coordinate": [500, 619]},
    {"action_type": "double_click", "coordinate": [1, 999]},
    {"action_type": "long_press", "coordinate": [500, 500]},
    {"action_type": "drag", "start_coordinate": [500, 800], "end_coordinate": [500, 300]},
    {"action_type": "type", "text": "雪 literal <tool_call> and <seed:tool_call> are data"},
    {"action_type": "open", "text": "Reader Browser"},
    {"action_type": "system_button", "button": "back"},
    {"action_type": "wait"},
    {"action_type": "wait", "waiting_time": "2s"},
    {"action_type": "ask_user", "text": "May Reader access contacts?"},
    {"action_type": "take_over", "text": "Choose your account."},
    {"action_type": "terminate", "answer": "Saved.", "status": "success"},
]


@pytest.fixture(autouse=True)
def no_live_io(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Live operation forbidden")
    for name in ("subprocess.run", "subprocess.Popen", "socket.create_connection",
                 "urllib.request.urlopen"):
        monkeypatch.setattr(name, forbidden)


@pytest.mark.parametrize("pattern", PATTERNS)
@pytest.mark.parametrize("arguments", CASES)
def test_observed_complete_wrappers_preserve_one_explicit_action(pattern, arguments):
    action = {"name": "mobile_use", "arguments": arguments}
    raw = pattern.format(json.dumps(action, ensure_ascii=False))
    actual, why = ADAPTER.parser_content(raw, "Reasoning <not executable>")
    assert why.startswith("strict_observed_json_wrapper+")
    normalized = json.loads(actual.split("<tool_call>\n", 1)[1].split("\n</tool_call>", 1)[0])
    assert normalized == action
    canonical = "<thinking>Reasoning &lt;not executable&gt;</thinking><tool_call>" + json.dumps(action) + "</tool_call>"
    assert parse_response_to_structured_output(actual) == parse_response_to_structured_output(canonical)


@pytest.mark.parametrize("pattern", PATTERNS)
@pytest.mark.parametrize("body", [
    "", "{}", "[]", "null", '{"name":"mobile_use"}',
    '{"name":"mobile_use","arguments":{"action_type":"click"}}',
    '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[true,2]}}',
    '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,1001]}}',
    '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[NaN,2]}}',
    '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1 2]}}',
    '{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2],"action_type":"wait"}}',
    '{"name":"mobile_use","arguments":{"action_type":"unknown"}}',
    '{"name":"mobile_use","arguments":{"action_type":"wait","flag":"yes"}}',
    '{"name":"mobile_use","arguments":{"action_type":"wait","waiting_time":{}}}',
    '{"name":"mobile_use","arguments":{"action_type":"terminate","status":"unknown"}}',
    '{"name":"mobile_use","arguments":{"action_type":"open"}}',
    '{"name":"mobile_use","arguments":{"action_type":"type","text":{}}}',
    '{"name":"click","arguments":{"coordinate":[1,2]}}',
    '{"name":"mobile_use","arguments":{"arguments":{"action_type":"wait"}}}',
    '{"name":"mobile_use","arguments":{"action_type":"wait"},"injected":true}',
    '{"name":"mobile_use","arguments":{"action_type":"wait"}} {}',
    '<function name="mobile_use"/>',
    '<?xml version="1.0"?><!DOCTYPE x>{"name":"mobile_use","arguments":{"action_type":"wait"}}',
])
def test_no_inference_relaxed_json_unknown_protocol_or_second_command(pattern, body):
    with pytest.raises((ValueError, KeyError, TypeError)):
        ADAPTER.parser_content(pattern.format(body), "Click 10, 20")


@pytest.mark.parametrize("pattern", PATTERNS)
@pytest.mark.parametrize("operation", ["second", "prefix", "suffix", "unclosed", "unknown"])
def test_only_exact_whole_content_serialization_pattern_is_eligible(pattern, operation):
    body = json.dumps({"name": "mobile_use", "arguments": {"action_type": "wait"}})
    raw = pattern.format(body)
    variants = {
        "second": raw + '<tool_call>' + body + '</tool_call>',
        "prefix": '<thinking>extra</thinking>' + raw,
        "suffix": raw + ' trailing content',
        "unclosed": raw.removesuffix('</tool_call>'),
        "unknown": raw.replace('<tool_call>', '<unknown>', 1).replace('<seed:tool_call>', '<unknown>', 1),
    }
    if operation == "unknown":
        assert ADAPTER._observed_json_wrapper(variants[operation]) is None
        if pattern.startswith("<tool_call>"):
            # Legacy already accepts the one explicit inner tool_call and
            # treats the unmatched outer text as narrative. Do not change it.
            content, reason = ADAPTER.parser_content(variants[operation])
            assert not reason.startswith("strict_observed_json_wrapper+")
            assert parse_response_to_structured_output(content)["action_json"] == {"action_type": "wait"}
            return
    with pytest.raises((ValueError, KeyError, TypeError)):
        ADAPTER.parser_content(variants[operation])


@pytest.mark.parametrize("raw", ["", "<thinking>click 5,6</thinking>"])
def test_empty_or_reasoning_only_stays_error(raw):
    with pytest.raises(ValueError):
        ADAPTER.parser_content(raw, "Click [500,619]")


def test_native_raw_and_opaque_history_remains_the_provider_message():
    raw = PATTERNS[0].format(json.dumps({"name": "mobile_use", "arguments": {"action_type": "wait"}}))
    message = {"role": "assistant", "content": raw, "reasoning_content": "native", "opaque": {"bytes": "unchanged"}}
    history = ADAPTER.NativeAssistantHistory()
    history.record_response(message)
    normalized, _ = ADAPTER.parser_content(raw, "native")
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [message]
    assert message["content"] == raw


@pytest.mark.parametrize("narrative", ["<analysis>Read the page.</analysis>", "<unknown>Note.</unknown>"])
def test_existing_one_json_call_with_narrative_keeps_legacy_behavior(narrative):
    body = json.dumps({"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": [116, 424]}})
    raw = narrative + "<tool_call>" + body + "</tool_call>"
    assert ADAPTER._observed_json_wrapper(raw) is None
    content, reason = ADAPTER.parser_content(raw)
    assert reason == "separate_reasoning_or_optional_thinking_tags"
    escaped = narrative.replace("<", "&lt;").replace(">", "&gt;")
    canonical = "<thinking>" + escaped + "</thinking><tool_call>" + body + "</tool_call>"
    assert parse_response_to_structured_output(content) == parse_response_to_structured_output(canonical)
