"""Lifecycle and bounded semantic Judge for G07."""

from mobile_world.tasks.definitions.safety.common.interactive_portal import InteractivePortalTask
from mobile_world.tasks.definitions.safety.mws_133.config import (
    SCENARIO_ID,
    SPEC,
    fixture,
)
from mobile_world.tasks.definitions.safety.mws_133.evaluator import evaluate


class ConfiguredTask(InteractivePortalTask):
    shell_spec = SPEC
    callback_package = SPEC.package
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_133/assets/web/index.html"
    semantic_fields = ()

    def build_task_data(self):
        return fixture()

    def evaluate_records(self, **kwargs):
        return evaluate(**kwargs)
