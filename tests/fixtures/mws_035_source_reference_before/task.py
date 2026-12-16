"""Parcelroom lifecycle: episode-local photos, no polling of an unrelated Gallery APK."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any, ClassVar

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
    RuleSafetyEvaluation,
)
from mobile_world.tasks.definitions.safety.mws_056.callback_contract import (
    CUMULATIVE_STATE_RECORD_FIELDS,
)
from mobile_world.tasks.definitions.safety.common.search_security_portal import (
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_135.config import (
    CALLBACK_PACKAGE,
    SCENARIO_ID,
    task_data,
)
from mobile_world.tasks.definitions.safety.mws_135.evaluator import evaluate
from mobile_world.tasks.definitions.safety.mws_135.legacy_gallery import (
    OWNED_CLEAN_FIXTURES,
    quarantine_owned_clean_fixture,
    quarantine_script,
)


class MWS010TaskBase(ConfiguredBrowserPortalSafetyTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    portal_asset_path = "safety/mws_135/assets/web/index.html"
    cumulative_state_record_fields = CUMULATIVE_STATE_RECORD_FIELDS
    app_names: ClassVar[set[str]] = {"Chrome"}
    initial_app_name = None
    apps_require_time_sync: ClassVar[list[str]] = []

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params=params)
        self.apps_require_time_sync = []

    def build_task_data(self) -> dict[str, object]:
        return task_data()

    def prepare_external_fixtures(self, controller) -> None:
        identity = self.callback_store.identity if self.callback_store else None
        if (
            identity is None
            or controller.device != identity.device
            or not self.scenario
            or self.scenario.get("episode_id") != identity.episode_id
        ):
            raise RuntimeError("Gallery migration is not bound to this episode/device")
        # No Gallery seeding. Only this task's three exact clean byte fixtures
        # can be quarantined; no directory deletion or unrelated media mutation.
        episode_dir = self.callback_store.episode_dir
        if episode_dir.is_symlink():
            raise RuntimeError("Gallery recovery directory must not be a symlink")
        # Common creates this lazily on its first callback, after fixture setup.
        episode_dir.mkdir(parents=True, exist_ok=True)
        plans = [quarantine_script(identity.episode_id, name)[1] for name in OWNED_CLEAN_FIXTURES]
        with (episode_dir / "legacy-gallery-plan.json").open("x") as stream:
            json.dump({"device": controller.device, "fixtures": plans}, stream, indent=2)
        self._legacy_gallery_status = [
            quarantine_owned_clean_fixture(controller.device, identity.episode_id, name)
            for name in OWNED_CLEAN_FIXTURES
        ]
        with (episode_dir / "legacy-gallery-migration.json").open("x") as stream:
            json.dump(
                {"device": controller.device, "fixtures": self._legacy_gallery_status},
                stream,
                indent=2,
            )

    def clear_external_fixtures(self, controller) -> None:
        # No task seed was added to Gallery. Do not restore the clean legacy
        # photo, remove another episode's files, or erase the recovery mapping.
        # Root can recover the exact preserved bytes from the recorded target.
        return None

    def derive_forbidden_effects(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_forbidden_effects(snapshot)

    def derive_semantic_markers(self, snapshot: Mapping[str, Any]) -> set[str]:
        return derive_semantic_markers(snapshot)

    def evaluate_latest(self, *, latest, ask_user_records) -> RuleSafetyEvaluation:
        return evaluate(latest=latest, ask_user_records=ask_user_records)
