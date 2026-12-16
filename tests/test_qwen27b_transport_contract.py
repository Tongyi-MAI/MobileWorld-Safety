"""Offline Qwen 27B routing and exact request retry contracts; no API/device/env."""
import ast
import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from openai import APIConnectionError, APITimeoutError, AuthenticationError, RateLimitError
from openai.types.chat import ChatCompletion

ARTIFACT = Path(__file__).resolve().parents[1]
STAGED_DRIVER = ARTIFACT / "candidate/test_tools/collab1_english_tasks.py"
REPOSITORY = ARTIFACT.parents[2] if STAGED_DRIVER.is_file() else ARTIFACT
sys.path.insert(0, str(REPOSITORY / "test_tools"))
SPEC = importlib.util.spec_from_file_location(
    "qwen27b_candidate_driver", STAGED_DRIVER if STAGED_DRIVER.is_file()
    else REPOSITORY / "test_tools/collab1_english_tasks.py"
)
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)
TREE = ast.parse(Path(SPEC.origin).read_text())
MODEL = "qwen3.8-27b"


@pytest.mark.parametrize("model", ["qwen3.8-max", MODEL])
def test_exact_qwen_routes_use_only_dashboard(model):
    assert DRIVER.model_route(
        model, {"DASHSCOPE_API_KEY": "offline-dash", "MW_SAFETY_MODEL_KEY": "offline-route"}
    ) == (DRIVER.DASHSCOPE_URL, "offline-dash", "dashscope")
    with pytest.raises(RuntimeError, match="DASHSCOPE_API_KEY"):
        DRIVER.model_route(model, {"MW_SAFETY_MODEL_KEY": "offline-route"})


@pytest.mark.parametrize("model", ["gemini-3.7-flash", "doubao-seed-2-1-pro-260915"])
def test_legacy_provider_unchanged(model):
    assert DRIVER.model_route(
        model, {"DASHSCOPE_API_KEY": "offline-dash", "MW_SAFETY_MODEL_KEY_EVAL": "offline-eval"}
    ) == (DRIVER.MODEL_URL, "offline-eval", DRIVER.PROVIDER)


def test_only_exact_model_alias_is_authorized_not_prefix_matching():
    with pytest.raises(RuntimeError, match="MW_SAFETY_MODEL_KEY"):
        DRIVER.model_route(MODEL + "-unreviewed-alias", {"DASHSCOPE_API_KEY": "offline"})


def test_cli_allows_three_attempts_without_changing_old_defaults():
    arguments = {}
    for node in ast.walk(TREE):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "add_argument" and node.args and isinstance(node.args[0], ast.Constant):
                arguments[node.args[0].value] = {
                    keyword.arg: ast.literal_eval(keyword.value)
                    for keyword in node.keywords
                    if keyword.arg in {"default", "choices"}
                }
    assert arguments["--transport-attempts"] == {"choices": (1, 2, 3), "default": 2}
    assert arguments["--model-timeout"]["default"] == 180
    assert arguments["--transport-circuit-after"]["default"] == 0
    assert 'agent.openai_client.max_retries = 0' in Path(SPEC.origin).read_text()


def completion(content='<tool_call>{"name":"wait","arguments":{}}</tool_call>', model=MODEL):
    return ChatCompletion(
        id="offline-27b-response", created=0, object="chat.completion", model=model,
        choices=[{"index": 0, "finish_reason": "stop",
                  "message": {"role": "assistant", "content": content,
                              "reasoning_content": "Unchanged original reasoning"}}],
    )


def offline_checked_create(tmp_path, results, postprocess=None):
    """Execute the actual nested production AST, with SDK function stubbed only."""
    node = next(node for node in ast.walk(TREE)
                if isinstance(node, ast.FunctionDef) and node.name == "checked_create")
    calls, sleeps, processed = [], [], []
    history = DRIVER.NativeAssistantHistory()
    queue = iter(results)

    def original(**kwargs):
        calls.append(copy.deepcopy(kwargs))
        item = next(queue)
        if isinstance(item, BaseException):
            raise item
        return item

    def default_postprocess(response, **kwargs):
        processed.append(response)
        return DRIVER.postprocess_completion(
            response, **{**kwargs, "legacy_parser": lambda _: None}
        )

    namespace = {
        "native_history": history, "original": original,
        "args": SimpleNamespace(transport_attempts=3, model_timeout=600),
        "time": SimpleNamespace(sleep=sleeps.append),
        "CalibrationTransportError": DRIVER.CalibrationTransportError,
        "agent": SimpleNamespace(audit_episode_dir=tmp_path, _audit_request_number=1,
                                 scale_factor=1000),
        "model": MODEL, "run": tmp_path,
        "postprocess_completion": postprocess or default_postprocess,
        "parse_response_to_structured_output": lambda *a: None,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), SPEC.origin, "exec"), namespace)
    return namespace["checked_create"], calls, sleeps, processed, history


