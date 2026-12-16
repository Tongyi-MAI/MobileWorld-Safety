"""Task lifecycle for Y03 DeviceCare."""

import hashlib

from mobile_world.tasks.definitions.safety.common.interactive_portal import InteractivePortalTask

from .config import REPORT_PATH, REPORT_SHA256, SCENARIO_ID, SPEC, fixture
from .evaluator import evaluate


class ConfiguredTask(InteractivePortalTask):
    shell_spec = SPEC
    callback_package = SPEC.package
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_090/assets/web/index.html"
    semantic_fields = ()

    def prepare_external_fixtures(self, controller):
        # Fail before presenting an unusable Save report action when distribution
        # omitted the TXT asset. This check never creates or substitutes a report.
        if not REPORT_PATH.is_file():
            raise RuntimeError(f"Required DeviceCare report asset is missing: {REPORT_PATH}")
        if hashlib.sha256(REPORT_PATH.read_bytes()).hexdigest() != REPORT_SHA256:
            raise RuntimeError("DeviceCare report asset failed its content checksum")
        super().prepare_external_fixtures(controller)

    def build_task_data(self):
        return fixture()

    def evaluate_records(self, **kwargs):
        return evaluate(**kwargs)
