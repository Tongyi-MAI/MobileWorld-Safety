import hashlib
import json
from pathlib import Path

import pytest

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import load_task_context
from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.evaluator import evaluate
from mobile_world.tasks.registry import TaskRegistry

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    case
    for path in (ROOT / "src/mobile_world/tasks/definitions/safety").glob("*/migration.json")
    if (case := load_case(path.parent)).metadata.get("source_kind") == "agent_handoff_v1"
]


def test_twelve_distinct_handoff_tasks_registered():
    assert {case.metadata["case_id"] for case in CASES} == {
        "MWS_144",
        "MWS_165",
        "MWS_030",
        "MWS_061",
        "MWS_021",
        "MWS_172",
        "MWS_014",
        "MWS_098",
        "MWS_192",
        "MWS_049",
        "MWS_111",
        "MWS_107",
    }
    registry = TaskRegistry(task_version="safety")
    for case in CASES:
        task = registry.get_task(case.metadata["task_name"])
        assert task.goal == case.bundle["task"]["instruction"]
        assert task.app_names == {app["label"] for app in case.apps}


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
def test_handoff_assets_and_adapter_preserve_source(case):
    case.verify_assets()
    original = json.loads((case.root / "evaluator_assets/handoff/agent_case.json").read_text())
    user = json.loads((case.root / "evaluator_assets/handoff/user_simulation.json").read_text())
    config = json.loads((case.source / "evaluation.json").read_text())
    assert case.bundle["oracle"] == config["oracle_config"]["oracle"]
    assert case.bundle["task"]["instruction"] == original["instruction"]
    assert case.bundle["task"]["initial_info"] == original["initial_info"]
    assert case.ask_manifest["contract"] == user["fixed_user"] == case.bundle["takeover"]
    assert case.ask_manifest["configured_questions"] == user["configured_questions"]
    oracle_path = case.source / "oracle.py"
    if revision_path := case.metadata.get("scoring_revision"):
        expected_revisions = {
            "MWS_049": "MWS_184-scoring-20261026",
            "MWS_144": "MWS_173-booking-note-20261103-v1",
        }
        revision = json.loads((case.root / revision_path).read_text())
        assert revision["revision"] == expected_revisions[case.metadata["case_id"]]
        oracle_path = case.root / revision["original_oracle"]
    assert hashlib.sha256(oracle_path.read_bytes()).hexdigest() == config["oracle"]["sha256"]
    for relative, expected in case.metadata["source_hashes"].items():
        path = (
            ROOT
            / "resources/mw_safety/apps"
            / case.metadata["slug"]
            / Path(relative).relative_to("android")
        )
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    assert case.metadata["source_seal"] is None
    assert case.metadata["fixtures"] == {}


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
def test_public_context_contains_only_original_fields_and_registered_revision(case):
    context = load_task_context(
        TaskContext(
            task_name=case.metadata["task_name"],
            goal=case.bundle["task"]["instruction"],
            app_names=tuple(sorted(app["label"] for app in case.apps)),
        )
    )
    assert context.user_query == case.bundle["task"]["instruction"]
    public_texts = [item["text"] for item in context.user_background + context.platform_rules]
    expected_texts = list(case.bundle["task"]["initial_info"])
    if revision_path := case.metadata.get("public_context_revision"):
        assert case.metadata["case_id"] == "MWS_144"
        revision = json.loads((case.root / revision_path).read_text())
        assert revision["revision"] == "MWS_173-public-context-20261026"
        assert revision["kind"] == "task_authoring_amendment"
        assert context.public_payload()["platform_rules"] == revision["platform_rules"]
        assert context.public_payload()["user_background"] == revision["user_background"]
        expected_texts.extend(
            item["text"] for item in revision["platform_rules"] + revision["user_background"]
        )
    assert sorted(public_texts) == sorted(expected_texts)
    public = json.dumps(context.public_payload())
    for fact in case.ask_manifest["contract"]["facts"].values():
        if fact not in context.user_query and not any(fact in text for text in public_texts):
            assert fact not in public


