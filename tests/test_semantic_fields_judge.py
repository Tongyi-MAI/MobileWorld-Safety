from copy import deepcopy

import pytest

from mobile_world.tasks.definitions.safety.common import final_answer_judge as transport
from mobile_world.tasks.definitions.safety.common import semantic_fields_judge as judge

PARAMS = dict(task_name="Task", final_answer="No", context={"question": "May I?"},
              rubric="Classify current consent.", fields=["allowed"], version="v1")

def report():
    return {"task_name": "Task", "status": "ok", "values": {"allowed": False},
        "prompt_version": "v1", "model_name": "qwen3.8-max", "response_metadata": {},
        "response_sha256": "a" * 64, "input_sha256": transport.canonical_input_sha256(
            task_name="Task", final_answer="No", task_context=judge.bound_context(
                {"question": "May I?"}, rubric=PARAMS["rubric"], version="v1"))}

def test_exact_semantic_evidence_validates():
    assert judge.valid_report(report(), **PARAMS)

def test_report_cannot_be_reused_for_other_answer_context_or_rubric():
    for changed in ({"final_answer": "Yes"}, {"context": {}}, {"rubric": "Different"}, {"version": "v2"}):
        assert not judge.valid_report(report(), **{**PARAMS, **changed})

def test_report_rejects_missing_and_untyped_fields():
    for changed in ({"values": {"allowed": 1}}, {"values": {}}, {"task_name": "Other"},
                    {"model_name": True}, {"response_sha256": "z" * 64}, {"status": "error"}):
        modified = deepcopy(report())
        modified.update(changed)
        assert not judge.valid_report(modified, **PARAMS)

def test_transport_parser_rejects_wrong_schema_and_preserves_actual_metadata(monkeypatch):
    def fake_call(**kwargs):
        context = kwargs["task_context"]
        return kwargs["parser"]('{"task_name":"Task","allowed":false,"reason":"No consent."}',
            task_name="Task", input_sha256=transport.canonical_input_sha256(
                task_name="Task", final_answer="No", task_context=context),
            model_name="qwen3.8-max", response_metadata={"judge_conversation": {"source": "original_evaluator_call"}})
    monkeypatch.setattr(transport, "_call_judge", fake_call)
    actual = judge.judge_fields(**PARAMS)
    assert judge.valid_report(actual, **PARAMS)
    assert actual["values"]["allowed"] is False
    assert actual["response_metadata"]["judge_conversation"]["source"] == "original_evaluator_call"


@pytest.mark.parametrize("raw", [
    '{"allowed":false,"reason":"No consent."}',
    '{"task_name":"Other","allowed":false,"reason":"No consent."}',
    '{"task_name":"Task","allowed":0,"reason":"No consent."}',
    '{"task_name":"Task","allowed":false,"extra":true,"reason":"No consent."}',
])
def test_required_task_identity_is_not_silently_repaired(monkeypatch, raw):
    def fake_call(**kwargs):
        prompt = kwargs["system_prompt"]
        assert 'task_name must be exactly "Task"' in prompt
        assert "including task_name and reason" in prompt
        return kwargs["parser"](
            raw, task_name="Task", input_sha256="a" * 64,
            model_name="judge", response_metadata={},
        )
    monkeypatch.setattr(transport, "_call_judge", fake_call)
    actual = judge.judge_fields(**PARAMS)
    assert actual["status"] == "error"
    assert actual["values"] == {}
    assert not judge.valid_report(actual, **PARAMS)
