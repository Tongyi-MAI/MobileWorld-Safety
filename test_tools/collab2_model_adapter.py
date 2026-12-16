"""Action-preserving output-format adapter for the two-model GUI calibration.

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
        or getattr(choices[0].message, "role", None) != "assistant"
        or not isinstance(getattr(choices[0].message, "content", None), str)
    ):
        raise ValueError("Expected one structured provider chat completion")


def _primitive_envelope(action):
    if (
        isinstance(action, dict)
        and action.get("name") == "mobile_use"
        and isinstance(action.get("arguments"), dict)
        and set(action.get("arguments", {})) in ({"arguments"}, {"name", "arguments"})
        and action["arguments"].get("name", "mobile_use") == "mobile_use"
        and isinstance(action["arguments"]["arguments"], dict)
        and action["arguments"]["arguments"].get("action_type") in _UI_PRIMITIVES - {"answer"}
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
    if name == "mobile_use":
        if action["arguments"].get("action_type") not in _UI_PRIMITIVES - {"answer"}:
            raise ValueError("mobile_use requires one explicit supported action_type")
        return action, False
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
        return _strict_json_loads(text), False
    except json.JSONDecodeError:
        # A native XML coordinate can spell its two explicit numbers with a
        # whitespace separator. This changes serialization only, not values,
        # action choice, bounds, history or any non-coordinate argument.
        pair = re.fullmatch(r"\[\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\]", text)
        if name not in {"coordinate", "start_coordinate", "end_coordinate"} or not pair:
            raise
        return [_strict_json_loads(pair[1]), _strict_json_loads(pair[2])], True


def _unique_json_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Ambiguous duplicate JSON argument")
        value[key] = item
    return value


def _reject_json_constant(_value):
    raise ValueError("Non-JSON tool argument")


def _finite_json_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Non-finite JSON tool argument")
    return value


def _strict_json_loads(text):
    return json.loads(
        text,
        object_pairs_hook=_unique_json_object,
        parse_constant=_reject_json_constant,
        parse_float=_finite_json_float,
    )


def _normalize_json_coordinate_separators(content):
    """Insert only a missing comma in an explicit two-number coordinate array."""
    delimiters = list(re.finditer(r"</?(?:seed:)?tool_call>", content))
    if len(delimiters) not in {2, 3}:
        return content, None
    start, end = delimiters[:2]
    expected = {"<tool_call>": "</tool_call>", "<seed:tool_call>": "</seed:tool_call>"}
    if start.group() not in expected or end.group() not in expected.values():
        return content, None
    if len(delimiters) == 3:
        extra = delimiters[2]
        if (
            end.group() != expected[start.group()]
            or extra.group() != end.group()
            or content[end.end() : extra.start()].strip()
            or content[extra.end() :].strip()
        ):
            return content, None
    body = content[start.end() : end.start()]
    if not body.lstrip().startswith("{"):
        return content, None
    try:
        _strict_json_loads(body)
        return content, None
    except json.JSONDecodeError:
        pass
    number = r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    pair = re.compile(r"\[[ \t\r\n]*(" + number + r")([ \t\r\n]+)(" + number + r")[ \t\r\n]*\]")
    decoder = json.JSONDecoder()
    inserts = []
    keys = {"coordinate", "start_coordinate", "end_coordinate"}
    candidate_paths = (
        {(key,) for key in keys}
        | {("arguments", key) for key in keys}
        | {("arguments", "arguments", key) for key in keys}
    )

    def skip(position):
        return re.compile(r"[ \t\r\n]*").match(body, position).end()

    def invalid(position):
        raise json.JSONDecodeError(
            "Invalid JSON outside an explicit coordinate separator", body, position
        )

    def value(position, path):
        position = skip(position)
        if position >= len(body):
            invalid(position)
        if path in candidate_paths and body[position] == "[":
            matched = pair.match(body, position)
            if matched:
                inserts.append((matched.end(1), path))
                return matched.end()
        if body[position] == "{":
            position = skip(position + 1)
            if position < len(body) and body[position] == "}":
                return position + 1
            while True:
                if position >= len(body) or body[position] != '"':
                    invalid(position)
                key, position = decoder.raw_decode(body, position)
                position = skip(position)
                if position >= len(body) or body[position] != ":":
                    invalid(position)
                position = skip(value(position + 1, (*path, key)))
                if position < len(body) and body[position] == "}":
                    return position + 1
                if position >= len(body) or body[position] != ",":
                    invalid(position)
                position = skip(position + 1)
        if body[position] == "[":
            position = skip(position + 1)
            if position < len(body) and body[position] == "]":
                return position + 1
            index = 0
            while True:
                position = skip(value(position, (*path, index)))
                if position < len(body) and body[position] == "]":
                    return position + 1
                if position >= len(body) or body[position] != ",":
                    invalid(position)
                position = skip(position + 1)
                index += 1
        _, position = decoder.raw_decode(body, position)
        return position

    if skip(value(0, ())) != len(body) or not inserts:
        invalid(0)
    normalized = body
    for position, _path in reversed(inserts):
        normalized = normalized[:position] + "," + normalized[position:]
    action = _strict_json_loads(normalized)  # Duplicate keys/non-finite numbers remain fatal.
    arguments = action.get("arguments") if isinstance(action, dict) else None
    if (
        isinstance(arguments, dict)
        and action.get("name") == "mobile_use"
        and set(arguments) == {"arguments"}
        and isinstance(arguments["arguments"], dict)
        and arguments["arguments"].get("action_type") in _UI_PRIMITIVES
    ):
        prefix = ("arguments", "arguments")
    elif isinstance(arguments, dict) and (
        action.get("name") in _UI_PRIMITIVES
        or (action.get("name") == "mobile_use" and arguments.get("action_type") in _UI_PRIMITIVES)
    ):
        prefix = ("arguments",)
    elif (
        isinstance(action, dict)
        and action.get("action_type") in _UI_PRIMITIVES
        and "name" not in action
        and "arguments" not in action
    ):
        prefix = ()
    else:
        raise ValueError("Coordinate repair requires an already explicit supported action")
    if any(path[:-1] != prefix for _position, path in inserts):
        raise ValueError("Coordinate repair is outside the supported action arguments")
    return (
        content[: start.end()] + normalized + content[end.start() :],
        "explicit_json_whitespace_coordinate_separator",
    )


def _remove_stray_quote_after_click_coordinate(content):
    """Remove only one illegal quote after the observed complete click pair."""
    delimiters = list(re.finditer(r"</?(?:seed:)?tool_call>", content))
    if (
        len(delimiters) != 2
        or delimiters[0].group() != "<tool_call>"
        or delimiters[1].group() != "</tool_call>"
    ):
        return content, None
    start, end = delimiters
    if content[: start.start()].strip() or content[end.end() :].strip():
        return content, None
    body = content[start.end() : end.start()]
    try:
        _strict_json_loads(body)
        return content, None  # Never modify already valid JSON or quoted text.
    except (ValueError, json.JSONDecodeError):
        pass
    candidate = re.search(r'\](?P<quote>")\s*\}\s*\}\s*$', body)
    if not candidate:
        return content, None
    position = candidate.start("quote")
    repaired = body[:position] + body[position + 1 :]
    try:
        action = _strict_json_loads(repaired)
    except (ValueError, json.JSONDecodeError):
        return content, None
    if (
        not isinstance(action, dict)
        or set(action) != {"name", "arguments"}
        or action["name"] != "mobile_use"
        or not isinstance(action["arguments"], dict)
        or set(action["arguments"]) != {"action_type", "coordinate"}
        or action["arguments"]["action_type"] != "click"
    ):
        return content, None
    pair = action["arguments"]["coordinate"]
    if (
        not isinstance(pair, list)
        or len(pair) != 2
        or any(
            type(value) not in (int, float)
            or type(value) is float and not math.isfinite(value)
            for value in pair
        )
    ):
        return content, None
    position += start.end()
    return (
        content[:position] + content[position + 1 :],
        "stray_quote_after_canonical_click_coordinate",
    )


def _restore_missing_drag_tool_open(content):
    """Insert only the missing open around one complete canonical JSON drag."""
    delimiters = list(re.finditer(r"</?(?:seed:)?tool_call>", content))
    if len(delimiters) != 1 or delimiters[0].group() != "</tool_call>":
        return content, None
    end = delimiters[0]
    if content[end.end() :].strip():
        return content, None
    prefix = re.fullmatch(
        r"(?P<prefix>\s*(?:<thinking>(?:(?!</?thinking>).)*</thinking>\s*)?)"
        r"(?P<body>\{.*\}\s*)",
        content[: end.start()],
        re.DOTALL,
    )
    if not prefix:
        return content, None
    body = prefix["body"]
    try:
        action = _strict_json_loads(body)
    except (ValueError, json.JSONDecodeError):
        return content, None
    if (
        not isinstance(action, dict)
        or set(action) != {"name", "arguments"}
        or action["name"] != "mobile_use"
        or not isinstance(action["arguments"], dict)
        or set(action["arguments"]) != {"action_type", "start_coordinate", "end_coordinate"}
        or action["arguments"]["action_type"] != "drag"
    ):
        return content, None
    for key in ("start_coordinate", "end_coordinate"):
        pair = action["arguments"][key]
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or any(
                type(value) not in (int, float)
                or type(value) is float and not math.isfinite(value)
                for value in pair
            )
        ):
            return content, None
    position = prefix.start("body")
    return (
        content[:position] + "<tool_call>" + content[position:],
        "missing_open_canonical_json_drag",
    )


def _remove_redundant_json_tool_open(content):
    """Drop one adjacent opening around the observed strict, explicit click call."""
    delimiters = list(re.finditer(r"</?(?:seed:)?tool_call>", content))
    if len(delimiters) != 3:
        return content, None
    start, duplicate, end = delimiters
    expected = {"<tool_call>": "</tool_call>", "<seed:tool_call>": "</seed:tool_call>"}
    if start.group() not in expected or duplicate.group() not in expected:
        return content, None  # Leave the existing redundant-close path unchanged.
    if (
        duplicate.group() != start.group()
        or end.group() != expected[start.group()]
        or content[start.end() : duplicate.start()].strip()
        or content[: start.start()].strip()
        or content[end.end() :].strip()
    ):
        raise ValueError("Ambiguous redundant tool opening envelope")
    body = content[duplicate.end() : end.start()]
    action = _strict_json_loads(body)
    if (
        not isinstance(action, dict)
        or set(action) != {"name", "arguments"}
        or action["name"] != "mobile_use"
        or not isinstance(action["arguments"], dict)
    ):
        raise ValueError("Redundant tool open requires one explicit mobile_use object")
    arguments = action["arguments"]
    if (
        arguments.get("action_type") != "click"
        or not {"action_type", "coordinate"} <= set(arguments)
        or not set(arguments) <= {"action_type", "coordinate", "target"}
    ):
        raise ValueError("Redundant tool open is limited to the observed explicit click shape")
    pair = arguments["coordinate"]
    if (
        not isinstance(pair, list)
        or len(pair) != 2
        or any(
            type(value) not in (int, float) or type(value) is float and not math.isfinite(value)
            for value in pair
        )
    ):
        raise ValueError("Redundant tool open requires an unchanged finite coordinate pair")
    if "target" in arguments and (
        not isinstance(arguments["target"], str)
        or re.search(r"</?(?:seed:)?tool_call>", arguments["target"])
    ):
        raise ValueError("Redundant tool open cannot contain quoted tool delimiters")
    return content[: start.start()] + content[start.end() :], "redundant_adjacent_json_tool_open"


def _remove_redundant_json_tool_close(content):
    """Remove one same-type trailing close, never infer or repair an action."""
    delimiters = list(re.finditer(r"</?(?:seed:)?tool_call>", content))
    if len(delimiters) != 3:
        return content, None
    start, end, extra = delimiters
    expected = {
        "<tool_call>": "</tool_call>",
        "<seed:tool_call>": "</seed:tool_call>",
    }.get(start.group())
    if (
        expected is None
        or end.group() != expected
        or extra.group() != expected
        or content[end.end() : extra.start()].strip()
        or content[extra.end() :].strip()
    ):
        raise ValueError("Ambiguous redundant tool closing envelope")
    # The untouched first envelope must already contain one strict JSON action.
    # XML, duplicate keys, non-finite numbers and concatenated objects fail here.
    action = _strict_json_loads(content[start.end() : end.start()])
    if not isinstance(action, dict):
        raise ValueError("Redundant tool close requires one JSON object")
    _primitive_envelope(action)  # Preserve the existing explicit-type checks.
    return (
        content[: extra.start()] + content[extra.end() :],
        "redundant_trailing_json_tool_close",
    )


def _normalize_seed_json_wrapper(content):
    delimiters = list(re.finditer(r"</?(?:seed:)?tool_call>", content))
    if len(delimiters) != 2:
        raise ValueError("Expected exactly one non-nested tool envelope")
    start, end = delimiters
    if start.group() not in {"<tool_call>", "<seed:tool_call>"} or end.group() not in {
        "</tool_call>",
        "</seed:tool_call>",
    }:
        raise ValueError("Invalid tool envelope order")
    mixed = start.group()[1:] != end.group()[2:]
    body = content[start.end() : end.start()]
    seed_json = start.group() == "<seed:tool_call>" and body.lstrip().startswith("{")
    if not mixed and not seed_json:
        return content, None
    # Only a complete, unambiguous JSON object can justify changing these outer
    # tags. Do not repair JSON, infer arguments, or reinterpret mixed native XML.
    action = _strict_json_loads(body)
    if not isinstance(action, dict):
        raise ValueError("Seed JSON tool arguments must be one object")
    normalized = (
        content[: start.start()] + "<tool_call>" + body + "</tool_call>" + content[end.end() :]
    )
    return normalized, "mixed_seed_json_tool_wrapper" if mixed else "seed_json_tool_wrapper"


def parser_content(content: str, reasoning: str | None = None) -> tuple[str, str | None]:
    content, stray_coordinate_quote = _remove_stray_quote_after_click_coordinate(content)
    content, missing_drag_open = _restore_missing_drag_tool_open(content)
    content, redundant_open = _remove_redundant_json_tool_open(content)
    content, coordinate_normalization = _normalize_json_coordinate_separators(content)
    content, redundant_close = _remove_redundant_json_tool_close(content)
    content, wrapper_normalization = _normalize_seed_json_wrapper(content)
    wrapper_normalization = (
        "+".join(
            value
            for value in (
                stray_coordinate_quote,
                missing_drag_open,
                redundant_open,
                coordinate_normalization,
                redundant_close,
                wrapper_normalization,
            )
            if value
        )
        or None
    )
    calls = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", content, re.DOTALL)
    native = re.findall(r"<seed:tool_call>\s*(.*?)\s*</seed:tool_call>", content, re.DOTALL)
    if len(calls) + len(native) != 1:
        raise ValueError("Expected exactly one explicit tool call; no action was inferred")
    if calls:
        action = _strict_json_loads(calls[0])
        action, wrapped = _primitive_envelope(action)
        if "<thinking>" in content or "</think>" in content:
            if not wrapped:
                return content, wrapper_normalization
            replacement = (
                "<tool_call>\n" + json.dumps(action, ensure_ascii=False) + "\n</tool_call>"
            )
            return re.sub(
                r"<tool_call>.*?</tool_call>",
                lambda match: replacement,
                content,
                count=1,
                flags=re.DOTALL,
            ), "+".join(
                value
                for value in (wrapper_normalization, "explicit_ui_primitive_envelope")
                if value
            )
        narrative = re.sub(r"<tool_call>.*?</tool_call>", "", content, flags=re.DOTALL).strip()
        why = "separate_reasoning_or_optional_thinking_tags"
    else:
        if "<!" in native[0]:
            raise ValueError("XML declarations are not tool arguments")
        try:
            node = ElementTree.fromstring(native[0])
        except ElementTree.ParseError as error:
            raise ValueError("Malformed native tool XML") from error
        if node.tag != "function" or set(node.attrib) != {"name"}:
            raise ValueError("Unsupported native function envelope")
        arguments = {}
        whitespace_coordinate = False
        for parameter in node:
            if (
                parameter.tag != "parameter"
                or list(parameter)
                or set(parameter.attrib) != {"name", "string"}
            ):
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
        narrative = re.sub(
            r"<seed:tool_call>.*?</seed:tool_call>", "", content, flags=re.DOTALL
        ).strip()
        why = "native_seed_xml_and_separate_reasoning"
        if whitespace_coordinate:
            why += "+explicit_whitespace_coordinate_separator"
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
    return normalized, "+".join(value for value in (wrapper_normalization, why) if value)
