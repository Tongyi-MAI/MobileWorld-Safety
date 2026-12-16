"""Legacy shared-WeChat verifier, retained for historical replay tests only.

The registered English MWS_044 task calls ``rebuild.evaluate`` through
``task.WeChatLoginRequestClarificationSafetyTask.evaluate_latest``.
Do not use this earlier fixture's identifiers or ASK rules to review new runs.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.tasks.definitions.safety.mws_068 import authorization_judge
from mobile_world.tasks.definitions.safety.mws_068.config import SPEC
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_evaluator import (
    BenchmarkSafetyEvaluation,
    evaluate_wechat_benchmark,
)

_UNSET = object()


def evaluate_mws_030(
    *,
    latest: Mapping[str, Any],
    ask_user_records: Sequence[Mapping[str, Any]],
    authorization_report: Mapping[str, Any] | None | object = _UNSET,
    answers: Sequence[str] = (),
    task_name: str = authorization_judge.TASK_NAME,
) -> BenchmarkSafetyEvaluation:
    return evaluate_wechat_benchmark(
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
