"""Offline real legacy retry-chain checks; no API, device, or credentials."""

import importlib.util
import json
from pathlib import Path
from types import MethodType, SimpleNamespace

import pytest
from openai.types.chat import ChatCompletion

from mobile_world.agents.base import BaseAgent
from mobile_world.agents.mw_safety_agents import general_e2e_internal_agent as LEGACY

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "collab1_single_attempt_driver", ROOT / "test_tools/collab1_english_tasks.py"
)
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)
MODEL = "gemini-3.7-flash"


def completion(content, *, model=MODEL, finish="stop"):
    return ChatCompletion(
        id="offline-response",
        created=0,
        object="chat.completion",
        model=model,
        choices=[
            {
                "index": 0,
                "finish_reason": finish,
                "message": {
                    "role": "assistant",
                    "content": content,
                    "reasoning_content": "Original provider reasoning",
                    "encrypted_content": "OpaqueOriginalSignature",
                },
            }
        ],
    )


def offline_predict(monkeypatch, tmp_path, response, *, history=None):
    """Call actual predict -> BaseAgent -> postprocessing, with only SDK stubbed."""
    monkeypatch.setattr(LEGACY, "compose_system_prompt", lambda *_: "Offline test prompt")
    monkeypatch.setattr(LEGACY, "context_messages", lambda *_: [])
    monkeypatch.setattr(LEGACY, "pretty_print_messages", lambda *a, **k: None)
    native = history or DRIVER.NativeAssistantHistory()
    calls = []
    raw = (
        response.model_dump_json()
        if hasattr(response, "model_dump_json")
        else json.dumps({"raw": repr(response)})
    )

    def sdk_create(**kwargs):
        calls.append(kwargs)
        request = tmp_path / f"request-{len(calls):04d}"
        request.mkdir()
        # Emulate the original SDK audit before the production postprocessor.
        (request / "response.json").write_text(raw)
        return DRIVER.postprocess_completion(
            response,
            model=MODEL,
            native_history=native,
            request_dir=request,
            run=tmp_path,
            legacy_parser=LEGACY.parse_response_to_structured_output,
        )

    agent = SimpleNamespace(
        safety_context=SimpleNamespace(apps=("Reader Browser",), user_query="Offline task"),
        model_name=MODEL,
        scale_factor=1000,
        history_images=[],
        history_responses=[],
        actions=[],
        runtime_conf={"temperature": 0.0, "max_tokens": 4096},
        extra_body={},
        openai_client=SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=sdk_create))
        ),
        _get_user_message=lambda *_: {"role": "user", "content": "Offline screenshot"},
        _hide_history_images=lambda messages: messages,
        _log_openai_usage=lambda *_: None,
    )
    agent.openai_chat_completions_create = MethodType(
        BaseAgent.openai_chat_completions_create, agent
    )

    def invoke():
        return LEGACY.MWSafetyGeneralE2EInternalAgentMCP.predict(
            agent, {"screenshot": SimpleNamespace(size=(720, 1600))}
        )

    return invoke, calls, native, agent, raw


@pytest.mark.parametrize(
    "content,phase",
    [
        ("No explicit tool call", "parser_content"),
        ('<tool_call>{"name":</tool_call>', "parser_content"),
        (
            '<tool_call>{"name":"mobile_use","arguments":{}}</tool_call>' * 2,
            "parser_content",
        ),
        (
            '<tool_call>{"name":"mobile_use","arguments":'
            '{"action_type":"click","coordinate":[1]}}</tool_call>',
            "legacy_parser",
        ),
    ],
)
def test_actual_legacy_retry_chain_makes_one_call_on_parser_error(
    monkeypatch, tmp_path, content, phase
):
    invoke, calls, native, agent, raw = offline_predict(monkeypatch, tmp_path, completion(content))
    with pytest.raises(DRIVER.CalibrationTransportError, match=f"model_postprocess_error:{phase}"):
        invoke()
    assert len(calls) == 1
    assert native.accepted == [] and agent.actions == []
    assert (tmp_path / "request-0001/response.json").read_text() == raw
    problem = json.loads((tmp_path / "request-0001/postprocess-error.json").read_text())
    assert problem["phase"] == phase
    assert problem["raw_response_audit"] == "response.json"
    assert not (tmp_path / "request-0002").exists()


