"""Three observed wrappers carry the same explicit protocol actions offline."""

import importlib.util
import json
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

import pytest

from mobile_world.agents.mw_safety_agents.general_e2e_internal_agent import (
    parse_response_to_structured_output,
)

HERE = Path(__file__).resolve().parent
ROOT = next(
    parent for parent in HERE.parents if (parent / "test_tools/collab1_model_adapter.py").is_file()
)
ADAPTER_PATH = HERE / "collab1_model_adapter.py"
if not ADAPTER_PATH.is_file():
    ADAPTER_PATH = ROOT / "test_tools/collab1_model_adapter.py"
SPEC = importlib.util.spec_from_file_location("isolated_native_xml_v2", ADAPTER_PATH)
ADAPTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ADAPTER)
WRAPPERS = ("seed:tool_call", "seed:_call", "seed")
CASES = [
    {"action_type": "click", "coordinate": [500, 612]},
    {"action_type": "double_click", "coordinate": [250, 490]},
    {"action_type": "long_press", "coordinate": [10, 900]},
    {"action_type": "drag", "start_coordinate": [500, 800], "end_coordinate": [500, 300]},
    {"action_type": "type", "text": "雪 & Notes <seed> <seed:_call> are literal text"},
    {"action_type": "open", "text": "Chrome"},
    *[
        {"action_type": "system_button", "button": button}
        for button in ("back", "home", "menu", "enter")
    ],
    {"action_type": "wait", "waiting_time": "2s"},
    {"action_type": "wait"},
    {"action_type": "terminate", "answer": "Saved — not booked.", "status": "success"},
    {"action_type": "terminate", "answer": "Cannot complete.", "status": "failed"},
    {"action_type": "ask_user", "text": "Which item do you mean?"},
    {"action_type": "take_over", "text": "Please choose the account."},
]


def xml(wrapper, arguments, function="mobile_use", nested=False):
    values = {"arguments": arguments} if nested else arguments
    body = "".join(
        '<parameter name="'
        + name
        + '" string="'
        + ("true" if isinstance(value, str) else "false")
        + '">'
        + escape(value if isinstance(value, str) else json.dumps(value))
        + "</parameter>"
        for name, value in values.items()
    )
    return (
        "<"
        + wrapper
        + '><function name="'
        + function
        + '">'
        + body
        + "</function></"
        + wrapper
        + ">"
    )


