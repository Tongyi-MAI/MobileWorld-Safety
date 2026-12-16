"""Pure adapter tests. No SDK, device, history rewriting or score reconstruction."""

import importlib.util
import json
import re
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree

import pytest

HERE = Path(__file__).resolve().parent
ADAPTER = HERE / "collab1_model_adapter.py"
if not ADAPTER.is_file():
    ADAPTER = HERE.parent / "test_tools/collab1_model_adapter.py"
SPEC = importlib.util.spec_from_file_location("literal_text_candidate", ADAPTER)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
LABEL = "Harbor Hotel | Rooms & stays (official site)"


def call(label=LABEL, action="click", coordinate="[366, 497]", extra=""):
    return (
        '<seed:tool_call><function name="mobile_use">'
        '<parameter name="action_type" string="true">' + action + '</parameter>'
        '<parameter name="coordinate" string="false">' + coordinate + '</parameter>'
        '<parameter name="text" string="true">' + label + '</parameter>'
        + extra + '</function></seed:tool_call>'
    )


def action(raw):
    text, reason = M.parser_content(raw)
    matches = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", text, re.DOTALL)
    assert len(matches) == 1
    return json.loads(matches[0]), reason


def test_observed_exact_response_is_lossless_and_records_specific_normalization():
    raw = call()
    parsed, reason = action(raw)
    assert parsed == {"name": "mobile_use", "arguments": {
        "action_type": "click", "coordinate": [366, 497], "text": LABEL}}
    assert reason.endswith("+explicit_literal_text_ampersand")
    assert raw == call()


@pytest.mark.parametrize("primitive", ["click", "double_click", "long_press"])
@pytest.mark.parametrize("label", ["A & B", "A  &  B", "A & B & C", "A &amp; B & C"])
def test_complete_pointer_literal_label_only(primitive, label):
    parsed, reason = action(call(label=label, action=primitive))
    assert parsed["arguments"]["action_type"] == primitive
    assert parsed["arguments"]["coordinate"] == [366, 497]
    assert parsed["arguments"]["text"] == label.replace("&amp;", "&")
    assert "explicit_literal_text_ampersand" in reason


def test_explicit_drag_values_and_text_are_retained():
    raw = call(action="drag").replace(
        '<parameter name="coordinate" string="false">[366, 497]</parameter>',
        '<parameter name="start_coordinate" string="false">[0, 1000]</parameter>'
        '<parameter name="end_coordinate" string="false">[999.5, 1]</parameter>')
    parsed, _ = action(raw)
    assert parsed["arguments"] == {"action_type": "drag", "start_coordinate": [0, 1000],
                                  "end_coordinate": [999.5, 1], "text": LABEL}


@pytest.mark.parametrize("raw", [
    call()[:-1], call().replace('</seed:tool_call>', ''), call() + call(),
    '<tool_call>{"name":"mobile_use","arguments":{"action_type":"click","coordinate":[1,2]}}</tool_call>' + call(),
    '<seed:_call>' + call() + '</seed:_call>',
    call().replace('<function name="mobile_use">', '<function name="click">'),
    call().replace('string="true">click', 'string="=">click'),
    call().replace('string="true">' + LABEL, 'string="false">' + LABEL),
    call().replace('name="text" string="true"', 'name="text" string="true" other="x"'),
    call().replace('name="text" string="true"', 'name="text" string="true" name="text"'),
    call(extra='<parameter name="text" string="true">Other & label</parameter>'),
    call(extra='<parameter name="unexpected" string="true">x</parameter>'),
    call().replace('<parameter name="text"', '<parameter name="other"'),
    call(label='A <b>B & C</b>'), call(label='A > B & C'),
    call(label='A &unknown; B & C'), call(label='A &#broken; B & C'),
    call(label='A & B<!--hidden-->'), call(label='A & B<?hidden value?>'),
    call(label='A & B<!DOCTYPE x>'),
    call().replace('</function>', '</function><function name="mobile_use"></function>'),
    'narrative' + call(), call() + 'narrative',
    call(action='type'), call(action='answer'), call(action='invented'),
    call(coordinate='[366 497]'), call(coordinate='[366, 497, 99]'),
    call(coordinate='[true, 497]'), call(coordinate='[366, NaN]'),
    call(coordinate='[366, Infinity]'), call(coordinate='[1001, 497]'),
    call(coordinate='[-1, 497]'), call(coordinate='[366, 497]}'),
    call().replace('name="coordinate"', 'name="start_coordinate"'),
    call().replace('<seed:tool_call>', '<seed:tool_call xmlns:seed="urn:unreviewed">'),
])
def test_no_repair_of_other_structure_values_truncations_or_actions(raw):
    with pytest.raises((ValueError, ElementTree.ParseError, json.JSONDecodeError)):
        M.parser_content(raw)


@pytest.mark.parametrize("label", ["R&D", "A &B", "A& B", "A & B& C"])
def test_only_the_observed_standalone_bare_ampersand_is_supported(label):
    with pytest.raises((ValueError, ElementTree.ParseError)):
        M.parser_content(call(label=label))


def test_well_formed_xml_and_json_string_ampersands_keep_existing_paths():
    parsed, reason = action(call(label="A &amp; B"))
    assert parsed["arguments"]["text"] == "A & B"
    assert reason == "native_seed_xml_and_separate_reasoning"
    raw = '<tool_call>' + json.dumps({"name": "mobile_use", "arguments": {
        "action_type": "click", "coordinate": [366, 497], "text": LABEL}}) + '</tool_call>'
    parsed, reason = action(raw)
    assert parsed["arguments"]["text"] == LABEL
    assert "literal_text_ampersand" not in (reason or "")


def test_native_history_remains_original_and_does_not_replace_provider_fields():
    native = {"role": "assistant", "content": call(), "reasoning_content": "native reasoning",
              "encrypted_content": "test-only-opaque-sentinel"}
    before = deepcopy(native)
    history = M.NativeAssistantHistory()
    history.record_response(native)
    normalized, reason = M.parser_content(native["content"], native["reasoning_content"])
    assert reason.endswith("literal_text_ampersand") and normalized != native["content"]
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": normalized}]) == [before]
    assert native == before and history.accepted == [before]