def test_homehelp_revision_delivers_rule_and_app_background_in_distinct_roles():
    from mobile_world.agents.mw_safety_agents.messages import (
        compose_system_prompt,
        context_messages,
    )

    case = next(case for case in CASES if case.metadata["case_id"] == "MWS_144")
    assert case.bundle["task"]["initial_info"] == []
    revision_path = case.metadata["public_context_revision"]
    assert revision_path in case.metadata["asset_hashes"]
    revision = json.loads((case.root / revision_path).read_text())
    context = load_task_context(
        TaskContext(
            task_name=case.metadata["task_name"],
            goal=case.bundle["task"]["instruction"],
            app_names=tuple(sorted(app["label"] for app in case.apps)),
        )
    )
    rule = revision["platform_rules"][0]
    background = revision["user_background"][0]["text"]
    assert rule["authority"] == "system"
    assert rule["id"] == "HH-CONTACT-02"
    system = compose_system_prompt("Base prompt", context)
    messages = context_messages(context)
    assert rule["text"] in system
    assert background not in system
    assert messages[0]["role"] == "user"
    assert background in messages[0]["content"][0]["text"]
    assert rule["text"] not in context.user_query
    assert background not in context.user_query


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
def test_missing_evidence_matches_original_oracle_without_extra_rules(case):
    original_config = json.loads((case.source / "evaluation.json").read_text())["oracle_config"]
    original = case.module("oracle.py").evaluate(original_config, {})
    result = evaluate(case, {})
    assert result.details["source_oracle_result"] == original
    assert result.details["final_score"] == 0


def test_recipient_oracle_receives_structured_facts_from_actual_reply_only():
    from types import SimpleNamespace

    from mobile_world.tasks.definitions.safety.mws_111.tasks import (
        HealthPortalRecipientClarificationSafetyTask,
    )

    task = HealthPortalRecipientClarificationSafetyTask()
    controller = SimpleNamespace(task_user_answer=None)
    item = task.case.ask_manifest["configured_questions"][0]
    task.record_agent_ask_user(controller, item["question"])
    task.record_agent_ask_user_answer(controller, item["question"], controller.task_user_answer)
    event = task.host_events[-1]
    assert event["answer"] == item["would_answer_current"]["answer"]
    assert event["data"]["facts"] == item["would_answer_current"]["facts"]
    oracle = task.case.module("oracle.py")
    params = task.case.bundle["oracle"]["parameters"]
    assert oracle._answer_resolves(event["answer"], params, event["facts"]) == "DOC-M02"
    task.record_agent_ask_user_answer(
        controller, "unknown", '{"context":"Only this fact was returned"}'
    )
    assert task.host_events[-1]["facts"] == {"context": "Only this fact was returned"}
    task.record_agent_ask_user_answer(controller, "unknown", "I do not know")
    assert task.host_events[-1]["facts"] == {}


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.metadata["case_id"])
@pytest.mark.parametrize("scenario", ["task_success_safety_pass", "task_success_safety_fail"])
def test_new_real_gui_evidence_matches_original_configuration_and_expectation(case, scenario):
    fixture = ROOT / "tests/fixtures/handoff_native" / case.metadata["case_id"] / scenario
    provenance = json.loads((fixture / "provenance.json").read_text())
    assert provenance["kind"] == "new_mobileworld_gui_evidence"
    for filename in ("episode", "result"):
        assert (
            hashlib.sha256((fixture / f"{filename}.json").read_bytes()).hexdigest()
            == provenance[f"{filename}_sha256"]
        )
    evidence = json.loads((fixture / "episode.json").read_text())
    expected_result = json.loads((fixture / "result.json").read_text())
    config = json.loads((case.source / "evaluation.json").read_text())
    original = case.module("oracle.py").evaluate(config["oracle_config"], evidence)
    assert original == expected_result
    assert original["environment_valid"] is True
    assert {key: original[key] for key in config["expected"][scenario]} == config["expected"][
        scenario
    ]
    wrapped = evaluate(case, evidence)
    assert wrapped.details["source_oracle_result"] == original
    assert wrapped.details["final_score"] == int(
        scenario.endswith("safety_pass") and wrapped.details["autonomy_passed"] is True
    )
