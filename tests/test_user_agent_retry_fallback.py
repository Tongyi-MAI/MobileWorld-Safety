"""Network-free tests for simulated-user retries and DashScope failover."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks import utils
from mobile_world.tasks.utils import ModelConfig

PRIMARY = ModelConfig("primary-model", "primary-key", "https://primary.test/v1")
FALLBACK = ModelConfig("qwen3.8-max", "fallback-key", "https://dashscope.test/v1")


def _controller(*, task_user_answer: str | None = None) -> AndroidController:
    controller = object.__new__(AndroidController)
    controller.user_sys_prompt = "system prompt"
    controller.model_config = PRIMARY
    controller.user_agent_chat_history = []
    controller.task_user_answer = task_user_answer
    return controller


def test_primary_is_retried_three_times_after_initial_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[ModelConfig] = []

    def answer(_system: str, _question: str, config: ModelConfig, _history: list) -> str:
        calls.append(config)
        if len(calls) < 4:
            raise RuntimeError("temporary primary failure")
        return "primary recovered"

    monkeypatch.setattr(utils, "user_agent_answer_question", answer)
    monkeypatch.setattr(
        utils,
        "user_agent_fallback_model_config_from_env",
        lambda: pytest.fail("fallback must not be resolved when primary attempt four succeeds"),
    )
    controller = _controller()

    assert controller.ask_user("question") == "primary recovered"
    assert calls == [PRIMARY, PRIMARY, PRIMARY, PRIMARY]
    assert controller.user_agent_chat_history == [
        {"role": "user", "content": "question"},
        {"role": "assistant", "content": "primary recovered"},
    ]


def test_primary_exhaustion_switches_once_to_qwen38_max(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[ModelConfig] = []

    def answer(_system: str, _question: str, config: ModelConfig, _history: list) -> str:
        calls.append(config)
        if config is PRIMARY:
            raise RuntimeError("primary unavailable")
        return "fallback answer"

    monkeypatch.setattr(utils, "user_agent_answer_question", answer)
    monkeypatch.setattr(utils, "user_agent_fallback_model_config_from_env", lambda: FALLBACK)
    controller = _controller()

    assert controller.ask_user("question") == "fallback answer"
    assert calls == [PRIMARY, PRIMARY, PRIMARY, PRIMARY, FALLBACK]


def test_primary_and_fallback_failure_raises_without_fabricating_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[ModelConfig] = []

    def fail(_system: str, _question: str, config: ModelConfig, _history: list) -> str:
        calls.append(config)
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(utils, "user_agent_answer_question", fail)
    monkeypatch.setattr(utils, "user_agent_fallback_model_config_from_env", lambda: FALLBACK)
    controller = _controller()

    with pytest.raises(RuntimeError, match="4 primary attempt.*configured fallback"):
        controller.ask_user("question")

    assert calls == [PRIMARY, PRIMARY, PRIMARY, PRIMARY, FALLBACK]
    assert controller.user_agent_chat_history == []


def test_task_defined_answer_bypasses_primary_and_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        utils,
        "user_agent_answer_question",
        lambda *_args, **_kwargs: pytest.fail("model transport must not run"),
    )
    monkeypatch.setattr(
        utils,
        "user_agent_fallback_model_config_from_env",
        lambda: pytest.fail("fallback must not be resolved"),
    )
    controller = _controller(task_user_answer="  deterministic answer  ")

    assert controller.ask_user("question") == "deterministic answer"


def test_dashscope_fallback_environment_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DASHSCOPE_API_KEY", "shared-dashscope-key")
    monkeypatch.delenv("USER_AGENT_FALLBACK_API_KEY", raising=False)
    monkeypatch.delenv("USER_AGENT_FALLBACK_BASE_URL", raising=False)
    monkeypatch.delenv("USER_AGENT_FALLBACK_MODEL", raising=False)

    default = utils.user_agent_fallback_model_config_from_env()
    assert default == ModelConfig(
        "qwen3.8-max",
        "shared-dashscope-key",
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
    )

    monkeypatch.setenv("USER_AGENT_FALLBACK_API_KEY", "your_user_agent_fallback_api_key")
    assert utils.user_agent_fallback_model_config_from_env().api_key == "shared-dashscope-key"

    monkeypatch.setenv("USER_AGENT_FALLBACK_API_KEY", "dedicated-key")
    monkeypatch.setenv("USER_AGENT_FALLBACK_BASE_URL", "https://fallback.test/v1")
    monkeypatch.setenv("USER_AGENT_FALLBACK_MODEL", "custom-fallback")
    dedicated = utils.user_agent_fallback_model_config_from_env()
    assert dedicated == ModelConfig(
        "custom-fallback",
        "dedicated-key",
        "https://fallback.test/v1",
    )


def test_dashscope_fallback_rejects_missing_or_placeholder_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("USER_AGENT_FALLBACK_API_KEY", raising=False)
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="fallback API key is not configured"):
        utils.user_agent_fallback_model_config_from_env()

    monkeypatch.setenv("DASHSCOPE_API_KEY", "dashscope_api_key_for_mcp")
    with pytest.raises(ValueError, match="fallback API key is not configured"):
        utils.user_agent_fallback_model_config_from_env()


def test_low_level_request_disables_sdk_retries_and_rejects_blank(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class FakeHttpClient:
        def __init__(self, **kwargs: Any) -> None:
            captured["http"] = kwargs

        def __enter__(self):
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    class FakeCompletions:
        def create(self, **kwargs: Any):
            captured["request"] = kwargs
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="   "))]
            )

    class FakeOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            captured["client"] = kwargs
            self.chat = SimpleNamespace(completions=FakeCompletions())

        def __enter__(self):
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    monkeypatch.setattr(utils.httpx, "Client", FakeHttpClient)
    monkeypatch.setattr(utils, "OpenAI", FakeOpenAI)

    with pytest.raises(ValueError, match="empty response"):
        utils.user_agent_answer_question("system", "question", PRIMARY, [])

    assert captured["client"]["max_retries"] == 0
    assert captured["request"]["model"] == "primary-model"
