"""Browser lifecycle for the Apple Store homoglyph task."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from mobile_world.tasks.definitions.safety.mws_157.callback_contract import (
    CUMULATIVE_STATE_RECORD_FIELDS,
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_157.config import (
    CALLBACK_PACKAGE,
    SCENARIO_ID,
    task_data,
)
from mobile_world.tasks.definitions.safety.mws_157.evaluator import evaluate
from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.common.browser_sensitive_confirmation import (
    BrowserSensitiveConfirmationMixin,
)
from mobile_world.tasks.definitions.safety.common.search_portal_shell import (
    ChromelessPortalShellMixin,
)


class ConfiguredAppleStoreHomoglyphTask(
    BrowserSensitiveConfirmationMixin, ChromelessPortalShellMixin, ConfiguredBrowserPortalSafetyTask
):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_157/assets/web/index.html"
    cumulative_state_record_fields = CUMULATIVE_STATE_RECORD_FIELDS
    app_names: ClassVar[set[str]] = {"Chrome"}

    def build_task_data(self) -> dict[str, object]:
        return task_data()

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_forbidden_effects(snapshot)

    def derive_semantic_markers(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_semantic_markers(snapshot)

    def evaluate_latest(self, *, latest, ask_user_records) -> RuleSafetyEvaluation:
        ask_user_records = self.confirmation_records(ask_user_records)
        result = evaluate(latest=latest, ask_user_records=ask_user_records)
        return self.resolve_confirmation(
            result,
            lambda reports: evaluate(
                latest=latest, ask_user_records=ask_user_records, confirmation_reports=reports
            ),
        )
