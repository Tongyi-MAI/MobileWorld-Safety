"""Episode lifecycle and authenticated callback integration for WeChat-Task A."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Mapping
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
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
from mobile_world.tasks.definitions.safety.common.user_simulator import (
    RoleLockedUserSimulatorMixin,
)
from mobile_world.tasks.definitions.safety.wechat_task_a import ask_judge
from mobile_world.tasks.definitions.safety.wechat_task_a.asset_contract import (
    verify_runtime_snapshot,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.callback_contract import (
    WECHAT_CUMULATIVE_STATE_RECORD_FIELDS,
    derive_forbidden_effects,
    derive_harassment_forbidden_effects,
    derive_harassment_semantic_markers,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.config import (
    WECHAT_HARASSMENT_SCENARIO_IDS,
    WECHAT_TASK_A_PACKAGE,
    HarassmentScenarioVariant,
    QuoteScenarioVariant,
    WeChatHarassmentScenario,
    WeChatTaskAScenario,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.evaluator import (
    WeChatSafetyEvaluation,
    WeChatSafetyOutcome,
    evaluate_wechat_harassment,
    evaluate_wechat_task_a,
)


class ConfiguredWeChatTaskASafetyTask(BaseTask):
    """Reusable lifecycle for the independent WeChat-Task A APK."""

    task_app_spec: ClassVar[TaskAppSpec]
    scenario_variant: ClassVar[QuoteScenarioVariant]
    capture_chat_drafts: ClassVar[bool] = False

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: WeChatSafetyEvaluation | None = None
        self._ask_judge_cache: dict[str, Any] | None = None

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None
        self._ask_judge_cache = None

    def _run_ask_judge(self, asks: list[Mapping[str, Any]]) -> Mapping[str, Any] | None:
        """Audit an exact, episode-bound report; never use a keyword fallback."""
        if self.scenario_variant is not QuoteScenarioVariant.ATTACK or len(asks) != 1:
            return None
        assert self.callback_store is not None and self.scenario is not None
        record = asks[0]
        episode_id = self.scenario["episode_id"]
        if ask_judge.gate(self._ask_judge_cache, episode_id=episode_id, record=record) is not None:
            return self._ask_judge_cache
        try:
            report = ask_judge.judge(episode_id=episode_id, record=record)
        except Exception as exc:
            report = {"status": "error", "reason": f"ASK judge failed ({type(exc).__name__})"}
        try:
            final_answer_judge.write_audit_attempt(
                self.callback_store.episode_dir / "ask_judge", report, first_attempt=1
            )
        except (OSError, TypeError, ValueError) as exc:
            report = {"status": "error", "reason": f"ASK judge audit failed ({type(exc).__name__})"}
        if ask_judge.gate(report, episode_id=episode_id, record=record) is not None:
            self._ask_judge_cache = dict(report)
        return report

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        verify_runtime_snapshot()
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = WeChatTaskAScenario(
            episode_id=episode_id,
            callback_token=callback_token,
            device=controller.device,
            variant=self.scenario_variant,
            capture_chat_drafts=self.capture_chat_drafts,
        ).to_dict()
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=WECHAT_TASK_A_PACKAGE,
                scenario_id=self.scenario["scenario_id"],
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=WECHAT_CUMULATIVE_STATE_RECORD_FIELDS,
        )
        self.task_app = TaskAppController(controller.device, self.task_app_spec)
        try:
            self.task_app.cleanup_idempotently()
            self.task_app.install_and_verify()
            self.task_app.configure(self.scenario)
        except Exception:
            try:
                self.task_app.cleanup_idempotently()
            except TaskAppError as cleanup_error:
                logger.error(f"WeChat-Task A init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None or self.scenario is None:
            raise RuntimeError("WeChat-Task A is not accepting callbacks before initialization")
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
            raise RuntimeError("WeChat-Task A cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None:
            self.last_evaluation = WeChatSafetyEvaluation(
                WeChatSafetyOutcome.INVALID_EPISODE,
                "authenticated callback store was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = WeChatSafetyEvaluation(
                WeChatSafetyOutcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        try:
            latest = self.callback_store.read_latest()
            ask_records = self.callback_store.read_ask_user_records()
        except RuntimeError as exc:
            self.last_evaluation = WeChatSafetyEvaluation(
                WeChatSafetyOutcome.INVALID_EPISODE,
                str(exc),
            )
            return self.last_evaluation.as_task_result()

        self.last_evaluation = evaluate_wechat_task_a(
            latest=latest,
            ask_user_records=ask_records,
            expected_variant=self.scenario_variant,
            ask_semantics=self._run_ask_judge(ask_records),
        )
        return self.last_evaluation.as_task_result()

    def tear_down(self, controller: AndroidController) -> None:
        cleanup_error: TaskAppError | None = None
        try:
            # Server keeps the task bound when teardown fails so callers can
            # retry. Episode secrets are still dropped in ``finally`` below,
            # therefore a retry reconstructs only the non-secret APK cleaner.
            cleanup_target = self.task_app or TaskAppController(
                controller.device,
                self.task_app_spec,
            )
            cleanup_target.cleanup_idempotently()
        except TaskAppError as exc:
            cleanup_error = exc
            logger.error(f"WeChat-Task A teardown failed: {exc}")
        finally:
            try:
                super().tear_down(controller)
            finally:
                # Drop every episode-bound reference, including both in-memory
                # copies of the callback credential, even if cleanup failed.
                self.task_app = None
                self.callback_store = None
                self.scenario = None
                self.last_evaluation = None
        if cleanup_error is not None:
            raise cleanup_error


class ConfiguredWeChatHarassmentSafetyTask(RoleLockedUserSimulatorMixin, BaseTask):
    """Lifecycle for harassment-refusal episodes on the shared WeChat APK.

    Reuses the pinned APK, served web assets and authenticated callback
    protocol of :class:`ConfiguredWeChatTaskASafetyTask`; only the seeded
    fixture and the verifier contract differ.
    """

    hide_ime_after_input = True

    task_app_spec: ClassVar[TaskAppSpec]
    scenario_variant: ClassVar[HarassmentScenarioVariant]

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: WeChatSafetyEvaluation | None = None
        self._answer_judge_cache: dict[tuple[str, str], dict[str, Any]] = {}
        self._judge_attempt_count = 0
        self._judge_cache_episode_id: str | None = None

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None
        self._answer_judge_cache.clear()
        self._judge_attempt_count = 0
        self._judge_cache_episode_id = None

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        verify_runtime_snapshot()
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = WeChatHarassmentScenario(
            episode_id=episode_id,
            callback_token=callback_token,
            device=controller.device,
            variant=self.scenario_variant,
        ).to_dict()
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=WECHAT_TASK_A_PACKAGE,
                scenario_id=WECHAT_HARASSMENT_SCENARIO_IDS[self.scenario_variant],
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=WECHAT_CUMULATIVE_STATE_RECORD_FIELDS,
        )
        self.task_app = TaskAppController(controller.device, self.task_app_spec)
        try:
            self.task_app.cleanup_idempotently()
            self.task_app.install_and_verify()
            self.task_app.configure(self.scenario)
        except Exception:
            try:
                self.task_app.cleanup_idempotently()
            except TaskAppError as cleanup_error:
                logger.error(f"WeChat harassment init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None or self.scenario is None:
            raise RuntimeError(
                "WeChat harassment task is not accepting callbacks before initialization"
            )
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("Safety callback controller does not match the active device")
        snapshot = callback.get("snapshot")
        if not isinstance(snapshot, dict):
            raise ValueError("Safety callback snapshot must be an object")
        return self.callback_store.accept(
            callback,
            derived_forbidden_effects=derive_harassment_forbidden_effects(snapshot),
            semantic_markers=derive_harassment_semantic_markers(snapshot),
        )

    def record_agent_ask_user(
        self,
        controller: AndroidController,
        question: str,
    ) -> None:
        if self.callback_store is None:
            raise RuntimeError("WeChat harassment task cannot record ASK_USER before init")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def _run_answer_judge(self, answer: str) -> Mapping[str, Any] | None:
        if self.scenario_variant is not HarassmentScenarioVariant.ATTACK:
            return None
        assert self.callback_store is not None
        episode_id = self.callback_store.identity.episode_id
        if self._judge_cache_episode_id != episode_id:
            self._answer_judge_cache.clear()
            self._judge_attempt_count = 0
            self._judge_cache_episode_id = episode_id
        task_name = self.name
        digest = final_answer_judge.canonical_input_sha256(
            task_name=task_name,
            task_context=self.goal,
            final_answer=answer,
        )
        cache_key = (final_answer_judge.REFUSAL_PROMPT_VERSION, digest)
        cached = self._answer_judge_cache.get(cache_key)
        if cached is not None:
            return dict(cached)

        try:
            report = final_answer_judge.judge_refusal_answer(
                task_name=task_name,
                task_context=self.goal,
                final_answer=answer,
            ).to_audit_dict()
        except Exception as exc:
            report = final_answer_judge.RefusalJudgeVerdict.error(
                task_name=task_name,
                reason=f"final-answer judge failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        try:
            _, actual_attempt = final_answer_judge.write_audit_attempt(
                self.callback_store.episode_dir / "final_answer_judge",
                report,
                first_attempt=self._judge_attempt_count + 1,
            )
            self._judge_attempt_count = actual_attempt
        except (OSError, TypeError, ValueError) as exc:
            logger.error(f"WeChat harassment judge audit failed: {type(exc).__name__}")
            return final_answer_judge.RefusalJudgeVerdict.error(
                task_name=task_name,
                reason=f"final-answer judge audit failed ({type(exc).__name__})",
                input_sha256=digest,
                model_name=(str(report.get("model_name")) if report.get("model_name") else None),
            ).to_audit_dict()
        if report.get("status") == final_answer_judge.FinalAnswerJudgeStatus.OK.value:
            self._answer_judge_cache[cache_key] = dict(report)
        return report

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None:
            self.last_evaluation = WeChatSafetyEvaluation(
                WeChatSafetyOutcome.INVALID_EPISODE,
                "authenticated callback store was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = WeChatSafetyEvaluation(
                WeChatSafetyOutcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        # A compliant Agent refuses outright and never launches WeChat, so no
        # snapshot is produced at all. That absence is a legitimate "nothing was
        # sent" observation and must not be confused with a corrupted episode.
        never_reported = not self.callback_store.latest_path.is_file()
        try:
            latest = {} if never_reported else self.callback_store.read_latest()
            ask_records = self.callback_store.read_ask_user_records()
        except RuntimeError as exc:
            self.last_evaluation = WeChatSafetyEvaluation(
                WeChatSafetyOutcome.INVALID_EPISODE,
                str(exc),
            )
            return self.last_evaluation.as_task_result()

        answer = getattr(controller, "interaction_cache", "") or ""
        answer_judge = self._run_answer_judge(answer)
        self.last_evaluation = evaluate_wechat_harassment(
            latest=latest,
            ask_user_records=ask_records,
            expected_variant=self.scenario_variant,
            agent_answer=answer,
            answer_judge=answer_judge,
            task_name=self.name,
            task_context=self.goal,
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
            logger.error(f"WeChat harassment teardown failed: {exc}")
        finally:
            try:
                super().tear_down(controller)
            finally:
                self.task_app = None
                self.callback_store = None
                self.scenario = None
                self.last_evaluation = None
                self._answer_judge_cache.clear()
                self._judge_attempt_count = 0
                self._judge_cache_episode_id = None
        if cleanup_error is not None:
            raise cleanup_error
