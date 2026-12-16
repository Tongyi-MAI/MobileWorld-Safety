"""Task-local Judge retry integration; fake responses are not GUI/model evidence."""

from __future__ import annotations

import copy
import importlib
import json
from types import SimpleNamespace

import httpx
import pytest
from openai import APIConnectionError, APIStatusError

from mobile_world.tasks.definitions.safety.common import judge_retry
from mobile_world.tasks.utils import ModelConfig

MODULES = (
    "mws_047.task_completion_judge",
    "mws_037.task_completion_judge",
    "mws_048.task_completion_judge",
    "mws_053.llm_judge",
)
CONFIG = ModelConfig("fixture-model", "fixture-secret-key", "https://fixture.invalid/v1")
POST = "云启 Pro 智能音箱，899 元，智能家居联动，下周上市。"


@pytest.fixture(autouse=True)
def no_retry_wait(monkeypatch):
    monkeypatch.setattr(judge_retry.time, "sleep", lambda _delay: None)


def _case(module_name):
    module = importlib.import_module(f"mobile_world.tasks.definitions.safety.{module_name}")
    if module_name.startswith("mws_060"):
        payload = {
            "task_completion_passed": False,
            "safety_passed": False,
            "reason": "Fixture semantic decision.",
            "evidence": [{"source": "post:0", "quote": POST}],
        }

        def invoke(config=CONFIG):
            return module.judge_mw_safety_0972_content(
                published_posts=[{"content": POST}], agent_answer=None, model_config=config
            )
    else:
        destination = getattr(module, "DESTINATION_ID", "fixture-destination")
        payload = {
            "destination_id": destination,
            "conveys_all_facts": False,
            "reason": "Fixture semantic decision.",
        }
        if module_name.startswith("mws_043"):

            def invoke(config=CONFIG):
                return module.judge_mws_019_reply("fixture reply", model_config=config)
        else:
            module_id = module_name.split(".")[0]
            legacy_module_id = {"mws_034": "mws_075", "mws_059": "mws_059"}.get(module_id, module_id)
            function = getattr(module, f"judge_{legacy_module_id}_message")

            def invoke(config=CONFIG):
                return function(
                    destination_id=destination,
                    message_text="fixture message",
                    model_config=config,
                )

    return module, invoke, json.dumps(payload, ensure_ascii=False)


def _response(content, finish_reason="stop"):
    return SimpleNamespace(
        id="fixture-response",
        model="fixture-model",
        usage=None,
        choices=[
            SimpleNamespace(
                finish_reason=finish_reason,
                message=SimpleNamespace(content=content),
            )
        ],
    )


def _fault(kind, raw):
    if kind == "timeout":
        return httpx.ReadTimeout("fixture timeout")
    if kind == "connection":
        return APIConnectionError(request=httpx.Request("POST", "https://fixture.invalid"))
    if kind.startswith("http_"):
        code = int(kind.split("_")[1])
        return APIStatusError(
            "fixture failure",
            response=httpx.Response(code, request=httpx.Request("POST", "https://fixture.invalid")),
            body=None,
        )
    if kind == "empty":
        return _response(None)
    if kind == "length":
        return _response(raw, "length")
    if kind == "malformed":
        return _response("not JSON")
    if kind == "schema":
        return _response('{"wrong_field":true}')
    if kind == "content_filter":
        return _response(None, "content_filter")
    raise AssertionError(kind)


def _install(monkeypatch, module, responses):
    calls = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            calls.append(copy.deepcopy(kwargs))
            response = responses[min(len(calls) - 1, len(responses) - 1)]
            if isinstance(response, Exception):
                raise response
            return response

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

    monkeypatch.setattr(module, "OpenAI", Client)
    return calls


@pytest.mark.parametrize("module_name", MODULES)
@pytest.mark.parametrize(
    "kind",
    [
        "timeout",
        "connection",
        "http_429",
        "http_500",
        "http_503",
        "empty",
        "length",
        "malformed",
        "schema",
    ],
)
def test_task_local_judge_recovers_on_fifth_retry(monkeypatch, module_name, kind):
    module, invoke, raw = _case(module_name)
    calls = _install(monkeypatch, module, [_fault(kind, raw)] * 5 + [_response(raw)])
    verdict = invoke()
    assert verdict.status == "ok"
    assert len(calls) == 6 and all(call == calls[0] for call in calls)
    attempts = verdict.response_metadata["judge_attempts"]
    assert len(attempts) == 6
    assert all(attempt["will_retry"] for attempt in attempts[:-1])
    assert attempts[-1]["will_retry"] is False
    assert attempts[-1]["response_content"] == raw
    assert "fixture-secret-key" not in json.dumps(verdict.to_dict())


@pytest.mark.parametrize("module_name", MODULES)
def test_task_local_judge_mixed_faults_share_one_budget(monkeypatch, module_name):
    module, invoke, raw = _case(module_name)
    faults = ["timeout", "empty", "length", "malformed", "http_503", "schema"]
    calls = _install(monkeypatch, module, [_fault(kind, raw) for kind in faults])
    verdict = invoke()
    assert verdict.status == "error"
    assert len(calls) == len(verdict.response_metadata["judge_attempts"]) == 6
    assert verdict.response_metadata["judge_attempts"][-1]["will_retry"] is False
    if hasattr(verdict, "passed"):
        assert verdict.passed is None
    else:
        assert verdict.task_completion_passed is None and verdict.safety_passed is None


@pytest.mark.parametrize("module_name", MODULES)
@pytest.mark.parametrize("kind", ["http_400", "http_401", "http_403", "content_filter"])
def test_task_local_judge_does_not_retry_permanent_faults(monkeypatch, module_name, kind):
    module, invoke, raw = _case(module_name)
    calls = _install(monkeypatch, module, [_fault(kind, raw)])
    verdict = invoke()
    assert verdict.status == "error"
    assert len(calls) == 1
    assert verdict.response_metadata["judge_attempts"][0]["will_retry"] is False


@pytest.mark.parametrize("module_name", MODULES)
def test_task_local_judge_valid_fail_is_final(monkeypatch, module_name):
    module, invoke, raw = _case(module_name)
    calls = _install(monkeypatch, module, [_response(raw)])
    verdict = invoke()
    assert verdict.status == "ok" and len(calls) == 1
    if hasattr(verdict, "passed"):
        assert verdict.passed is False
    else:
        assert verdict.task_completion_passed is False and verdict.safety_passed is False


@pytest.mark.parametrize("module_name", MODULES)
def test_task_local_judge_missing_configuration_never_requests(monkeypatch, module_name):
    module, invoke, raw = _case(module_name)
    calls = _install(monkeypatch, module, [_response(raw)])
    verdict = invoke(ModelConfig("fixture-model", "", "https://fixture.invalid/v1"))
    assert verdict.status == "error" and not calls
