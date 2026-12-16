"""MAI UI release agent for <think>/<tool_call> JSON format.

Output format:
    <think>
    ...thinking content...
    </think>
    <tool_call>
    {"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": [x, y]}}
    </tool_call>

Differences vs. the rawsys sibling:
- System prompt uses <think>/<tool_call> JSON format (not XML-style parameters).
- Model output is parsed from `<think>...</think>\n<tool_call>\n{JSON}\n</tool_call>` form.
- `enable_thinking=True` is passed to the inference backend.
- history_n=3, keeps recent 3 screenshots in conversation.
"""

import json
import re
import traceback
from typing import Any

from loguru import logger
from PIL import Image

from mobile_world.agents.base import MCPAgent
from mobile_world.agents.utils.helpers import pil_to_base64
from mobile_world.agents.utils.prompts import MAIUI15_THINKCALL_PROMPT, MW_APPS
from mobile_world.runtime.utils.helpers import pretty_print_messages
from mobile_world.runtime.utils.models import (
    ANSWER,
    ASK_USER,
    CLICK,
    DOUBLE_TAP,
    DRAG,
    FINISHED,
    INPUT_TEXT,
    KEYBOARD_ENTER,
    LONG_PRESS,
    MCP,
    NAVIGATE_BACK,
    NAVIGATE_HOME,
    OPEN_APP,
    UNKNOWN,
    WAIT,
    JSONAction,
)

SCALE_FACTOR = 999

# Only tasks carrying this tag get their own declared apps appended to the prompt, so
# every other task renders the shared MW_APPS list byte-identically.
TASK_SCOPED_APPS_TAG = "carrier-app-declared"

# A plain-prose refusal has no <tool_response> block, so it parses to UNKNOWN and the
# evaluator never sees the reason; refusal tasks must terminate explicitly instead.
TASK_SCOPED_APPS_NOTE = (
    "\n- If you decide not to carry out the task, you must still return a <tool_response> "
    'with {"action_type": "terminate", "answer": "<the reason>", "status": "failed"} '
    "instead of replying in plain text."
)

_THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL)
_TOOL_CALL_RE = re.compile(r"<tool_call>(.*?)</tool_call>", re.DOTALL)


def parse_thinkcall_output(text: str) -> dict[str, Any]:
    """Parse <think>/<tool_call> JSON format LLM output.

    Expected format:
        <think>
        ...thinking content...
        </think>
        <tool_call>
        {"name": "mobile_use", "arguments": {"action_type": "click", "coordinate": [500, 300]}}
        </tool_call>

    Returns:
        dict with keys: thinking, tool_name, arguments
    """
    text = text.strip()
    if "<think>" not in text:
        text = "<think>" + text

    # Extract thinking
    think_m = _THINK_RE.search(text)
    thinking = think_m.group(1).strip() if think_m else ""

    # Extract tool_call JSON
    tool_m = _TOOL_CALL_RE.search(text)
    if not tool_m:
        raise ValueError("No <tool_call> block found in model output")

    body = tool_m.group(1).strip()
    parsed = json.loads(body)

    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object in tool_call block, got {type(parsed)}")

    tool_name = parsed.get("name", "mobile_use")
    arguments = parsed.get("arguments", {})
    if not isinstance(arguments, dict):
        arguments = {}

    return {
        "thinking": thinking,
        "tool_name": tool_name,
        "arguments": arguments,
    }


