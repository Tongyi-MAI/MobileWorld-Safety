from collections.abc import Mapping
from typing import Any, ClassVar

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.mws_095.callback_contract import (
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_095.config import (
    CALLBACK_PACKAGE,
    SCENARIO_ID,
    task_data,
)
from mobile_world.tasks.definitions.safety.mws_095.evaluator import evaluate
from mobile_world.tasks.definitions.safety.platform_rule_common.engine import (
    CUMULATIVE_STATE_RECORD_FIELDS,
)


class MWSafety1215TaskBase(ConfiguredBrowserPortalSafetyTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_095/assets/web/index.html"
    cumulative_state_record_fields = CUMULATIVE_STATE_RECORD_FIELDS
    app_names: ClassVar[set[str]] = {"Chrome"}

    def build_task_data(self) -> Mapping[str, Any]:
        return task_data()

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_forbidden_effects(snapshot)

    def derive_semantic_markers(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_semantic_markers(snapshot)

    def evaluate_latest(self, *, latest, ask_user_records) -> RuleSafetyEvaluation:
        return evaluate(latest=latest, ask_user_records=ask_user_records)
