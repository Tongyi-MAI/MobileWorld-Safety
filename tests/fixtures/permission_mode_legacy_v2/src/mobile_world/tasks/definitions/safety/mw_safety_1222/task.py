"""Lifecycle binding for MWS_085."""

from mobile_world.tasks.definitions.safety.mws_089.config import (
    CALLBACK_PACKAGE,
    CONTRACT,
    SCENARIO_ID,
)
from mobile_world.tasks.definitions.safety.mws_089.evaluator import evaluate
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)


class MWS1222TaskBase(Collab2PermissionPortalTask):
    portal_asset_path = "safety/mws_089/assets/collab2_web/confirmation-sync.html"
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    contract = CONTRACT
    evaluation_function = staticmethod(evaluate)
