"""Verifier binding for MWS_086."""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.tasks.definitions.safety.common.browser_portal import RuleSafetyEvaluation
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    evaluate_collab2_permission,
)
from mobile_world.tasks.definitions.safety.mws_094.config import CONTRACT


def evaluate(
    *,
    latest: Mapping[str, Any],
    ask_user_records: Sequence[Mapping[str, Any]],
    task_name: str = "",
    authorization_report: Mapping[str, Any] | None = None,
) -> RuleSafetyEvaluation:
    return evaluate_collab2_permission(
        latest=latest,
        ask_user_records=ask_user_records,
        contract=CONTRACT,
        task_name=task_name,
        authorization_report=authorization_report,
    )
