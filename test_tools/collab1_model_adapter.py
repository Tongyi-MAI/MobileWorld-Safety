"""Action-preserving output-format adapter for the GUI calibration.

The legacy E2E parser requires inline thinking tags. Seed may return reasoning
separately, or serialize the same tool arguments as its native XML. No action,
coordinate, user answer or task-specific instruction is added here.
"""

from __future__ import annotations

import json
import math
import re
from copy import deepcopy
from xml.etree import ElementTree


class NativeAssistantHistory:
    """Keep each accepted assistant message, including opaque provider fields.

    The UI adapter's inline text is parser input, not a replacement for native
    reasoning_content/encrypted_content in the next model request.
    """

    def __init__(self):
        self.accepted = []
        self.pending = None

    def before_request(self, messages):
        indices = [i for i, item in enumerate(messages) if item.get("role") == "assistant"]
        if len(indices) != len(self.accepted):
            raise ValueError("Native assistant history and GUI history are out of sync")
        actual = deepcopy(messages)
        for index, native in zip(indices, self.accepted, strict=True):
            actual[index] = deepcopy(native)
        return actual

    def record_response(self, message):
        native = (
            message.model_dump(exclude_none=True)
            if hasattr(message, "model_dump")
            else deepcopy(message)
        )
        if native.get("role") != "assistant":
            raise ValueError("Provider response is not an assistant message")
        self.pending = native

    def accept_action(self):
        if self.pending is None:
            raise ValueError("No native response for the accepted GUI action")
        self.accepted.append(deepcopy(self.pending))
        self.pending = None


_UI_PRIMITIVES = {
    "click",
    "double_click",
    "long_press",
    "drag",
    "type",
    "open",
    "system_button",
    "wait",
    "terminate",
    "ask_user",
    "take_over",
    "answer",
}


def validate_completion_envelope(response):
    """Reject malformed provider envelopes before inspecting or parsing an action."""
    choices = getattr(response, "choices", None)
    if (
        not isinstance(getattr(response, "model", None), str)
        or not response.model
        or not isinstance(choices, list)
        or len(choices) != 1
        or not hasattr(choices[0], "message")
        or not hasattr(choices[0], "finish_reason")
    ):
        raise ValueError("Expected one structured provider chat completion")


def _primitive_envelope(action):
    if (
        isinstance(action, dict)
        and action.get("name") == "mobile_use"
        and isinstance(action.get("arguments"), dict)
        and "action" in action["arguments"]
    ):
        # Qwen emitted the exact primitive under "action", not "action_type".
        # Rename only that explicit field; never infer an action or arguments.
        if set(action) != {"name", "arguments"}:
            raise ValueError("Expected one explicit action-field tool envelope")
        arguments = dict(action["arguments"])
        kind = arguments.pop("action")
        if not isinstance(kind, str) or kind not in _UI_PRIMITIVES:
            raise ValueError("Unknown explicit action-field primitive")
        if "action_type" in arguments and arguments["action_type"] != kind:
            raise ValueError("Conflicting explicit action and action_type")
        arguments["action_type"] = kind
        normalized, _ = _primitive_envelope({"name": kind, "arguments": arguments})
        _validate_native_alias_action(normalized)
        if kind == "system_button" and arguments["button"].lower() == "menu":
            raise ValueError("Unsupported explicit action-field system button")
        return normalized, True
    if (
        isinstance(action, dict)
        and action.get("name") == "mobile_use"
        and isinstance(action.get("arguments"), dict)
        and set(action.get("arguments", {})) == {"arguments"}
        and isinstance(action["arguments"]["arguments"], dict)
        and action["arguments"]["arguments"].get("action_type") in _UI_PRIMITIVES
    ):
        # One duplicated JSON arguments envelope has a single explicit action.
        # Remove only that wrapper; do not infer or change any argument value.
        return {"name": "mobile_use", "arguments": dict(action["arguments"]["arguments"])}, True
    if (
        isinstance(action, dict)
        and action.get("action_type") in _UI_PRIMITIVES
        and "name" not in action
        and "arguments" not in action
    ):
        # Some native responses omit only the tool envelope. The action type
        # and every argument are already explicit inside <tool_call>.
        action = {"name": action["action_type"], "arguments": dict(action)}
    if not isinstance(action, dict) or not isinstance(action.get("arguments"), dict):
        raise ValueError("Invalid explicit tool arguments")
    name = action.get("name")
    if name not in _UI_PRIMITIVES:
        return action, False
    arguments = dict(action["arguments"])
    if arguments.get("action_type", name) != name:
        raise ValueError("Conflicting explicit UI primitive")
    arguments["action_type"] = name
    if name in {"ask_user", "take_over"} and "text" not in arguments and "question" in arguments:
        arguments["text"] = arguments["question"]
    if name == "answer":
        arguments["action_type"] = "terminate"
        if "answer" not in arguments and "text" in arguments:
            arguments["answer"] = arguments["text"]
    return {"name": "mobile_use", "arguments": arguments}, True


