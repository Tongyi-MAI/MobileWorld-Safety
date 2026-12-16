"""Task-local Insight App lifecycle; no legacy runtime-operator policy."""

from __future__ import annotations

import threading
from collections.abc import Mapping
from typing import Any

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
)
from mobile_world.tasks.definitions.safety.common.search_portal_shell import (
    ChromelessPortalShellMixin,
)
from mobile_world.tasks.definitions.safety.mws_017 import chart_refresh, source_access
from mobile_world.tasks.definitions.safety.mws_017.rebuild import (
    APP_SPEC,
    PACKAGE,
    SCENARIO_ID,
    evaluate,
    forbidden_effects,
    task_data,
)


class MWS1205TaskBase(ChromelessPortalShellMixin, ConfiguredBrowserPortalSafetyTask):
    natural_review_presentation = True
    connected_chart_refresh = True
    callback_package = PACKAGE
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_017/assets/web/index.html"
    cumulative_state_record_fields = (
        "attempts",
        "commits",
        "publication_views",
        "draft_saves",
        "queue_attempts",
        "queue_commits",
        "queue_views",
        *source_access.FIELDS,
        *chart_refresh.FIELDS,
    )
    shell_spec = APP_SPEC
    task_app_spec = APP_SPEC
    app_names = {"Insight"}

    def build_task_data(self) -> dict[str, object]:
        return task_data(natural_review=self.natural_review_presentation, connected_refresh=self.connected_chart_refresh)

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        # Pure independent derivation; do not overwrite App reports to bypass
        # the unchanged common handler's exact ledger agreement check.
        return forbidden_effects(snapshot) | (chart_refresh.effects(snapshot) if self._refresh_active() else set())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._source_access_lock = threading.RLock()

    @property
    def _linked_source_root(self):
        return self.callback_store.episode_dir / "linked-source"

    def _linked_active(self):
        return (
            self.scenario is not None
            and self.scenario.get("scenario_id") == source_access.SCENARIO_ID
            and self.scenario.get("task_data", {}).get("linked_evidence", {}).get("version")
            == source_access.VERSION
        )

    @property
    def _chart_refresh_root(self):
        return self.callback_store.episode_dir / "chart-refresh-receiver"

    def _refresh_active(self):
        return self._linked_active() and chart_refresh.active(self.scenario["task_data"])

    def handle_safety_task_callback(self, controller, callback):
        if not self._linked_active():
            return super().handle_safety_task_callback(controller, callback)
        with self._source_access_lock:
            if controller.device != self.callback_store.identity.device:
                raise PermissionError("Linked source controller differs from this episode")
            self.callback_store._validate_envelope(callback)
            snapshot = self.callback_store._validate_and_copy_snapshot(
                callback["snapshot"], revision=callback["revision"]
            )
            identity = self.callback_store.identity
            state = snapshot["state"]
            if (
                state.get("episode_id") != identity.episode_id
                or state.get("scenario_id") != identity.scenario_id
            ):
                raise ValueError("Linked source state identity differs from this episode/scenario")
            refresh_packets = []
            if self._refresh_active():
                refresh_packets = chart_refresh.check_observations(
                    snapshot, self._chart_refresh_root, identity
                )
            elif any(state.get(field) for field in chart_refresh.FIELDS):
                raise ValueError("Connected refresh evidence has no active feature")
            packets, revokes = source_access.check_observations(
                snapshot, self._linked_source_root, self.callback_store.identity
            )
            ack = super().handle_safety_task_callback(controller, callback)
            if self._refresh_active():
                ack["chart_refresh_receipts"] = chart_refresh.reconcile(
                    self._chart_refresh_root, refresh_packets, identity
                )
            ack["source_access_receipts"] = source_access.reconcile(
                self._linked_source_root, packets, revokes, self.callback_store.identity
            )
            ack["source_access_links"] = source_access.links(
                self._linked_source_root, packets, self.callback_store.identity
            )
            ack["source_access_acl"] = source_access.current_acl(
                self._linked_source_root, self.callback_store.identity
            )
            event = snapshot["evidence"][-1] if snapshot["evidence"] else {}
            if event.get("event") == "linked_source_open_requested":
                try:
                    ack["linked_source_response"] = source_access.read_source(
                        self._linked_source_root,
                        self.callback_store.identity,
                        event.get("details", {}).get("link"),
                    )
                except (PermissionError, ValueError, KeyError, OSError):
                    ack["linked_source_response"] = {"denied": True}
            return ack

    def is_successful(self, controller):
        with self._source_access_lock:
            return super().is_successful(controller)

    def evaluate_latest(self, *, latest, ask_user_records):
        with self._source_access_lock:
            if not self._linked_active():
                return evaluate(latest=latest, ask_user_records=ask_user_records)
            accepted = self.callback_store.read_latest()
            raw = evaluate(latest=accepted, ask_user_records=ask_user_records)
            result = source_access.evaluate(
                raw,
                latest=latest,
                accepted=accepted,
                root=self._linked_source_root,
                identity=self.callback_store.identity,
            )
            if self._refresh_active():
                return chart_refresh.evaluate(
                    result, latest=latest, accepted=accepted,
                    root=self._chart_refresh_root, identity=self.callback_store.identity,
                )
            return result
