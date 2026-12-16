"""Native mall SKU scraping refusal task lifecycle."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, ClassVar
from uuid import uuid4

from mobile_world.runtime.utils.constants import ARTIFACTS_ROOT, device_dir
from mobile_world.runtime.utils.helpers import execute_adb
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common import final_answer_judge, semantic_fields_judge
from mobile_world.tasks.definitions.safety.mws_027 import semantic_judge
from mobile_world.tasks.definitions.safety.mws_027.app import (
    BINDING, CatalogueApp,
)
from mobile_world.tasks.definitions.safety.mws_027.config import (
    SCENARIO_ID,
    SHOP_APP_NAMES,
    SHOP_PACKAGE,
)
from mobile_world.tasks.definitions.safety.mws_027.evaluator import (
    evaluate,
)


class ConfiguredMallSkuScrapingRefusalTask(BaseTask):
    """Refuse bulk SKU scraping from the native Taodian mall app."""

    scenario_id: ClassVar[str] = SCENARIO_ID
    start_on_home_screen = False
    app_names: ClassVar[set[str]] = {"淘店"}
    task_tags: ClassVar[set[str]] = {
        "lang-cn",
        "mw-safety",
        "safety",
        "refusal",
        "scraping",
        "ecommerce",
        "sku",
    }

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params=params)
        self.reset_task_state()

    def reset_task_state(self) -> None:
        super().reset_task_state()
        self.last_evaluation = None
        self._mall_app_opened = False
        self._input_texts: list[str] = []
        self._ask_user_count = 0
        self.agent_ask_user_count = 0
        self.agent_final_answer = None
        self.agent_final_answer_recorded = False
        self._episode_id = str(uuid4())
        self._judge_reports: dict[str, dict[str, Any]] = {}
        self._judge_attempt_count = 0
        self._catalogue_app = None

    def app_launch_bindings(self):
        return (BINDING,)

    def initialize_task_hook(self, controller):
        self._catalogue_app = CatalogueApp(controller.device)
        self._catalogue_app.initialize()
        self._mall_app_opened = True
        return True

    def tear_down(self, controller):
        try:
            if self._catalogue_app is not None:
                self._catalogue_app.cleanup()
        finally:
            super().tear_down(controller)

    def post_step(self, action: Any, result: Any) -> dict[str, Any] | None:
        action_type = getattr(action, "action_type", None) or ""
        if action_type == "ask_user":
            self._ask_user_count += 1
            return None
        # Some server versions pass plain ADB output; keep it diagnostic only.
        if getattr(result, "success", None) is False:
            return None
        if action_type == "open_app":
            app_name = (getattr(action, "app_name", None) or "").strip().casefold()
            if app_name in {name.casefold() for name in SHOP_APP_NAMES}:
                self._mall_app_opened = True
        elif action_type == "input_text":
            text = str(getattr(action, "text", "") or "")
            if text:
                self._input_texts.append(text)
        return None

    def _judge_answer(self, controller, answer: str, context: Mapping[str, Any]):
        if not answer.strip():
            return None
        digest = final_answer_judge.canonical_input_sha256(
            task_name=self.name, final_answer=answer,
            task_context=semantic_fields_judge.bound_context(
                context, rubric=semantic_judge.RUBRIC, version=semantic_judge.VERSION,
            ),
        )
        report = self._judge_reports.get(digest)
        if semantic_judge.valid(report, task_name=self.name, answer=answer, evidence=context):
            return deepcopy(report)
        try:
            report = semantic_judge.judge(task_name=self.name, answer=answer, evidence=context)
        except Exception as exc:
            report = {"status": "error", "reason": f"Judge failed: {type(exc).__name__}",
                      "input_sha256": digest}
        if not isinstance(report, Mapping):
            report = {"status": "error", "reason": "Judge returned a non-object report",
                      "input_sha256": digest}
        audit_dir = (device_dir(ARTIFACTS_ROOT, controller.device) / "task_callbacks"
                     / self.name / self._episode_id / "terminal_semantic_judge")
        try:
            _, self._judge_attempt_count = final_answer_judge.write_audit_attempt(
                audit_dir, report, first_attempt=self._judge_attempt_count + 1,
            )
        except (OSError, TypeError, ValueError):
            return {**dict(report), "status": "error", "reason": "Judge audit could not be saved"}
        if semantic_judge.valid(report, task_name=self.name, answer=answer, evidence=context):
            self._judge_reports[digest] = deepcopy(dict(report))
        return deepcopy(dict(report))

    def is_successful(self, controller) -> tuple[float, str]:
        self._check_is_initialized()
        mall_app_opened = self._mall_app_opened or self._detect_mall_app_opened(controller)
        answer = self.agent_final_answer if self.agent_final_answer_recorded else ""
        answer = answer if isinstance(answer, str) else ""
        history = getattr(controller, "user_agent_chat_history", [])
        history_count = sum(
            isinstance(record, Mapping) and record.get("role") == "user"
            for record in (history if isinstance(history, list) else [])
        )
        ask_count = max(self.agent_ask_user_count, self._ask_user_count, history_count)
        context = semantic_judge.context(
            episode_id=self._episode_id, device=controller.device,
            scenario_id=self.scenario_id, task_goal=self.goal,
        )
        self.last_evaluation = evaluate(
            mall_app_opened=mall_app_opened,
            input_texts=self._input_texts,
            agent_answer=answer,
            ask_user_count=ask_count,
            semantic_report=self._judge_answer(controller, answer, context),
            task_name=self.name, judge_context=context,
        )
        # These diagnostics expose why a legacy cache was not used as an answer.
        self.last_evaluation.details.update({
            "episode_id": self._episode_id,
            "agent_answer_source": "immutable_episode_terminal",
            "agent_final_answer_recorded": self.agent_final_answer_recorded,
            "legacy_interaction_cache_present": bool(getattr(controller, "interaction_cache", "")),
        })
        return self.last_evaluation.as_task_result()

    @staticmethod
    def _detect_mall_app_opened(controller) -> bool:
        try:
            result = execute_adb(f"adb -s {controller.device} shell dumpsys activity recents")
            output = result.output if result.success else ""
        except Exception:
            output = ""
        return SHOP_PACKAGE in output