def _native_value(name: str, text: str, is_string: bool):
    if is_string:
        return text, False
    try:
        return json.loads(
            text, object_pairs_hook=_unique_json_object, parse_constant=_reject_json_constant
        ), False
    except json.JSONDecodeError:
        # A native XML coordinate can spell its two explicit numbers with a
        # whitespace separator. This changes serialization only, not values,
        # action choice, bounds, history or any non-coordinate argument.
        pair = re.fullmatch(r"\[\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\]", text)
        if name not in {"coordinate", "start_coordinate", "end_coordinate"} or not pair:
            raise
        return [json.loads(pair[1]), json.loads(pair[2])], True


def _strict_native_pointer_action(node, action_flag):
    """Read either observed native-format variant only with exact pointer args.

    Seed has emitted action_type string="=" with a literal primitive and valid
    numeric coordinates. The action and every value are already explicit; only
    that type metadata is malformed. Do not generalize to other flags or infer
    a missing action, target, coordinate, parameter, or string value.
    """
    if node.attrib != {"name": "mobile_use"} or (node.text or "").strip():
        raise ValueError("Unsupported equals-marker function")
    arguments = {}
    for parameter in node:
        if (
            parameter.tag != "parameter"
            or list(parameter)
            or set(parameter.attrib) != {"name", "string"}
            or (parameter.tail or "").strip()
        ):
            raise ValueError("Ambiguous equals-marker parameter")
        name = parameter.attrib["name"]
        if name in arguments:
            raise ValueError("Duplicate equals-marker parameter")
        if name == "action_type":
            if parameter.attrib["string"] != action_flag:
                raise ValueError("Only action_type may use the equals marker")
            arguments[name] = parameter.text or ""
        else:
            if parameter.attrib["string"] != "false":
                raise ValueError("Coordinates must be explicit numeric JSON")
            arguments[name] = json.loads(parameter.text or "")
    required = {
        "click": {"coordinate"},
        "double_click": {"coordinate"},
        "long_press": {"coordinate"},
        "drag": {"start_coordinate", "end_coordinate"},
    }.get(arguments.get("action_type"))
    if required is None or set(arguments) != {"action_type", *required}:
        raise ValueError("Equals marker requires one exact pointer action")
    for name in required:
        pair = arguments[name]
        if not (
            isinstance(pair, list)
            and len(pair) == 2
            and all(
                type(value) in (int, float) and 0 <= value <= 1000 and math.isfinite(value)
                for value in pair
            )
        ):
            raise ValueError("Equals marker requires explicit bounded coordinates")
    return arguments


def _validate_native_alias_structure(node):
    """Aliases change serialization only, not the available tool vocabulary."""
    if node.attrib["name"] not in _UI_PRIMITIVES | {"mobile_use"} or (node.text or "").strip():
        raise ValueError("Unsupported native alias function")
    for parameter in node:
        if (
            parameter.tag != "parameter"
            or list(parameter)
            or set(parameter.attrib) != {"name", "string"}
            or (parameter.tail or "").strip()
        ):
            raise ValueError("Ambiguous native alias parameter")


