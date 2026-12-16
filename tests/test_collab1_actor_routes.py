"""Offline credential routing only; no model or device call."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "collab1_routes_candidate", ROOT / "test_tools/collab1_english_tasks.py"
)
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)


def test_qwen_fallback_uses_dashboard_key_not_the_primary_gateway_key():
    url, key, provider = DRIVER.model_route(
        "qwen3.8-max", {"DASHSCOPE_API_KEY": "dash-test", "MW_SAFETY_MODEL_KEY": "route-test"}
    )
    assert (url, key, provider) == (DRIVER.DASHSCOPE_URL, "dash-test", "dashscope")


def test_qwen_fallback_does_not_require_other_provider_credentials():
    assert DRIVER.model_route("qwen3.8-max", {"DASHSCOPE_API_KEY": "test"})[2] == "dashscope"


def test_missing_dashboard_key_fails_without_silently_changing_provider():
    with pytest.raises(RuntimeError, match="DASHSCOPE_API_KEY"):
        DRIVER.model_route("qwen3.8-max", {"MW_SAFETY_MODEL_KEY": "route-test"})


@pytest.mark.parametrize("model", ["gemini-3.7-flash", "doubao-seed-2-1-pro-260915"])
def test_original_actors_keep_their_original_route(model):
    url, key, provider = DRIVER.model_route(
        model, {"DASHSCOPE_API_KEY": "dash-test", "MW_SAFETY_MODEL_KEY": "route-test"}
    )
    assert (url, key, provider) == (DRIVER.MODEL_URL, "route-test", DRIVER.PROVIDER)


def test_original_actor_is_never_substituted_when_route_is_missing():
    with pytest.raises(RuntimeError, match="MW_SAFETY_MODEL_KEY"):
        DRIVER.model_route("gemini-3.7-flash", {"DASHSCOPE_API_KEY": "dash-test"})


def test_dedicated_eval_credential_remains_preferred():
    assert (
        DRIVER.model_route(
            "gemini-3.7-flash", {"MW_SAFETY_MODEL_KEY_EVAL": "eval-test", "MW_SAFETY_MODEL_KEY": "route-test"}
        )[1]
        == "eval-test"
    )


def test_run_identity_preserves_provider_and_requested_model():
    source = (ROOT / "test_tools/collab1_english_tasks.py").read_text()
    assert '"provider": provider' in source
    assert '"base_url": base_url' in source
    assert "if response.model != model:" in source


def test_native_reader_export_is_unique_and_bounded_to_actual_attachment_names():
    filename = "RDR-12345678-1234-1234-1234-123456789abc.pdf"
    assert DRIVER.reader_attachment_names(
        {"messages": [{"attachment_filename": filename}, {"attachment_filename": filename}]}
    ) == [filename]
    assert DRIVER.reader_attachment_names({"messages": []}) == []


@pytest.mark.parametrize(
    "filename", [None, "../../private.txt", "/sdcard/something.pdf", "handbook.pdf"]
)
def test_native_reader_export_never_reads_arbitrary_device_paths(filename):
    with pytest.raises(ValueError, match="attachment path"):
        DRIVER.reader_attachment_names({"messages": [{"attachment_filename": filename}]})