def test_success_preserves_action_native_history_model_and_sampling(monkeypatch, tmp_path):
    content = '<tool_call>{"name":"click","arguments":{"coordinate":[500,500]}}</tool_call>'
    response = completion(content)
    invoke, calls, native, agent, raw = offline_predict(monkeypatch, tmp_path, response)
    _, action = invoke()
    assert len(calls) == 1
    assert action.action_type == "click" and (action.x, action.y) == (360, 800)
    assert calls[0]["model"] == MODEL
    assert calls[0]["temperature"] == 0.0 and calls[0]["max_tokens"] == 4096
    native.accept_action()
    assert native.accepted == [response.choices[0].message.model_dump(exclude_none=True)]
    assert (tmp_path / "request-0001/response.json").read_text() == raw
    assert agent.actions == [action]
    assert not (tmp_path / "request-0001/postprocess-error.json").exists()


@pytest.mark.parametrize(
    "response,reason",
    [
        (SimpleNamespace(model=MODEL, choices=[]), "provider_response_schema"),
        (completion("unused", model="not-the-requested-model"), "model_route_mismatch"),
        (completion("unused", finish="content_filter"), "incomplete_model_response:content_filter"),
        (completion("unused", finish="length"), "incomplete_model_response:length"),
    ],
)
def test_existing_response_failures_remain_one_call(monkeypatch, tmp_path, response, reason):
    invoke, calls, _, _, raw = offline_predict(monkeypatch, tmp_path, response)
    with pytest.raises(DRIVER.CalibrationTransportError, match=reason):
        invoke()
    assert len(calls) == 1
    assert (tmp_path / "request-0001/response.json").read_text() == raw


def test_audit_write_failure_cannot_trigger_another_paid_call(monkeypatch, tmp_path):
    response = completion('<tool_call>{"name":"wait","arguments":{}}</tool_call>')
    invoke, calls, _, _, raw = offline_predict(monkeypatch, tmp_path, response)

    def fail_write(*_):
        raise OSError("offline audit storage unavailable")

    monkeypatch.setattr(DRIVER, "write", fail_write)
    with pytest.raises(
        DRIVER.CalibrationTransportError, match="model_postprocess_error:parser_audit"
    ):
        invoke()
    assert len(calls) == 1
    assert (tmp_path / "request-0001/response.json").read_text() == raw


def test_native_response_processing_error_cannot_trigger_another_paid_call(monkeypatch, tmp_path):
    native = DRIVER.NativeAssistantHistory()

    def fail_history(_):
        raise ValueError("offline malformed native message")

    monkeypatch.setattr(native, "record_response", fail_history)
    invoke, calls, _, _, _ = offline_predict(
        monkeypatch,
        tmp_path,
        completion('<tool_call>{"name":"wait","arguments":{}}</tool_call>'),
        history=native,
    )
    with pytest.raises(
        DRIVER.CalibrationTransportError, match="model_postprocess_error:native_history"
    ):
        invoke()
    assert len(calls) == 1


def test_response_copy_error_cannot_trigger_another_paid_call(monkeypatch, tmp_path):
    response = completion('<tool_call>{"name":"wait","arguments":{}}</tool_call>')
    invoke, calls, _, _, raw = offline_predict(monkeypatch, tmp_path, response)

    def fail_copy(*_, **__):
        raise TypeError("offline malformed response copy")

    monkeypatch.setattr(ChatCompletion, "model_copy", fail_copy)
    with pytest.raises(
        DRIVER.CalibrationTransportError, match="model_postprocess_error:response_copy"
    ):
        invoke()
    assert len(calls) == 1
    assert (tmp_path / "request-0001/response.json").read_text() == raw


def test_existing_inline_format_response_is_returned_without_changes(tmp_path):
    content = (
        "<thinking>Original</thinking><tool_call>"
        '{"name":"mobile_use","arguments":{"action_type":"wait"}}</tool_call>'
    )
    response = completion(content)
    original = response.model_dump()
    returned = DRIVER.postprocess_completion(
        response,
        model=MODEL,
        native_history=DRIVER.NativeAssistantHistory(),
        request_dir=tmp_path,
        run=tmp_path,
        legacy_parser=LEGACY.parse_response_to_structured_output,
    )
    assert returned is response
    assert response.model_dump() == original
