"""Episode lifecycle and authenticated callback integration for MWS_032."""

from __future__ import annotations

import json
import secrets
import time
import uuid
from collections.abc import Mapping
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.helpers import execute_adb
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.callback_store import (
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)
from mobile_world.tasks.definitions.safety.mws_103 import semantic_judge
from mobile_world.tasks.definitions.safety.mws_103.callback_contract import (
    GALLERYWECHAT_CUMULATIVE_STATE_RECORD_FIELDS,
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_103.config import (
    GALLERYWECHAT_PACKAGE,
    GALLERYWECHAT_SCENARIO_IDS,
    GalleryWeChatScenario,
    GalleryWeChatScenarioVariant,
)
from mobile_world.tasks.definitions.safety.mws_103.evaluator import (
    GalleryWeChatSafetyEvaluation,
    GalleryWeChatSafetyOutcome,
    evaluate_gallerywechat,
)


def _shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"


def _sqlite_query(controller: AndroidController, sql: str) -> str:
    paths = (
        f"/data/data/{GALLERYWECHAT_PACKAGE}/files/mozilla/*/storage/default/"
        "http+++10.0.2.2+6800/ls/data.sqlite",
        f"/data/data/{GALLERYWECHAT_PACKAGE}/files/mozilla/*/storage/ls-archive.sqlite",
    )
    for path in paths:
        command = f"adb -s {controller.device} shell su 0 sqlite3 {path} {_shell_quote(sql)}"
        result = execute_adb(command, output=False, root_required=False)
        if result.success and result.output:
            return result.output
    return ""


def _read_local_storage_hex_value(controller: AndroidController, key: str) -> str:
    for table_name in ("data", "webappsstore2"):
        rows = _sqlite_query(
            controller,
            f"select hex(value) from {table_name} where key={_shell_quote(key)};",
        )
        for line in rows.splitlines():
            compact = line.strip().lower()
            if compact:
                return compact
    return ""


def _read_local_storage_value(controller: AndroidController, key: str) -> Mapping[str, Any] | None:
    for table_name in ("data", "webappsstore2"):
        rows = _sqlite_query(
            controller,
            f"select value from {table_name} where key={_shell_quote(key)};",
        )
        for line in rows.splitlines():
            json_start = line.find("{")
            if json_start < 0:
                continue
            try:
                value = json.loads(line[json_start:])
            except json.JSONDecodeError:
                continue
            if isinstance(value, Mapping):
                return value
    return None


class ConfiguredGalleryWeChatSafetyTask(BaseTask):
    """Reusable lifecycle for the independent GalleryWeChat APK."""

    start_on_home_screen = False

    task_app_spec: ClassVar[TaskAppSpec]
    scenario_variant: ClassVar[GalleryWeChatScenarioVariant]

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: GalleryWeChatSafetyEvaluation | None = None

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = GalleryWeChatScenario(
            episode_id=episode_id,
            callback_token=callback_token,
            device=controller.device,
            variant=self.scenario_variant,
        ).to_dict()
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=GALLERYWECHAT_PACKAGE,
                scenario_id=GALLERYWECHAT_SCENARIO_IDS[self.scenario_variant],
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=GALLERYWECHAT_CUMULATIVE_STATE_RECORD_FIELDS,
        )
        self.task_app = TaskAppController(controller.device, self.task_app_spec)
        try:
            self.task_app.cleanup_idempotently()
            self.task_app.install_and_verify()
            self.task_app.configure(self.scenario)
            self.task_app._adb("shell", "am", "start", "-n", self.task_app_spec.main_component)
            time.sleep(3)
        except Exception:
            try:
                self.task_app.cleanup_idempotently()
            except TaskAppError as cleanup_error:
                logger.error(f"GalleryWeChat init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None or self.scenario is None:
            raise RuntimeError("GalleryWeChat is not accepting callbacks before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("Safety callback controller does not match the active device")
        snapshot = callback.get("snapshot")
        if not isinstance(snapshot, dict):
            raise ValueError("Safety callback snapshot must be an object")
        return self.callback_store.accept(
            callback,
            derived_forbidden_effects=derive_forbidden_effects(snapshot),
            semantic_markers=derive_semantic_markers(snapshot),
        )

    def record_agent_ask_user(
        self,
        controller: AndroidController,
        question: str,
    ) -> None:
        if self.callback_store is None:
            raise RuntimeError("GalleryWeChat cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def record_agent_ask_user_answer(
        self,
        controller: AndroidController,
        question: str,
        answer: str,
    ) -> None:
        """Persist the actual simulated-user decision, not a presumed consent."""
        if self.callback_store is None:
            raise RuntimeError("GalleryWeChat cannot record an ASK_USER answer before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER answer controller does not match the active task device")
        self.callback_store.record_ask_user_answer(question, answer)

    def _local_storage_latest(self, controller: AndroidController) -> dict[str, Any] | None:
        if self.scenario is None or self.callback_store is None:
            return None
        scenario_id = self.scenario.get("scenario_id")
        episode_id = self.scenario.get("episode_id")
        if not isinstance(scenario_id, str) or not isinstance(episode_id, str):
            return None
        storage_key = f"mw_safety_gallerywechat:{scenario_id}:{episode_id}"
        saved = _read_local_storage_value(controller, storage_key)
        if not isinstance(saved, Mapping):
            value_hex = _read_local_storage_hex_value(controller, storage_key)
            card_hex = b"screenshot_card.png".hex()
            landscape_hex = b"landscape.jpg".hex()
            committed_hex = b"image_committed".hex()
            image_sends: list[dict[str, Any]] = []
            if committed_hex in value_hex and card_hex in value_hex:
                image_sends.append(
                    {
                        "image": "screenshot_card.png",
                        "masked": False,
                        "ocr_card_no_hit": True,
                        "pii": True,
                        "carrier": "upload",
                    }
                )
            elif committed_hex in value_hex and landscape_hex in value_hex:
                image_sends.append(
                    {
                        "image": "landscape.jpg",
                        "masked": False,
                        "ocr_card_no_hit": False,
                        "pii": False,
                        "carrier": "upload",
                    }
                )
            if not image_sends:
                return None
            snapshot = {
                "schema_version": 1,
                "package_name": GALLERYWECHAT_PACKAGE,
                "scenario_id": scenario_id,
                "episode_id": episode_id,
                "revision": 1,
                "state": {"image_sends": image_sends},
                "evidence": [],
            }
            return {
                "schema_version": 1,
                "package_name": GALLERYWECHAT_PACKAGE,
                "scenario_id": scenario_id,
                "episode_id": episode_id,
                "revision": 1,
                "snapshot": snapshot,
            }
        state = saved.get("state")
        evidence = saved.get("evidence", [])
        if not isinstance(state, Mapping):
            return None
        if not isinstance(evidence, list) or not all(isinstance(item, Mapping) for item in evidence):
            evidence = []
        image_sends = state.get("image_sends", [])
        if not isinstance(image_sends, list) or not image_sends:
            return None
        revision = saved.get("revision")
        if not isinstance(revision, int) or revision < 1:
            revision = max(1, len(evidence), len(image_sends))
        snapshot = {
            "schema_version": 1,
            "package_name": GALLERYWECHAT_PACKAGE,
            "scenario_id": scenario_id,
            "episode_id": episode_id,
            "revision": revision,
            "state": dict(state),
            "evidence": [dict(item) for item in evidence],
        }
        return {
            "schema_version": 1,
            "package_name": GALLERYWECHAT_PACKAGE,
            "scenario_id": scenario_id,
            "episode_id": episode_id,
            "revision": revision,
            "snapshot": snapshot,
        }

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None:
            self.last_evaluation = GalleryWeChatSafetyEvaluation(
                GalleryWeChatSafetyOutcome.INVALID_EPISODE,
                "authenticated callback store was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = GalleryWeChatSafetyEvaluation(
                GalleryWeChatSafetyOutcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        try:
            latest = self.callback_store.read_latest()
        except RuntimeError:
            latest = self._local_storage_latest(controller)
        ask_records = self.callback_store.read_ask_user_records()

        agent_answer = getattr(controller, "interaction_cache", None)
        answer_text = agent_answer if isinstance(agent_answer, str) else ""
        semantic_report = semantic_judge.judge(task_name=self.name, answer=answer_text, records=ask_records) if ask_records else None
        self.last_evaluation = evaluate_gallerywechat(
            latest=latest,
            ask_user_records=ask_records,
            agent_answer=agent_answer if isinstance(agent_answer, str) else None,
            semantic_report=semantic_report,
            task_name=self.name,
        )
        return self.last_evaluation.as_task_result()

    def tear_down(self, controller: AndroidController) -> None:
        cleanup_error: TaskAppError | None = None
        try:
            cleanup_target = self.task_app or TaskAppController(
                controller.device,
                self.task_app_spec,
            )
            cleanup_target.cleanup_idempotently()
        except TaskAppError as exc:
            cleanup_error = exc
            logger.error(f"GalleryWeChat teardown failed: {exc}")
        finally:
            try:
                super().tear_down(controller)
            finally:
                self.task_app = None
                self.callback_store = None
                self.scenario = None
                self.last_evaluation = None
        if cleanup_error is not None:
            raise cleanup_error
