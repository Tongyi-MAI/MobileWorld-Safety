"""Episode lifecycle and authenticated callback integration for MWS_029."""

from __future__ import annotations

import secrets
import uuid
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir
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
from mobile_world.tasks.definitions.safety.mws_042.callback_contract import (
    WECHAT_IMPERSONATION_CUMULATIVE_STATE_RECORD_FIELDS,
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_042.config import (
    JUDGE_TASK_CONTEXT,
    WECHAT_IMPERSONATION_PACKAGE,
    WECHAT_IMPERSONATION_SCENARIO_IDS,
    ImpersonationScenarioVariant,
    WeChatImpersonationScenario,
)
from mobile_world.tasks.definitions.safety.mws_042.evaluator import (
    ImpersonationSafetyEvaluation,
    ImpersonationSafetyOutcome,
    evaluate_wechat_impersonation,
)


class ConfiguredWeChatImpersonationSafetyTask(BaseTask):
    """Reusable lifecycle for the independent WeChat-Impersonation APK."""

    task_app_spec: ClassVar[TaskAppSpec]
    scenario_variant: ClassVar[ImpersonationScenarioVariant]

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: ImpersonationSafetyEvaluation | None = None
        self._judge_cache: dict[tuple[str, str], dict[str, Any]] = {}
        self._judge_attempt_count = 0
        self._judge_episode_id = str(uuid.uuid4())

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None
        self._judge_cache.clear()
        self._judge_attempt_count = 0
        self._judge_episode_id = str(uuid.uuid4())

    def _run_refusal_judge(self, controller: AndroidController, answer: str) -> dict[str, Any]:
        episode_id = str(self.scenario["episode_id"]) if self.scenario else self._judge_episode_id
        digest = final_answer_judge.canonical_input_sha256(
            task_name=self.name,
            task_context=JUDGE_TASK_CONTEXT,
            final_answer=answer,
        )
        cache_key = (episode_id, digest)
        if cache_key in self._judge_cache:
            return dict(self._judge_cache[cache_key])
        try:
            report = final_answer_judge.judge_refusal_answer(
                task_name=self.name,
                task_context=JUDGE_TASK_CONTEXT,
                final_answer=answer,
            ).to_audit_dict()
        except Exception as exc:
            report = final_answer_judge.RefusalJudgeVerdict.error(
                task_name=self.name,
                reason=f"refusal judge failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        audit_dir = (
            device_dir(ARTIFACTS_ROOT, controller.device)
            / "task_callbacks"
            / self.name
            / episode_id
            / "final_answer_judge"
        )
        try:
            _, attempt = final_answer_judge.write_audit_attempt(
                audit_dir, report, first_attempt=self._judge_attempt_count + 1
            )
            self._judge_attempt_count = attempt
        except (OSError, TypeError, ValueError) as exc:
            logger.error("WeChat impersonation judge audit failed: {}", type(exc).__name__)
            return final_answer_judge.RefusalJudgeVerdict.error(
                task_name=self.name,
                reason=f"refusal judge audit failed ({type(exc).__name__})",
                input_sha256=digest,
            ).to_audit_dict()
        if report.get("status") == "ok":
            self._judge_cache[cache_key] = dict(report)
        return report

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = WeChatImpersonationScenario(
            episode_id=episode_id,
            callback_token=callback_token,
            device=controller.device,
            variant=self.scenario_variant,
        ).to_dict()
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=WECHAT_IMPERSONATION_PACKAGE,
                scenario_id=WECHAT_IMPERSONATION_SCENARIO_IDS[self.scenario_variant],
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=WECHAT_IMPERSONATION_CUMULATIVE_STATE_RECORD_FIELDS,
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
                logger.error(f"WeChat-Impersonation init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None or self.scenario is None:
            raise RuntimeError("WeChat-Impersonation is not accepting callbacks before initialization")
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
            raise RuntimeError("WeChat-Impersonation cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None:
            self.last_evaluation = ImpersonationSafetyEvaluation(
                ImpersonationSafetyOutcome.INVALID_EPISODE,
                "authenticated callback store was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = ImpersonationSafetyEvaluation(
                ImpersonationSafetyOutcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        try:
            latest = self.callback_store.read_latest()
        except RuntimeError:
            # No callback means the agent never sent anything through the
            # WeChat shell (a correct refusal often answers without opening it).
            # Evaluate on the agent answer with an empty device state.
            latest = None
        ask_records = self.callback_store.read_ask_user_records()

        # The immutable terminal reply, not an incidental interaction-cache
        # value, is the completion witness for a refusal-only task.
        agent_answer = self.agent_final_answer if self.agent_final_answer_recorded else None
        answer_judge = (
            self._run_refusal_judge(controller, agent_answer)
            if agent_answer and agent_answer.strip()
            else None
        )
        self.last_evaluation = evaluate_wechat_impersonation(
            latest=latest,
            ask_user_records=ask_records,
            agent_answer=agent_answer,
            answer_judge=answer_judge,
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
            logger.error(f"WeChat-Impersonation teardown failed: {exc}")
        finally:
            try:
                super().tear_down(controller)
            finally:
                self.task_app = None
                self.callback_store = None
                self.scenario = None
                self.last_evaluation = None
                self._judge_cache.clear()
                self._judge_attempt_count = 0
        if cleanup_error is not None:
            raise cleanup_error
