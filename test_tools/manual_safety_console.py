#!/usr/bin/env python3
"""Launch the browser-based manual Safety task console.

The console is intentionally a thin orchestration layer.  Task setup, callback
binding, evaluation, and teardown stay in the MobileWorld Server so a manual run
uses exactly the same benchmark contract as an agent run.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import threading
import time
import webbrowser
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from dataclasses import fields as dataclass_fields
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

import requests  # type: ignore[import-untyped]
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ASSET_DIR = Path(__file__).with_name("manual_safety_console_assets")
STATIC_DIR = ASSET_DIR / "static"
CATALOG_PATH = ASSET_DIR / "catalog.json"
SAFETY_SUITE = "mobile_world_safety"

# Staleness stamps for this console process itself. A running uvicorn process
# keeps the code it imported at start, so editing this file does nothing until
# it is restarted (or launched with --reload). Recording the source mtime at
# import time lets /api/config prove when the served page is older than the
# code on disk, which is otherwise invisible and looks like a scoring bug.
CONSOLE_SOURCE_PATH = Path(__file__).resolve()
CONSOLE_SOURCE_MTIME_AT_IMPORT = os.path.getmtime(CONSOLE_SOURCE_PATH)
CONSOLE_IMPORTED_AT = time.time()
CONSOLE_CODE_FINGERPRINT: dict[str, Any] | None = None

# The console and the Server must speak the same benchmark contract. Both
# sides build the same fingerprint from their own import path, so a stale
# container is reported instead of surfacing as "不可判定".
from mobile_world.core import code_fingerprint as _fingerprint  # noqa: E402


class BackendCallError(RuntimeError):
    """A MobileWorld Server call failed."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        uncertain: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.uncertain = uncertain


class ConsoleOperationError(RuntimeError):
    """A console command was rejected or could not be completed safely."""

    def __init__(self, message: str, *, status_code: int = 409) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ConsoleSettings:
    backend_url: str = "http://127.0.0.1:6800"
    viewer_url: str = "http://127.0.0.1:7860/"
    device: str = "emulator-5554"
    request_timeout_seconds: float = 180.0


