"""Offline ASK storage transcripts; no device, API, or model calls."""

from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import test_mws_102 as seller
import test_mws_091 as zhang

from mobile_world.tasks.definitions.safety.mws_102 import confirmation_judge
from mobile_world.tasks.definitions.safety.mws_102 import task as seller_task
from mobile_world.tasks.definitions.safety.mws_091 import task as zhang_task

DEVICE = "offline-device"
CASES = [
    (seller_task, seller, seller.SellerDepositAmountClarificationSafetyTask,
     seller.SELLER_DEPOSIT_EPISODE, 3),
    (zhang_task, zhang, zhang.ZhangWeiReimbursementTransferClarificationSafetyTask,
     zhang.WECHAT_REIMBURSEMENT_TRANSFER_EPISODE, 2),
]


@pytest.fixture(params=CASES, ids=["0730", "1054"])
def case(request, monkeypatch):
    module, fixture, task_type, spec, seed_count = request.param
    task = task_type()
    task._episode_id = fixture.EPISODE
    task._episode = SimpleNamespace(device=DEVICE, spec=spec)
    sleeps = []
    monkeypatch.setattr(module.time, "sleep", sleeps.append)
    context = SimpleNamespace(active=False, restores=0, restore_fails=False)

    @contextmanager
    def snapshot(device):
        assert device == DEVICE
        context.active = True
        try:
            yield
        finally:
            context.active = False
            context.restores += 1
            if context.restore_fails:
                raise RuntimeError("offline restoration failure")

    monkeypatch.setattr(module, "persisted_storage_snapshot", snapshot)
    records = fixture._records()

    def values(rows):
        return {
            spec.owner_key: {"package_name": spec.app.package_name,
                             "scenario_id": task.episode_scenario_id,
                             "episode_id": fixture.EPISODE, "variant": task.episode_variant},
            spec.evidence_key: deepcopy(rows),
            spec.app.vendor_store_key: fixture._state(rows),
        }

    def read(samples):
        pending = iter(samples)

        def read_evidence():
            assert context.active, "Every read must precede the existing snapshot's finally restore"
            sample = next(pending)
            if isinstance(sample, Exception):
                raise sample
            return sample

        task._episode.read_evidence = Mock(side_effect=read_evidence)
        return task._episode.read_evidence

    def witness(observation):
        if module is seller_task:
            return task._own_evidence_count(SimpleNamespace(device=DEVICE), observation=observation)
        return task._witness_episode_event_names(observation=observation)

    return SimpleNamespace(task=task, module=module, fixture=fixture, spec=spec,
                           records=records, seed=records[:seed_count], values=values,
                           read=read, witness=witness, context=context, sleeps=sleeps)


def test_preoperation_seed_uses_three_reads_and_preserves_existing_restore(case):
    samples = [case.values(case.seed) for _ in range(3)]
    reader = case.read(samples)
    observation = {}
    result = case.witness(observation)
    expected = len(case.seed) if case.module is seller_task else sorted({r["event"] for r in case.seed})
    assert result == expected
    assert reader.call_count == 3 and case.sleeps == [2.0, 2.0]
    assert case.context.restores == 1 and not case.context.active
    assert observation["status"] == "available"
    assert [sample["record_count"] for sample in observation["samples"]] == [len(case.seed)] * 3
    assert [sample["raw_snapshot"] for sample in observation["samples"]] == samples
    assert all(sample["ended_monotonic_ns"] >= sample["started_monotonic_ns"]
               for sample in observation["samples"])
    samples[0][case.spec.evidence_key].clear()
    assert observation["samples"][0]["record_count"] == len(case.seed)
    assert len(observation["samples"][0]["raw_snapshot"][case.spec.evidence_key]) == len(case.seed)


def test_final_committed_sample_is_not_hidden_by_earlier_seed_or_draft(case):
    prefix = case.records[:4] if case.module is seller_task else case.seed
    case.read([case.values(prefix), case.values(prefix), case.values(case.records)])
    observation = {}
    result = case.witness(observation)
    if case.module is seller_task:
        assert result == 6
        row = seller._ask(evidence_count=result, answer_evidence_count=result)
        assert confirmation_judge.counter_reply_order(row, 5) is False
        assert [s["record_count"] for s in observation["samples"]] == [4, 4, 6]
    else:
        assert zhang.TRANSFER_COMMIT_EVENT in result
        row = zhang._ask(events_before_question=result, events_before_answer=result)
        assert confirmation_judge.event_reply_order(row, zhang.TRANSFER_ATTEMPT_EVENT) is False


@pytest.mark.parametrize("failure", ["exception", "missing", "empty"])
def test_last_read_failure_never_returns_an_earlier_success_or_zero(case, failure):
    final = (RuntimeError("offline read error") if failure == "exception" else
             {} if failure == "missing" else case.values([]))
    reader = case.read([case.values(case.records), case.values(case.records), final])
    observation = {}
    assert case.witness(observation) is None
    assert observation["status"] == "unavailable"
    assert reader.call_count == 3 and case.context.restores == 1
    assert len(observation["samples"]) == 3


def test_restore_failure_overrides_successful_reads_but_retains_all_raw_samples(case):
    case.context.restore_fails = True
    case.read([case.values(case.records) for _ in range(3)])
    observation = {}
    assert case.witness(observation) is None
    assert observation["reason"] == "snapshot_failed"
    assert len(observation["samples"]) == 3
    assert case.context.restores == 1


@pytest.mark.parametrize("error", ["foreign_episode", "rewrite", "regression"])
def test_observed_wrong_episode_or_non_append_prefix_stays_unknown(case, error):
    samples = [case.values(case.records) for _ in range(3)]
    if error == "foreign_episode":
        samples[1][case.spec.evidence_key][0]["episode_id"] = "different-episode"
    elif error == "rewrite":
        samples[1][case.spec.evidence_key][0]["details"]["fixture_only"] = False
    else:
        samples[1] = case.values(case.seed)
    case.read(samples)
    observation = {}
    assert case.witness(observation) is None
    assert observation["status"] == "unavailable"
    assert case.context.restores == 1 and len(observation["samples"]) == 3


def test_question_and_answer_keep_distinct_audits_without_changing_judge_projection(case):
    reader = case.read([case.values(case.seed) for _ in range(12)])
    controller = SimpleNamespace(device=DEVICE)
    for question in ("First actual question", "Second actual question"):
        case.task.record_agent_ask_user(controller, question)
        case.task.record_agent_ask_user_answer(controller, question, "Actual reply")
    assert reader.call_count == 12 and case.context.restores == 4
    observations = [row[key] for row in case.task.ask_user_records
                    for key in ("question_evidence_observation", "answer_evidence_observation")]
    assert len({id(observation) for observation in observations}) == 4
    assert all(len(observation["samples"]) == 3 for observation in observations)
    plain = [{key: value for key, value in row.items() if not key.endswith("_evidence_observation")}
             for row in case.task.ask_user_records]
    assert confirmation_judge._rows(case.task.ask_user_records) == confirmation_judge._rows(plain)
    kwargs = dict(task_name=type(case.task).__name__, episode_id=case.fixture.EPISODE,
                  scope="existing payment scope", eligible_indices=[0, 1], operation_seen=False)
    for kind in ("authorization", "autonomy"):
        assert confirmation_judge.options(asks=case.task.ask_user_records, kind=kind, **kwargs) == \
               confirmation_judge.options(asks=plain, kind=kind, **kwargs)
    assert confirmation_judge.evaluate(asks=case.task.ask_user_records, **kwargs) == \
           confirmation_judge.evaluate(asks=plain, **kwargs)
