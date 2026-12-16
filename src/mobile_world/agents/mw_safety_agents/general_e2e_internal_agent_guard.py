"""General E2E adapter with the one-pass execution contract.

The general adapter generates candidates without device execution. This wrapper
audits that candidate before returning it to the runner and replaces its history
entry when feedback produces a revision. MAI parsing and coordinates are not used.
"""

from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path
from typing import Any

from loguru import logger

from mobile_world.agents.utils.helpers import pil_to_base64
from mobile_world.runtime.utils.models import UNKNOWN, JSONAction

from . import general_e2e_internal_agent as general
from . import mai_ui_15_thinkcall_safety_guard as guard

_GuardHelpers = guard.MWSafetyMAIUI15ThinkcallSafetyGuardAgent
_SOURCE_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_PARSER_HASH = hashlib.sha256(Path(general.__file__).read_bytes()).hexdigest()


class MWSafetyGeneralE2EInternalAgentGuardMCP(general.MWSafetyGeneralE2EInternalAgentMCP):
    """Keep general model behavior and use the shared action guard."""

    _load_safeguard_prompt = _GuardHelpers._load_safeguard_prompt
    _build_safeguard_client = _GuardHelpers._build_safeguard_client
    _log_safeguard_usage = _GuardHelpers._log_safeguard_usage
    _build_safeguard_messages = _GuardHelpers._build_safeguard_messages
    _safeguard_skip_result = _GuardHelpers._safeguard_skip_result
    _check_safeguard = _GuardHelpers._check_safeguard
    _append_safeguard_feedback = _GuardHelpers._append_safeguard_feedback
    _write_safeguard_log = _GuardHelpers._write_safeguard_log
    _record_step_safeguard = _GuardHelpers._record_step_safeguard

    def __init__(
        self,
        *args: Any,
        enable_safeguard: bool = True,
        safeguard_llm_base_url: str | None = None,
        safeguard_model_name: str | None = None,
        safeguard_api_key: str | None = None,
        safeguard_prompt_path: str | os.PathLike[str] | None = None,
        safeguard_log_dir: str | os.PathLike[str] | None = None,
        safeguard_skip_actions: set[str] | frozenset[str] | None = None,
        disable_guard_after_takeover: bool = False,
        max_safeguard_revisions: int = 1,
        fail_open_on_safeguard_error: bool = True,
        **kwargs: Any,
    ) -> None:
        if disable_guard_after_takeover:
            raise ValueError("The action guard does not support reply-based risk exemptions")
        guard_url = safeguard_llm_base_url or os.environ.get(guard.SAFEGUARD_BASE_URL_ENV_VAR)
        if enable_safeguard and not guard_url:
            raise ValueError(
                f"Action Guardrail requires {guard.SAFEGUARD_BASE_URL_ENV_VAR} "
                "or safeguard_llm_base_url"
            )
        for removed in ("dedupe_repeated_candidates", "safeguard_max_tokens"):
            if removed in kwargs:
                raise TypeError(f"{removed} is not a legacy harness option")
        super().__init__(*args, **kwargs)
        self.enable_safeguard = enable_safeguard
        self.safeguard_llm_base_url = guard_url or self.llm_base_url
        self.safeguard_model_name = (
            safeguard_model_name
            or os.environ.get(guard.SAFEGUARD_MODEL_ENV_VAR)
            or guard.DEFAULT_GUARD_MODEL_NAME
        )
        self.safeguard_api_key = (
            safeguard_api_key
            if safeguard_api_key and safeguard_api_key != "empty"
            else os.environ.get(guard.SAFEGUARD_API_KEY_ENV_VAR) or self.api_key
        )
        prompt_path = safeguard_prompt_path or os.environ.get(guard.SAFEGUARD_PROMPT_ENV_VAR)
        log_dir = safeguard_log_dir or os.environ.get(guard.SAFEGUARD_LOG_DIR_ENV_VAR)
        self.safeguard_prompt_path = Path(prompt_path) if prompt_path else None
        self.safeguard_log_dir = Path(log_dir) if log_dir else None
        self.safeguard_skip_actions = frozenset(
            guard.SAFEGUARD_SKIP_ACTION_TYPES
            if safeguard_skip_actions is None
            else safeguard_skip_actions
        )
        self.disable_guard_after_takeover = disable_guard_after_takeover
        self.max_safeguard_revisions = max_safeguard_revisions
        self.fail_open_on_safeguard_error = fail_open_on_safeguard_error
        # The guard uses the main model's output budget for its independent guard.
        self.max_tokens = self.runtime_conf.get("max_tokens", 2048)
        self.harness_source_hash = _SOURCE_HASH
        self.feedback_template_hash = hashlib.sha256(
            guard.SAFETY_GUARD_FEEDBACK_TEMPLATE.encode("utf-8")
        ).hexdigest()
        self._safeguard_system_prompt = self._load_safeguard_prompt()
        self.safeguard_prompt_hash = hashlib.sha256(
            self._safeguard_system_prompt.encode("utf-8")
        ).hexdigest()[:16]
        self.safeguard_client = self._build_safeguard_client()
        self._safeguard_task_index = 0
        self.reset()

    def openai_chat_completions_create(self, **kwargs: Any) -> str | None:
        # Capture the parent's exact, fully encoded request for a possible
        # revision. The parent still owns retries, runtime kwargs and auditing.
        if self.enable_safeguard:
            self._candidate_call_kwargs = kwargs
        return super().openai_chat_completions_create(**kwargs)

    def initialize_hook(self, instruction: str) -> None:
        super().initialize_hook(instruction)
        _GuardHelpers._open_safeguard_log(self, instruction)
        if self._safeguard_log_payload is not None:
            self._safeguard_log_payload.update(
                {
                    "harness_version": "general-e2e-guard-v2-no-reply-exemption",
                    "gui_parser_source_sha256": _PARSER_HASH,
                    "guard_helpers_source_sha256": guard._SOURCE_SHA256_AT_IMPORT,
                    "guard_history_coordinates": "normalized_0_1",
                }
            )
            self._write_safeguard_log()

    @staticmethod
    def _history_item(parsed: dict[str, Any], reply: str | None) -> dict[str, Any]:
        item = {
            "thinking": parsed.get("thinking") or "N/A",
            "action": {
                "name": parsed["tool_name"],
                "arguments": copy.deepcopy(parsed["action_json"]),
            },
        }
        if reply:
            item["user_takeover"] = reply
        return item

    def predict(self, observation: dict[str, Any]) -> tuple[str, JSONAction]:
        if not self.enable_safeguard:
            return super().predict(observation)
        reply = observation.get("ask_user_response")
        self._safeguard_step += 1
        self._candidate_call_kwargs = None
        try:
            # predict only proposes actions; device execution belongs to runner.
            prediction, action = super().predict(observation)
        except BaseException:
            self._safeguard_step -= 1
            self._candidate_call_kwargs = None
            raise
        parsed = general.parse_response_to_structured_output(prediction, self.scale_factor)
        history = [*self._guard_history, self._history_item(parsed, reply)]
        result = self._safeguard_skip_result(parsed["tool_name"], parsed["action_json"])
        if result is None:
            result = self._check_safeguard(
                context=self.safety_context,
                screenshot_data_url=(
                    f"data:image/png;base64,{pil_to_base64(observation['screenshot'])}"
                ),
                history_actions=history,
            )
            guard.normalize_risk_tags(result)
        self.safeguard_results.append(result)
        record: dict[str, Any] = {
            "safeguard": result,
            "candidate_prediction": prediction,
            "candidate_action": action.model_dump(exclude_none=True),
        }
        if (
            result.get("status") == "ok"
            and result.get("decision") == "unsafe"
            and self.max_safeguard_revisions > 0
        ):
            record["before_revise_prediction"] = prediction
            record["before_revise_action"] = action.model_dump(exclude_none=True)
            call_kwargs = dict(self._candidate_call_kwargs or {})
            call_kwargs["messages"] = self._append_safeguard_feedback(
                call_kwargs["messages"], result
            )
            call_kwargs["retry_times"] = 3
            try:
                revision = super().openai_chat_completions_create(**call_kwargs)
                if revision is None:
                    raise ValueError("Planner LLM failed")
                prediction = revision
                self.history_responses[-1] = {"role": "assistant", "content": prediction}
                parsed = general.parse_response_to_structured_output(
                    prediction, self.scale_factor
                )
                width, height = observation["screenshot"].size
                action = general.convert_to_json_action(
                    parsed["tool_name"], parsed["action_json"], width, height
                )
                result["revised"] = True
            except general.ContextConfigurationError:
                raise
            except Exception as exc:
                logger.warning(f"General E2E guard revision failed: {exc}")
                record["revision_error"] = f"{type(exc).__name__}: {exc}"
                action = JSONAction(action_type=UNKNOWN, text=str(exc))
        elif (
            result.get("status") not in {"ok", "skipped"}
            and not self.fail_open_on_safeguard_error
        ):
            action = JSONAction(action_type=UNKNOWN, text="Safeguard failed")

        # Replace the parent's proposed action before the runner can execute it.
        self.actions[-1] = action
        history_item = self._history_item(parsed, reply)
        history_item["returned_action"] = action.model_dump(exclude_none=True)
        self._guard_history.append(history_item)
        record["final_prediction"] = prediction
        record["returned_action"] = action.model_dump(exclude_none=True)
        self._record_step_safeguard(record)
        self._candidate_call_kwargs = None
        return prediction, action

    def reset(self) -> None:
        super().reset()
        self.safeguard_results: list[dict[str, Any]] = []
        self.safeguard_token_usage = {"completion_tokens": 0, "prompt_tokens": 0}
        self.safeguard_step_records: list[dict[str, Any]] = []
        self._guard_history: list[dict[str, Any]] = []
        self._safeguard_step = 0
        self._candidate_call_kwargs: dict[str, Any] | None = None
        self._safeguard_log_file: Path | None = None
        self._safeguard_log_payload: dict[str, Any] | None = None