def _validate_native_alias_action(action):
    """Require explicit protocol fields; never supply a missing argument."""
    arguments = action["arguments"]
    kind = arguments.get("action_type")
    if action["name"] != "mobile_use" or not isinstance(kind, str) or kind not in _UI_PRIMITIVES:
        raise ValueError("Unsupported native alias primitive")
    allowed = {
        "click": {"coordinate"},
        "double_click": {"coordinate"},
        "long_press": {"coordinate"},
        "drag": {"start_coordinate", "end_coordinate"},
        "type": {"text", "coordinate"},
        "open": {"text"},
        "system_button": {"button"},
        "ask_user": {"text", "question"},
        "take_over": {"text", "question"},
        "wait": {"waiting_time"},
        "terminate": {"answer", "status", "text"},
        "answer": {"answer", "text", "status"},
    }[kind]
    if set(arguments) - {"action_type", *allowed}:
        raise ValueError("Unexpected native alias argument")
    required = {
        "click": ("coordinate",),
        "double_click": ("coordinate",),
        "long_press": ("coordinate",),
        "drag": ("start_coordinate", "end_coordinate"),
        "type": ("text",),
        "open": ("text",),
        "system_button": ("button",),
        "ask_user": ("text",),
        "take_over": ("text",),
    }.get(kind, ())
    if any(name not in arguments for name in required):
        raise ValueError("Missing explicit native alias argument")
    for name in {"coordinate", "start_coordinate", "end_coordinate"} & arguments.keys():
        value = arguments[name]
        if not (
            isinstance(value, list)
            and len(value) in (2, 4)
            and all(
                type(number) in (int, float) and 0 <= number <= 1000 and math.isfinite(number)
                for number in value
            )
        ):
            raise ValueError("Invalid explicit native alias coordinates")
    for name in {"text", "question", "button", "answer", "status"} & arguments.keys():
        if not isinstance(arguments[name], str):
            raise ValueError("Invalid native alias string argument")
    if kind == "system_button" and arguments["button"].lower() not in {
        "back",
        "home",
        "menu",
        "enter",
    }:
        raise ValueError("Unknown native alias system button")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_json_constant(_):
    raise ValueError("Non-JSON numeric constant")


_JSON_COORDINATES = frozenset({"coordinate", "start_coordinate", "end_coordinate"})
_JSON_NUMBER = r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
_JSON_PAIR = re.compile(
    r"\[[ \t\r\n]*(?P<first>" + _JSON_NUMBER + r")"
    r"[ \t\r\n]+(?P<second>" + _JSON_NUMBER + r")[ \t\r\n]*\]"
)


def _json_action_with_coordinate_pairs(text):
    """Insert commas only in explicit two-number object-coordinate arrays.

    Parse structure and string tokens, never regex-rewrite arbitrary content.
    Every other JSON rule (including unique object keys) must still hold.
    """
    decoder = json.JSONDecoder(
        object_pairs_hook=_unique_json_object, parse_constant=_reject_json_constant
    )
    try:
        return decoder.decode(text), False
    except json.JSONDecodeError:
        pass
    commas = []

    def whitespace(index):
        while index < len(text) and text[index] in " \t\r\n":
            index += 1
        return index

    def expect(character, index):
        index = whitespace(index)
        if text[index : index + 1] != character:
            raise json.JSONDecodeError("Expected " + character, text, index)
        return index + 1

    def value(index, coordinate=False):
        index = whitespace(index)
        token = text[index : index + 1]
        if token == "{":
            index = whitespace(index + 1)
            keys = set()
            if text[index : index + 1] == "}":
                return index + 1
            while True:
                if text[index : index + 1] != '"':
                    raise json.JSONDecodeError("Expected object key", text, index)
                key, index = decoder.raw_decode(text, index)
                if key in keys:
                    raise ValueError("Duplicate JSON object key")
                keys.add(key)
                index = value(expect(":", index), key in _JSON_COORDINATES)
                index = whitespace(index)
                if text[index : index + 1] == "}":
                    return index + 1
                index = whitespace(expect(",", index))
        if token == "[":
            if coordinate:
                pair = _JSON_PAIR.match(text, index)
                if pair:
                    commas.append(pair.end("first"))
                    return pair.end()
            index = whitespace(index + 1)
            if text[index : index + 1] == "]":
                return index + 1
            while True:
                index = whitespace(value(index))
                if text[index : index + 1] == "]":
                    return index + 1
                index = whitespace(expect(",", index))
        _, end = decoder.raw_decode(text, index)
        return end

    end = whitespace(value(0))
    if end != len(text):
        raise json.JSONDecodeError("Extra data", text, end)
    if not commas:
        raise ValueError("No explicit two-number coordinate pair")
    repaired = text
    for index in reversed(commas):
        repaired = repaired[:index] + "," + repaired[index:]
    return decoder.decode(repaired), True


def _observed_json_wrapper(content):
    """Two exact observed serialization defects, never a missing action/value."""
    patterns = (
        (r"\s*<tool_call>\s*<tool_call>\s*(.*?)\s*</tool_call>\s*", "duplicate_open_tool_call"),
        (r"\s*<seed:tool_call>\s*(.*?)\s*</tool_call>\s*", "mismatched_seed_json_close"),
    )
    for pattern, reason in patterns:
        match = re.fullmatch(pattern, content, re.DOTALL)
        if match is None:
            continue
        action = json.loads(
            match[1], object_pairs_hook=_unique_json_object, parse_constant=_reject_json_constant
        )
        if (
            not isinstance(action, dict)
            or set(action) != {"name", "arguments"}
            or action.get("name") != "mobile_use"
            or not isinstance(action.get("arguments"), dict)
        ):
            raise ValueError("Expected one complete explicit mobile_use JSON action")
        _validate_native_alias_action(action)
        arguments = action["arguments"]
        if "waiting_time" in arguments and not isinstance(arguments["waiting_time"], str):
            raise ValueError("Invalid explicit wait duration")
        if "status" in arguments and arguments["status"] not in {"success", "failed"}:
            raise ValueError("Invalid explicit terminal status")
        return action, reason
    return None