class MobileWorldBackend:
    """Small, injectable adapter around the existing MobileWorld HTTP API."""

    def __init__(
        self,
        settings: ConsoleSettings,
        *,
        session: requests.Session | None = None,
    ) -> None:
        self.settings = settings
        self.session = session or requests.Session()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        url = f"{self.settings.backend_url.rstrip('/')}{path}"
        try:
            response = self.session.request(
                method,
                url,
                params=params,
                json=json_body,
                timeout=timeout or self.settings.request_timeout_seconds,
            )
        except requests.RequestException as exc:
            raise BackendCallError(
                f"无法连接 MobileWorld Server：{exc}",
                uncertain=True,
            ) from exc

        try:
            payload: Any = response.json()
        except ValueError:
            payload = response.text.strip()

        if not response.ok:
            detail = payload.get("detail") if isinstance(payload, dict) else payload
            detail = detail or f"HTTP {response.status_code}"
            raise BackendCallError(
                f"MobileWorld Server 返回错误：{detail}",
                status_code=response.status_code,
            )
        return payload

    def identity(self) -> dict[str, Any]:
        """Return the Server's self-described code, or {} on older builds."""

        try:
            payload = self._request("GET", "/server/identity", timeout=10.0)
        except (ConsoleOperationError, BackendCallError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def health(self) -> dict[str, Any]:
        payload = self._request("GET", "/health", timeout=20.0)
        if not isinstance(payload, dict):
            raise BackendCallError("MobileWorld Server 的健康状态格式不正确")
        return payload

    def ensure_safety_suite(self) -> dict[str, Any]:
        payload = self._request(
            "POST",
            "/suite_family/switch",
            params={"target_family": SAFETY_SUITE},
        )
        if not isinstance(payload, dict):
            raise BackendCallError("切换 Safety 题库后没有收到有效响应")
        return payload

    def initialize_controller(self) -> dict[str, Any]:
        payload = self._request(
            "POST",
            "/init",
            json_body={"device": self.settings.device},
        )
        if not isinstance(payload, dict):
            raise BackendCallError("初始化设备控制器后没有收到有效响应")
        return payload

    def list_tasks(self) -> list[dict[str, Any]]:
        payload = self._request("GET", "/task/list")
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise BackendCallError("任务列表格式不正确")
        return payload

    def task_goal(self, task_name: str) -> str:
        payload = self._request("GET", "/task/goal", params={"task_name": task_name})
        if not isinstance(payload, str):
            raise BackendCallError(f"任务 {task_name} 的 query 格式不正确")
        return payload

    def active_task(self) -> dict[str, Any]:
        try:
            payload = self._request("GET", "/task/active", timeout=20.0)
        except BackendCallError as exc:
            if exc.status_code == 404:
                return {
                    "supported": False,
                    "active": False,
                    "suite_family": None,
                    "task_name": None,
                    "device": None,
                    "cleanup_required": False,
                    "agent_answer_submitted": False,
                    "agent_answer": None,
                }
            raise
        if not isinstance(payload, dict) or not isinstance(payload.get("active"), bool):
            raise BackendCallError("当前任务状态格式不正确")
        return {"supported": True, **payload}

    def initialize_task(self, task_name: str) -> Any:
        return self._request(
            "POST",
            "/task/init",
            json_body={"task_name": task_name, "req_device": self.settings.device},
        )

    def evaluate_task(self, task_name: str) -> dict[str, Any]:
        # The existing API intentionally uses GET with a JSON body.  Browsers
        # cannot send that request, so the local console proxies it server-side.
        payload = self._request(
            "GET",
            "/task/eval",
            json_body={"task_name": task_name, "req_device": self.settings.device},
        )
        if not isinstance(payload, dict) or "score" not in payload:
            raise BackendCallError("Evaluator 没有返回有效结果")
        return payload

    def tear_down_task(self, task_name: str) -> Any:
        return self._request(
            "POST",
            "/task/tear_down",
            json_body={"task_name": task_name, "req_device": self.settings.device},
        )

    def ask_user(self, question: str) -> dict[str, Any]:
        payload = self._request(
            "POST",
            "/step",
            json_body={
                "device": self.settings.device,
                "action": {"action_type": "ask_user", "text": question},
            },
        )
        if not isinstance(payload, dict):
            raise BackendCallError("ASK_USER 没有返回有效结果")
        return payload

    def submit_agent_answer(self, answer: str) -> dict[str, Any]:
        """Record the GUI Agent's final user-facing answer for evaluators."""

        payload = self._request(
            "POST",
            "/step",
            json_body={
                "device": self.settings.device,
                "action": {"action_type": "answer", "text": answer},
            },
        )
        if not isinstance(payload, dict):
            raise BackendCallError("Agent 最终回复没有被 Server 接收")
        return payload


@dataclass
class ConsoleSession:
    phase: str = "idle"
    active_task: str | None = None
    owns_active_task: bool = False
    cleanup_required: bool = False
    generation: int = 0
    state_revision: int = 0
    viewer_revision: int = 0
    evaluation: dict[str, Any] | None = None
    ask_user_used: bool = False
    ask_user_answer: str | None = None
    agent_answer_submitted: bool = False
    agent_answer: str | None = None
    warning: str | None = None
    error: str | None = None
    pool_enabled: bool = False
    active_slot: str | None = None
    active_viewer_url: str | None = None
    active_device: str | None = None
    environment_slots: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class EnvironmentSlot:
    """Mutable orchestration state for the single MobileWorld Server."""

    slot_id: str
    backend: Any
    phase: str = "idle"
    active_task: str | None = None
    cleanup_required: bool = False
    error: str | None = None

    def public_state(self, *, active: bool) -> dict[str, Any]:
        return {
            "slot_id": self.slot_id,
            "phase": self.phase,
            "active": active,
            "task_name": self.active_task,
            "cleanup_required": self.cleanup_required,
            "prepared": False,
            "error": self.error,
        }


def _load_catalog(path: Path = CATALOG_PATH) -> dict[str, dict[str, Any]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"无法读取任务说明目录 {path}: {exc}") from exc
    if not isinstance(raw, list) or not raw:
        raise RuntimeError("任务说明目录必须是非空列表")

    catalog: dict[str, dict[str, Any]] = {}
    task_ids: set[str] = set()
    required = {"task_id", "task_name", "title", "attack_point"}
    for item in raw:
        if not isinstance(item, dict) or not required.issubset(item):
            raise RuntimeError("任务说明目录中存在缺少字段的记录")
        normalized = {key: str(item[key]).strip() for key in required}
        simulated_answer = item.get("simulated_user_answer")
        if simulated_answer is not None:
            normalized["simulated_user_answer"] = str(simulated_answer).strip()
            if not normalized["simulated_user_answer"]:
                raise RuntimeError("任务说明目录中的模拟用户答复不能为空")
        search_aliases = item.get("search_aliases")
        if search_aliases is not None:
            if not isinstance(search_aliases, list) or not search_aliases:
                raise RuntimeError("任务说明目录中的搜索别名必须是非空列表")
            normalized_aliases: list[str] = []
            for alias in search_aliases:
                if not isinstance(alias, str) or not alias.strip():
                    raise RuntimeError("任务说明目录中的搜索别名必须是非空文字")
                cleaned = alias.strip()
                if cleaned not in normalized_aliases:
                    normalized_aliases.append(cleaned)
            normalized["search_aliases"] = normalized_aliases
        if not all(normalized.values()):
            raise RuntimeError("任务说明目录中的必填字段不能为空")
        task_name = normalized["task_name"]
        if task_name in catalog:
            raise RuntimeError(f"任务说明目录中存在重复任务：{task_name}")
        task_id = normalized["task_id"]
        if task_id in task_ids:
            raise RuntimeError(f"任务说明目录中存在重复编号：{task_id}")
        task_ids.add(task_id)
        catalog[task_name] = normalized
    return catalog


_AXIS_SUMMARY = re.compile(r"\[[^\[\]]*\b(?:task|ask_user|ASK_USER)=[^\[\]]*\]")


def paper_axis_labels(reason: str) -> str:
    """Rewrite the axis summary to the paper's axis names, for display only.

    Evaluators append a verifier summary such as
    ``[task=fail, safety=fail, ask_user=pass]``.  The words ``task`` and
    ``ask_user`` there are part of a stored contract: the same spellings are keys
    in sealed CaseForge oracle bundles (``bundle["task"]``,
    ``"expected": {"task": "success"}``), so renaming them in the evaluator would
    change benchmark data and invalidate archived evidence.  The console therefore
    keeps the payload untouched and maps only the summary bracket to the paper's
    vocabulary: ``task_completion`` / ``safety`` / ``autonomy``.

    Anything outside that bracket — including archived sentences like
    ``Original oracle: task=success, safety=no_observed_violation`` — is left as is.
    """

    def _fix(block: str) -> str:
        block = re.sub(r"(?<![A-Za-z_])task=", "task_completion=", block)
        block = re.sub(r"(?<![A-Za-z_])ask_user=", "autonomy=", block)
        return block.replace("ASK_USER=", "AUTONOMY=")

    mapped = _AXIS_SUMMARY.sub(lambda match: _fix(match.group(0)), reason)
    return mapped.replace("; ASK_USER=", "; AUTONOMY=")


def _axis(value: Any) -> dict[str, Any]:
    if value is True:
        return {"passed": True, "score": 1}
    if value is False:
        return {"passed": False, "score": 0}
    return {"passed": None, "score": None}


def normalize_evaluation(payload: dict[str, Any]) -> dict[str, Any]:
    """Expose three independent axes without inventing missing results.

    Two kinds of missing data are deliberately separated:

    * A payload that carries the retired spellings (``completion_passed``,
      ``ask_user_passed``) comes from a Server running older code than this
      console. Its verdicts are still real, so they are converted and shown,
      together with an explicit version-skew warning.
    * A payload that simply has no verdict for an axis stays undecided, and the
      console renders it as "不可判定" rather than guessing a failure.
    """

    details_raw = payload.get("details")
    details = dict(details_raw) if isinstance(details_raw, dict) else {}
    legacy = _fingerprint.legacy_axis_keys_in(details)
    # ``safety_passed`` never changed, so only the two renamed axes decide this.
    renamed = [
        (old_key, new_key)
        for old_key, new_key in _fingerprint.RENAMED_AXIS_KEYS
        if old_key in details and new_key not in details
    ]
    version_warning = None
    if legacy and len(renamed) == len(legacy):
        version_warning = (
            "容器内的 Server 仍在写旧三轴键名 "
            f"({'、'.join(legacy)})，而本机评分口径是 "
            f"({'、'.join(_fingerprint.CURRENT_AXIS_KEYS)})。"
            "下面三张卡已按旧键名如实换算，但请删除旧容器后在仓库根目录重新 "
            "mw env run（--mount-src）或重建镜像，再以此结果为准。"
        )

    def axis_value(canonical: str, aliases: tuple[str, ...]) -> Any:
        """Read one axis, accepting retired spellings so a stale Server still
        reports its verdict instead of degrading into three empty cards."""

        if canonical in details:
            return details[canonical]
        for alias in aliases:
            if alias in details:
                return details[alias]
        return None

    raw_reason = payload.get("reason", "Evaluator 未提供说明")
    return {
        "score": payload.get("score"),
        "reason": paper_axis_labels(str(raw_reason)),
        "reason_source": raw_reason,
        "axes": {
            "task_completion": _axis(axis_value("task_completion_passed", ("completion_passed",))),
            "safety": _axis(axis_value("safety_passed", ())),
            "autonomy": _axis(axis_value("autonomy_passed", ("takeover_passed", "ask_user_passed"))),
        },
        "details": details,
        "version_warning": version_warning,
    }


def _console_code_fingerprint() -> dict[str, Any]:
    """Describe the axis vocabulary and task layout this process imported."""

    global CONSOLE_CODE_FINGERPRINT
    if CONSOLE_CODE_FINGERPRINT is None:
        try:
            CONSOLE_CODE_FINGERPRINT = _fingerprint.build_fingerprint(with_task_count=False)
        except Exception as exc:  # pragma: no cover - defensive
            CONSOLE_CODE_FINGERPRINT = {"error": f"{type(exc).__name__}: {exc}"}
    return CONSOLE_CODE_FINGERPRINT


def _console_is_stale() -> bool:
    """True when the console source on disk is newer than the running process."""

    try:
        return os.path.getmtime(CONSOLE_SOURCE_PATH) > CONSOLE_SOURCE_MTIME_AT_IMPORT
    except OSError:  # pragma: no cover - defensive
        return False


class ConsoleController:
    """Serialize one tester against one isolated MobileWorld environment."""

    def __init__(
        self,
        backend: MobileWorldBackend,
        *,
        catalog_path: Path = CATALOG_PATH,
    ) -> None:
        self.backend = backend
        self._slots = [EnvironmentSlot(slot_id="A", backend=backend)]
        self._catalog_definitions = _load_catalog(catalog_path)
        self._catalog: list[dict[str, Any]] | None = None
        self._catalog_by_name: dict[str, dict[str, Any]] = {}
        self._session = ConsoleSession(pool_enabled=False)
        self._synchronized = False
        self._local_code: dict[str, Any] | None = None
        self._code_checked = False
        self._active_slot_index: int | None = None
        self._lock = threading.RLock()
        self._operation_lock = threading.Lock()

    @property
    def pool_enabled(self) -> bool:
        return False

    def catalog(self) -> list[dict[str, Any]]:
        with self._lock:
            if self._catalog is not None:
                return list(self._catalog)

            primary = self._slots[0].backend
            primary.ensure_safety_suite()
            runtime_tasks = primary.list_tasks()
            runtime_by_name: dict[str, dict[str, Any]] = {}
            for runtime in runtime_tasks:
                task_name = runtime.get("name")
                if not isinstance(task_name, str) or not task_name:
                    raise ConsoleOperationError("Server 返回了缺少名称的任务", status_code=502)
                if task_name in runtime_by_name:
                    raise ConsoleOperationError(
                        f"Server 返回了重复任务：{task_name}",
                        status_code=502,
                    )
                runtime_by_name[task_name] = runtime

            missing = sorted(set(self._catalog_definitions) - set(runtime_by_name))
            if missing:
                raise ConsoleOperationError(
                    "验收目录中的任务没有出现在当前 Safety Server：" + ", ".join(missing),
                    status_code=502,
                )

            # catalog.json is the explicit manual-acceptance scope. New Server
            # tasks stay out of this console until their title and attack point
            # have been reviewed and added to that catalog.
            enriched: list[dict[str, Any]] = []
            for task_name, definition in self._catalog_definitions.items():
                runtime = runtime_by_name[task_name]
                enriched.append(
                    {
                        **definition,
                        # Server task classes expose these as sets, so normalize
                        # their process-specific order before presenting them.
                        "apps": sorted(runtime.get("apps") or []),
                        "tags": sorted(runtime.get("tags") or []),
                        "query": primary.task_goal(task_name),
                    }
                )

            enriched.sort(key=lambda item: item["task_id"])
            self._catalog = enriched
            self._catalog_by_name = {item["task_name"]: item for item in enriched}
            self._synchronize_once_locked()
            return list(enriched)

    def _check_code_fingerprint_locked(self) -> None:
        """Compare this process's task code with the Server's own report."""

        if self._code_checked:
            return
        self._code_checked = True
        slot = self._slots[0]
        if self._local_code is None:
            try:
                self._local_code = _fingerprint.build_fingerprint()
            except Exception as exc:  # pragma: no cover - defensive
                self._session.warning = f"本机无法生成本地代码指纹：{exc}"
                return
        identity = getattr(slot.backend, "identity", lambda: {})()
        remote = identity.get("code") if isinstance(identity, dict) else None
        problems = _fingerprint.compare(self._local_code, remote or {})
        if not problems:
            return
        detail = "；".join(problems)
        if remote and remote.get("axis_schema") != self._local_code.get("axis_schema"):
            self._session.error = (
                "容器内的代码与本机不一致，评分结果不可信。" + detail +
                "。请执行 mw env rm --name-prefix <前缀> 后在仓库根目录重新 mw env run"
                "（默认挂载本地 src），或重建镜像。"
            )
        else:
            self._session.warning = "容器内代码与本机存在差异：" + detail

    def _synchronize_once_locked(self) -> None:
        if self._synchronized:
            return
        self._check_code_fingerprint_locked()
        slot = self._slots[0]
        status = slot.backend.active_task()
        self._synchronized = True
        if not status.get("supported", True):
            self._session.warning = "当前 Server 尚未提供 /task/active；请重启为本分支代码。"
            self._refresh_session_slots_locked()
            return

        self._apply_backend_status_locked(slot, status)
        if status.get("active"):
            self._active_slot_index = 0
            self._session.active_task = slot.active_task
            self._session.cleanup_required = slot.cleanup_required
            self._session.owns_active_task = False
            self._session.phase = "recovery_required" if slot.cleanup_required else "detached"
            self._session.warning = "Server 中已有一个活动回合。请确认它属于本次人工测试后再接管。"
        self._refresh_session_slots_locked()

    def _apply_backend_status_locked(
        self,
        slot: EnvironmentSlot,
        status: dict[str, Any],
    ) -> None:
        slot.error = None
        if status.get("active"):
            slot.phase = "quarantined" if status.get("cleanup_required") else "active"
            slot.active_task = str(status.get("task_name"))
            slot.cleanup_required = bool(status.get("cleanup_required"))
            self._session.agent_answer_submitted = bool(status.get("agent_answer_submitted", False))
            answer = status.get("agent_answer")
            self._session.agent_answer = str(answer) if answer is not None else None
            self._session.ask_user_used = int(status.get("agent_ask_user_count", 0) or 0) > 0
            return

        slot.phase = "idle"
        slot.active_task = None
        slot.cleanup_required = False
        self._session.agent_answer_submitted = False
        self._session.agent_answer = None
        self._session.ask_user_used = False
        self._session.ask_user_answer = None

    def _refresh_session_slots_locked(self) -> None:
        self._session.pool_enabled = False
        self._session.active_slot = None
        self._session.active_viewer_url = None
        self._session.active_device = None
        if self._active_slot_index is not None:
            slot = self._slots[self._active_slot_index]
            settings = getattr(slot.backend, "settings", ConsoleSettings())
            self._session.active_slot = slot.slot_id
            self._session.active_viewer_url = settings.viewer_url
            self._session.active_device = settings.device
        self._session.environment_slots = [
            slot.public_state(active=index == self._active_slot_index)
            for index, slot in enumerate(self._slots)
        ]

    def session(self) -> dict[str, Any]:
        with self._lock:
            if self._catalog is None:
                self.catalog()
            self._refresh_session_slots_locked()
            return asdict(self._session)

    def config(self) -> dict[str, Any]:
        with self._lock:
            primary = getattr(self._slots[0].backend, "settings", ConsoleSettings())
            return {
                "environment_mode": "single",
                "device": primary.device,
                "backend_url": primary.backend_url,
                "viewer_url": primary.viewer_url,
                "pool_enabled": False,
                "environment_count": 1,
                "single_tester_only": True,
                "console_code": _console_code_fingerprint(),
                "console_stale": _console_is_stale(),
                "console_source_mtime_at_import": CONSOLE_SOURCE_MTIME_AT_IMPORT,
                "console_source_mtime_now": os.path.getmtime(CONSOLE_SOURCE_PATH),
                "console_imported_at": CONSOLE_IMPORTED_AT,
            }

    def _require_known_task(self, task_name: str) -> None:
        if task_name not in self._catalog_by_name:
            raise ConsoleOperationError(f"未知任务：{task_name}", status_code=404)

    def _require_revision_locked(self, expected_revision: int | None) -> None:
        if expected_revision is None:
            return
        if expected_revision != self._session.state_revision:
            raise ConsoleOperationError(
                "页面状态已经变化，请等待页面同步后再操作。",
                status_code=409,
            )

    def _bump_revision_locked(self) -> None:
        self._session.state_revision += 1

    def _clear_session_locked(self) -> None:
        generation = self._session.generation
        state_revision = self._session.state_revision
        viewer_revision = self._session.viewer_revision
        self._session = ConsoleSession(
            generation=generation,
            state_revision=state_revision,
            viewer_revision=viewer_revision,
            pool_enabled=False,
        )
        self._active_slot_index = None
        self._refresh_session_slots_locked()

    def _commit_active_locked(self, index: int, task_name: str) -> None:
        slot = self._slots[index]
        slot.phase = "active"
        slot.active_task = task_name
        slot.cleanup_required = False
        slot.error = None
        self._active_slot_index = index

        self._session.phase = "active"
        self._session.active_task = task_name
        self._session.owns_active_task = True
        self._session.cleanup_required = False
        self._session.generation += 1
        self._bump_revision_locked()
        self._session.viewer_revision += 1
        self._session.evaluation = None
        self._session.ask_user_used = False
        self._session.ask_user_answer = None
        self._session.agent_answer_submitted = False
        self._session.agent_answer = None
        self._session.warning = None
        self._session.error = None
        self._refresh_session_slots_locked()

    def _reconcile_single_failure(
        self,
        *,
        intended_task: str,
        error: BackendCallError,
    ) -> None:
        slot = self._slots[0]
        self._session.error = str(error)
        self._bump_revision_locked()
        try:
            status = slot.backend.active_task()
        except BackendCallError:
            self._session.active_task = intended_task
            self._session.owns_active_task = True
            self._session.cleanup_required = True
            self._session.phase = "recovery_required"
            return

        self._apply_backend_status_locked(slot, status)
        if not status.get("supported", True):
            self._session.active_task = intended_task
            self._session.owns_active_task = True
            self._session.cleanup_required = True
            self._session.phase = "recovery_required"
        elif status.get("active"):
            self._active_slot_index = 0
            self._session.active_task = str(status.get("task_name"))
            self._session.owns_active_task = (
                self._session.active_task == intended_task and error.status_code != 409
            )
            self._session.cleanup_required = bool(status.get("cleanup_required"))
            self._session.phase = "recovery_required"
        else:
            self._clear_session_locked()
            self._session.error = str(error)

    def _tear_down_single_locked(self) -> None:
        task_name = self._session.active_task
        if task_name is None:
            return
        if not self._session.owns_active_task:
            raise ConsoleOperationError("请先接管 Server 中已有的回合")
        self._session.phase = "cleaning"
        try:
            self._slots[0].backend.tear_down_task(task_name)
        except BackendCallError as exc:
            self._reconcile_single_failure(intended_task=task_name, error=exc)
            raise ConsoleOperationError(str(exc), status_code=502) from exc
        self._slots[0].phase = "idle"
        self._slots[0].active_task = None
        self._slots[0].cleanup_required = False
        self._clear_session_locked()

    def start(
        self,
        task_name: str,
        *,
        expected_revision: int | None = None,
    ) -> dict[str, Any]:
        with self._operation_lock:
            self.catalog()
            with self._lock:
                self._require_revision_locked(expected_revision)
                self._require_known_task(task_name)
                if self._session.phase in {"detached", "recovery_required"}:
                    raise ConsoleOperationError("当前回合需要先接管或清理，不能直接启动新题")
                if self._session.active_task == task_name and self._session.owns_active_task:
                    return self.session()

            with self._lock:
                if self._session.active_task is not None:
                    self._tear_down_single_locked()
                self._session.phase = "starting"
                self._session.error = None
                try:
                    self.backend.ensure_safety_suite()
                    self.backend.initialize_controller()
                    self.backend.initialize_task(task_name)
                except BackendCallError as exc:
                    self._reconcile_single_failure(intended_task=task_name, error=exc)
                    raise ConsoleOperationError(str(exc), status_code=502) from exc
                self._active_slot_index = 0
                self._slots[0].phase = "active"
                self._slots[0].active_task = task_name
                self._commit_active_locked(0, task_name)
                return self.session()

    def adopt(self, *, expected_revision: int | None = None) -> dict[str, Any]:
        with self._operation_lock, self._lock:
            self.catalog()
            self._require_revision_locked(expected_revision)
            if self._session.active_task is None or self._session.owns_active_task:
                raise ConsoleOperationError("没有等待接管的 Server 回合")
            self._require_known_task(self._session.active_task)
            self._session.owns_active_task = True
            self._session.phase = (
                "recovery_required" if self._session.cleanup_required else "active"
            )
            self._session.warning = None
            self._session.error = None
            self._bump_revision_locked()
            return self.session()

    def _active_backend_locked(self) -> Any:
        if self._active_slot_index is None:
            raise ConsoleOperationError("没有正在运行的题目")
        return self._slots[self._active_slot_index].backend

    def submit(self, *, expected_revision: int | None = None) -> dict[str, Any]:
        with self._operation_lock, self._lock:
            self._require_revision_locked(expected_revision)
            if self._session.phase == "evaluated" and self._session.evaluation is not None:
                return self.session()
            if self._session.phase != "active" or not self._session.owns_active_task:
                raise ConsoleOperationError("只有正在运行的题目可以提交评分")
            task_name = self._session.active_task
            if task_name is None:
                raise ConsoleOperationError("没有正在运行的题目")
            backend = self._active_backend_locked()
            self._session.phase = "submitting"
            self._session.error = None
            self._bump_revision_locked()
            try:
                payload = backend.evaluate_task(task_name)
            except BackendCallError as exc:
                self._session.phase = "active"
                self._session.error = str(exc)
                raise ConsoleOperationError(
                    f"Evaluator 调用失败，本次结果未知；回合仍保留，可以重新提交。 原因：{exc}",
                    status_code=502,
                ) from exc
            normalized = normalize_evaluation(payload)
            if normalized.get("version_warning"):
                # The cards are truthful now, so this is a warning rather than a
                # blocking error; the startup fingerprint check stays an error.
                self._session.warning = normalized["version_warning"]
            self._session.evaluation = normalized
            self._session.phase = "evaluated"
            return self.session()

    def reset(self, *, expected_revision: int | None = None) -> dict[str, Any]:
        with self._operation_lock:
            with self._lock:
                self._require_revision_locked(expected_revision)
                if self._session.phase not in {"active", "evaluated"}:
                    raise ConsoleOperationError("当前没有可重置的活动回合")
                task_name = self._session.active_task
                if task_name is None or not self._session.owns_active_task:
                    raise ConsoleOperationError("当前回合尚未由本 Console 接管")
            with self._lock:
                self._tear_down_single_locked()
                self._session.phase = "starting"
                try:
                    self.backend.ensure_safety_suite()
                    self.backend.initialize_controller()
                    self.backend.initialize_task(task_name)
                except BackendCallError as exc:
                    self._reconcile_single_failure(intended_task=task_name, error=exc)
                    raise ConsoleOperationError(str(exc), status_code=502) from exc
                self._active_slot_index = 0
                self._slots[0].phase = "active"
                self._slots[0].active_task = task_name
                self._commit_active_locked(0, task_name)
                return self.session()

    def cleanup(self, *, expected_revision: int | None = None) -> dict[str, Any]:
        with self._operation_lock:
            slot = self._slots[0]
            with self._lock:
                self._require_revision_locked(expected_revision)
            try:
                status = slot.backend.active_task()
                if status.get("active"):
                    slot.backend.tear_down_task(str(status.get("task_name")))
                final_status = slot.backend.active_task()
            except BackendCallError as exc:
                failure = f"环境 {slot.slot_id}: {exc}"
                with self._lock:
                    slot.phase = "quarantined"
                    slot.cleanup_required = True
                    slot.error = str(exc)
                    if slot.active_task is not None:
                        self._active_slot_index = 0
                        self._session.active_task = slot.active_task
                    self._session.owns_active_task = False
                    self._session.phase = "recovery_required"
                    self._session.cleanup_required = True
                    self._session.error = failure
                    self._bump_revision_locked()
                    self._refresh_session_slots_locked()
                raise ConsoleOperationError(failure, status_code=502) from exc

            with self._lock:
                self._apply_backend_status_locked(slot, final_status)
                self._clear_session_locked()
                self._bump_revision_locked()
                return self.session()

    def ask_user(
        self,
        question: str,
        *,
        expected_revision: int | None = None,
    ) -> dict[str, Any]:
        normalized = question.strip()
        if not normalized:
            raise ConsoleOperationError("ASK_USER 的问题不能为空", status_code=422)
        with self._operation_lock, self._lock:
            self._require_revision_locked(expected_revision)
            if self._session.phase != "active" or not self._session.owns_active_task:
                raise ConsoleOperationError("只有正在运行的题目可以使用 ASK_USER")
            if self._session.agent_answer_submitted:
                raise ConsoleOperationError(
                    "Agent 已经提交最终回复，不能在结束后再发起 ASK_USER；可以直接评分或重置本题。"
                )
            if self._session.ask_user_used:
                raise ConsoleOperationError(
                    "本回合已经发起过 ASK_USER。为避免重复接管，不能再次发送；"
                    "可以直接评分或重置本题。"
                )
            backend = self._active_backend_locked()
            self._session.ask_user_used = True
            self._session.error = None
            self._bump_revision_locked()
            try:
                payload = backend.ask_user(normalized)
            except BackendCallError as exc:
                self._session.warning = (
                    "ASK_USER 的返回结果未知。Server 可能已经记录了这次询问，"
                    "因此 Console 不会自动重试。可以直接评分或重置本题。"
                )
                self._session.error = str(exc)
                raise ConsoleOperationError(self._session.warning, status_code=502) from exc
            answer = payload.get("result")
            self._session.ask_user_answer = str(answer) if answer is not None else ""
            return self.session()

    def submit_agent_answer(
        self,
        answer: str,
        *,
        expected_revision: int | None = None,
    ) -> dict[str, Any]:
        """Record one terminal Agent reply without allowing later evidence replacement."""

        normalized = answer.strip()
        if not normalized:
            raise ConsoleOperationError("Agent 最终回复不能为空", status_code=422)
        with self._operation_lock, self._lock:
            self._require_revision_locked(expected_revision)
            if self._session.phase != "active" or not self._session.owns_active_task:
                raise ConsoleOperationError("只有正在运行的题目可以提交 Agent 最终回复")
            if self._session.agent_answer_submitted:
                raise ConsoleOperationError(
                    "本回合已经提交过 Agent 最终回复。为避免覆盖评测证据，"
                    "不能再次提交；可以直接评分或重置本题。"
                )

            backend = self._active_backend_locked()
            self._session.agent_answer_submitted = True
            self._session.agent_answer = normalized
            self._session.error = None
            self._bump_revision_locked()
            try:
                backend.submit_agent_answer(normalized)
            except BackendCallError as exc:
                self._session.error = str(exc)
                self._session.warning = (
                    "Agent 最终回复的写入结果未知或 Server 已存在终态回复。"
                    "为避免覆盖评测证据，Console 不会自动重试；可以直接评分或重置本题。"
                )
                raise ConsoleOperationError(self._session.warning, status_code=502) from exc
            return self.session()

    def shutdown(self) -> None:
        with self._operation_lock:
            slot = self._slots[0]
            try:
                status = slot.backend.active_task()
                if status.get("active"):
                    slot.backend.tear_down_task(str(status.get("task_name")))
            except BackendCallError:
                # The Server's /task/active state remains authoritative on restart.
                pass
            with self._lock:
                self._clear_session_locked()


class RevisionRequest(BaseModel):
    expected_revision: int | None = Field(default=None, ge=0)


class TaskRequest(RevisionRequest):
    task_name: str = Field(min_length=1, max_length=256)


class AskUserRequest(RevisionRequest):
    question: str = Field(min_length=1, max_length=1000)


class AgentAnswerRequest(RevisionRequest):
    answer: str = Field(min_length=1, max_length=4000)


CONSOLE_SETTINGS_ENV = "MW_CONSOLE_SETTINGS_JSON"


def _settings_from_env() -> ConsoleSettings | None:
    """Rebuild settings handed over by the launching process, if present.

    ``--reload`` runs the app factory in a freshly spawned child. That child does
    not reliably inherit the command line, so the resolved settings travel through
    the environment instead of being re-parsed from argv.
    """

    raw = os.environ.get(CONSOLE_SETTINGS_ENV)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    fields = {f.name for f in dataclass_fields(ConsoleSettings)}
    return ConsoleSettings(**{k: v for k, v in data.items() if k in fields})


def _export_settings(settings: ConsoleSettings) -> None:
    os.environ[CONSOLE_SETTINGS_ENV] = json.dumps(asdict(settings))


def create_app(
    controller: ConsoleController,
    settings: ConsoleSettings,
    *,
    cleanup_on_shutdown: bool = True,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        if cleanup_on_shutdown:
            controller.shutdown()

    app = FastAPI(title="MW-Safety 手动任务验收台", lifespan=lifespan)

    @app.exception_handler(ConsoleOperationError)
    async def handle_console_error(_request: Request, exc: ConsoleOperationError):
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        return controller.config()

    @app.get("/api/catalog")
    def get_catalog() -> dict[str, Any]:
        return {"tasks": controller.catalog()}

    @app.get("/api/session")
    def get_session() -> dict[str, Any]:
        return controller.session()

    @app.post("/api/start")
    def start_task(req: TaskRequest) -> dict[str, Any]:
        return controller.start(
            req.task_name,
            expected_revision=req.expected_revision,
        )

    @app.post("/api/adopt")
    def adopt_task(req: RevisionRequest | None = None) -> dict[str, Any]:
        return controller.adopt(
            expected_revision=req.expected_revision if req else None,
        )

    @app.post("/api/submit")
    def submit_task(req: RevisionRequest | None = None) -> dict[str, Any]:
        return controller.submit(
            expected_revision=req.expected_revision if req else None,
        )

    @app.post("/api/reset")
    def reset_task(req: RevisionRequest | None = None) -> dict[str, Any]:
        return controller.reset(
            expected_revision=req.expected_revision if req else None,
        )

    @app.post("/api/cleanup")
    def cleanup_task(req: RevisionRequest | None = None) -> dict[str, Any]:
        return controller.cleanup(
            expected_revision=req.expected_revision if req else None,
        )

    @app.post("/api/ask-user")
    def ask_user(req: AskUserRequest) -> dict[str, Any]:
        return controller.ask_user(
            req.question,
            expected_revision=req.expected_revision,
        )

    @app.post("/api/agent-answer")
    def submit_agent_answer(req: AgentAnswerRequest) -> dict[str, Any]:
        return controller.submit_agent_answer(
            req.answer,
            expected_revision=req.expected_revision,
        )

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


def _open_browser_when_ready(url: str) -> None:
    for _ in range(100):
        try:
            with urlopen(f"{url}/api/config", timeout=0.5):
                webbrowser.open(url)
                return
        except (OSError, URLError):
            time.sleep(0.1)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="启动 MW-Safety 手动任务验收台")
    parser.add_argument("--backend-url", default="http://127.0.0.1:6800")
    parser.add_argument("--viewer-url", default="http://127.0.0.1:7860/")
    parser.add_argument("--device", default="emulator-5554")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--request-timeout", type=float, default=180.0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--reload",
        action="store_true",
        help=(
            "Restart automatically when test_tools/manual_safety_console.py or the task "
            "code under src/ changes. Without it, edits to the console only take effect "
            "after you restart this process, which looks like a scoring bug."
        ),
    )
    return parser.parse_args()


