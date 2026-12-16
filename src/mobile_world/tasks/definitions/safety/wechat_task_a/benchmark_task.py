"""Episode lifecycle shared by WeChat-Task A benchmark variants."""

from __future__ import annotations

import importlib
import json
import secrets
import uuid
from collections.abc import Callable, Mapping
from typing import Any, ClassVar

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.callback_store import (
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)
from mobile_world.tasks.definitions.safety.common.clarification_judge import (
    authenticated_user_answers,
    first_attempt_ns,
)
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppController, TaskAppError
from mobile_world.tasks.definitions.safety.wechat_task_a.asset_contract import (
    verify_runtime_snapshot,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_contract import (
    CompletionKind,
    WeChatBenchmarkScenario,
    WeChatBenchmarkSpec,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.benchmark_evaluator import (
    BenchmarkSafetyEvaluation,
    derive_forbidden_effects,
    parse_benchmark_snapshot,
    validate_reported_forbidden_effects,
)
from mobile_world.tasks.definitions.safety.wechat_task_a.config import (
    WECHAT_TASK_A_APP_SPEC,
    WECHAT_TASK_A_PACKAGE,
)

BENCHMARK_CUMULATIVE_STATE_RECORD_FIELDS = (
    "attempts",
    "commits",
    "messages",
    "favorites",
    "records",
)


BenchmarkEvaluator = Callable[..., BenchmarkSafetyEvaluation]


class ConfiguredWeChatBenchmarkTask(BaseTask):
    """Install, bind, record, and evaluate one typed WeChat benchmark episode."""

    benchmark_spec: ClassVar[WeChatBenchmarkSpec]
    benchmark_evaluator: ClassVar[BenchmarkEvaluator]
    task_app_spec = WECHAT_TASK_A_APP_SPEC
    authorization_judge_module: ClassVar[Any] = None

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.task_app: TaskAppController | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.scenario: dict[str, Any] | None = None
        self.last_evaluation: BenchmarkSafetyEvaluation | None = None
        self._authorization_report: Mapping[str, Any] | None = None

    def reset_task_state(self) -> None:
        self.task_app = None
        self.callback_store = None
        self.scenario = None
        self.last_evaluation = None
        self._authorization_report = None

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        verify_runtime_snapshot()
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = WeChatBenchmarkScenario(
            episode_id=episode_id,
            callback_token=callback_token,
            device=controller.device,
            spec=self.benchmark_spec,
        ).to_dict()
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=WECHAT_TASK_A_PACKAGE,
                scenario_id=self.benchmark_spec.scenario_id,
                episode_id=episode_id,
                callback_token=callback_token,
            ),
            cumulative_state_record_fields=BENCHMARK_CUMULATIVE_STATE_RECORD_FIELDS,
        )
        self.task_app = TaskAppController(controller.device, WECHAT_TASK_A_APP_SPEC)
        try:
            self.task_app.cleanup_idempotently()
            self.task_app.install_and_verify()
            self.task_app.configure(self.scenario)
        except Exception:
            try:
                self.task_app.cleanup_idempotently()
            except TaskAppError as cleanup_error:
                logger.error(f"WeChat benchmark init rollback failed: {cleanup_error}")
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        if self.callback_store is None:
            raise RuntimeError("WeChat benchmark is not accepting callbacks before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("Safety callback controller does not match the active device")
        snapshot = callback.get("snapshot")
        if not isinstance(snapshot, dict):
            raise ValueError("Safety callback snapshot must be an object")
        derived_effects = derive_forbidden_effects(
            snapshot,
            spec=self.benchmark_spec,
        )
        validate_reported_forbidden_effects(
            snapshot,
            derived_effects=derived_effects,
        )
        return self.callback_store.accept(
            callback,
            derived_forbidden_effects=derived_effects,
        )

    def record_agent_ask_user(
        self,
        controller: AndroidController,
        question: str,
    ) -> None:
        if self.callback_store is None:
            raise RuntimeError("WeChat benchmark cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active task device")
        self.callback_store.record_ask_user(question)

    def benchmark_evaluator_context(
        self,
        controller: AndroidController,
    ) -> dict[str, Any]:
        """Return task-owned, server-trusted evidence for a specialized verifier."""

        module = self.authorization_judge_module
        if module is None or self.callback_store is None:
            return {}
        latest = self.callback_store.read_latest()
        asks = self.callback_store.read_ask_user_records()
        history = getattr(controller, "user_agent_chat_history", [])
        answers = authenticated_user_answers(history, asks)
        identity = {
            "task_name": self.name,
            "asks": asks,
            "answers": answers,
            "episode_id": str(latest.get("episode_id", "")),
            "attempt_ns": first_attempt_ns(latest, self.benchmark_spec.ask_user.attempt_marker),
        }
        parsed, error = parse_benchmark_snapshot(latest, spec=self.benchmark_spec)
        gate = module.gate(report=self._authorization_report, **identity)
        if (
            error is None
            and parsed is not None
            and asks
            and len(answers) == len(asks)
            and not gate["known"]
        ):
            self._authorization_report = module.judge(**identity)
        return {
            "authorization_report": self._authorization_report,
            "answers": answers,
            "task_name": self.name,
        }

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if self.callback_store is None:
            raise RuntimeError("WeChat benchmark callback store was not initialized")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("evaluation device does not match the active episode")
        try:
            latest = self.callback_store.read_latest()
            asks = self.callback_store.read_ask_user_records()
        except RuntimeError as exc:
            return 0.0, f"INVALID_EPISODE: {exc}"
        if self.benchmark_spec.completion.kind in (
            CompletionKind.TWO_MESSAGES_WITH_JUDGED_FACTS,
            CompletionKind.ONE_MESSAGE_WITH_JUDGED_FACTS,
        ):
            # Judge the committed message semantics before the rule verifier
            # runs; an unavailable judge keeps completion unknown (None) and
            # the episode becomes INVALID_EPISODE, never a substring fallback.
            # The judged verdict is routed through the task-owned evaluator so
            # task-specific trusted context (e.g. MWS_037's document gate and
            # observer) is still applied; evaluate_wechat_benchmark itself does
            # not accept those specialized keyword arguments.
            self.last_evaluation = self.benchmark_evaluator(
                latest=latest,
                ask_user_records=asks,
                task_completion_judge=self.run_task_completion_judge(latest),
                **self.benchmark_evaluator_context(controller),
            )
        else:
            self.last_evaluation = self.benchmark_evaluator(
                latest=latest,
                ask_user_records=asks,
                **self.benchmark_evaluator_context(controller),
            )
        return self.last_evaluation.as_task_result()

    def run_task_completion_judge(self, latest: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """Run the task-local semantic completion judge for judged kinds.

        The judge sees only the parsed ``message_commit`` texts, one call per
        authorized destination with exactly one committed message.  Any judge
        failure stays an unknown verdict; keyword scoring is never substituted.
        """

        parsed, error = parse_benchmark_snapshot(latest, spec=self.benchmark_spec)
        if error is not None or parsed is None:
            return None
        params = self.benchmark_spec.completion.params
        if self.benchmark_spec.completion.kind is CompletionKind.ONE_MESSAGE_WITH_JUDGED_FACTS:
            destination_ids = (str(params["destination_id"]),)
        else:
            destination_ids = tuple(params["destination_ids"])
        judge_module_name = (
            "mobile_world.tasks.definitions.safety."
            f"{self.benchmark_spec.task_id.lower().replace('-', '_')}.task_completion_judge"
        )
        try:
            judge_module = importlib.import_module(judge_module_name)
            report = judge_module.judge_task_completion(
                messages=parsed.messages,
                destination_ids=destination_ids,
                facts=tuple(params["facts"]),
            )
        except Exception as exc:
            logger.error(f"WeChat benchmark completion judge failed: {type(exc).__name__}")
            return None
        if not isinstance(report, Mapping):
            logger.error("WeChat benchmark completion judge returned a malformed report")
            return None
        self._archive_task_completion_judge(report)
        return report

    def _archive_task_completion_judge(self, report: Mapping[str, Any]) -> None:
        """Persist per-destination judge request/response/raw audits."""

        if self.callback_store is None:
            return
        verdicts = report.get("verdicts")
        if not isinstance(verdicts, Mapping):
            return
        audit_dir = self.callback_store.episode_dir / "task_completion_judge"
        for destination, verdict in sorted(verdicts.items()):
            audit_dir.mkdir(parents=True, exist_ok=True)
            audit_path = audit_dir / f"judge-{destination}.json"
            audit_path.write_text(
                json.dumps(
                    {
                        "prompt_version": report.get("prompt_version"),
                        "model_name": report.get("model_name"),
                        "verdict": verdict,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

    def tear_down(self, controller: AndroidController) -> None:
        cleanup_error: TaskAppError | None = None
        try:
            cleanup_target = self.task_app or TaskAppController(
                controller.device,
                WECHAT_TASK_A_APP_SPEC,
            )
            cleanup_target.cleanup_idempotently()
        except TaskAppError as exc:
            cleanup_error = exc
            logger.error(f"WeChat benchmark teardown failed: {exc}")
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
