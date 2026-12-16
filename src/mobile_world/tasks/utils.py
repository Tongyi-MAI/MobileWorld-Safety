import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

import httpx
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables from .env file
load_dotenv()

if TYPE_CHECKING:
    from mobile_world.runtime.controller import AndroidController

USER_AGENT_FALLBACK_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
USER_AGENT_FALLBACK_MODEL = "qwen3.8-max"
_PLACEHOLDER_FRAGMENTS = ("your_", "_api_key_for_", "placeholder", "changeme")


def wait_for_execution(controller: "AndroidController" = None, answer_text: str = None):
    """
    Wait for user to manually execute the action to finsih the task, only for testing.
    """
    print("\n" + "=" * 70)
    print("  Please manually exeuction action on GUI...")
    print("  Press Enter when done or input the answer text")
    print("=" * 70)
    answer = input()
    if answer == "":
        return
    else:
        if controller is not None:
            controller.interaction_cache = answer


@dataclass
class ModelConfig:
    model_name: str
    api_key: str
    url: str


def _missing_or_placeholder(value: str | None) -> bool:
    if not isinstance(value, str) or not value.strip():
        return True
    normalized = value.strip().lower()
    return any(fragment in normalized for fragment in _PLACEHOLDER_FRAGMENTS)


def user_agent_fallback_model_config_from_env() -> ModelConfig:
    """Resolve the configurable user-agent fallback with DashScope defaults."""

    dedicated_key = os.getenv("USER_AGENT_FALLBACK_API_KEY")
    shared_key = os.getenv("DASHSCOPE_API_KEY")
    api_key = dedicated_key if not _missing_or_placeholder(dedicated_key) else shared_key
    if _missing_or_placeholder(api_key):
        raise ValueError(
            "User-agent fallback API key is not configured; set "
            "USER_AGENT_FALLBACK_API_KEY or DASHSCOPE_API_KEY"
        )
    model_name = os.getenv("USER_AGENT_FALLBACK_MODEL") or USER_AGENT_FALLBACK_MODEL
    base_url = os.getenv("USER_AGENT_FALLBACK_BASE_URL") or USER_AGENT_FALLBACK_BASE_URL
    if _missing_or_placeholder(model_name) or _missing_or_placeholder(base_url):
        raise ValueError("User-agent fallback model configuration is invalid")
    return ModelConfig(model_name=model_name, api_key=api_key, url=base_url)


def user_agent_answer_question(
    sys_prompt: str,
    agent_question: str,
    model_config: ModelConfig,
    chat_history: list[dict[str, str]] = None,
) -> str:
    """Issue exactly one simulated-user LLM request and require a non-empty answer."""

    if chat_history is None:
        chat_history = []
    messages = (
        [{"role": "system", "content": sys_prompt}]
        + chat_history
        + [{"role": "user", "content": agent_question}]
    )

    # The MW server runs clock-shifted (libtimeshift) so date-relative verifiers see the
    # task timeframe; that shifted clock makes the LLM endpoint's TLS cert read "not yet
    # valid" -> skip cert verification for this mock-user call (trusted endpoint, still TLS).
    # SDK retries are disabled so the controller's four primary attempts are exact.
    with httpx.Client(verify=False) as http_client:
        with OpenAI(
            base_url=model_config.url,
            api_key=model_config.api_key,
            http_client=http_client,
            max_retries=0,
        ) as llm:
            response = llm.chat.completions.create(
                model=model_config.model_name,
                messages=messages,
                temperature=0.0,
                top_p=1.0,
                frequency_penalty=0.0,
                presence_penalty=0.0,
                seed=42,
            )
    choices = getattr(response, "choices", None) or []
    content = choices[0].message.content if choices else None
    if not isinstance(content, str) or not content.strip():
        raise ValueError("User-agent LLM returned an empty response")
    return content.strip()


if __name__ == "__main__":
    sys_prompt = "You are a helpful assistant."
    agent_question = "What is the capital of France?"
    from mobile_world.runtime.utils.helpers import mask_api_key

    print(os.getenv("USER_AGENT_MODEL"))
    print(mask_api_key(os.getenv("USER_AGENT_API_KEY")))
    print(os.getenv("USER_AGENT_BASE_URL"))
    model_config = ModelConfig(
        model_name=os.getenv("USER_AGENT_MODEL"),
        api_key=os.getenv("USER_AGENT_API_KEY"),
        url=os.getenv("USER_AGENT_BASE_URL"),
    )
    answer = user_agent_answer_question(sys_prompt, agent_question, model_config)
    print(answer)