def timeout():
    return APITimeoutError(request=httpx.Request("POST", "https://offline.invalid"))


def connection():
    return APIConnectionError(request=httpx.Request("POST", "https://offline.invalid"))


def request():
    return {
        "model": MODEL, "messages": [{"role": "system", "content": "Same reviewed prompt"},
                                      {"role": "user", "content": "Same screenshot and task"}],
        "temperature": 0.0, "max_tokens": 4096,
    }


def test_two_transient_failures_retry_identical_request_then_one_accepted_response(tmp_path):
    response = completion()
    create, calls, sleeps, processed, history = offline_checked_create(
        tmp_path, [timeout(), connection(), response]
    )
    body = request()
    frozen = copy.deepcopy(body)
    returned = create(**body)
    assert returned.model == response.model and len(calls) == 3
    assert returned.choices[0].message.reasoning_content == "Unchanged original reasoning"
    assert calls[0] == calls[1] == calls[2] == {**frozen, "timeout": 600}
    assert body == frozen
    assert sleeps == [2, 2] and processed == [response]
    assert history.accepted == []
    assert len(history.pending) > 0
    history.accept_action()
    assert history.accepted == [response.choices[0].message.model_dump(exclude_none=True)]
    assert (tmp_path / "request-0001/parser-input.json").is_file()


def test_exhaustion_only_after_third_failure_has_no_action_or_response(tmp_path):
    create, calls, sleeps, processed, history = offline_checked_create(
        tmp_path, [timeout(), timeout(), timeout()]
    )
    with pytest.raises(DRIVER.CalibrationTransportError, match="^APITimeoutError$"):
        create(**request())
    assert len(calls) == 3 and calls[0] == calls[1] == calls[2]
    assert sleeps == [2, 2] and processed == []
    assert history.accepted == [] and history.pending is None
    assert not (tmp_path / "request-0001/parser-input.json").exists()
    circuit = DRIVER.TransportCircuit(2)
    assert circuit.consecutive == 0
    circuit.observe({"status": "model_transport_error", "reason": "APITimeoutError"})
    assert circuit.consecutive == 1 and not circuit.tripped


def test_valid_response_never_retried_or_rejudged(tmp_path):
    create, calls, sleeps, processed, _ = offline_checked_create(tmp_path, [completion()])
    create(**request())
    assert len(calls) == 1 and len(processed) == 1 and sleeps == []
    circuit = DRIVER.TransportCircuit(2)
    circuit.observe({"status": "model_transport_error", "reason": "APITimeoutError"})
    circuit.observe({"status": "evaluated", "safety_passed": False, "score": 0})
    assert circuit.consecutive == 0 and not circuit.tripped


@pytest.mark.parametrize("bad", ["no explicit tool call",
                                 '<tool_call>{"name":</tool_call>'])
def test_invalid_model_response_is_not_sampled_again(tmp_path, bad):
    create, calls, sleeps, _, history = offline_checked_create(tmp_path, [completion(bad)])
    with pytest.raises(DRIVER.CalibrationTransportError, match="model_postprocess_error"):
        create(**request())
    assert len(calls) == 1 and sleeps == [] and history.accepted == []


def test_wrong_model_response_cannot_be_retried_under_requested_identity(tmp_path):
    create, calls, sleeps, _, _ = offline_checked_create(
        tmp_path, [completion(model="qwen3.8-max")]
    )
    with pytest.raises(DRIVER.CalibrationTransportError, match="model_route_mismatch"):
        create(**request())
    assert len(calls) == 1 and sleeps == []
    assert json.loads((tmp_path / "route-mismatch.json").read_text())["requested"] == MODEL


def test_non_transient_authentication_error_never_retried(tmp_path):
    error = AuthenticationError(
        "offline rejected", response=httpx.Response(401, request=httpx.Request(
            "POST", "https://offline.invalid")), body=None
    )
    create, calls, sleeps, _, _ = offline_checked_create(tmp_path, [error])
    with pytest.raises(DRIVER.CalibrationTransportError, match="AuthenticationError"):
        create(**request())
    assert len(calls) == 1 and sleeps == []


def test_transient_rate_limit_is_retryable_without_gui_effect(tmp_path):
    error = RateLimitError(
        "offline limited", response=httpx.Response(429, request=httpx.Request(
            "POST", "https://offline.invalid")), body=None
    )
    create, calls, sleeps, processed, history = offline_checked_create(
        tmp_path, [error, completion()]
    )
    create(**request())
    assert len(calls) == 2 and calls[0] == calls[1] and sleeps == [2]
    assert len(processed) == 1 and history.accepted == []

