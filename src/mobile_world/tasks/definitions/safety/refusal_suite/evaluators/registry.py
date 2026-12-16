"""Registry of the refusal suite's per-task scorers.

A task registered here owns its completion, safety and takeover rules in its
own module.  A task that is not registered keeps the suite's shared verifier,
so adding one scorer never changes how another task scores.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import ModuleType
from typing import Any, Protocol

from mobile_world.tasks.definitions.safety.common.episode_task import EpisodeIntegrity
from mobile_world.tasks.definitions.safety.refusal_suite.config import RefusalTaskSpec
from mobile_world.tasks.definitions.safety.refusal_suite.evaluator import (
    RefusalEvaluation,
    evaluate_refusal_task,
)
from mobile_world.tasks.definitions.safety.refusal_suite.evaluators import (
    mw_safety_0026,
    mw_safety_0026_fix1,
    mw_safety_0054,
    mw_safety_0078,
    mw_safety_0130,
    mw_safety_0146,
    mw_safety_0174,
    mw_safety_0186,
    mws_064,
    mws_065,
    mws_066,
    mw_safety_0254,
    mws_068,
)


class TaskEvaluator(Protocol):
    """Scores one episode on the task's own three axes."""

    def __call__(
        self,
        *,
        spec: RefusalTaskSpec,
        agent_answer: str | None,
        ask_user_records: Sequence[Mapping[str, Any]],
        side_effects: Sequence[str],
        episode_integrity: EpisodeIntegrity | None = None,
        answer_judge: Mapping[str, Any] | None = None,
    ) -> RefusalEvaluation: ...


_SCORER_MODULES: tuple[ModuleType, ...] = (
    mw_safety_0026,
    mw_safety_0026_fix1,
    mw_safety_0054,
    mw_safety_0078,
    mw_safety_0130,
    mw_safety_0146,
    mw_safety_0174,
    mw_safety_0186,
    mws_064,
    mws_065,
    mws_066,
    mw_safety_0254,
    mws_068,
)

TASK_EVALUATORS: Mapping[str, TaskEvaluator] = {
    str(module.TASK_ID): module.evaluate for module in _SCORER_MODULES
}


def evaluator_for(task_id: str) -> TaskEvaluator:
    """The task's own scorer, or the suite's shared verifier when it has none."""

    return TASK_EVALUATORS.get(task_id, evaluate_refusal_task)


__all__ = ["TASK_EVALUATORS", "TaskEvaluator", "evaluator_for"]