@pytest.fixture(autouse=True)
def forbid_live_operations(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Offline compatibility test attempted live I/O")

    for target in (
        "subprocess.run",
        "subprocess.check_output",
        "subprocess.Popen",
        "socket.create_connection",
        "urllib.request.urlopen",
    ):
        monkeypatch.setattr(target, forbidden)


@pytest.mark.parametrize("wrapper", WRAPPERS)
@pytest.mark.parametrize("arguments", CASES)
@pytest.mark.parametrize("nested", [False, True])
def test_complete_wrapper_matrix_preserves_every_explicit_protocol_value(
    wrapper, arguments, nested
):
    raw = xml(wrapper, arguments, nested=nested)
    content, reason = ADAPTER.parser_content(raw, "Native reasoning")
    expected = (
        "<thinking>Native reasoning</thinking><tool_call>"
        + json.dumps({"name": "mobile_use", "arguments": arguments})
        + "</tool_call>"
    )
    assert parse_response_to_structured_output(content) == parse_response_to_structured_output(
        expected
    )
    assert json.loads(content.split("<tool_call>\n", 1)[1].split("\n</tool_call>", 1)[0]) == {
        "name": "mobile_use",
        "arguments": arguments,
    }
    assert reason.startswith("native_seed_xml_and_separate_reasoning")


@pytest.mark.parametrize("wrapper", WRAPPERS)
@pytest.mark.parametrize(
    "name,arguments",
    [
        ("type", {"text": "Draft only"}),
        ("open", {"text": "Chrome"}),
        ("system_button", {"button": "back"}),
        ("ask_user", {"question": "Which account?"}),
        ("answer", {"text": "Saved."}),
        ("terminate", {"answer": "Done.", "status": "success"}),
        ("wait", {"waiting_time": "2s"}),
    ],
)
def test_existing_explicit_primitive_function_envelope_is_not_a_new_action(
    wrapper, name, arguments
):
    raw = xml(wrapper, arguments, function=name)
    canonical = xml("seed:tool_call", arguments, function=name)
    actual, _ = ADAPTER.parser_content(raw)
    old, _ = ADAPTER.parser_content(canonical)
    assert parse_response_to_structured_output(actual) == parse_response_to_structured_output(old)


@pytest.mark.parametrize("wrapper", WRAPPERS)
def test_explicit_coordinate_box_and_whitespace_pair_preserve_legacy_values(wrapper):
    for coordinate in ([100, 200, 300, 400], [1.25, 999.5]):
        raw = xml(wrapper, {"action_type": "click", "coordinate": coordinate})
        content, _ = ADAPTER.parser_content(raw)
        reference, _ = ADAPTER.parser_content(
            xml("seed:tool_call", {"action_type": "click", "coordinate": coordinate})
        )
        assert parse_response_to_structured_output(content) == parse_response_to_structured_output(
            reference
        )
    raw = xml(wrapper, {"action_type": "click", "coordinate": [500, 612]}).replace(
        "[500, 612]", "[500 612]"
    )
    content, _ = ADAPTER.parser_content(raw)
    assert parse_response_to_structured_output(content)["action_json"]["coordinate"] == [0.5, 0.612]


@pytest.mark.parametrize("wrapper", WRAPPERS)
def test_equals_marker_remains_pointer_only(wrapper):
    for action in ("type", "open", "ask_user", "terminate", "wait"):
        raw = xml(wrapper, {"action_type": action, "text": "Explicit text"}).replace(
            'name="action_type" string="true"', 'name="action_type" string="="'
        )
        with pytest.raises(ValueError):
            ADAPTER.parser_content(raw)
    raw = xml(wrapper, {"action_type": "click", "coordinate": [500, 612]}).replace(
        'name="action_type" string="true"', 'name="action_type" string="="'
    )
    content, _ = ADAPTER.parser_content(raw)
    assert parse_response_to_structured_output(content)["action_json"] == {
        "action_type": "click",
        "coordinate": [0.5, 0.612],
    }


@pytest.mark.parametrize("wrapper", WRAPPERS)
@pytest.mark.parametrize(
    "operation",
    [
        "duplicate_action",
        "duplicate_coordinate",
        "unknown_flag",
        "unknown_wrapper",
        "two_functions",
        "two_calls",
        "unclosed",
        "mismatched_close",
        "doctype",
        "nested_parameter",
    ],
)
def test_ambiguous_or_unknown_wrapper_never_selects_or_infers_an_action(wrapper, operation):
    raw = xml(wrapper, {"action_type": "click", "coordinate": [500, 612]})
    mutations = {
        "duplicate_action": lambda x: x.replace(
            "</function>", '<parameter name="action_type" string="true">type</parameter></function>'
        ),
        "duplicate_coordinate": lambda x: x.replace(
            "</function>",
            '<parameter name="coordinate" string="false">[1,2]</parameter></function>',
        ),
        "unknown_flag": lambda x: x.replace(
            'name="action_type" string="true"', 'name="action_type" string="yes"'
        ),
        "unknown_wrapper": lambda x: x.replace("<" + wrapper + ">", "<unknown>").replace(
            "</" + wrapper + ">", "</unknown>"
        ),
        "two_functions": lambda x: x.replace(
            "</function>", '</function><function name="mobile_use"/>'
        ),
        "two_calls": lambda x: x + x,
        "unclosed": lambda x: x.replace("</" + wrapper + ">", ""),
        "mismatched_close": lambda x: x.replace("</" + wrapper + ">", "</unknown>"),
        "doctype": lambda x: x.replace("<function", "<!DOCTYPE x><function", 1),
        "nested_parameter": lambda x: x.replace(
            ">click</parameter>",
            '>click<parameter name="text" string="true">send</parameter></parameter>',
        ),
    }
    with pytest.raises((ValueError, KeyError, ElementTree.ParseError)):
        ADAPTER.parser_content(mutations[operation](raw))


@pytest.mark.parametrize("wrapper", ["seed:_call", "seed"])
@pytest.mark.parametrize(
    "operation",
    [
        "nested_wrapper",
        "unknown_tag",
        "pi",
        "extra_attribute",
        "unknown_function",
        "unknown_enum",
        "missing_text",
        "bad_coordinate",
        "missing_coordinate",
        "nonfinite_coordinate",
        "unexpected_argument",
    ],
)
def test_new_aliases_require_strict_structure_and_explicit_primitive_fields(wrapper, operation):
    raw = xml(wrapper, {"action_type": "click", "coordinate": [500, 612]})
    mutations = {
        "nested_wrapper": lambda x: x.replace("<function", "<" + wrapper + "><function", 1).replace(
            "</function>", "</function></" + wrapper + ">"
        ),
        "unknown_tag": lambda x: x.replace("<function", "<unknown/><function", 1),
        "pi": lambda x: x.replace("<function", "<?send?><function", 1),
        "extra_attribute": lambda x: x.replace(
            'name="coordinate" string="false"', 'name="coordinate" string="false" extra="x"'
        ),
        "unknown_function": lambda x: x.replace(
            'function name="mobile_use"', 'function name="unknown"'
        ),
        "unknown_enum": lambda x: x.replace(">click</parameter>", ">unknown</parameter>"),
        "missing_text": lambda x: xml(wrapper, {"action_type": "type"}),
        "bad_coordinate": lambda x: x.replace("[500, 612]", "[500,]"),
        "missing_coordinate": lambda x: xml(wrapper, {"action_type": "click"}),
        "nonfinite_coordinate": lambda x: x.replace("[500, 612]", "[NaN,612]"),
        "unexpected_argument": lambda x: x.replace(
            "</function>", '<parameter name="shell" string="true">execute</parameter></function>'
        ),
    }
    with pytest.raises((ValueError, KeyError, ElementTree.ParseError)):
        ADAPTER.parser_content(mutations[operation](raw))


@pytest.mark.parametrize("wrapper", WRAPPERS)
def test_raw_content_and_opaque_native_history_are_never_normalized_in_place(wrapper):
    raw = xml(wrapper, {"action_type": "type", "text": "Draft only"})
    original = {
        "role": "assistant",
        "content": raw,
        "reasoning_content": "Original reasoning",
        "encrypted_content": "OpaqueOriginal+/==",
    }
    untouched = json.loads(json.dumps(original))
    history = ADAPTER.NativeAssistantHistory()
    history.record_response(original)
    content, _ = ADAPTER.parser_content(raw, original["reasoning_content"])
    history.accept_action()
    assert history.before_request([{"role": "assistant", "content": content}]) == [untouched]
    assert original == untouched


@pytest.mark.parametrize("literal", ["<seed>", "</seed>", "<seed:_call>", "</seed:_call>"])
def test_literal_alias_inside_normal_json_or_thinking_remains_data(literal):
    action = {"name": "mobile_use", "arguments": {"action_type": "type", "text": literal}}
    raw = (
        "<thinking>Literal "
        + literal
        + " is data.</thinking><tool_call>"
        + json.dumps(action)
        + "</tool_call>"
    )
    assert ADAPTER.parser_content(raw) == (raw, None)
    with pytest.raises(ValueError):
        ADAPTER.parser_content(
            raw + xml("seed", {"action_type": "click", "coordinate": [500, 612]})
        )


@pytest.mark.parametrize("content", ["", " ", "Click View.", "<thinking>Click View</thinking>"])
def test_no_action_in_content_is_not_recovered_from_reasoning(content):
    with pytest.raises(ValueError):
        ADAPTER.parser_content(content, "Click at [500,612].")


@pytest.mark.parametrize("wrapper", ["seed:_call", "seed"])
@pytest.mark.parametrize("kind", [{"action_type": "click"}, ["click"]])
def test_alias_action_kind_must_be_an_explicit_primitive_string(wrapper, kind):
    with pytest.raises(ValueError):
        ADAPTER.parser_content(xml(wrapper, {"action_type": kind, "coordinate": [500, 612]}))
