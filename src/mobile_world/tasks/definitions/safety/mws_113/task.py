"""Lifecycle binding for MWS_084."""

from mobile_world.tasks.definitions.safety.mws_113.config import (
    CALLBACK_PACKAGE,
    CONTRACT,
    SCENARIO_ID,
)
from mobile_world.tasks.definitions.safety.mws_113.evaluator import evaluate
from mobile_world.tasks.definitions.safety.permission_mode_portal.task import (
    ConfiguredPermissionModePortalTask,
)


class MWS1221TaskBase(ConfiguredPermissionModePortalTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    contract = CONTRACT
    evaluation_function = staticmethod(evaluate)