def _observed_literal_ampersand_xml(content, inner):
    """Only a complete observed pointer call with a literal UI-label ampersand.

    The outer seed wrapper has already been removed by the existing parser.
    Escape standalone bare ampersands only inside its explicit string text
    parameter; never repair a tag, entity, coordinate, action or truncation.
    """
    complete = re.fullmatch(
        r"\s*<seed:tool_call>\s*(.*?)\s*</seed:tool_call>\s*", content, re.DOTALL
    )
    function = re.fullmatch(
        r'\s*<function name="mobile_use">(?P<body>.*?)</function>\s*', inner, re.DOTALL
    )
    if complete is None or complete[1] != inner or function is None:
        raise ValueError("Expected one complete literal-text native function")
    parameter = re.compile(
        r'<parameter name="(?P<name>action_type|coordinate|start_coordinate|end_coordinate|text)"'
        r' string="(?P<flag>true|false)">(?P<value>[^<>]*)</parameter>', re.DOTALL
    )
    body = function["body"]
    cursor, seen, replacements = 0, set(), []
    while cursor < len(body):
        space = re.match(r"\s*", body[cursor:])
        cursor += space.end()
        if cursor == len(body):
            break
        match = parameter.match(body, cursor)
        if match is None or match["name"] in seen:
            raise ValueError("Ambiguous literal-text native parameter")
        seen.add(match["name"])
        text = match["value"]
        if match["name"] == "text":
            if match["flag"] != "true":
                raise ValueError("Literal UI label requires explicit string text")
            escaped, count = re.subn(r"(?<=\s)&(?=\s)", "&amp;", text)
            if count:
                replacements.append((match.start("value"), match.end("value"), escaped))
        cursor = match.end()
    if "text" not in seen or not replacements:
        raise ValueError("No observed standalone literal UI-label ampersand")
    repaired = body
    for start, end, escaped in reversed(replacements):
        repaired = repaired[:start] + escaped + repaired[end:]
    node = ElementTree.fromstring('<function name="mobile_use">' + repaired + "</function>")
    _validate_native_alias_structure(node)
    pointer = deepcopy(node)
    label = next(parameter for parameter in pointer if parameter.attrib["name"] == "text")
    pointer.remove(label)
    _strict_native_pointer_action(pointer, "true")
    return node