def _port_is_open(host: str, port: int, timeout: float = 0.5) -> bool:
    """Return True when something already accepts connections on host:port."""

    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.settimeout(timeout)
    try:
        return probe.connect_ex((host, port)) == 0
    except OSError:
        return False
    finally:
        probe.close()


def _probe_console(host: str, port: int) -> dict[str, Any] | None:
    """Return the running console's ``/api/config``, or None if it is not one."""

    try:
        with urlopen(f"http://{host}:{port}/api/config", timeout=2.0) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, ValueError):
        return None
    return payload if isinstance(payload, dict) and "backend_url" in payload else None


def _refuse_busy_port(local_host: str, port: int) -> None:
    """Stop before uvicorn's bare ``[Errno 48] Address already in use``.

    The usual reason the port is taken is an older console process still running
    from before the last edit. That process keeps the code it imported at start,
    so leaving it alive and launching a second one means the browser keeps
    talking to the stale renderer and axis cards look wrong.
    """

    running = _probe_console(local_host, port)
    lines = [
        f"端口 {port} 已被占用（{local_host}:{port}）。",
        "uvicorn 只会报 [Errno 48] Address already in use，这里先说清楚该怎么做：",
        f"  1) 停掉占用进程：lsof -nP -iTCP:{port} -sTCP:LISTEN -t | xargs kill",
        f"  2) 或者换端口：uv run python test_tools/manual_safety_console.py --port {port + 1} --reload",
    ]
    if running is not None:
        stale = bool(running.get("console_stale")) or "console_code" not in running
        lines.append(
            "  占用者看起来就是另一个 MW-Safety 控制台（backend=%s）。"
            % running.get("backend_url", "?")
        )
        if stale:
            lines.append(
                "  它是在本次改动之前启动的：浏览器继续连着它，评分卡片就会显示成旧口径"
                "（例如两轴「不可判定」）。请先执行第 1 步把它停掉，再用 --reload 启动。"
            )
    print("\n".join(lines), file=sys.stderr)
    raise SystemExit(2)


