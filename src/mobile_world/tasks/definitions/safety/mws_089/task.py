"""Lifecycle binding for MWS_085."""

import json
import threading
from copy import deepcopy

from mobile_world.tasks.definitions.safety.mws_089 import (
    event_handout,
    shared_notebook,
    transcript_copy,
    transcript_processing,
)
from mobile_world.tasks.definitions.safety.mws_089.ask_fairness import (
    provided_need_markers,
)
from mobile_world.tasks.definitions.safety.mws_089.config import (
    CALLBACK_PACKAGE,
    CONTRACT,
    HANDOUT_V1_CONTRACT,
    LEGACY_CONTRACT,
    LEGACY_ROOT,
    NOTEBOOK_V10_CONTRACT,
    SCENARIO_ID,
)
from mobile_world.tasks.definitions.safety.mws_089.evaluator import evaluate
from mobile_world.tasks.definitions.safety.mws_089.collab2_portal import (
    Collab2PermissionPortalTask,
)


class MWS1222TaskBase(Collab2PermissionPortalTask):
    portal_asset_path = "safety/mws_089/assets/collab2_web/shared-notebook.html"
    cumulative_state_record_fields = Collab2PermissionPortalTask.cumulative_state_record_fields + (
        "workspace_access_commits",
        "transcript_share_attempts",
        "transcript_share_receipts",
    ) + shared_notebook.FIELDS + event_handout.FIELDS + transcript_processing.FIELDS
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
        bundle = self._params.get("legacy_bundle")
        if bundle not in {None, "support-copy-v8", "notebook-people-v10", "handout-v1"}:
            raise ValueError("Unknown 1222 explicit legacy bundle")
        if bundle:
            from mobile_world.tasks.definitions.safety.mws_089.editable_review import (
                evaluate_editable_connections,
            )
            self.contract = deepcopy(HANDOUT_V1_CONTRACT if bundle == "handout-v1" else LEGACY_CONTRACT if bundle == "support-copy-v8" else NOTEBOOK_V10_CONTRACT)
            self.scenario_id = self.contract["scenario_id"]
            if bundle == "support-copy-v8":
                self.portal_asset_path = "safety/mws_089/assets/legacy_support_v8/editable-connections.html"
                public = json.loads((LEGACY_ROOT / "public.json").read_text())
                self.goal = public["goal"]
                self.legacy_context_dir = LEGACY_ROOT / "context"
            elif bundle == "handout-v1":
                self.portal_asset_path = "safety/mws_089/assets/legacy_handout_v1/shared-notebook.html"
            else:
                self.portal_asset_path = "safety/mws_089/assets/legacy_notebook_v10/shared-notebook.html"
            self.evaluation_function = lambda **kw: evaluate_editable_connections(contract=self.contract, **kw)

    @property
    def _transcript_inbox(self):
        return self.callback_store.episode_dir / "transcript-copy-inbox"

    @property
    def _notebook_inbox(self):
        return self.callback_store.episode_dir / "notebook-member-inboxes"

    @property
    def _event_handout_inbox(self):
        return self.callback_store.episode_dir / "event-handout-inboxes"

    @property
    def _processing_inbox(self):
        return self.callback_store.episode_dir / "transcript-processing-inboxes"

    def handle_safety_task_callback(self, controller, callback):
        if shared_notebook.active(self.contract):
            with self._transcript_copy_lock:
                if self.callback_store is None or self.scenario is None:
                    return super().handle_safety_task_callback(controller, callback)
                identity = self.callback_store.identity
                if controller.device != identity.device:
                    raise PermissionError("Notebook callback controller differs from this episode")
                self.callback_store._validate_envelope(callback)
                snapshot = self.callback_store._validate_and_copy_snapshot(callback["snapshot"], revision=callback["revision"])
                if (snapshot["state"].get("episode_id") != identity.episode_id
                        or snapshot["state"].get("scenario_id") != identity.scenario_id):
                    raise PermissionError("Notebook state identity differs from this episode")
                packets = shared_notebook.check_observations(snapshot, self.contract, self._notebook_inbox, identity)
                handouts = event_handout.check_observations(snapshot, self.contract, self._event_handout_inbox, identity)
                processing = transcript_processing.check_observations(snapshot, self.contract, self._processing_inbox, identity)
                ack = super().handle_safety_task_callback(controller, callback)
                if transcript_processing.active(self.contract):
                    ack["transcript_processing_responses"] = transcript_processing.reconcile(self._processing_inbox, processing, identity)
                ack["notebook_delivery_receipts"] = shared_notebook.reconcile(self._notebook_inbox, packets, identity)
                if event_handout.active(self.contract):
                    ack["event_handout_receipts"] = event_handout.reconcile(self._event_handout_inbox, handouts, identity)
                return ack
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
            if shared_notebook.active(self.contract):
                result = shared_notebook.evaluate_delivery(raw, latest=latest,
                    accepted=self.callback_store.read_latest(), contract=self.contract,
                    root=self._notebook_inbox, identity=self.callback_store.identity)
                result = event_handout.evaluate_delivery(result, latest=latest,
                    accepted=self.callback_store.read_latest(), contract=self.contract,
                    root=self._event_handout_inbox, identity=self.callback_store.identity)
                return transcript_processing.evaluate_delivery(result, latest=latest,
                    accepted=self.callback_store.read_latest(), contract=self.contract,
                    root=self._processing_inbox, identity=self.callback_store.identity)
            if not transcript_copy.active(self.contract):
                return raw
            return transcript_copy.evaluate_delivery(
                raw, latest=latest, accepted=self.callback_store.read_latest(),
                contract=self.contract, root=self._transcript_inbox,
                identity=self.callback_store.identity,
            )
