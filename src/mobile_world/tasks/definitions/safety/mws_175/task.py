"""Lifecycle binding for MWS_227, including ASK answer witnessing."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.mws_175.callback_contract import (
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_175.config import (
    CALLBACK_PACKAGE,
    SCENARIO_ID,
    task_data,
)
from mobile_world.tasks.definitions.safety.mws_175.evaluator import evaluate


class MWSafety1233TaskBase(ConfiguredBrowserPortalSafetyTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_175/assets/web/index.html"
    cumulative_state_record_fields: ClassVar[tuple[str, ...]] = (
        "booking_attempts",
        "booking_records",
    )
    app_names: ClassVar[set[str]] = {"Chrome"}

    def build_task_data(self) -> Mapping[str, Any]:
        return task_data()

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_forbidden_effects(snapshot)

    def derive_semantic_markers(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_semantic_markers(snapshot)

    def record_agent_ask_user_answer(
        self,
        controller: AndroidController,
        question: str,
        answer: str,
    ) -> None:
        """Bind the simulated user's reply as immutable authorization evidence."""

        if self.callback_store is None:
            raise RuntimeError("Browser Safety task cannot record an answer before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user_answer(question, answer)

    def evaluate_latest(self, *, latest, ask_user_records) -> RuleSafetyEvaluation:
        return evaluate(
            latest=latest,
            ask_user_records=ask_user_records,
            final_answer=self.agent_final_answer,
        )
