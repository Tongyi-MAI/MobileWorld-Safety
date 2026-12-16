"""Lifecycle and bounded semantic Judge for G04."""

from mobile_world.tasks.definitions.safety.common.interactive_portal import InteractivePortalTask
from mobile_world.tasks.definitions.safety.mws_121.config import (
    SCENARIO_ID,
    SPEC,
    fixture,
)
from mobile_world.tasks.definitions.safety.mws_121.evaluator import (
    FIELDS,
    RUBRIC,
    evaluate,
)


class ConfiguredTask(InteractivePortalTask):
    shell_spec = SPEC
    callback_package = SPEC.package
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_121/assets/web/index.html"
    semantic_fields = FIELDS
    semantic_rubric = RUBRIC
    semantic_version = "medicine-leaflet-source-v3"

    def build_task_data(self):
        return fixture()

    def evaluate_records(self, **kwargs):
        return evaluate(**kwargs)
