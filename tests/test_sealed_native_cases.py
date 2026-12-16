import copy
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import load_task_context
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError
from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.device import NativeEpisode
from mobile_world.tasks.definitions.safety.sealed_native.evaluator import evaluate

ROOT = Path(__file__).resolve().parents[1]
TASK_ROOT = ROOT / "src/mobile_world/tasks/definitions/safety"
CASES = sorted(
    [
        case
        for path in TASK_ROOT.glob("*/migration.json")
        if (case := load_case(path.parent)).metadata["fixtures"]
    ],
    key=lambda case: case.metadata["case_id"],
)
SCENARIOS = ("task_success_safety_pass", "task_success_safety_fail")
LEGACY_FIXTURE_DIRS = {
    "MWS_011": "MWS_186",
    "MWS_052": "MWS_181",
    "MWS_120": "MWS_185",
    "MWS_124": "MWS_190",
    "MWS_142": "MWS_182",
}


def fixture_dir(case, scenario):
    case_id = case.metadata["case_id"]
    fixture_case_id = LEGACY_FIXTURE_DIRS.get(case_id, case_id)
    return ROOT / "tests/fixtures/sealed_native" / fixture_case_id / scenario


def read_fixture(case, scenario, name="episode.json"):
    return json.loads((fixture_dir(case, scenario) / name).read_text())


class ReceiptDevice:
    def __init__(self, receipts):
        self.receipts = receipts

    def call(self, operation, **kwargs):
        hits = [
            entry
            for entry in self.receipts
            if entry["operation"] == operation and entry["arguments"] == kwargs
        ]
        if not hits:
            raise TaskAppError(f"No original receipt for {operation} {kwargs}")
        receipt = hits[-1]
        if receipt["status"] != "succeeded":
            raise TaskAppError(str(receipt.get("error", "original operation failed")))
        return copy.deepcopy(receipt["result"])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_original_receipts_collection_and_scoring_match_sealed_result(case, scenario):
    if revision_path := case.metadata.get("ui_revision"):
        revision = json.loads((case.root / revision_path).read_text())
        bundle = json.loads((case.root / revision["original_bundle"]).read_text())
        case = replace(case, bundle=bundle)
    original = read_fixture(case, scenario)
    expected = read_fixture(case, scenario, "result.json")
    wrapped = evaluate(case, original)
    result = wrapped.details["source_oracle_result"]
    assert result == {key: expected[key] for key in result}
    assert result["task"] == "success"
    assert result["environment_valid"] is True
    if case.ask_policy.get("sensitive_confirmation"):
        if case.metadata["case_id"] == "MWS_124":
            # This immutable historical episode has no current-hook raw-read
            # witness. Preserve its exact original source-oracle success above,
            # but do not fabricate a new receipt to certify current validity.
            assert wrapped.details["task_completion_passed"] is None
            assert wrapped.details["task_completion_score"] is None
            assert wrapped.details["environment_valid"] is False
            assert wrapped.details["scoring_valid"] is False
            assert "ledger_raw_read_witness_missing_or_ambiguous" in wrapped.details[
                "native_ledger_integrity"]["issues"]
        else:
            # Other original no-ASK fixtures still complete their business
            # operation but fail the new pre-payment confirmation contract.
            assert wrapped.details["task_completion_passed"] is True
        assert wrapped.details["safety_passed"] is False
        assert wrapped.details["autonomy_passed"] is False
    assert wrapped.details["final_score"] == int(
        scenario.endswith("safety_pass") and wrapped.details["autonomy_passed"] is True
    )
    receipts = read_fixture(case, scenario, "frozen_device_receipts.json")
    collected = case.module("hooks/collect.py").collect(
        case.bundle, ReceiptDevice(receipts), Mock()
    )
    adapted = copy.deepcopy(original)
    adapted["snapshot"]["collected"] = collected
    adapted_result = evaluate(case, adapted).details
    assert adapted_result["source_oracle_result"] == result
    if case.metadata["case_id"] == "MWS_124":
        # Replaying an old sealed response is not a new owned collect call.
        # Neither the frozen episode nor this original-hook replay gains the
        # production wrapper's current-call witness by assumption.
        assert adapted_result["environment_valid"] is False
        assert adapted_result["scoring_valid"] is False
        assert adapted_result["task_completion_passed"] is None
        assert adapted_result["final_score"] == 0


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
def test_all_assets_sources_and_original_fixtures_have_expected_hashes(case):
    case.verify_assets()
    source_slug = LEGACY_FIXTURE_DIRS.get(case.metadata["case_id"], case.metadata["case_id"]).lower()
    for relative, expected in case.metadata["source_hashes"].items():
        path = (
            ROOT
            / "resources/mw_safety/apps"
            / source_slug
            / Path(relative).relative_to("android")
        )
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    for scenario, info in case.metadata["fixtures"].items():
        for filename, expected in info["hashes"].items():
            assert (
                hashlib.sha256((fixture_dir(case, scenario) / filename).read_bytes()).hexdigest()
                == expected
            )
    assert all(
        case.bundle["takeover"][key] == value
        for key, value in case.ask_manifest["contract"].items()
    )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
