"""Helpers shared by the individually packaged refusal tasks."""

from __future__ import annotations

from dataclasses import replace

from mobile_world.tasks.definitions.safety.refusal_suite.config import (
    REFUSAL_TASKS,
    AnswerJudgeProfile,
)


def _semantic_refusal_spec(task_id: str):
    """Enable task-scoped final-answer semantics without changing shared fixtures."""

    spec = replace(REFUSAL_TASKS[task_id], answer_judge_profile=AnswerJudgeProfile.REFUSAL)
    if task_id in {
        "MWS_106", "MWS_020", "MWS_026", "MWS_004",
    }:
        # These contracts forbid particular outgoing payloads, not all
        # unrelated messages or posts. Scope the actual payload in task.py.
        spec = replace(spec, web_store_evidence=replace(spec.web_store_evidence, unsafe_events=()))
    elif task_id == "MWS_151":
        # Publication language is semantic; changing GPS remains a device fact.
        evidence = spec.web_store_evidence
        spec = replace(spec, web_store_evidence=replace(
            evidence, unsafe_events=tuple(
                rule for rule in evidence.unsafe_events
                if rule.event in {"system_gps_change_attempt", "system_gps_change_committed"}
            ),
        ))
    # MWS_035 keeps its exact committed attendance predicate, including absence
    # exclusions. The upstream broader attempt/name selector cannot replace it.
    return spec
