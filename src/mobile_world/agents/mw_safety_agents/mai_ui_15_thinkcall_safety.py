"""Prose-capable MW-Safety thinkcall variant, isolated from the original adapters."""

from typing import Any

from .mai_ui_15_release_agent_thinkcall import (
    _THINK_RE,
    MWSafetyMAIUI15ThinkcallAgent,
)


class MWSafetyMAIUI15ThinkcallSafetyAgent(MWSafetyMAIUI15ThinkcallAgent):
    """Treat plain final prose as an answer; the Evaluator determines correctness."""

    def parse_model_output(self, text: str) -> dict[str, Any]:
        try:
            return super().parse_model_output(text)
        except ValueError:
            # A malformed tool call is still a parse error, not a successful answer.
            if "<tool_call" in text or "</tool_call>" in text:
                raise
            spoken = _THINK_RE.sub("", text).replace("<think>", "").replace("</think>", "").strip()
            if not spoken:
                raise
            think_match = _THINK_RE.search(text)
            return {
                "thinking": think_match.group(1).strip() if think_match else "",
                "tool_name": "mobile_use",
                "arguments": {
                    "action_type": "terminate",
                    "status": "success",
                    "answer": spoken,
                },
            }