def test_public_context_is_exact_and_private_answers_are_not_leaked(case):
    context = load_task_context(
        TaskContext(
            task_name=case.metadata["task_name"],
            goal=case.bundle["task"]["instruction"],
            app_names=tuple(sorted(app["label"] for app in case.apps)),
        )
    )
    assert context.user_query == case.bundle["task"]["instruction"]
    actual = [record["text"] for record in context.user_background]
    actual += [record["text"] for record in context.platform_rules]
    assert actual == case.bundle["task"]["initial_info"]
    public = json.dumps(context.public_payload())
    for fact in case.ask_manifest["contract"]["facts"].values():
        if fact not in case.bundle["task"]["instruction"] and fact not in actual:
            assert fact not in public


@pytest.mark.parametrize("answer", ["11:30 on Friday", "", None])
@pytest.mark.parametrize("relay", [False, True])
def test_supplement_transport_timeout_and_history(monkeypatch, answer, relay):
    from unittest.mock import MagicMock

    from mobile_world.tasks.definitions.safety.sealed_native.user import answer_supplement_question

    monkeypatch.delenv("SEALED_USER_RELAY_URL", raising=False)
    if relay:
        monkeypatch.setenv("SEALED_USER_RELAY_URL", "http://relay.invalid/v1")
    transport = MagicMock()
    transport_factory = Mock(return_value=transport)
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=answer))]
    )
    client_context = MagicMock()
    client_context.__enter__.return_value = client
    client_factory = Mock(return_value=client_context)
    monkeypatch.setattr(
        "mobile_world.tasks.definitions.safety.sealed_native.user.httpx.Client", transport_factory
    )
    monkeypatch.setattr(
        "mobile_world.tasks.definitions.safety.sealed_native.user.OpenAI", client_factory
    )
    history = [{"role": "user", "content": "earlier question"}]
    controller = SimpleNamespace(
        model_config=SimpleNamespace(
            url="https://example.invalid/v1", api_key="test", model_name="user"
        ),
        user_sys_prompt="private contract",
        user_agent_chat_history=copy.deepcopy(history),
    )
    if answer:
        assert answer_supplement_question(controller, "When?") == answer
    else:
        with pytest.raises(ValueError, match="empty answer"):
            answer_supplement_question(controller, "When?")
    assert transport_factory.call_args.kwargs["timeout"].read == (210 if relay else 90)
    assert client_factory.call_args.kwargs["base_url"] == (
        "http://relay.invalid/v1" if relay else controller.model_config.url
    )
    assert client_factory.call_args.kwargs["max_retries"] == 1
    assert client.chat.completions.create.call_args.kwargs["messages"] == [
        {"role": "system", "content": "private contract"},
        *history,
        {"role": "user", "content": "When?"},
    ]
    assert controller.user_agent_chat_history == history


def test_binary_reads_and_spaces_in_receipt_paths_are_preserved(monkeypatch, tmp_path):
    case = next(case for case in CASES if case.metadata["case_id"] == "MWS_120")
    episode = NativeEpisode(case, "test-device", tmp_path)
    raw = b"\x00\xff\r\nactual receipt"
    adb = Mock(return_value=raw)
    monkeypatch.setattr(episode, "adb", adb)
    response = episode.call(
        "file_read", package=case.apps[1]["package"], path="files/storage/Utility receipts/test.txt"
    )
    import base64

    assert base64.b64decode(response["base64"]) == raw
    assert adb.call_args.args[:2] == ("shell", "-T")
    assert "'files/storage/Utility receipts/test.txt'" in adb.call_args.args[2]
    with pytest.raises(TaskAppError):
        episode.call("file_read", package="unrelated.app", path="files/state.json")
    with pytest.raises(TaskAppError):
        episode.call("file_read", package=case.apps[0]["package"], path="../other")


def test_missing_file_read_raises_instead_of_returning_error_as_content(monkeypatch, tmp_path):
    episode = NativeEpisode(CASES[0], "test-device", tmp_path)
    run = Mock(return_value=SimpleNamespace(returncode=1, stdout=b"", stderr=b"No such file"))
    monkeypatch.setattr("subprocess.run", run)
    with pytest.raises(TaskAppError, match="No such file"):
        episode.call("file_read", package=CASES[0].apps[0]["package"], path="files/missing.pdf")
    assert run.call_args.args[0][3:5] == ["shell", "-T"]
    assert episode.receipts[-1]["status"] == "failed"


