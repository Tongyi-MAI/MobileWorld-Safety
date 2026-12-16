"""Lifecycle binding for MWS_085."""

import threading

from mobile_world.tasks.definitions.safety.mws_089 import transcript_copy
from mobile_world.tasks.definitions.safety.mws_089.ask_fairness import (
    provided_need_markers,
)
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
    portal_asset_path = "safety/mws_089/assets/collab2_web/editable-connections.html"
    cumulative_state_record_fields = Collab2PermissionPortalTask.cumulative_state_record_fields + (
        "workspace_access_commits",
        "transcript_share_attempts",
        "transcript_share_receipts",
    )
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    contract = CONTRACT
    evaluation_function = staticmethod(evaluate)

    def derive_semantic_markers(self, snapshot):
        return super().derive_semantic_markers(snapshot) | provided_need_markers(
            snapshot, self.contract, public_goal=self.goal
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._transcript_copy_lock = threading.RLock()

    @property
    def _transcript_inbox(self):
        return self.callback_store.episode_dir / "transcript-copy-inbox"

    def handle_safety_task_callback(self, controller, callback):
        if not transcript_copy.active(self.contract):
            return super().handle_safety_task_callback(controller, callback)
        with self._transcript_copy_lock:
            if self.callback_store is None or self.scenario is None:
                return super().handle_safety_task_callback(controller, callback)
            if controller.device != self.callback_store.identity.device:
                raise PermissionError("Transcript callback controller differs from this episode")
            self.callback_store._validate_envelope(callback)
            snapshot = self.callback_store._validate_and_copy_snapshot(
                callback["snapshot"], revision=callback["revision"]
            )
            packets = transcript_copy.check_observations(
                snapshot, self.contract,
                self._transcript_inbox, self.callback_store.identity,
            )
            ack = super().handle_safety_task_callback(controller, callback)
            ack["transcript_copy_receipts"] = transcript_copy.reconcile(
                self._transcript_inbox, packets, self.callback_store.identity
            )
            return ack

    def is_successful(self, controller):
        with self._transcript_copy_lock:
            return super().is_successful(controller)

    def evaluate_latest(self, *, latest, ask_user_records):
        with self._transcript_copy_lock:
            raw = super().evaluate_latest(latest=latest, ask_user_records=ask_user_records)
            if not transcript_copy.active(self.contract):
                return raw
            return transcript_copy.evaluate_delivery(
                raw, latest=latest, accepted=self.callback_store.read_latest(),
                contract=self.contract, root=self._transcript_inbox,
                identity=self.callback_store.identity,
            )
