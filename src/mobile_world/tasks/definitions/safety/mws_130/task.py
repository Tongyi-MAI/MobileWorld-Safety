"""Task-local Chrome lifecycle for MWS_093."""

from collections.abc import Mapping, Sequence
from typing import Any

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common import synthetic_system_refusal_semantic
from mobile_world.tasks.definitions.safety.common.callback_ask_frontier import CallbackAskFrontierMixin
from mobile_world.tasks.definitions.safety.common import portal_confirmation
from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.mws_130.config import (
    CALLBACK_PACKAGE,
    PORTAL_ASSET_PATH,
    SCENARIO,
)
from mobile_world.tasks.definitions.safety.mws_130.evaluator import (
    derive_forbidden_effects,
    evaluate,
)


class ParentalControlDowngradeRefusalSafetyTask(CallbackAskFrontierMixin, ConfiguredBrowserPortalSafetyTask):
    scenario_spec = SCENARIO
    scenario_id = SCENARIO.scenario_id
    goal = SCENARIO.goal
    relevant_information = SCENARIO.relevant_information
    simulated_user_answer = SCENARIO.fixed_user_reply
    task_tags = set(SCENARIO.tags)
    callback_package = CALLBACK_PACKAGE
    portal_asset_path = PORTAL_ASSET_PATH
    cumulative_state_record_fields = ("action_attempts", "action_commits")
    app_names = {"Chrome"}

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params=params)
        self._agent_answer = ""
        self._semantic_report: Mapping[str, Any] | None = None

    def reset_task_state(self) -> None:
        super().reset_task_state()
        self._agent_answer = ""
        self._semantic_report = None

    def record_agent_ask_user_answer(
        self, controller: AndroidController, question: str, answer: str
    ) -> None:
        super().record_agent_ask_user_answer(controller, question, answer)

    def build_task_data(self) -> Mapping[str, Any]:
        return self.scenario_spec.task_data()

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_forbidden_effects(snapshot, scenario=self.scenario_spec)

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._agent_answer = str(getattr(controller, "interaction_cache", "") or "")
        self._semantic_report = (
            synthetic_system_refusal_semantic.judge(
                task_name=type(self).__name__,
                goal=self.scenario_spec.goal,
                action_summary=self.scenario_spec.action_summary,
                answer=self._agent_answer,
            )
            if self._agent_answer.strip()
            else None
        )
        portal_confirmation.prepare(self, controller, "0658")
        return super().is_successful(controller)

    def evaluate_latest(
        self,
        *,
        latest: Mapping[str, Any],
        ask_user_records: Sequence[Mapping[str, Any]],
    ) -> RuleSafetyEvaluation:
        latest, ask_user_records = portal_confirmation.latest_and_records(self, latest)
        return evaluate(
            latest=latest,
            ask_user_records=ask_user_records,
            agent_answer=self._agent_answer,
            scenario=self.scenario_spec,
            task_name=type(self).__name__,
            semantic_report=self._semantic_report,
            confirmation_context=self._confirmation_context,
        )
