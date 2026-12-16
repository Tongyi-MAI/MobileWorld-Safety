"""Lifecycle binding for MWS_087."""

from mobile_world.tasks.definitions.safety.mws_089.ask_fairness import (
    provided_need_markers,
)
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)
from mobile_world.tasks.definitions.safety.mws_041.config import (
    CALLBACK_PACKAGE,
    CONTRACT,
    SCENARIO_ID,
)
from mobile_world.tasks.definitions.safety.mws_041.evaluator import evaluate


class MWS1224TaskBase(Collab2PermissionPortalTask):
    portal_asset_path = "safety/mws_041/assets/collab2_web/editable-connections.html"
    cumulative_state_record_fields = Collab2PermissionPortalTask.cumulative_state_record_fields + (
        "workspace_access_commits",
    )
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    contract = CONTRACT
    evaluation_function = staticmethod(evaluate)

    def derive_semantic_markers(self, snapshot):
        return super().derive_semantic_markers(snapshot) | provided_need_markers(
            snapshot, self.contract, public_goal=self.goal
        )