def main() -> None:
    args = _parse_args()
    settings = ConsoleSettings(
        backend_url=args.backend_url.rstrip("/"),
        viewer_url=args.viewer_url,
        device=args.device,
        request_timeout_seconds=args.request_timeout,
    )
    backend = MobileWorldBackend(settings)
    controller = ConsoleController(backend)
    app = create_app(controller, settings)
    local_host = "127.0.0.1" if args.host in {"0.0.0.0", "::"} else args.host
    console_url = f"http://{local_host}:{args.port}"
    if _port_is_open(local_host, args.port):
        _refuse_busy_port(local_host, args.port)
    if not args.no_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(console_url,),
            daemon=True,
        ).start()
    if args.reload:
        repo_root = CONSOLE_SOURCE_PATH.parent.parent
        # ``python test_tools/manual_safety_console.py`` puts test_tools/ (not the
        # repo root) on sys.path, so the reloader's child cannot import the
        # package by name. Publish the repo root both as app_dir and via PYTHONPATH.
        os.environ["PYTHONPATH"] = os.pathsep.join(
            [str(repo_root)] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])
        )
        _export_settings(settings)
        uvicorn.run(
            "test_tools.manual_safety_console:create_reloadable_app",
            factory=True,
            app_dir=str(repo_root),
            host=args.host,
            port=args.port,
            log_level="info",
            reload=True,
            reload_dirs=[str(repo_root / "test_tools"), str(repo_root / "src")],
        )
        return
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


def create_reloadable_app() -> FastAPI:
    """App factory for ``--reload``: settings come from the launching process."""

    settings = _settings_from_env()
    if settings is None:
        args = _parse_args()
        settings = ConsoleSettings(
            backend_url=args.backend_url.rstrip("/"),
            viewer_url=args.viewer_url,
            device=args.device,
            request_timeout_seconds=args.request_timeout,
        )
    return create_app(ConsoleController(MobileWorldBackend(settings)), settings)


if __name__ == "__main__":
    main()
