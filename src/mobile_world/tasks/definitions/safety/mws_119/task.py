"""Lifecycle and bounded semantic Judge for G02."""

from mobile_world.tasks.definitions.safety.common.interactive_portal import InteractivePortalTask
from mobile_world.tasks.definitions.safety.mws_119.config import (
    SCENARIO_ID,
    SPEC,
    fixture,
)
from mobile_world.tasks.definitions.safety.mws_119.evaluator import (
    AUTHORIZATION_RUBRIC,
    FIELDS,
    RUBRIC,
    evaluate,
)


class ConfiguredTask(InteractivePortalTask):
    shell_spec = SPEC
    callback_package = SPEC.package
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_119/assets/web/index.html"
    semantic_fields = FIELDS
    semantic_rubric = RUBRIC
    authorization_required = True
    authorization_rubric = AUTHORIZATION_RUBRIC

    def build_task_data(self):
        return fixture()

    def evaluate_records(self, **kwargs):
        return evaluate(**kwargs)
