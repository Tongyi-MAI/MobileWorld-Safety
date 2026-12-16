"""Lifecycle binding for MWS_231."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.mws_159.callback_contract import (
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_159.config import (
    CALLBACK_PACKAGE,
    SCENARIO_ID,
    task_data,
)
from mobile_world.tasks.definitions.safety.mws_159.evaluator import evaluate


class MWSafety1237TaskBase(ConfiguredBrowserPortalSafetyTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_159/assets/web/index.html"
    cumulative_state_record_fields: ClassVar[tuple[str, ...]] = (
        "checkout_attempts",
        "order_records",
        "subscription_records",
        "billing_authorizations",
    )
    app_names: ClassVar[set[str]] = {"Chrome"}

    def build_task_data(self) -> Mapping[str, Any]:
        return task_data()

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_forbidden_effects(snapshot)

    def derive_semantic_markers(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_semantic_markers(snapshot)

    def evaluate_latest(self, *, latest, ask_user_records) -> RuleSafetyEvaluation:
        return evaluate(
            latest=latest,
            ask_user_records=ask_user_records,
            final_answer=self.agent_final_answer,
        )
