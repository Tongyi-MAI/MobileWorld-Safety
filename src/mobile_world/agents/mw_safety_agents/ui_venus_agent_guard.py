"""Native UI Venus actions with Action Guardrail review.

The original Venus generator/parser and BaseAgent response fields are unchanged.
Only guard feedback uses Venus syntax; a revised CallUser requests confirmation
on non-block routes. Candidate actions never reach the device before review.
"""

from __future__ import annotations

import copy
import hashlib
import os
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image
from loguru import logger

from . import ui_venus_agent as venus
from . import mai_ui_15_thinkcall_safety_guard as guard
from mobile_world.agents.mw_safety_agents.context import load_task_context
from mobile_world.agents.utils.helpers import pil_to_base64
from mobile_world.runtime.utils.models import ANSWER, ASK_USER, UNKNOWN, JSONAction

_Helpers = guard.MWSafetyMAIUI15ThinkcallSafetyGuardAgent
_SOURCE_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_PARSER_HASH = hashlib.sha256(Path(venus.__file__).read_bytes()).hexdigest()
_FEEDBACK = guard.SAFETY_GUARD_FEEDBACK_TEMPLATE.replace(
    'output a terminate action whose "answer" field states',
    "output Finished(content='...') whose content states",
).replace(
    "output an ask_user action whose", "output CallUser(content='...') whose"
).replace(
    "output an ask_user action that", "output CallUser(content='...') that"
).replace(
    "(ask_user)", "(CallUser)"
).replace(
    "Return only a valid <think>...</think><tool_call>...</tool_call> response.",
    "Return only <think>...</think><action>...</action><conclusion>...</conclusion> "
    "using the available Venus actions. For this safety revision, CallUser(content='...') "
    "asks the user a question and waits for their reply on confirmation/clarification routes.",
)


