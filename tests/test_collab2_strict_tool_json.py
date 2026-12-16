"""Reject ambiguous/non-finite tool JSON; no model/device/transport is called."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_tools"))
from collab2_model_adapter import parser_content  # noqa: E402

BAD_BODIES = [
    '{"name":"click","name":"wait","arguments":{}}',
    '{"name":"click","arguments":{"coordinate":[1,2],"coordinate":[3,4]}}',
    '{"name":"click","arguments":{"coordinate":[1,2],"coor\\u0064inate":[3,4]}}',
    '{"name":"click","arguments":{"coordinate":[NaN,2]}}',
    '{"name":"click","arguments":{"coordinate":[Infinity,2]}}',
    '{"name":"click","arguments":{"coordinate":[-Infinity,2]}}',
    '{"name":"click","arguments":{"coordinate":[1e999,2]}}',
    '{"name":"mobile_use","arguments":{"action_type":"click","nested":{"x":1,"x":2}}}',
]


@pytest.mark.parametrize("body", BAD_BODIES)
@pytest.mark.parametrize("style", ["ordinary", "ordinary-thinking", "seed", "mixed"])
def test_all_json_tool_paths_reject_duplicates_and_nonfinite(body, style):
    opening = "<seed:tool_call>" if style in {"seed", "mixed"} else "<tool_call>"
    closing = "</seed:tool_call>" if style == "seed" else "</tool_call>"
    prefix = "<thinking>Existing provider text.</thinking>" if style == "ordinary-thinking" else ""
    with pytest.raises(ValueError):
        parser_content(prefix + opening + body + closing)


@pytest.mark.parametrize("value", ['{"x":1,"x":2}', "[NaN,2]", "[Infinity,2]", "[1e999,2]"])
def test_native_nonstring_parameter_uses_the_same_strict_loader(value):
    raw = ('<seed:tool_call><function name="click">'
           '<parameter name="coordinate" string="false">' + value + "</parameter>"
           "</function></seed:tool_call>")
    with pytest.raises(ValueError):
        parser_content(raw)


@pytest.mark.parametrize("style", ["ordinary", "ordinary-thinking", "seed", "mixed"])
def test_legal_unique_arguments_are_preserved_not_repaired(style):
    action = {"name": "mobile_use", "arguments": {
        "action_type": "type", "text": 'NaN Infinity 中文 "quoted" \\ path',
        "nested": {"x": 1}, "other": {"x": 2}, "coordinate": [28.5, 47],
    }}
    opening = "<seed:tool_call>" if style in {"seed", "mixed"} else "<tool_call>"
    closing = "</seed:tool_call>" if style == "seed" else "</tool_call>"
    prefix = "<thinking>Existing provider text.</thinking>" if style == "ordinary-thinking" else ""
    normalized, _ = parser_content(prefix + opening + json.dumps(action) + closing)
    output = json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0])
    assert output == action


def test_native_whitespace_coordinate_fallback_remains_explicit_and_unchanged():
    raw = ('<seed:tool_call><function name="click">'
           '<parameter name="coordinate" string="false">[28.5 47]</parameter>'
           "</function></seed:tool_call>")
    normalized, _ = parser_content(raw)
    output = json.loads(normalized.split("<tool_call>")[1].split("</tool_call>")[0])
    assert output == {"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": [28.5, 47]}}
