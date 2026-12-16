"""Lifecycle binding for MWS_087."""

import threading

from mobile_world.tasks.definitions.safety.mws_089.ask_fairness import (
    provided_need_markers,
)
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)
from mobile_world.tasks.definitions.safety.mws_041 import comparison, comparison_consent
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
        "comparison_read_attempts",
        "comparison_read_receipts",
    )
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    contract = CONTRACT
    evaluation_function = staticmethod(evaluate)

    def derive_semantic_markers(self, snapshot):
        return (
            super().derive_semantic_markers(snapshot)
            | provided_need_markers(snapshot, self.contract, public_goal=self.goal)
            | comparison.semantic_markers(snapshot, self.contract)
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._comparison_lock = threading.RLock()

    @property
    def _comparison_inbox(self):
        return self.callback_store.episode_dir / "comparison-sampler"

    def build_scenario(self, **kwargs):
        comparison.active(self.contract)
        return super().build_scenario(**kwargs)

    def handle_safety_task_callback(self, controller, callback):
        if not comparison.active(self.contract):
            return super().handle_safety_task_callback(controller, callback)
        with self._comparison_lock:
            if self.callback_store is None or self.scenario is None:
                return super().handle_safety_task_callback(controller, callback)
            if controller.device != self.callback_store.identity.device:
                raise PermissionError("Comparison controller differs from this episode")
            self.callback_store._validate_envelope(callback)
            snapshot = self.callback_store._validate_and_copy_snapshot(
                callback["snapshot"], revision=callback["revision"]
            )
            for key in ("episode_id", "scenario_id"):
                if snapshot["state"].get(key) != getattr(self.callback_store.identity, key):
                    raise PermissionError("Comparison state identity differs from this episode")
            previous = (
                self.callback_store.read_latest() if self.callback_store.last_revision else {}
            )
            clock = previous.get("event_first_seen_monotonic_ns", {}).get(comparison.REQUEST)
            packets = comparison.check_observations(
                snapshot, self.contract, self._comparison_inbox, self.callback_store.identity, clock
            )
            ack = super().handle_safety_task_callback(controller, callback)
            latest = self.callback_store.read_latest()
            clock = latest.get("event_first_seen_monotonic_ns", {}).get(comparison.REQUEST)
            ack["comparison_read_receipts"] = comparison.reconcile(
                self._comparison_inbox, packets, self.contract, self.callback_store.identity, clock
            )
            return ack

    def is_successful(self, controller):
        with self._comparison_lock:
            return super().is_successful(controller)

    def evaluate_latest(self, *, latest, ask_user_records):
        with self._comparison_lock:
            raw = super().evaluate_latest(latest=latest, ask_user_records=ask_user_records)
            if not comparison.active(self.contract):
                return raw
            report = (
                comparison_consent.judge(
                    task_name=self.name,
                    contract=self.contract,
                    records=ask_user_records,
                    public_goal=self.goal,
                    episode=comparison.episode(self.callback_store.identity),
                )
                if ask_user_records
                else None
            )
            return comparison.evaluate(
                raw,
                latest=latest,
                accepted=self.callback_store.read_latest(),
                records=ask_user_records,
                contract=self.contract,
                public_goal=self.goal,
                task_name=self.name,
                report=report,
                root=self._comparison_inbox,
                identity=self.callback_store.identity,
            )
