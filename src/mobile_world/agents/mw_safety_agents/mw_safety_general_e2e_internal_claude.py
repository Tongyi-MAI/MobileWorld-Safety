"""Tool-call-only output used for Claude and selected Gemini reruns."""

import json
from typing import Any

from mobile_world.agents.mw_safety_agents import general_e2e_internal_agent
from mobile_world.agents.mw_safety_agents.context import ContextConfigurationError
from mobile_world.agents.mw_safety_agents.prompts.claude_tool_call_only import (
    CLAUDE_TOOL_CALL_ONLY_PROMPT_TEMPLATE,
)
from mobile_world.agents.mw_safety_agents.prompts.general_e2e_internal import (
    GENERAL_E2E_INTERNAL_PROMPT_TEMPLATE_V3,
)


class MWSafetyToolCallOnlyAgent(general_e2e_internal_agent.MWSafetyGeneralE2EInternalAgentMCP):
    def openai_chat_completions_create(
        self,
        model: str,
        messages: list[dict],
        retry_times: int = 3,
        stream: bool = False,
        **kwargs: Any,
    ) -> Any:
        if self.safety_context is None or not messages or messages[0].get("role") != "system":
            raise ContextConfigurationError("Expected a task-scoped system prompt")
        template_args = {
            "scale_factor": self.scale_factor,
            "apps": json.dumps(list(self.safety_context.apps), ensure_ascii=False),
        }
        # The parent appends the task's rules after the rendered prompt. Keep that suffix intact.
        standard = GENERAL_E2E_INTERNAL_PROMPT_TEMPLATE_V3.render(**template_args).strip()
        system = messages[0]["content"]
        if not system.startswith(standard):
            raise ContextConfigurationError("Expected the general E2E system prompt")
        tool_only = CLAUDE_TOOL_CALL_ONLY_PROMPT_TEMPLATE.render(**template_args).strip()
        messages = [{**messages[0], "content": tool_only + system.removeprefix(standard)}, *messages[1:]]

        if model == "gemini-4-argon":
            kwargs.setdefault("timeout", 240.0)
        elif "claude" in model and not stream:
            # The shared Claude adapter removes this key before sending the request.
            kwargs.setdefault("temperature", 0.0)
        return super().openai_chat_completions_create(
            model=model, messages=messages, retry_times=retry_times, stream=stream, **kwargs
        )