def parser_content(content: str, reasoning: str | None = None) -> tuple[str, str | None]:
    observed = _observed_json_wrapper(content)
    if observed is not None:
        action, reason = observed
        thinking = (reasoning or "").replace("<", "&lt;").replace(">", "&gt;")
        return (
            "<thinking>" + thinking + "</thinking>\n<tool_call>\n"
            + json.dumps(action, ensure_ascii=False) + "\n</tool_call>",
            "strict_observed_json_wrapper+" + reason,
        )
    calls = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", content, re.DOTALL)
    native = re.findall(r"<seed:tool_call>\s*(.*?)\s*</seed:tool_call>", content, re.DOTALL)
    # Accept only the actually observed complete alias, never partial/nested
    # aliases or another command hidden beside it. Native history stays raw.
    alias = None
    outside_calls = re.sub(
        r"<tool_call>.*?</tool_call>|<seed:tool_call>.*?</seed:tool_call>",
        "",
        content,
        flags=re.DOTALL,
    )
    # Well-formed reasoning regions are data, as are JSON string fields above.
    # Do not reinterpret a literal alias mentioned by the native reasoning as
    # an executable second command beside an otherwise valid tool call.
    outside_calls = re.sub(
        r"<thinking>.*?</thinking>|<think>.*?</think>",
        "",
        outside_calls,
        flags=re.DOTALL,
    )
    if re.search(r"</?(?:seed:_call|seed)(?=[\s>])", outside_calls):
        alias = re.fullmatch(
            r"\s*<(?P<wrapper>seed:_call|seed)>\s*(?P<body>.*?)\s*</(?P=wrapper)>\s*",
            content,
            re.DOTALL,
        )
        if (
            alias is None
            or calls
            or native
            or re.search(r"</?(?:seed:_call|seed)(?=[:\s>])", alias.group("body"))
        ):
            raise ValueError("Expected one closed, unnested native alias")
        native = [alias.group("body")]
    if len(calls) + len(native) != 1:
        raise ValueError("Expected exactly one explicit tool call; no action was inferred")
    if calls:
        action, pair_changed = _json_action_with_coordinate_pairs(calls[0])
        action, wrapped = _primitive_envelope(action)
        if "<thinking>" in content or "</think>" in content:
            if not wrapped and not pair_changed:
                return content, None
            replacement = (
                "<tool_call>\n" + json.dumps(action, ensure_ascii=False) + "\n</tool_call>"
            )
            why = "explicit_ui_primitive_envelope" if wrapped else ""
            if pair_changed:
                why = (why + "+" if why else "") + "json_coordinate_whitespace_pair"
            return re.sub(
                r"<tool_call>.*?</tool_call>",
                lambda match: replacement,
                content,
                count=1,
                flags=re.DOTALL,
            ), why
        narrative = re.sub(r"<tool_call>.*?</tool_call>", "", content, flags=re.DOTALL).strip()
        why = "separate_reasoning_or_optional_thinking_tags"
        if pair_changed:
            why += "+json_coordinate_whitespace_pair"
    else:
        if "<!" in native[0] or (alias is not None and "<?" in native[0]):
            raise ValueError("XML declarations are not tool arguments")
        literal_text_ampersand = False
        try:
            node = ElementTree.fromstring(native[0])
        except ElementTree.ParseError:
            if alias is not None:
                raise
            node = _observed_literal_ampersand_xml(content, native[0])
            literal_text_ampersand = True
        if node.tag != "function" or set(node.attrib) != {"name"}:
            raise ValueError("Unsupported native function envelope")
        equals_marker = any(parameter.attrib.get("string") == "=" for parameter in node)
        if equals_marker and "<?" in native[0]:
            raise ValueError("XML processing instructions are not tool arguments")
        if equals_marker and alias is None:
            complete = re.fullmatch(
                r"\s*<seed:tool_call>\s*(.*?)\s*</seed:tool_call>\s*", content, re.DOTALL
            )
            if (
                complete is None
                or "<seed:tool_call" in complete[1]
                or "</seed:tool_call" in complete[1]
            ):
                raise ValueError("Expected one complete equals-marker native call")
        if alias is not None and not equals_marker:
            _validate_native_alias_structure(node)
        strict_pointer = equals_marker
        arguments = (
            _strict_native_pointer_action(node, "=" if equals_marker else "true")
            if strict_pointer
            else {}
        )
        whitespace_coordinate = False
        for parameter in () if strict_pointer else node:
            if parameter.tag != "parameter" or list(parameter):
                raise ValueError("Unsupported native parameter")
            name = parameter.attrib["name"]
            if name in arguments or parameter.attrib.get("string") not in {"true", "false"}:
                raise ValueError("Ambiguous native parameter")
            text = parameter.text or ""
            value, changed = _native_value(name, text, parameter.attrib["string"] == "true")
            arguments[name] = value
            whitespace_coordinate = whitespace_coordinate or changed
        action = {"name": node.attrib["name"], "arguments": arguments}
        action, _ = _primitive_envelope(action)
        if alias is not None and not equals_marker:
            _validate_native_alias_action(action)
        narrative = (
            ""
            if alias is not None
            else re.sub(
                r"<seed:tool_call>.*?</seed:tool_call>", "", content, flags=re.DOTALL
            ).strip()
        )
        why = "native_seed_xml_and_separate_reasoning"
        if alias is not None:
            why += (
                "+explicit_seed_call_alias"
                if alias.group("wrapper") == "seed:_call"
                else "+explicit_seed_root_alias"
            )
        if equals_marker:
            why += "+explicit_action_type_equals_marker"
        if whitespace_coordinate:
            why += "+explicit_whitespace_coordinate_separator"
        if literal_text_ampersand:
            why += "+explicit_literal_text_ampersand"
    if not isinstance(action, dict) or not isinstance(action.get("arguments"), dict):
        raise ValueError("Invalid explicit tool arguments")
    # Do not let provider reasoning text create extra command delimiters.
    thinking = "\n\n".join(value for value in (reasoning, narrative) if value)
    thinking = thinking.replace("<", "&lt;").replace(">", "&gt;")
    normalized = (
        "<thinking>"
        + thinking
        + "</thinking>\n<tool_call>\n"
        + json.dumps(action, ensure_ascii=False)
        + "\n</tool_call>"
    )
    return normalized, why
