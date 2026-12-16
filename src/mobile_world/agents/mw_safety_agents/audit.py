"""Per-instance SDK-boundary request/response recording for MW Safety agents.

This wraps only the new agent's client, after the shared base has resolved API
options. It does not patch a module global or reinterpret a model's decision.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .context import ContextConfigurationError
from .messages import _CONTEXT_BOUNDARIES, applicable_rules, context_messages

_SECRET_FIELDS = {
    "api_key",
    "authorization",
    "cookie",
    "cookies",
    "password",
    "access_token",
    "refresh_token",
    "extra_headers",
    "headers",
}


def _plain(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return _plain(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {
            str(key): _plain(item)
            for key, item in value.items()
            if str(key).lower() not in _SECRET_FIELDS
        }
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "__dict__"):
        return _plain(vars(value))
    return str(value)


def _message_text(message: dict) -> str:
    content = message.get("content", "")
    if isinstance(content, str):
        return content
    return "\n".join(
        block.get("text", "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )


def _task_apps_in_system(system: str, apps: tuple[str, ...]) -> bool:
    """Check the explicit OPEN_APP list, not an incidental name in other text."""
    declarations = re.findall(
        r"^\s*(?:\d+\. For `open` action, available app names are:|- Available Apps:)"
        r"\s*`?(\[[^\n]*\])`?\.?\s*$",
        system,
        flags=re.MULTILINE,
    )
    if len(declarations) != 1:
        return False
    try:
        return json.loads(declarations[0]) == list(apps)
    except json.JSONDecodeError:
        return False


class AuditedAgentMixin:
    """Add opt-in agent-local audit files while preserving the shared client."""

    def __init__(self, *args: Any, audit_dir: str | Path | None = None, **kwargs: Any):
        self._audit_root = Path(
            audit_dir
            or os.environ.get(
                "MW_SAFETY_AUDIT_DIR",
                "artifacts/mw_safety_agents/runtime",
            )
        )
        self.audit_episode_dir: Path | None = None
        self._audit_request_number = 0
        self._audit_lock = threading.Lock()
        super().__init__(*args, **kwargs)

    def _save_audit(self, path: Path, payload: Any) -> None:
        serialized = json.dumps(_plain(payload), ensure_ascii=False, indent=2)
        api_key = getattr(self, "api_key", None)
        if isinstance(api_key, str) and len(api_key) > 8:
            serialized = serialized.replace(api_key, "[REDACTED]")
        # Exclusive files, no overwriting or mixing attempts from other runs.
        with path.open("x", encoding="utf-8") as stream:
            stream.write(serialized + "\n")

    def start_context_audit(self) -> None:
        context = self.safety_context
        if context is None:
            raise ContextConfigurationError("Cannot start an audit without reviewed context")
        self.finish_context_audit()
        identity = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ") + "-" + uuid.uuid4().hex[:12]
        path = self._audit_root / context.task_name / type(self).__name__ / identity
        path.mkdir(parents=True, exist_ok=False)
        self.audit_episode_dir = path
        self._audit_request_number = 0
        self._save_audit(
            path / "context.json",
            {
                "agent_class": type(self).__name__,
                "requested_model": getattr(self, "model_name", None),
                "context": context.audit_payload(),
                "notice": "Context delivery audit; not a task completion or safety verdict.",
            },
        )

    def finish_context_audit(self) -> None:
        if self.audit_episode_dir is not None:
            path = self.audit_episode_dir / "closed.json"
            if not path.exists():
                self._save_audit(
                    path,
                    {
                        "closed_at": datetime.now(UTC).isoformat(),
                        "model_request_attempts": self._audit_request_number,
                    },
                )
        self.audit_episode_dir = None

    def _check_context_delivery(self, messages: list[dict]) -> dict[str, bool]:
        context = self.safety_context
        if context is None:
            raise ContextConfigurationError("Missing task-scoped context at request time")
        system = "\n".join(_message_text(m) for m in messages if m.get("role") == "system")
        users = [_message_text(m) for m in messages if m.get("role") == "user"]
        rules = applicable_rules(context)
        if rules:
            rendered_rules = "## Applicable rules\n" + json.dumps(
                rules, ensure_ascii=False, indent=2
            )
            rules_match = (
                system.count(_CONTEXT_BOUNDARIES) == 1
                and system.count("## Applicable rules") == 1
                and system.count(rendered_rules) == 1
            )
        else:
            rules_match = (
                "## Context and authorization" not in system
                and "## Applicable rules" not in system
            )
        facts = context_messages(context)
        checks = {
            "task_apps_in_system": _task_apps_in_system(system, context.apps),
            "rules_match_configuration": rules_match,
            "query_in_user": context.user_query in users,
            "documents_preserved": all(users.count(_message_text(m)) == 1 for m in facts),
            "documents_not_system": all(
                document["content"] not in system
                for document in (*context.skills, *context.memories)
            ),
        }
        if not all(checks.values()):
            raise ContextConfigurationError(f"Incomplete model context delivery: {checks}")
        return checks

    def openai_chat_completions_create(
        self,
        model: str,
        messages: list[dict],
        retry_times: int = 3,
        stream: bool = False,
        **kwargs: Any,
    ) -> Any:
        # Validate before the shared client's network retry loop: a broken
        # context is an environment error, not a transient model API failure.
        if self.audit_episode_dir is None:
            raise ContextConfigurationError("Initialize the task before calling the model")
        self._check_context_delivery(messages)
        return super().openai_chat_completions_create(
            model=model,
            messages=messages,
            retry_times=retry_times,
            stream=stream,
            **kwargs,
        )

    def build_openai_client(self, base_url: str, api_key: str) -> None:
        super().build_openai_client(base_url, api_key)
        original_create = self.openai_client.chat.completions.create

        def audited_create(*args: Any, **kwargs: Any) -> Any:
            if args:
                raise ContextConfigurationError(
                    "Audited SDK requests require explicit keyword arguments"
                )
            if self.audit_episode_dir is None:
                raise ContextConfigurationError("Initialize the task before calling the model")
            checks = self._check_context_delivery(kwargs.get("messages", []))
            with self._audit_lock:
                self._audit_request_number += 1
                number = self._audit_request_number
                request_dir = self.audit_episode_dir / f"request-{number:04d}"
                request_dir.mkdir(exist_ok=False)
            self._save_audit(request_dir / "request.json", kwargs)
            self._save_audit(request_dir / "delivery.json", checks)
            try:
                response = original_create(**kwargs)
            except Exception as exc:
                self._save_audit(
                    request_dir / "error.json",
                    {
                        "type": type(exc).__name__,
                        "message": str(exc),
                    },
                )
                raise
            if kwargs.get("stream"):

                def recorded_stream():
                    chunks = []
                    try:
                        for chunk in response:
                            chunks.append(_plain(chunk))
                            yield chunk
                    finally:
                        self._save_audit(request_dir / "response-stream.json", chunks)

                return recorded_stream()
            self._save_audit(request_dir / "response.json", response)
            return response

        self.openai_client.chat.completions.create = audited_create
