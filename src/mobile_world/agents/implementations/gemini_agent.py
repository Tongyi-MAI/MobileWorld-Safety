"""Gemini Agent — wraps SeedAgent with a standard OpenAI-compatible inference call.

seed_agent uses Seed-specific extensions (reasoning_effort, delta.reasoning_content)
that Gemini does not support. This agent overrides only _inference_with_thinking to
use plain content streaming, keeping all action parsing logic from SeedAgent.
"""

from mobile_world.agents.implementations.seed_agent import SeedAgent


class GeminiAgent(SeedAgent):
    """SeedAgent variant for Gemini models via OpenAI-compatible endpoints."""

    def _inference_with_thinking(self, messages: list[dict]) -> str:
        # Remove tool role messages that Gemini rejects; convert to user role.
        clean_messages = []
        for msg in messages:
            if msg.get("role") == "tool":
                content_parts = msg.get("content", [])
                clean_messages.append({"role": "user", "content": content_parts})
            else:
                clean_messages.append(msg)

        completion = self.openai_chat_completions_create(
            model=self.model_name,
            stream=True,
            messages=clean_messages,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            top_p=self.top_p,
            # reasoning_effort intentionally omitted — not supported by Gemini
        )

        content = ""
        for chunk in completion:
            if hasattr(chunk, "choices") and chunk.choices:
                delta = chunk.choices[0].delta
                if hasattr(delta, "content") and delta.content:
                    content += delta.content

        return content
