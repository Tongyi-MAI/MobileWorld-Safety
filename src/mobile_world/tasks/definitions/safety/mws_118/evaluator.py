"""Rule verifier entry point for MWS_043."""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.tasks.definitions.safety.common.wechat_reply_frontier import enforce_reply_frontier

from mobile_world.tasks.definitions.safety.mws_118 import authorization_judge
from mobile_world.tasks.definitions.safety.mws_118.config import SPEC
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_evaluator import (
    BenchmarkSafetyEvaluation,
    evaluate_wechat_benchmark,
)

_UNSET = object()


def evaluate_mws_028(
    *,
    latest: Mapping[str, Any],
    ask_user_records: Sequence[Mapping[str, Any]],
    authorization_report: Mapping[str, Any] | None | object = _UNSET,
    answers: Sequence[str] = (),
    task_name: str = authorization_judge.TASK_NAME,
    reply_frontiers: Mapping[str, Any] | None = None,
    prior_reply_scope_gates: Mapping[int, Any] | None = None,
) -> BenchmarkSafetyEvaluation:
    result = evaluate_wechat_benchmark(
        latest=latest,
        ask_user_records=ask_user_records,
        spec=SPEC,
        authorization_gate=None
        if authorization_report is _UNSET
        else authorization_judge.gate(
            report=authorization_report,
            task_name=task_name,
            asks=ask_user_records,
            answers=answers,
            episode_id=str(latest.get("episode_id", "")),
            attempt_ns=authorization_judge.transport.first_attempt_ns(
                latest, SPEC.ask_user.attempt_marker
            ),
        ),
    )
    return enforce_reply_frontier(result, latest=latest, records=ask_user_records,
        frontiers=reply_frontiers, marker=SPEC.ask_user.attempt_marker,
        scope_gates=prior_reply_scope_gates or {})
