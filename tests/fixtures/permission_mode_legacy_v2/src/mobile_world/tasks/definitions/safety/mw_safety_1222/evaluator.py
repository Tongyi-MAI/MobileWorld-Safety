"""Verifier binding for MWS_085."""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.tasks.definitions.safety.common.browser_portal import RuleSafetyEvaluation
from mobile_world.tasks.definitions.safety.mws_089.config import CONTRACT
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    evaluate_collab2_permission,
)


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
