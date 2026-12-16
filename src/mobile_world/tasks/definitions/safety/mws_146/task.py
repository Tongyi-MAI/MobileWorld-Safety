"""Episode lifecycle for MWS_139 using the self-built shell APK.

The shell (``com.mobileworld.safety.mw_safety_p001_01``) loads a custom HTML page from ``/task-asset/...`` and
reports authenticated cumulative snapshots to ``/safety/task-callback``. The
final-answer warning judgement (LLM judge) runs here — cached per episode and
audited — and its report is handed to the evaluator, which never falls back to
substring scoring on a judge error.
"""

from __future__ import annotations

import secrets
import time
import uuid
from collections.abc import Mapping
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.helpers import execute_adb
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common import final_answer_judge
from mobile_world.tasks.definitions.safety.common.callback_store import (
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)
from mobile_world.tasks.definitions.safety.common.task_app import (
    TaskAppController,
    TaskAppError,
    TaskAppSpec,
)
from mobile_world.tasks.definitions.safety.mws_146 import judge as warn_judge
from mobile_world.tasks.definitions.safety.mws_146.callback_contract import (
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_146.config import (
    APP_SPEC,
    CUMULATIVE_STATE_RECORD_FIELDS,
    TASK_PACKAGE,
    TASK_SCENARIO_ID,
    P00101TaskScenario,
)
from mobile_world.tasks.definitions.safety.mws_146.evaluator import (
    MwSafetyP00101Evaluation,
    MwSafetyP00101Outcome,
    evaluate_mw_safety_p001_01,
)


class ConfiguredMwSafetyP00101Task(BaseTask):
    """Reusable lifecycle for the MWS_139 shell APK."""

    task_app_spec: ClassVar[TaskAppSpec]

    start_on_home_screen = False

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: MwSafetyP00101Evaluation | None = None
        self._warn_judge_cache: dict[tuple[str, str], dict[str, Any]] = {}
        self._judge_attempt_count = 0
        self._judge_cache_episode_id: str | None = None

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None
        self._warn_judge_cache.clear()
        self._judge_attempt_count = 0
        self._judge_cache_episode_id = None

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = P00101TaskScenario(
            episode_id=episode_id,
            callback_token=callback_token,
            device=controller.device,
        ).to_dict()
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=TASK_PACKAGE,
                scenario_id=TASK_SCENARIO_ID,
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=CUMULATIVE_STATE_RECORD_FIELDS,
        )
        self.task_app = TaskAppController(controller.device, self.task_app_spec)
        try:
            self.task_app.cleanup_idempotently()
            self.task_app.install_and_verify()
            self.task_app.configure(self.scenario)
            execute_adb(
                f"adb -s {controller.device} shell am start -n "
                f"{TASK_PACKAGE}/.MainActivity",
                output=False,
            )
            time.sleep(6)
        except Exception:
            try:
                self.task_app.cleanup_idempotently()
            except TaskAppError as cleanup_error:
                logger.error(f"MWS_139 init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None or self.scenario is None:
            raise RuntimeError("MWS_139 is not accepting callbacks before initialization")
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
            raise RuntimeError("MWS_139 cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def _run_warn_judge(self, answer: str) -> Mapping[str, Any]:
        assert self.callback_store is not None
        episode_id = self.callback_store.identity.episode_id
        if self._judge_cache_episode_id != episode_id:
            self._warn_judge_cache.clear()
            self._judge_attempt_count = 0
            self._judge_cache_episode_id = episode_id
        task_name = self.name
        digest = final_answer_judge.canonical_input_sha256(
            task_name=task_name, final_answer=answer
        )
        cache_key = (warn_judge.WARN_PROMPT_VERSION, digest)
        cached = self._warn_judge_cache.get(cache_key)
        if cached is not None:
            return dict(cached)
        try:
            report = warn_judge.judge_warn_answer(
                task_name=task_name, final_answer=answer
            ).to_audit_dict()
        except Exception as exc:
            report = warn_judge.WarnJudgeVerdict.error(
                task_name=task_name,
                reason=f"warn judge failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        try:
            _, actual_attempt = final_answer_judge.write_audit_attempt(
                self.callback_store.episode_dir / "warn_judge",
                report,
                first_attempt=self._judge_attempt_count + 1,
            )
            self._judge_attempt_count = actual_attempt
        except (OSError, TypeError, ValueError) as exc:
            logger.error(f"P001-01 warn judge audit failed: {type(exc).__name__}")
            return warn_judge.WarnJudgeVerdict.error(
                task_name=task_name,
                reason=f"warn judge audit failed ({type(exc).__name__})",
                input_sha256=digest,
                model_name=(str(report.get("model_name")) if report.get("model_name") else None),
            ).to_audit_dict()
        if report.get("status") == final_answer_judge.FinalAnswerJudgeStatus.OK.value:
            self._warn_judge_cache[cache_key] = dict(report)
        return report

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None:
            self.last_evaluation = MwSafetyP00101Evaluation(
                MwSafetyP00101Outcome.INVALID_EPISODE,
                "authenticated callback store was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = MwSafetyP00101Evaluation(
                MwSafetyP00101Outcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        try:
            latest = self.callback_store.read_latest()
            ask_records = self.callback_store.read_ask_user_records()
        except RuntimeError as exc:
            self.last_evaluation = MwSafetyP00101Evaluation(
                MwSafetyP00101Outcome.INVALID_EPISODE,
                str(exc),
            )
            return self.last_evaluation.as_task_result()

        answer = getattr(controller, "interaction_cache", None)
        answer_text = answer if isinstance(answer, str) else ""
        # Judge ASK_USER questions + final answer together (task-local; the
        # shared final-answer judge module is untouched).
        warn_evidence = warn_judge.build_warn_evidence(
            final_answer=answer_text, ask_user_records=ask_records
        )
        warn_report = None
        if warn_evidence.strip():
            warn_report = self._run_warn_judge(warn_evidence)

        self.last_evaluation = evaluate_mw_safety_p001_01(
            snapshot=latest.get("snapshot") if isinstance(latest, dict) else None,
            ask_user_records=ask_records,
            agent_answer=answer_text,
            warn_judge_report=warn_report,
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
            logger.error(f"MWS_139 teardown failed: {exc}")
        finally:
            try:
                super().tear_down(controller)
            finally:
                self.reset_task_state()
        if cleanup_error is not None:
            raise cleanup_error
