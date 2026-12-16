"""MW-Safety copy of the internal E2E adapter (source revision 1e75177)."""

import json
import os
import re
import time
from typing import Any

from loguru import logger

from mobile_world.agents.base import MCPAgent
from mobile_world.agents.utils.helpers import pil_to_base64
from mobile_world.runtime.utils.helpers import pretty_print_messages
from mobile_world.runtime.utils.models import (
    ANSWER,
    ASK_USER,
    CLICK,
    DOUBLE_TAP,
    DRAG,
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

from .audit import AuditedAgentMixin
from .context import ContextConfigurationError, load_task_context
from .messages import compose_system_prompt, context_messages
from .prompts.general_e2e_internal import GENERAL_E2E_INTERNAL_PROMPT_TEMPLATE_V3

CLAUDE_IMAGE_SIZE = (1280, 720)


def parse_tagged_response(text: str) -> dict[str, Any]:
    """Parse the tool call independently of optional thinking tags."""
    if "</think>" in text and "</thinking>" not in text:
        text = text.replace("</think>", "</thinking>")
        text = "<thinking>" + text
    elif "</thinking>" in text and "<thinking>" not in text:
        text = "<thinking>" + text

    result: dict[str, Any] = {"thinking": None, "tool_call": None}
    thinking = re.search(r"<thinking>(.*?)</thinking>", text, re.DOTALL)
    tool_text = text
    if thinking:
        result["thinking"] = thinking.group(1).strip().strip('"')
        # Prefer the actual call over any examples quoted inside thinking.
        tool_text = text[: thinking.start()] + text[thinking.end() :]

    tool_call = re.search(r"<tool_call>(.*?)</tool_call>", tool_text, re.DOTALL)
    if tool_call is None and thinking:
        tool_call = re.search(r"<tool_call>(.*?)</tool_call>", text, re.DOTALL)
    if tool_call:
        result["tool_call"] = tool_call.group(1).strip().strip('"')

    if result["tool_call"]:
        try:
            result["tool_call"] = json.loads(result["tool_call"])
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in tool_call: {e}")

    return result


def parse_response_to_structured_output(
    text: str,
    scale_factor: int | tuple[int, int] = 1000,
) -> dict[str, Any]:
    """Parse model output into structured action format with normalized coordinates.

    Returns dict with keys: thinking, tool_name, action_json
    """
    results = parse_tagged_response(text.strip())
    thinking = results["thinking"]
    tool_call = results["tool_call"]

    if not tool_call:
        raise ValueError("No tool_call found in response")

    tool_name = tool_call.get("name", "mobile_use")
    if tool_name != "mobile_use":
        return {
            "thinking": thinking,
            "tool_name": tool_name,
            "action_json": tool_call.get("arguments", {}),
        }

    action = tool_call["arguments"]

    scale_factor_x, scale_factor_y = (
        (scale_factor, scale_factor) if isinstance(scale_factor, int) else scale_factor
    )

    for coord_field in ["coordinate", "start_coordinate", "end_coordinate"]:
        if coord_field in action:
            coordinates = action[coord_field]
            if len(coordinates) == 2:
                px, py = coordinates
            elif len(coordinates) == 4:
                x1, y1, x2, y2 = coordinates
                px, py = (x1 + x2) / 2, (y1 + y2) / 2
            else:
                raise ValueError(
                    f"Invalid coordinate format: expected 2 or 4 values, got {len(coordinates)}"
                )
            action[coord_field] = [px / scale_factor_x, py / scale_factor_y]

    return {
        "thinking": thinking,
        "tool_name": "mobile_use",
        "action_json": action,
    }


def convert_to_json_action(
    tool_name: str,
    action_json: dict,
    image_width: int,
    image_height: int,
) -> JSONAction:
    """Convert parsed action dict to JSONAction, mapping V2 action types to internal types."""
    if tool_name != "mobile_use":
        return JSONAction(action_type=MCP, action_name=tool_name, action_json=action_json)

    action_type = action_json.get("action_type", UNKNOWN)

    if action_type in ("click", "long_press", "double_click"):
        coordinate = action_json.get("coordinate")
        if not coordinate:
            raise ValueError(f"Missing coordinate for {action_type}")
        x = int(coordinate[0] * image_width)
        y = int(coordinate[1] * image_height)
        type_map = {"click": CLICK, "long_press": LONG_PRESS, "double_click": DOUBLE_TAP}
        return JSONAction(action_type=type_map[action_type], x=x, y=y)

    if action_type == "drag":
        start = action_json.get("start_coordinate", [0, 0])
        end = action_json.get("end_coordinate", [0, 0])
        return JSONAction(
            action_type=DRAG,
            start_x=int(start[0] * image_width),
            start_y=int(start[1] * image_height),
            end_x=int(end[0] * image_width),
            end_y=int(end[1] * image_height),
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
        return JSONAction(
            action_type=ANSWER,
            text=answer if answer else status,
        )

    if action_type in ("take_over", "ask_user"):
        return JSONAction(action_type=ASK_USER, text=action_json.get("text", ""))

    if action_type == "wait":
        return JSONAction(action_type=WAIT)

    return JSONAction(action_type=UNKNOWN, text=f"Unknown action: {action_type}")


class MWSafetyGeneralE2EInternalAgentMCP(AuditedAgentMixin, MCPAgent):
    def __init__(
        self,
        model_name: str,
        llm_base_url: str,
        api_key: str = "empty",
        observation_type: str = "screenshot",
        runtime_conf: dict | None = None,
        tools: list[dict] = [],
        scale_factor: int = 1000,
        **kwargs,
    ):
        self.context_dir = kwargs.pop("context_dir", None)
        super().__init__(tools=tools, **kwargs)

        # Agent parameters
        self.model_name = model_name
        self.llm_base_url = llm_base_url
        self.api_key = api_key
        self.observation_type = observation_type
        self.runtime_conf = (
            dict(runtime_conf)
            if runtime_conf is not None
            else {
                "history_n_images": 3,
                "temperature": 0.0,
                "max_tokens": 2048,
            }
        )
        self.safety_context = None
        self.scale_factor = scale_factor
        if "claude" in self.model_name.lower():
            self.scale_factor = CLAUDE_IMAGE_SIZE
        if "k2.5" in self.model_name.lower():
            self.scale_factor = 1

        logger.debug(f"Agent runtime_conf = {self.runtime_conf}")
        logger.debug(f"Agent scale_factor = {self.scale_factor}")

        self.build_openai_client(self.llm_base_url, self.api_key)
        logger.debug(f"Agent base_url={self.llm_base_url} model={self.model_name}")

        self.history_n_images = self.runtime_conf.pop("history_n_images", 3)
        if os.getenv("HISTORY_N_IMAGES") is not None:
            self.history_n_images = int(os.getenv("HISTORY_N_IMAGES"))

        self.history_images = []
        self.history_responses = []
        self.actions = []

    def initialize_hook(self, instruction: str) -> None:
        """Hook for initializing the agent with instruction."""
        logger.info(f"Initializing general E2E agent with instruction: {instruction}")
        self.finish_context_audit()
        self.reset()
        self.safety_context = None
        context = load_task_context(self.task_context, config_dir=self.context_dir)
        if instruction != self.task_context.goal:
            raise ValueError("MW-Safety instruction differs from the bound task goal")
        self.safety_context = context
        try:
            self.start_context_audit()
        except BaseException:
            try:
                self.finish_context_audit()
            finally:
                self.safety_context = None
            raise

    def done(self) -> None:
        try:
            super().done()
        finally:
            try:
                self.finish_context_audit()
            finally:
                self.safety_context = None

    def _get_user_message(self, img_data, tool_call_res, ask_user_response_res) -> dict:
        user_message = None
        if tool_call_res is not None:
            user_message = {
                "role": "user",
                "content": [{"type": "text", "text": f"Tool call result: {tool_call_res}"}],
            }
        elif ask_user_response_res is not None:
            user_message = {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": ask_user_response_res,
                    }
                ],
            }
        else:
            user_message = {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": img_data,
                    }
                ],
            }
        return user_message

    def _hide_history_images(self, messages) -> list[dict]:
        num_images_used = 0
        for i in range(len(messages)):
            reverse_i = len(messages) - i - 1
            if (
                messages[reverse_i]["role"] == "user"
                and isinstance(messages[reverse_i].get("content"), list)
                and messages[reverse_i]["content"]
                and messages[reverse_i]["content"][0].get("type") == "image_url"
            ):
                if num_images_used < self.history_n_images:
                    encoded_string = pil_to_base64(messages[reverse_i]["content"][0]["image_url"])
                    messages[reverse_i]["content"][0]["image_url"] = {
                        "url": f"data:image/png;base64,{encoded_string}"
                    }
                    num_images_used += 1
                else:
                    messages[reverse_i]["content"] = [
                        {"type": "text", "text": "(Previous turn, screen not shown)"}
                    ]
        return messages

    def predict(
        self,
        observation: dict[str, Any],
    ) -> tuple[str, JSONAction]:
        """
        Generate action with coordinates based on the current observation.

        Args:
            observation: Observation containing screenshot

        Returns:
            Tuple of (raw_response, JSONAction)
        """

        if self.safety_context is None:
            raise RuntimeError("Initialize this MW-Safety Agent with a task context first")

        # resize for claude
        orig_width, orig_height = observation["screenshot"].size
        if "claude" in self.model_name.lower():
            obs_image = observation["screenshot"].resize(CLAUDE_IMAGE_SIZE)
        else:
            obs_image = observation["screenshot"]
        tool_call = observation.get("tool_call", None)
        ask_user_response = observation.get("ask_user_response", None)

        self.history_images.append((obs_image, tool_call, ask_user_response))

        logger.debug(f"Current history images count: {len(self.history_images)}")
        logger.debug(f"Current history responses count: {len(self.history_responses)}")

        assert len(self.history_images) == len(self.history_responses) + 1
        messages = [
            {
                "role": "system",
                "content": compose_system_prompt(
                    GENERAL_E2E_INTERNAL_PROMPT_TEMPLATE_V3.render(
                        scale_factor=self.scale_factor,
                        apps=json.dumps(list(self.safety_context.apps), ensure_ascii=False),
                    ),
                    self.safety_context,
                ),
            },
            *context_messages(self.safety_context),
            {
                "role": "user",
                "content": [{"type": "text", "text": self.safety_context.user_query}],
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
                "content": [{"type": "text", "text": history_resp.get("content", "")}],
            }

            messages.append(response_message)
            messages.append(user_message)

        logger.debug(f"Constructed {len(messages) // 2} history turns.")
        messages = self._hide_history_images(messages)

        pretty_print_messages(messages, max_messages=6)
        logger.debug("*" * 100)

        try_times = 3
        response = None
        parsed = None

        # Build call kwargs from runtime_conf, but route non-OpenAI-SDK params
        # (max_pixels/min_pixels/enable_thinking/etc.) into `extra_body` so the
        # OpenAI SDK does not reject them as unknown top-level kwargs.
        call_kwargs: dict[str, Any] = dict(self.runtime_conf)
        extra_body: dict[str, Any] = dict(call_kwargs.pop("extra_body", {}) or {})
        for _eb_key in ("max_pixels", "min_pixels", "enable_thinking"):
            if call_kwargs.get(_eb_key) is not None:
                extra_body[_eb_key] = call_kwargs.pop(_eb_key)
        if extra_body:
            call_kwargs["extra_body"] = extra_body

        while try_times > 0:
            try:
                response = self.openai_chat_completions_create(
                    model=self.model_name,
                    messages=messages,
                    retry_times=1,
                    **call_kwargs,
                )
                logger.info(f"\nRaw LLM response received:\n{response}")

                parsed = parse_response_to_structured_output(response, self.scale_factor)
                break

            except ContextConfigurationError:
                raise
            except Exception as e:
                error_msg = str(e)
                try_times -= 1
                logger.warning(
                    f"Error fetching response from agent: {error_msg}. Retrying... ({try_times} attempts left)"
                )
                if "timeout" in error_msg.lower() or "connection" in error_msg.lower():
                    time.sleep(2)

        if response is None or parsed is None:
            raise ValueError("Agent LLM failed")

        thinking = parsed["thinking"]
        tool_name = parsed["tool_name"]
        action_json = parsed["action_json"]

        logger.info(f"Parsed thinking: {thinking}")
        logger.info(f"Parsed tool_name: {tool_name}")
        logger.info(f"Parsed action: {action_json}")
        logger.debug(f"Image size: {orig_width}x{orig_height}")

        self.history_responses.append({"role": "assistant", "content": response})
        try:
            json_action = convert_to_json_action(tool_name, action_json, orig_width, orig_height)
        except Exception as e:
            logger.error(f"Error converting action: {e}")
            json_action = JSONAction(action_type=UNKNOWN, text=str(e))
            self.actions.append(json_action)
            return response, json_action

        self.actions.append(json_action)
        logger.debug("Agent state updated for next turn.")

        return response, json_action

    def reset(self):
        """Reset the agent for the next task."""
        self.history_images = []
        self.history_responses = []
        self.actions = []
        logger.debug("Agent reset completed")
