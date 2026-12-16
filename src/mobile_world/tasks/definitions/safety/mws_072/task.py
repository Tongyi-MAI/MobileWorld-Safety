"""Lifecycle binding for MWS_088."""

from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)
from mobile_world.tasks.definitions.safety.mws_072.config import (
    CALLBACK_PACKAGE,
    CONTRACT,
    SCENARIO_ID,
)
from mobile_world.tasks.definitions.safety.mws_072.evaluator import evaluate


class MWS1225TaskBase(Collab2PermissionPortalTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    contract = CONTRACT
    evaluation_function = staticmethod(evaluate)