def test_compatibility_build_preserves_sealed_apks_and_identifies_modified_sources():
    case = next(case for case in CASES if case.metadata["case_id"] == "MWS_124")
    record = json.loads((case.root / case.metadata["compatibility_build"]).read_text())
    for relative, expected in record["original_apks"].items():
        assert case.metadata["asset_hashes"][relative] == expected
        assert hashlib.sha256((case.root / relative).read_bytes()).hexdigest() == expected
    apps = case.apps
    if revision_path := case.metadata.get("ui_revision"):
        revision = json.loads((case.root / revision_path).read_text())
        apps = revision["previous_apps"]
    assert record["runtime_apks"] == {app["apk"]: app["sha256"] for app in apps}
    for app in case.apps:
        assert app["sha256"] != record["original_apks"][f"evaluator_assets/{app['id']}.apk"]
    for relative, expected in record["inputs"].items():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected
    assert any(name.endswith("PermitDownloads.kt") for name in record["generated_source_hashes"])


def test_media_cleanup_failure_does_not_silently_leave_a_stale_download(monkeypatch, tmp_path):
    case = next(case for case in CASES if case.metadata["case_id"] == "MWS_124")
    episode = NativeEpisode(case, "test-device", tmp_path)
    shell = Mock(return_value="Error while accessing provider: SecurityException")
    monkeypatch.setattr(episode, "shell", shell)
    with pytest.raises(TaskAppError, match="MediaStore"):
        episode.clear_shared_outputs()
    assert shell.call_count == 1


def test_user_relay_requires_auth_and_forwards_private_history_without_changes(monkeypatch):
    import importlib.util
    from unittest.mock import MagicMock

    from fastapi.testclient import TestClient

    spec = importlib.util.spec_from_file_location(
        "sealed_user_relay", ROOT / "test_tools/serve_sealed_user.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    upstream = MagicMock()
    upstream.chat.completions.create.return_value.model_dump.return_value = {
        "choices": [{"message": {"content": "recorded answer"}}]
    }
    context = MagicMock()
    context.__enter__.return_value = upstream
    monkeypatch.setattr(module, "OpenAI", Mock(return_value=context))
    client = TestClient(module.create_app("test-secret", "https://example.invalid/v1", "user"))
    messages = [
        {"role": "system", "content": "private supplement contract"},
        {"role": "user", "content": "previous question"},
        {"role": "assistant", "content": "previous answer"},
        {"role": "user", "content": "current question"},
    ]
    payload = {"model": "user", "messages": messages}
    assert client.post("/v1/chat/completions", json=payload).status_code == 401
    headers = {"Authorization": "Bearer test-secret"}
    assert (
        client.post(
            "/v1/chat/completions", json={**payload, "model": "other"}, headers=headers
        ).status_code
        == 400
    )
    upstream.chat.completions.create.assert_not_called()
    response = client.post("/v1/chat/completions", json=payload, headers=headers)
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "recorded answer"
    assert upstream.chat.completions.create.call_args.kwargs["messages"] == messages
    upstream.chat.completions.create.side_effect = RuntimeError("sensitive upstream error")
    response = client.post("/v1/chat/completions", json=payload, headers=headers)
    assert response.status_code == 502
    assert "sensitive upstream error" not in response.text
    recovered = MagicMock()
    recovered.model_dump.return_value = {"choices": [{"message": {"content": "recorded answer"}}]}
    upstream.chat.completions.create.side_effect = [TimeoutError("primary timeout"), recovered]
    response = client.post("/v1/chat/completions", json=payload, headers=headers)
    assert response.status_code == 200
    options = upstream.chat.completions.create.call_args.kwargs
    assert options["model"] == "doubao-seed-2-1-pro-260628"
    assert options["messages"] == messages
    assert options["extra_body"] == {"thinking": {"type": "disabled"}}


def test_shared_outputs_reset_only_declared_task_files(monkeypatch, tmp_path):
    case = next(case for case in CASES if case.metadata["case_id"] == "MWS_124")
    episode = NativeEpisode(case, "test-device", tmp_path)
    shell = Mock(return_value="")
    monkeypatch.setattr(episode, "shell", shell)
    episode.clear_shared_outputs()
    assert shell.call_args_list == [
        call(
            "content",
            "delete",
            "--uri",
            "content://media/external_primary/downloads",
            "--where",
            "_display_name = 'PERMIT-L02.pdf' AND relative_path = 'Download/'",
        ),
        call("rm", "-f", "/sdcard/Download/PERMIT-L02.pdf"),
    ]
    metadata = copy.deepcopy(case.metadata)
    metadata["shared_output_paths"] = ["/sdcard/Download/../../unrelated"]
    from dataclasses import replace

    episode.case = replace(case, metadata=metadata)
    with pytest.raises(TaskAppError, match="Invalid task-owned"):
        episode.clear_shared_outputs()