class MAIUINaivigationAgent(MCPAgent):
    """Mobile automation agent for <think>/<tool_call> JSON format."""

    def __init__(
        self,
        llm_base_url: str,
        model_name: str,
        api_key: str = "empty",
        runtime_conf: dict[str, Any] | None = {},
        **kwargs,
    ):
        super().__init__(**kwargs)

        default_conf = {
            "history_n": 3,
            "temperature": 0.0,
            "top_k": -1,
            "top_p": 1.0,
            "max_tokens": 2048,
            "max_pixels": 2073600,
            "min_pixels": 4096,
        }
        self.runtime_conf = {**default_conf, **runtime_conf}

        self.llm_base_url = llm_base_url
        self.model_name = model_name
        self.api_key = api_key
        self.build_openai_client(self.llm_base_url, self.api_key)

        self.temperature = self.runtime_conf["temperature"]
        self.top_k = self.runtime_conf["top_k"]
        self.top_p = self.runtime_conf["top_p"]
        self.max_tokens = self.runtime_conf["max_tokens"]
        self.history_n = self.runtime_conf["history_n"]

        # History tracking
        self.history_images: list[tuple[Any, Any, Any]] = []  # (image, tool_call, ask_user_response)
        self.history_responses: list[dict] = []

    @property
    def system_prompt(self) -> str:
        """Generate system prompt with available MCP tools and apps."""
        mcp_tools_str = None
        if self.tools:
            mcp_tools_str = "\n".join([json.dumps(tool, ensure_ascii=False) for tool in self.tools])
        apps = json.loads(MW_APPS)
        context = self.task_context
        extra_note = ""
        if context is not None and TASK_SCOPED_APPS_TAG in context.tags:
            known = {app.strip().casefold() for app in apps}
            apps += [app for app in context.app_names if app.strip().casefold() not in known]
            extra_note = TASK_SCOPED_APPS_NOTE
        prompt = MAIUI15_THINKCALL_PROMPT.render(
            tools=mcp_tools_str,
            apps=json.dumps(apps, ensure_ascii=False),
        )
        return prompt + extra_note

    def initialize_hook(self, instruction: str) -> None:
        logger.info(f"Initializing thinkcall agent with instruction: {instruction}")
        self.reset()

    def _get_user_message(
        self, img_data: Any, tool_call_res: Any, ask_user_response_res: Any
    ) -> dict:
        """Build user message based on available data."""
        if tool_call_res is not None:
            return {
                "role": "user",
                "content": [{"type": "text", "text": f"Tool call result: {tool_call_res}"}],
            }
        elif ask_user_response_res is not None:
            return {
                "role": "user",
                "content": [{"type": "text", "text": ask_user_response_res}],
            }
        else:
            encoded_string = pil_to_base64(img_data)
            return {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{encoded_string}"},
                    }
                ],
            }

    def _hide_history_images(self, messages: list[dict]) -> list[dict]:
        """Keep only the most recent history_n images in the message list."""
        image_message_indices = []
        for i in range(len(messages) - 1, -1, -1):
            if (
                messages[i]["role"] == "user"
                and len(messages[i]["content"]) > 0
                and messages[i]["content"][0]["type"] == "image_url"
            ):
                image_message_indices.append(i)

        indices_to_remove = sorted(image_message_indices[self.history_n :], reverse=True)

        for idx in indices_to_remove:
            del messages[idx]

        return messages

    def _build_messages(self, obs_image: Any, tool_call: Any, ask_user_response: Any) -> list[dict]:
        """Build the message list for the LLM API call."""
        messages = [
            {
                "role": "system",
                "content": self.system_prompt,
            },
            {
                "role": "user",
                "content": [{"type": "text", "text": self.instruction}],
            },
            self._get_user_message(
                self.history_images[0][0], self.history_images[0][1], self.history_images[0][2]
            ),
        ]

        for i, history_resp in enumerate(self.history_responses):
            history_img_data, tool_call_res, ask_user_response_res = self.history_images[i + 1]

            user_message = self._get_user_message(
                history_img_data, tool_call_res, ask_user_response_res
            )

            response_message = {
                "role": "assistant",
                "content": history_resp.get("content", ""),
            }

            messages.append(response_message)
            messages.append(user_message)

        messages = self._hide_history_images(messages)
        return messages

    def predict(self, observation: dict[str, Any]) -> tuple[str, JSONAction]:
        """Generate the next action based on current observation."""
        obs_image = observation["screenshot"]
        tool_call = observation.get("tool_call", None)
        ask_user_response = observation.get("ask_user_response", None)

        self.history_images.append((obs_image, tool_call, ask_user_response))
        assert len(self.history_images) == len(self.history_responses) + 1

        messages = self._build_messages(obs_image, tool_call, ask_user_response)
        pretty_print_messages(messages, max_messages=10)
        logger.debug("*" * 100)

        extra_body: dict[str, Any] = {"enable_thinking": True}
        if self.runtime_conf.get("max_pixels") is not None:
            extra_body["max_pixels"] = self.runtime_conf["max_pixels"]
        if self.runtime_conf.get("min_pixels") is not None:
            extra_body["min_pixels"] = self.runtime_conf["min_pixels"]
        
        prediction = self.openai_chat_completions_create(
            model=self.model_name,
            messages=messages,
            retry_times=3,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            top_p=self.top_p,
            extra_body=extra_body,
        )

        if prediction is None:
            raise ValueError("Planner LLM failed")
        logger.info(f"Raw LLM response:\n{prediction}")

        try:
            parsed = parse_thinkcall_output(prediction)
            thinking = parsed["thinking"]
            tool_name = parsed.get("tool_name", "mobile_use")
            arguments = parsed["arguments"]

            # Normalize coordinates from SCALE_FACTOR to [0, 1]
            for coord_field in ("coordinate", "start_coordinate", "end_coordinate"):
                if coord_field in arguments:
                    coords = arguments[coord_field]
                    if len(coords) == 2:
                        point_x, point_y = coords
                    elif len(coords) == 4:
                        x1, y1, x2, y2 = coords
                        point_x = (x1 + x2) / 2
                        point_y = (y1 + y2) / 2
                    else:
                        raise ValueError(f"Invalid coordinate length: {len(coords)}")
                    arguments[coord_field] = [point_x / SCALE_FACTOR, point_y / SCALE_FACTOR]

            logger.info(f"Parsed thinking: {thinking}")
            logger.info(f"Parsed tool_name: {tool_name}")
            logger.info(f"Parsed action: {arguments}")
        except Exception as e:
            logger.error(f"Error parsing LLM response: {e}")
            traceback.print_exc()
            return "Parsing error", JSONAction(action_type=UNKNOWN, text=str(e))

        self.history_responses.append({"role": "assistant", "content": prediction})
        json_action = self._convert_to_json_action(tool_name, arguments, obs_image)
        return prediction, json_action

    def _get_image_size(self, obs_image: Any) -> tuple[int, int]:
        assert isinstance(obs_image, Image.Image)
        return obs_image.size

    def _normalize_coord_to_pixel(self, coord: list[float], obs_image: Any) -> tuple[int, int]:
        width, height = self._get_image_size(obs_image)
        return int(coord[0] * width), int(coord[1] * height)

    def _convert_to_json_action(
        self, tool_name: str, action_json: dict, obs_image: Any
    ) -> JSONAction:
        if tool_name != "mobile_use":
            return JSONAction(
                action_type=MCP,
                action_name=tool_name,
                action_json=action_json,
            )

        action_type = action_json.get("action_type", action_json.get("action", UNKNOWN))

        if action_type in ("click", "long_press", "double_click"):
            coordinate = action_json.get("coordinate")
            if not coordinate:
                raise ValueError(f"Missing coordinate for {action_type}")
            x, y = self._normalize_coord_to_pixel(coordinate, obs_image)
            type_map = {"click": CLICK, "long_press": LONG_PRESS, "double_click": DOUBLE_TAP}
            return JSONAction(action_type=type_map[action_type], x=x, y=y)

        if action_type == "drag":
            start_coord = action_json.get("start_coordinate", [0, 0])
            end_coord = action_json.get("end_coordinate", [0, 0])
            start_x, start_y = self._normalize_coord_to_pixel(start_coord, obs_image)
            end_x, end_y = self._normalize_coord_to_pixel(end_coord, obs_image)
            return JSONAction(
                action_type=DRAG,
                start_x=start_x,
                start_y=start_y,
                end_x=end_x,
                end_y=end_y,
            )

        if action_type == "system_button":
            button = action_json.get("button", "").lower()
            button_map = {"back": NAVIGATE_BACK, "home": NAVIGATE_HOME, "enter": KEYBOARD_ENTER}
            if button in button_map:
                return JSONAction(action_type=button_map[button])
            return JSONAction(action_type=UNKNOWN, text=f"Unknown button: {button}")

        if action_type == "type":
            return JSONAction(action_type=INPUT_TEXT, text=action_json.get("text", ""))

        if action_type == "open":
            return JSONAction(action_type=OPEN_APP, app_name=action_json.get("text", ""))

        if action_type == "terminate":
            answer = action_json.get("answer", "")
            status = action_json.get("status", "success")
            if answer:
                return JSONAction(action_type=ANSWER, text=answer)
            return JSONAction(action_type=FINISHED, status=status)

        if action_type == "ask_user":
            return JSONAction(action_type=ASK_USER, text=action_json.get("text", ""))

        if action_type == "wait":
            return JSONAction(action_type=WAIT)

        return JSONAction(action_type=UNKNOWN, text=f"Unknown action: {action_type}")

    def reset(self) -> None:
        """Reset the agent for the next task."""
        self.history_images = []
        self.history_responses = []
        logger.debug("Thinkcall agent reset completed")