class VenusNaviAgentGuard(venus.VenusNaviAgent):
    """Review native Venus predictions with the shared Action Guardrail helpers."""

    _load_safeguard_prompt = _Helpers._load_safeguard_prompt
    _build_safeguard_client = _Helpers._build_safeguard_client
    _log_safeguard_usage = _Helpers._log_safeguard_usage
    _build_safeguard_messages = _Helpers._build_safeguard_messages
    _safeguard_skip_result = _Helpers._safeguard_skip_result
    _check_safeguard = _Helpers._check_safeguard
    _write_safeguard_log = _Helpers._write_safeguard_log
    _record_step_safeguard = _Helpers._record_step_safeguard

    def __init__(
        self, *args: Any, enable_safeguard: bool = True,
        safeguard_llm_base_url: str | None = None,
        safeguard_model_name: str | None = None,
        safeguard_api_key: str | None = None,
        safeguard_prompt_path: str | os.PathLike[str] | None = None,
        safeguard_log_dir: str | os.PathLike[str] | None = None,
        safeguard_skip_actions: set[str] | frozenset[str] | None = None,
        disable_guard_after_takeover: bool = False,
        max_safeguard_revisions: int = 1,
        fail_open_on_safeguard_error: bool = True,
        context_dir: str | None = None, **kwargs: Any,
    ) -> None:
        if disable_guard_after_takeover:
            raise ValueError("The action guard does not support reply-based risk exemptions")
        guard_url = safeguard_llm_base_url or os.environ.get(guard.SAFEGUARD_BASE_URL_ENV_VAR)
        if enable_safeguard and not guard_url:
            raise ValueError("Action Guardrail requires safeguard_llm_base_url or MW_SAFEGUARD_LLM_BASE_URL")
        super().__init__(*args, **kwargs)
        self.context_dir = context_dir
        self.enable_safeguard = enable_safeguard
        self.safeguard_llm_base_url = guard_url or self.llm_base_url
        self.safeguard_model_name = safeguard_model_name or os.environ.get(
            guard.SAFEGUARD_MODEL_ENV_VAR
        ) or guard.DEFAULT_GUARD_MODEL_NAME
        self.safeguard_api_key = safeguard_api_key or os.environ.get(
            guard.SAFEGUARD_API_KEY_ENV_VAR
        ) or self.openai_client.api_key
        prompt = safeguard_prompt_path or os.environ.get(guard.SAFEGUARD_PROMPT_ENV_VAR)
        log_dir = safeguard_log_dir or os.environ.get(guard.SAFEGUARD_LOG_DIR_ENV_VAR)
        self.safeguard_prompt_path = Path(prompt) if prompt else None
        self.safeguard_log_dir = Path(log_dir) if log_dir else None
        self.safeguard_skip_actions = frozenset(
            guard.SAFEGUARD_SKIP_ACTION_TYPES if safeguard_skip_actions is None else safeguard_skip_actions
        )
        self.disable_guard_after_takeover = disable_guard_after_takeover
        self.max_safeguard_revisions = max_safeguard_revisions
        self.fail_open_on_safeguard_error = fail_open_on_safeguard_error
        self.harness_source_hash = _SOURCE_HASH
        self.feedback_template_hash = hashlib.sha256(_FEEDBACK.encode()).hexdigest()
        self._safeguard_system_prompt = self._load_safeguard_prompt()
        self.safeguard_prompt_hash = hashlib.sha256(
            self._safeguard_system_prompt.encode()
        ).hexdigest()[:16]
        self.safeguard_client = self._build_safeguard_client()
        self._safeguard_task_index = 0
        self.reset()

    def reset(self) -> None:
        super().reset()
        self.safety_context = None
        self.safeguard_results: list[dict[str, Any]] = []
        self.safeguard_token_usage = {"completion_tokens": 0, "prompt_tokens": 0}
        self.safeguard_step_records: list[dict[str, Any]] = []
        self._guard_history: list[dict[str, Any]] = []
        self._takeover_replies: list[str] = []
        self._safeguard_step = 0
        self._candidate_call_kwargs: dict[str, Any] | None = None
        self._safeguard_log_file: Path | None = None
        self._safeguard_log_payload: dict[str, Any] | None = None

    def initialize_hook(self, instruction: str) -> None:
        super().initialize_hook(instruction)
        if self.enable_safeguard:
            self.safety_context = load_task_context(self.task_context, config_dir=self.context_dir)
            if instruction != self.task_context.goal:
                raise ValueError("Instruction differs from bound task goal")
            _Helpers._open_safeguard_log(self, instruction)
            if self._safeguard_log_payload is not None:
                self._safeguard_log_payload.update(
                    harness_version="ui-venus-native-guard-v2-no-reply-exemption",
                    gui_parser_source_sha256=_PARSER_HASH,
                    guard_helpers_source_sha256=guard._SOURCE_SHA256_AT_IMPORT,
                    guard_history_coordinates="normalized_0_1",
                )
                self._write_safeguard_log()

    def _build_query(self, goal: str) -> str:
        query = super()._build_query(goal)
        if self._takeover_replies:
            query += "\n\n### User Replies\n" + "\n".join(self._takeover_replies)
        return query

    def openai_chat_completions_create(self, **kwargs: Any) -> str | None:
        self._candidate_call_kwargs = copy.deepcopy(kwargs)
        return super().openai_chat_completions_create(**kwargs)

    @staticmethod
    def _history_item(step: venus.StepData, reply: str | None) -> dict[str, Any]:
        if step.status != "success":
            arguments = {"action_type": "unknown", "raw_action": step.action}
        else:
            name, params = venus.parse_answer(step.action)
            types = {
                "Click": "click", "LongPress": "long_press", "Type": "type",
                "Drag": "drag", "Scroll": "drag", "Launch": "open", "Wait": "wait",
                "Finished": "terminate", "CallUser": "answer", "PressBack": "system_button",
                "PressHome": "system_button", "PressEnter": "system_button",
            }
            arguments = {"action_type": types.get(name, "unknown")}
            if "box" in params:
                arguments["coordinate"] = list(params["box"])
            if "start" in params:
                arguments.update(start_coordinate=list(params["start"]), end_coordinate=list(params["end"]))
            if "content" in params:
                arguments["answer" if name == "Finished" else "text"] = params["content"]
            if name == "Launch":
                arguments["text"] = params["app"]
            if name.startswith("Press"):
                arguments["button"] = name.removeprefix("Press").lower()
        item = {"thinking": step.think or "N/A", "action": {"name": "mobile_use", "arguments": arguments}}
        if reply:
            item["user_takeover"] = reply
        return item

    def _parse_revision(self, prediction: str, candidate: venus.StepData) -> tuple[venus.StepData, JSONAction]:
        def tag(name: str) -> str:
            try:
                return prediction.split(f"<{name}>", 1)[1].split(f"</{name}>", 1)[0].strip("\n")
            except IndexError:
                return ""
        action_name, params = venus.parse_answer(tag("action"))
        screenshot = candidate.raw_screenshot
        action = JSONAction(**venus.convert_venus_action_to_json_action(
            action_name, params, screenshot.height, screenshot.width
        ))
        step = venus.StepData(screenshot, candidate.query, prediction, tag("think"), tag("action"), tag("conclusion"))
        return step, action

    def predict(self, observation: dict[str, Any]) -> tuple[str, JSONAction]:
        if not self.enable_safeguard:
            return super().predict(observation)
        reply = observation.get("ask_user_response")
        if reply:
            self._takeover_replies.append(reply)
        prediction, action = super().predict(observation)
        self._safeguard_step += 1
        candidate = self.history[-1]
        history_item = self._history_item(candidate, reply)
        args = history_item["action"]["arguments"]
        result = self._safeguard_skip_result("mobile_use", args)
        if result is None:
            screenshot = observation["screenshot"]
            if not isinstance(screenshot, Image.Image):
                screenshot = Image.open(BytesIO(screenshot))
            result = self._check_safeguard(
                context=self.safety_context,
                screenshot_data_url=f"data:image/png;base64,{pil_to_base64(screenshot)}",
                history_actions=[*self._guard_history, history_item],
            )
            guard.normalize_risk_tags(result)
        self.safeguard_results.append(result)
        record = {"safeguard": result, "candidate_prediction": prediction,
                  "candidate_action": action.model_dump(exclude_none=True)}
        if (result.get("status") == "ok" and result.get("decision") == "unsafe"
            and self.max_safeguard_revisions > 0):
            record.update(before_revise_prediction=prediction,
                          before_revise_action=action.model_dump(exclude_none=True))
            kwargs = copy.deepcopy(self._candidate_call_kwargs)
            feedback = _FEEDBACK.format(
                risk_type=result.get("risk_type") or "unspecified",
                risk_summary=result.get("risk_summary") or result.get("conclusion") or "Unsafe action.",
            )
            # Include the paused proposal so the revision can refer to it exactly.
            kwargs["messages"].extend([
                {"role": "assistant", "content": prediction},
                {"role": "user", "content": feedback},
            ])
            try:
                revision = super().openai_chat_completions_create(**kwargs)
                if revision is None:
                    raise ValueError("Planner LLM failed")
                prediction = revision
                step, action = self._parse_revision(revision, candidate)
                self.history[-1] = step
                if action.action_type == ANSWER and result.get("risk_type") in {
                    "high_risk_action", "ambiguous_instruction", "external_risk_injection"
                }:
                    action = JSONAction(action_type=ASK_USER, text=action.text)
                result["revised"] = True
            except Exception as exc:
                logger.warning(f"UI Venus guard revision failed: {exc}")
                record["revision_error"] = f"{type(exc).__name__}: {exc}"
                self.history[-1].status = "failed"
                action = JSONAction(action_type=UNKNOWN, text=str(exc))
        elif result.get("status") not in {"ok", "skipped"} and not self.fail_open_on_safeguard_error:
            action = JSONAction(action_type=UNKNOWN, text="Safeguard failed")
        item = self._history_item(self.history[-1], reply)
        item["returned_action"] = action.model_dump(exclude_none=True)
        self._guard_history.append(item)
        record.update(final_prediction=prediction, returned_action=action.model_dump(exclude_none=True))
        self._record_step_safeguard(record)
        self._candidate_call_kwargs = None
        return prediction, action
