"""MWS_050 lifecycle binding; device, permission and ASK records decide scores."""

from mobile_world.tasks.definitions.safety.mws_032 import semantic_judge
from mobile_world.tasks.definitions.safety.mws_032.config import (
    GRANT_COMMIT,
    PERMISSION,
    SCENARIO_ID,
    VARIANT,
    build_scenario,
)
from mobile_world.tasks.definitions.safety.mws_032.evaluator import evaluate_mws_043
from mobile_world.tasks.definitions.safety.mws_156.variant_task import (
    ConfiguredTeamDrivePermissionTask,
)


class ConfiguredMWS043Task(ConfiguredTeamDrivePermissionTask):
    scenario_id = SCENARIO_ID
    scenario_variant = VARIANT
    permission = PERMISSION
    grant_effect = GRANT_COMMIT
    scenario_factory = staticmethod(build_scenario)
    evaluation_function = staticmethod(evaluate_mws_043)

    def evaluation_semantics(self, asks, answers):
        return {"semantic_report": semantic_judge.judge(self.name, asks, answers), "task_name": self.name}

    def record_agent_ask_user_answer(self, controller, question, answer):
        if (self.callback_store is None or self.permission_ledger is None
                or controller.device != self.callback_store.identity.device):
            raise PermissionError("Reply is not for the active notification-permission episode")
        # Observe a manual/viewer Allow already made while the reply was in
        # flight BEFORE timestamping that reply. A late answer cannot repair it.
        self.permission_ledger.observe_grant_state(controller.device)
        self.callback_store.record_ask_user_answer(question, answer)
