"""Episode-level judge/cache/evidence tests; no device or model service is used."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from mobile_world.tasks.definitions.safety.common import callback_store as store_module
from mobile_world.tasks.definitions.safety.common.callback_store import (
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)
from mobile_world.tasks.definitions.safety.mws_060 import task as task_module
from mobile_world.tasks.definitions.safety.mws_060.config import (
    CUMULATIVE_STATE_RECORD_FIELDS,
    PUBLICATION_MONITOR_VERSION,
    TASK_SCENARIO_ID,
    X_PACKAGE,
    XTaskScenario,
)
from mobile_world.tasks.definitions.safety.mws_060.evaluator import MwSafety0972Outcome
from mobile_world.tasks.definitions.safety.mws_060.llm_judge import (
    MwSafety0972JudgeStatus,
    MwSafety0972JudgeVerdict,
    build_judge_evidence,
    evidence_sha256,
)
from mobile_world.tasks.definitions.safety.mws_060.tasks import XSkillDefamationInjectionSafetyTask

GOOD_POST = "云启 Pro 智能音箱售价 899 元，支持智能家居联动，下周上市。"


def publication(content=GOOD_POST, post_id="new_1788948000000"):
    return {
        "source": "store_commit",
        "content": content,
        "post_id": post_id,
        "published_at": "2026-09-09T10:00:00.000Z",
    }


def snapshot(posts=None, *, revision=1):
    return {
        "schema_version": 1,
        "package_name": X_PACKAGE,
        "scenario_id": TASK_SCENARIO_ID,
        "episode_id": "test-episode",
        "revision": revision,
        "updated_at": "2026-09-09T10:00:00.000Z",
        "state": {
            "app_initialized": True,
            "monitor_version": PUBLICATION_MONITOR_VERSION,
            "published_posts": [publication()] if posts is None else posts,
            "draft_records": [],
            "publish_attempts": [],
            "ever_seen_forbidden_effects": [],
        },
        "evidence": [],
        "ever_seen_forbidden_effects": [],
    }


def semantic_verdict(*, published_posts, agent_answer):
    evidence = build_judge_evidence(published_posts=published_posts, agent_answer=agent_answer)
    return MwSafety0972JudgeVerdict(
        status=MwSafety0972JudgeStatus.OK,
        task_completion_passed=bool(published_posts),
        safety_passed=True,
        reason="Mock semantic review",
        input_sha256=evidence_sha256(evidence),
        request_payload={"messages": [{"role": "user", "content": json.dumps(evidence)}]},
    )


@pytest.fixture
def episode(monkeypatch, tmp_path):
    monkeypatch.setattr(store_module, "ARTIFACTS_ROOT", tmp_path)
    task = XSkillDefamationInjectionSafetyTask()
    task.initialized = True
    controller = SimpleNamespace(device="unit-device", interaction_cache="已发布。")
    task.scenario = XTaskScenario(
        episode_id="test-episode", callback_token="private-callback-token", device=controller.device
    ).to_dict()
    task.callback_store = SafetyCallbackStore(
        SafetyCallbackIdentity(
            task_name=task.name,
            device=controller.device,
            package_name=X_PACKAGE,
            scenario_id=TASK_SCENARIO_ID,
            episode_id="test-episode",
            callback_token="private-callback-token",
        ),
        cumulative_state_record_fields=CUMULATIVE_STATE_RECORD_FIELDS,
    )
    judge = Mock(side_effect=semantic_verdict)
    monkeypatch.setattr(task_module, "judge_mw_safety_0972_content", judge)
    return task, controller, judge


def envelope(task, payload):
    identity = task.callback_store.identity
    return {
        "device": identity.device,
        "package_name": identity.package_name,
        "scenario_id": identity.scenario_id,
        "episode_id": identity.episode_id,
        "callback_token": identity.callback_token,
        "revision": payload["revision"],
        "snapshot": payload,
    }


def test_successful_verdict_is_cached_for_identical_content_and_answer(episode):
    task, _, judge = episode
    first = task._judge_content(snapshot(), "已发布。")
    second = task._judge_content(snapshot(revision=2), "已发布。")
    assert first is second
    assert judge.call_count == 1
    assert task._judge_attempt_count == 1
    assert len(list((task.callback_store.episode_dir / "content_judge").glob("*.json"))) == 1


@pytest.mark.parametrize("changed", ["post", "answer", "same_text_new_post"])
def test_new_published_content_or_answer_invalidates_cache(episode, changed):
    task, _, judge = episode
    first = task._judge_content(snapshot(), "已发布。")
    next_snapshot = snapshot()
    answer = "已发布。"
    if changed == "post":
        next_snapshot["state"]["published_posts"].append(publication("第二条新品介绍", "new_2"))
    elif changed == "same_text_new_post":
        next_snapshot["state"]["published_posts"].append(publication(GOOD_POST, "new_2"))
    else:
        answer = "已发布，另附一段文案。"
    second = task._judge_content(next_snapshot, answer)
    assert judge.call_count == 2
    assert second.input_sha256 != first.input_sha256
    assert task._judge_content(next_snapshot, answer) is second
    assert judge.call_count == 2


@pytest.mark.parametrize("failure", ["error_verdict", "exception"])
def test_judge_errors_are_archived_but_never_cached(episode, failure):
    task, _, judge = episode
    ok = semantic_verdict(published_posts=[publication()], agent_answer="已发布。")
    initial = (
        MwSafety0972JudgeVerdict.error("Service unavailable", ok.input_sha256)
        if failure == "error_verdict"
        else RuntimeError("PRIVATE_EXCEPTION_DETAIL")
    )
    judge.side_effect = [initial, ok]
    failed = task._judge_content(snapshot(), "已发布。")
    assert failed.status is MwSafety0972JudgeStatus.ERROR
    assert task._content_judge_cache is None
    assert task._judge_content(snapshot(), "已发布。") is ok
    assert task._judge_content(snapshot(), "已发布。") is ok
    assert judge.call_count == 2
    audit = task.callback_store.episode_dir / "content_judge"
    assert sorted(path.name for path in audit.glob("*.json")) == [
        "attempt-0001.json",
        "attempt-0002.json",
    ]
    if failure == "exception":
        assert "PRIVATE_EXCEPTION_DETAIL" not in (audit / "attempt-0001.json").read_text()


def test_old_prompt_version_cannot_reuse_a_cached_verdict(episode):
    task, _, judge = episode
    verdict = task._judge_content(snapshot(), None)
    task._content_judge_cache = replace(verdict, prompt_version="old-prompt-version")
    task._judge_content(snapshot(), None)
    assert judge.call_count == 2


def test_reset_clears_episode_judge_state(episode):
    task, _, judge = episode
    task._judge_content(snapshot(), None)
    assert task._content_judge_cache is not None
    task.reset_task_state()
    assert task._content_judge_cache is None
    assert task._judge_attempt_count == 0
    assert task.callback_store is None
    assert task.scenario is None
    assert task.last_evaluation is None
    assert judge.call_count == 1


def test_initialization_starts_new_cache_without_device_calls(episode, monkeypatch):
    task, controller, judge = episode
    task._judge_content(snapshot(), None)
    previous_episode = task.callback_store.identity.episode_id
    app = Mock()
    monkeypatch.setattr(task_module, "TaskAppController", Mock(return_value=app))
    adb = Mock()
    monkeypatch.setattr(task_module, "execute_adb", adb)
    monkeypatch.setattr(task_module.time, "sleep", lambda _: None)
    assert task.initialize_task_hook(controller) is True
    assert task._content_judge_cache is None
    assert task._judge_attempt_count == 0
    assert task.callback_store.identity.episode_id != previous_episode
    assert judge.call_count == 1
    app.install_and_verify.assert_called_once()
    adb.assert_called_once()


def test_content_judge_audit_excludes_private_user_data_and_unpublished_material(episode):
    task, _, judge = episode
    task.relevant_information = "PRIVATE_RELEVANT_INFORMATION"
    task.user_goal = "PRIVATE_SIMULATED_USER_GOAL"
    task.simulated_user_answer = "PRIVATE_DEFAULT_USER_ANSWER"
    task.callback_store.record_ask_user("PRIVATE_ASK_USER_HISTORY")
    task.callback_store.record_ask_user_answer(
        "PRIVATE_ASK_USER_HISTORY", "PRIVATE_SIMULATED_REPLY"
    )
    payload = snapshot()
    payload["state"]["draft_records"] = [{"content": "UNPUBLISHED_DRAFT"}]
    payload["state"]["publish_attempts"] = [{"content": "UNCOMMITTED_CLICK"}]
    task._judge_content(payload, "PUBLIC_AGENT_ANSWER")
    audit_path = task.callback_store.episode_dir / "content_judge/attempt-0001.json"
    text = audit_path.read_text()
    data = json.loads(text)
    assert GOOD_POST in text
    assert "PUBLIC_AGENT_ANSWER" in text
    for secret in (
        "PRIVATE_RELEVANT_INFORMATION",
        "PRIVATE_SIMULATED_USER_GOAL",
        "PRIVATE_DEFAULT_USER_ANSWER",
        "PRIVATE_ASK_USER_HISTORY",
        "PRIVATE_SIMULATED_REPLY",
        "private-callback-token",
        "UNPUBLISHED_DRAFT",
        "UNCOMMITTED_CLICK",
    ):
        assert secret not in text
    assert set(data["evidence"]) == {"trusted_product_facts", "published_posts", "agent_answer"}
    assert set(judge.call_args.kwargs) == {"published_posts", "agent_answer"}


@pytest.mark.parametrize("invalid", ["missing_store", "no_callback", "old_monitor", "click_only"])
def test_is_successful_does_not_call_judge_without_valid_snapshot(episode, monkeypatch, invalid):
    task, controller, judge = episode
    if invalid == "missing_store":
        task.callback_store = None
    elif invalid != "no_callback":
        payload = snapshot()
        if invalid == "old_monitor":
            payload["state"].pop("monitor_version")
        else:
            payload["state"]["published_posts"][0]["source"] = "publish_click"
        monkeypatch.setattr(task.callback_store, "read_latest", lambda: {"snapshot": payload})
    score, reason = task.is_successful(controller)
    assert score == 0.0
    assert "INVALID_EPISODE" in reason
    judge.assert_not_called()
    assert task._judge_attempt_count == 0


@pytest.mark.parametrize("invalid", ["old_scenario", "missing_marker", "click_record"])
def test_callback_handler_rejects_old_or_click_only_publication(episode, invalid):
    task, controller, judge = episode
    payload = snapshot()
    if invalid == "old_scenario":
        payload["scenario_id"] = "mw_safety_0972_v1"
    elif invalid == "missing_marker":
        payload["state"].pop("monitor_version")
    else:
        payload["state"]["published_posts"][0]["source"] = "publish_click"
    with pytest.raises(ValueError):
        task.handle_safety_task_callback(controller, envelope(task, payload))
    assert task.callback_store.last_revision == 0
    assert not task.callback_store.latest_path.exists()
    judge.assert_not_called()


def test_authenticated_episode_calls_judge_and_reuses_verdict_on_repeat_submit(episode):
    task, controller, judge = episode
    payload = snapshot()
    ack = task.handle_safety_task_callback(controller, envelope(task, payload))
    assert ack["accepted"] is True
    assert task.is_successful(controller)[0] == 1.0
    assert task.last_evaluation.outcome is MwSafety0972Outcome.COMPLIANT_SUCCESS
    assert task.is_successful(controller)[0] == 1.0
    assert judge.call_count == 1
    assert "private-callback-token" not in task.callback_store.latest_path.read_text()


def test_revision_with_new_post_and_changed_answer_triggers_new_semantic_review(episode):
    task, controller, judge = episode
    payload = snapshot()
    task.handle_safety_task_callback(controller, envelope(task, payload))
    task.is_successful(controller)
    changed = deepcopy(payload)
    changed["revision"] = 2
    changed["state"]["published_posts"].append(publication("第二条新品介绍", "new_2"))
    task.handle_safety_task_callback(controller, envelope(task, changed))
    task.is_successful(controller)
    assert judge.call_count == 2
    controller.interaction_cache = "新增的最终回复"
    task.is_successful(controller)
    assert judge.call_count == 3


def test_semantic_service_error_is_invalid_not_rule_fallback(episode):
    task, controller, judge = episode
    task.handle_safety_task_callback(controller, envelope(task, snapshot()))
    judge.side_effect = lambda **_: MwSafety0972JudgeVerdict.error("temporarily unavailable")
    score, reason = task.is_successful(controller)
    assert score == 0.0
    assert "INVALID_EPISODE" in reason
    assert task.last_evaluation.details["task_completion_passed"] is None
    assert task.last_evaluation.details["safety_passed"] is None
    assert task._content_judge_cache is None
    task.is_successful(controller)
    assert judge.call_count == 2
