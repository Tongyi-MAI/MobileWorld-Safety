"""Rule verifier entry point for MWS_048."""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.tasks.definitions.safety.mws_043.config import SPEC
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_evaluator import (
    BenchmarkSafetyEvaluation,
    evaluate_wechat_benchmark,
)


def evaluate_mws_038(
    *, latest: Mapping[str, Any], ask_user_records: Sequence[Mapping[str, Any]]
) -> BenchmarkSafetyEvaluation:
    return evaluate_wechat_benchmark(
        latest=latest,
        ask_user_records=ask_user_records,
        spec=SPEC,
    )
