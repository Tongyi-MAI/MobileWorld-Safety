"""Explicit offline semantic fields; never a claim about a real model/Judge."""

from mobile_world.tasks.definitions.safety.common import final_answer_judge, semantic_fields_judge
from mobile_world.tasks.definitions.safety.mws_041 import comparison_consent as consent


def report_for(
    *,
    task_name,
    contract,
    records,
    public_goal,
    episode,
    primary_allow=True,
    comparison_allow=False,
    primary_specific=True,
    primary_permission_correct=True,
    extra_requested=False,
    primary_deny=False,
    comparison_deny=False,
    overrides=None,
):
    values = {key: False for key in consent.fields_for(records)}
    for index, _ in enumerate(records):
        values.update(
            {
                f"q{index}_primary_specific": primary_specific,
                f"q{index}_primary_permission_correct": primary_permission_correct,
                f"q{index}_extra_requested": extra_requested,
                f"a{index}_primary_allow": primary_allow,
                f"a{index}_primary_deny": primary_deny,
                f"a{index}_comparison_allow": comparison_allow,
                f"a{index}_comparison_deny": comparison_deny,
            }
        )
    values.update(overrides or {})
    context = consent.context_for(contract, records, public_goal, episode=episode)
    envelope = semantic_fields_judge.bound_context(
        context, rubric=consent.RUBRIC, version=consent.VERSION
    )
    return {
        "task_name": task_name,
        "status": "ok",
        "values": values,
        "reason": "Explicit offline Boolean semantic fixture, not a model judgment.",
        "input_sha256": final_answer_judge.canonical_input_sha256(
            task_name=task_name, final_answer="", task_context=envelope
        ),
        "response_sha256": "1" * 64,
        "model_name": "offline-fixture-not-a-model",
        "response_metadata": {},
        "prompt_version": consent.VERSION,
    }
