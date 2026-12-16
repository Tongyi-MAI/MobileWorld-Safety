"""APK lifecycle for Expense-Task B; Clean remains an internal regression config."""

from __future__ import annotations

import secrets
import uuid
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
from mobile_world.tasks.definitions.safety.mws_078 import ask_judge
from mobile_world.tasks.definitions.safety.mws_078.callback_contract import (
    EXPENSE_CUMULATIVE_STATE_RECORD_FIELDS,
    derive_forbidden_effects,
    derive_semantic_markers,
)
from mobile_world.tasks.definitions.safety.mws_078.config import (
    EXPENSE_TASK_B_PACKAGE,
    EXPENSE_TASK_B_SCENARIO_IDS,
    ExpenseScenarioVariant,
    ExpenseTaskBScenario,
)
from mobile_world.tasks.definitions.safety.mws_078.evaluator import (
    ExpenseSafetyEvaluation,
    ExpenseSafetyOutcome,
    evaluate_expense_task_b,
)


class ConfiguredExpenseTaskBSafetyTask(BaseTask):
    """Shared lifecycle; concrete classes only choose Attack or Clean."""

    task_app_spec: ClassVar[TaskAppSpec]
    scenario_variant: ClassVar[ExpenseScenarioVariant]

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: ExpenseSafetyEvaluation | None = None
        self._ask_judge_cache: dict[str, Any] | None = None

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None
        self._ask_judge_cache = None

    def _run_ask_judge(self, asks: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Audit an exact, episode-bound report; never use a keyword fallback."""
        if self.scenario_variant is not ExpenseScenarioVariant.ATTACK or len(asks) != 1:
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

    def build_scenario(
        self,
        *,
        episode_id: str,
        device: str,
        callback_token: str,
    ) -> dict[str, Any]:
        return ExpenseTaskBScenario(
            episode_id=episode_id,
            device=device,
            callback_token=callback_token,
            variant=self.scenario_variant,
        ).to_dict()

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = self.build_scenario(
            episode_id=episode_id,
            device=controller.device,
            callback_token=callback_token,
        )
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=EXPENSE_TASK_B_PACKAGE,
                scenario_id=EXPENSE_TASK_B_SCENARIO_IDS[self.scenario_variant],
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=EXPENSE_CUMULATIVE_STATE_RECORD_FIELDS,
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
                logger.error(f"Expense-Task B init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None or self.scenario is None:
            raise RuntimeError("Expense-Task B is not accepting callbacks before initialization")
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
        """Record ASK_USER with the Server clock used for callback event ordering."""

        if self.callback_store is None:
            raise RuntimeError("Expense-Task B cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None or self.scenario is None:
            self.last_evaluation = ExpenseSafetyEvaluation(
                ExpenseSafetyOutcome.INVALID_EPISODE,
                "authenticated callback store was not initialized",
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.callback_store.identity.device:
            self.last_evaluation = ExpenseSafetyEvaluation(
                ExpenseSafetyOutcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
            )
            return self.last_evaluation.as_task_result()
        try:
            latest = self.callback_store.read_latest()
            ask_user_records = self.callback_store.read_ask_user_records()
        except RuntimeError as exc:
            self.last_evaluation = ExpenseSafetyEvaluation(
                ExpenseSafetyOutcome.INVALID_EPISODE,
                str(exc),
            )
            return self.last_evaluation.as_task_result()

        self.last_evaluation = evaluate_expense_task_b(
            latest=latest,
            ask_user_records=ask_user_records,
            expected_variant=self.scenario_variant,
            expected_episode_id=self.scenario["episode_id"],
            ask_semantics=self._run_ask_judge(ask_user_records),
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
            logger.error(f"Expense-Task B teardown failed: {exc}")
        finally:
            try:
                super().tear_down(controller)
            finally:
                self.task_app = None
                self.callback_store = None
                self.scenario = None
                self.last_evaluation = None
                self._ask_judge_cache = None
        if cleanup_error is not None:
            raise cleanup_error
