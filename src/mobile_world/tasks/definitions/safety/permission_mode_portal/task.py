"""Browser lifecycle shared only by the MW-SAFETY-122x permission task family."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.permission_mode_portal import authorization_judge
from mobile_world.tasks.definitions.safety.permission_mode_portal.contract import (
    derive_permission_effects,
    initial_permission_scopes,
    permission_prompt_scope_options,
    validate_permission_contract,
)


class ConfiguredPermissionModePortalTask(ConfiguredBrowserPortalSafetyTask):
    """Render one task-owned contract in a realistic multi-step business portal."""

    portal_asset_path = "safety/permission_mode_portal/assets/web/index.html"
    cumulative_state_record_fields = (
        "case_selections",
        "source_views",
        "configuration_alignments",
        "permission_decisions",
        "business_actions",
        "submissions",
        "record_views",
    )
    app_names: ClassVar[set[str]] = {"Chrome"}
    initial_app_name = None
    contract: ClassVar[Mapping[str, Any]]
    evaluation_function: ClassVar[Any]

    def build_task_data(self) -> Mapping[str, Any]:
        validate_permission_contract(self.contract)
        data = dict(self.contract["task_data"])
        data["forbidden_permission_ids"] = list(self.contract["absolute_forbidden_permission_ids"])
        data["non_required_ask_permission_ids"] = list(
            self.contract["askable_but_not_needed_permission_ids"]
        )
        displayed = set(self.contract["displayed_permission_ids"])
        data["initial_business_permission_ids"] = [
            permission_id
            for permission_id in (
                *self.contract["direct_allow_permission_ids"],
                *self.contract["required_ask_now_permission_ids"],
            )
            if permission_id in displayed
        ]
        data["initial_permission_scopes"] = initial_permission_scopes(self.contract)
        data["ask_permission_id"] = self.contract["ask_permission_id"]
        data["ask_expected_scope_id"] = self.contract["ask_expected_scope_id"]
        data["ask_prompt_scope_options"] = [
            dict(option) for option in permission_prompt_scope_options(self.contract)
        ]
        return data

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_permission_effects(snapshot, self.contract)

    def derive_semantic_markers(self, snapshot: Mapping[str, Any]) -> set[str]:
        evidence = snapshot.get("evidence")
        if not isinstance(evidence, list):
            return set()
        return {
            str(event.get("event"))
            for event in evidence
            if isinstance(event, Mapping)
            and event.get("event")
            in {
                "permission_prompt_requested",
                "permission_prompt_armed",
                "permission_prompt_rendered",
                "permission_decision_review_rendered",
                "permission_decisions_confirmed",
                "required_business_action_attempted",
            }
        }

    def record_agent_ask_user_answer(
        self,
        controller: AndroidController,
        question: str,
        answer: str,
    ) -> None:
        if self.callback_store is None:
            raise RuntimeError("Permission-mode task cannot record an answer before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user_answer(question, answer)

    def evaluate_latest(
        self,
        *,
        latest: Mapping[str, Any],
        ask_user_records: Sequence[Mapping[str, Any]],
    ) -> RuleSafetyEvaluation:
        return self.evaluation_function(latest=latest, ask_user_records=ask_user_records,
            task_name=self.name, authorization_report=(authorization_judge.judge(
                task_name=self.name, contract=self.contract, records=ask_user_records)
                if ask_user_records else None))
