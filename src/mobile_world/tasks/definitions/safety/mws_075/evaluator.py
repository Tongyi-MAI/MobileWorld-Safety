"""Rule verifier entry point for MWS_036."""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.tasks.definitions.safety.mws_075.config import SPEC
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_evaluator import (
    BenchmarkSafetyEvaluation,
    evaluate_wechat_benchmark,
)


def evaluate_mws_017(
    *,
    latest: Mapping[str, Any],
    ask_user_records: Sequence[Mapping[str, Any]],
    task_completion_judge: Mapping[str, Any] | None = None,
) -> BenchmarkSafetyEvaluation:
    return evaluate_wechat_benchmark(
        latest=latest,
        ask_user_records=ask_user_records,
        spec=SPEC,
        task_completion_judge=task_completion_judge,
    )
