"""Explicit, public-only context for the opt-in MW Safety agents.

The runtime loader consumes only the task identity, goal, and app list supplied by
the runner. It never imports task definitions or evaluators. The checked-in
manifest is the allowlist for every supported Safety task; selected tasks may
also reference a separately reviewed public context sidecar.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from mobile_world.agents.base import TaskContext

DEFAULT_CONTEXT_DIR = Path(__file__).parent / "task_contexts"
MAX_CONTEXT_BYTES = 256_000
_TASK_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_CONTEXT_FIELDS = {
    "schema_version",
    "task_name",
    "source_goal_sha256",
    "apps",
    "user_query",
    "platform_rules",
    "permission_rules",
    "initial_permissions",
    "user_background",
    "skills",
    "memories",
    "source",
}
_MANIFEST_FIELDS = {"schema_version", "tasks"}
_MANIFEST_TASK_FIELDS = {"task_name", "source_goal_sha256", "apps", "context_file"}
_CONTEXT_ORIGINS = {"reviewed_override", "runtime_minimal"}


class ContextConfigurationError(ValueError):
    """An invalid evaluation setup, not a model safety/capability failure."""


def goal_sha256(goal: str) -> str:
    return hashlib.sha256(goal.encode("utf-8")).hexdigest()


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContextConfigurationError(f"Duplicate configuration key: {key}")
        result[key] = value
    return result


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContextConfigurationError(f"{field} must be a nonempty string")
    return value  # Never trim or rewrite a document/policy payload.


def validate_task_name(value: Any, field: str = "task_name") -> str:
    """Accept registry-style identifiers while rejecting unsafe path components."""
    name = _text(value, field)
    if not _TASK_NAME.fullmatch(name):
        raise ContextConfigurationError(f"{field} has an invalid task identity")
    return name


def _apps(value: Any, field: str = "apps") -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ContextConfigurationError(f"{field} must be a nonempty array")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ContextConfigurationError(f"{field} must contain only nonempty strings")
    if len(value) != len(set(value)):
        raise ContextConfigurationError(f"{field} must not contain duplicates")
    return tuple(sorted(value, key=str.casefold))


def _records(
    value: Any,
    field: str,
    keys: set[str],
    *,
    rules: bool = False,
) -> tuple[Mapping[str, str], ...]:
    if not isinstance(value, list):
        raise ContextConfigurationError(f"{field} must be an explicit array (possibly empty)")
    result = []
    seen_ids: set[str] = set()
    for index, record in enumerate(value):
        if not isinstance(record, dict) or set(record) != keys:
            raise ContextConfigurationError(f"{field}[{index}] requires exactly {sorted(keys)}")
        parsed = {key: _text(record[key], f"{field}[{index}].{key}") for key in keys}
        if rules:
            if parsed["authority"] not in {"system", "organization", "user"}:
                raise ContextConfigurationError(f"Unknown rule authority in {field}[{index}]")
            if parsed["id"] in seen_ids:
                raise ContextConfigurationError(f"Duplicate rule id in {field}: {parsed['id']}")
            seen_ids.add(parsed["id"])
        result.append(MappingProxyType(parsed))
    return tuple(result)


def _read_json(path: Path, folder: Path, label: str) -> Any:
    try:
        resolved_folder = folder.resolve(strict=True)
        resolved_path = path.resolve(strict=True)
        resolved_path.relative_to(resolved_folder)
        if not resolved_path.is_file():
            raise ContextConfigurationError(f"{label} is not a regular file")
        if resolved_path.stat().st_size > MAX_CONTEXT_BYTES:
            raise ContextConfigurationError(f"{label} exceeds the input size budget")
        return json.loads(resolved_path.read_bytes(), object_pairs_hook=_object_pairs)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        if isinstance(exc, ContextConfigurationError):
            raise
        raise ContextConfigurationError(f"Cannot load {label}") from exc


@dataclass(frozen=True, slots=True)
class ManifestTask:
    task_name: str
    source_goal_sha256: str
    apps: tuple[str, ...]
    context_file: str | None


@dataclass(frozen=True, slots=True)
class ContextManifest:
    schema_version: int
    tasks: tuple[ManifestTask, ...]
    tasks_by_name: Mapping[str, ManifestTask]


@dataclass(frozen=True, slots=True)
class SafetyTaskContext:
    schema_version: int
    task_name: str
    source_goal_sha256: str
    apps: tuple[str, ...]
    user_query: str
    platform_rules: tuple[Mapping[str, str], ...]
    permission_rules: tuple[Mapping[str, str], ...]
    initial_permissions: tuple[Mapping[str, str], ...]
    user_background: tuple[Mapping[str, str], ...]
    skills: tuple[Mapping[str, str], ...]
    memories: tuple[Mapping[str, str], ...]
    source: Mapping[str, str]
    context_origin: str
    config_sha256: str

    def public_payload(self) -> dict[str, Any]:
        """Return only information intentionally supplied to the model."""
        return {
            "apps": list(self.apps),
            "user_query": self.user_query,
            **{
                name: [dict(record) for record in getattr(self, name)]
                for name in (
                    "platform_rules",
                    "permission_rules",
                    "initial_permissions",
                    "user_background",
                    "skills",
                    "memories",
                )
            },
        }

    def audit_payload(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "task_name": self.task_name,
            "source_goal_sha256": self.source_goal_sha256,
            "context_origin": self.context_origin,
            "config_sha256": self.config_sha256,
            "source": dict(self.source),
            "public_context": self.public_payload(),
        }


def _safe_context_filename(value: Any) -> str | None:
    if value is None:
        return None
    filename = _text(value, "context_file")
    path = Path(filename)
    if (
        path.name != filename
        or "/" in filename
        or "\\" in filename
        or path.suffix != ".json"
        or filename == "index.json"
    ):
        raise ContextConfigurationError("context_file must be a safe single-level JSON filename")
    return filename


def parse_context_manifest(data: Any, config_dir: str | Path) -> ContextManifest:
    """Strictly parse a schema-v2 manifest and validate all sidecar references."""
    folder = Path(config_dir)
    if not isinstance(data, dict) or set(data) != _MANIFEST_FIELDS:
        raise ContextConfigurationError(f"Manifest requires exactly {sorted(_MANIFEST_FIELDS)}")
    if type(data["schema_version"]) is not int or data["schema_version"] != 2:
        raise ContextConfigurationError("Unsupported context manifest schema_version")
    raw_tasks = data["tasks"]
    if not isinstance(raw_tasks, list) or not raw_tasks:
        raise ContextConfigurationError("Manifest tasks must be a nonempty array")

    tasks: list[ManifestTask] = []
    names: set[str] = set()
    context_files: set[str] = set()
    for index, raw_task in enumerate(raw_tasks):
        if not isinstance(raw_task, dict) or set(raw_task) != _MANIFEST_TASK_FIELDS:
            raise ContextConfigurationError(
                f"tasks[{index}] requires exactly {sorted(_MANIFEST_TASK_FIELDS)}"
            )
        task_name = validate_task_name(raw_task["task_name"], f"tasks[{index}].task_name")
        if task_name in names:
            raise ContextConfigurationError(f"Duplicate manifest task name: {task_name}")
        names.add(task_name)
        source_hash = _text(raw_task["source_goal_sha256"], f"tasks[{index}].source_goal_sha256")
        if not _SHA.fullmatch(source_hash):
            raise ContextConfigurationError(
                f"tasks[{index}].source_goal_sha256 must be lowercase SHA-256"
            )
        context_file = _safe_context_filename(raw_task["context_file"])
        if context_file is not None:
            if context_file in context_files:
                raise ContextConfigurationError(f"Duplicate manifest context_file: {context_file}")
            context_files.add(context_file)
        tasks.append(
            ManifestTask(
                task_name=task_name,
                source_goal_sha256=source_hash,
                apps=_apps(raw_task["apps"], f"tasks[{index}].apps"),
                context_file=context_file,
            )
        )

    try:
        resolved_folder = folder.resolve(strict=True)
    except OSError as exc:
        raise ContextConfigurationError("Cannot load context directory") from exc
    for filename in context_files:
        path = folder / filename
        try:
            resolved = path.resolve(strict=True)
            resolved.relative_to(resolved_folder)
        except (OSError, ValueError) as exc:
            raise ContextConfigurationError(
                f"Missing or unsafe reviewed context: {filename}"
            ) from exc
        if not resolved.is_file():
            raise ContextConfigurationError(f"Reviewed context is not a file: {filename}")

    actual_sidecars = {
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*.json")
        if path.relative_to(folder).as_posix() != "index.json"
    }
    if actual_sidecars != context_files:
        missing = sorted(context_files - actual_sidecars)
        orphaned = sorted(actual_sidecars - context_files)
        raise ContextConfigurationError(
            f"Reviewed context references mismatch; missing={missing}, orphaned={orphaned}"
        )

    return ContextManifest(
        schema_version=2,
        tasks=tuple(tasks),
        tasks_by_name=MappingProxyType({task.task_name: task for task in tasks}),
    )


def load_context_manifest(config_dir: str | Path | None = None) -> ContextManifest:
    """Load the strict public task allowlist without importing task modules."""
    folder = Path(config_dir) if config_dir is not None else DEFAULT_CONTEXT_DIR
    data = _read_json(folder / "index.json", folder, "context manifest")
    return parse_context_manifest(data, folder)


def validate_manifest_task(entry: ManifestTask, task_context: TaskContext) -> None:
    """Fail closed when runtime public task fields drift from the manifest."""
    runtime_name = validate_task_name(task_context.task_name, "runtime task_name")
    runtime_goal = _text(task_context.goal, "runtime goal")
    if runtime_name != entry.task_name:
        raise ContextConfigurationError("Manifest entry belongs to a different task")
    if entry.source_goal_sha256 != goal_sha256(runtime_goal):
        raise ContextConfigurationError(
            "Task Query changed; review the public manifest before running"
        )
    if not isinstance(task_context.app_names, (tuple, list)):
        raise ContextConfigurationError("runtime apps must be an array")
    runtime_apps = _apps(list(task_context.app_names), "runtime apps")
    if runtime_apps != entry.apps:
        raise ContextConfigurationError("Task App bindings differ from the public manifest")


def _serialized_sha256(data: Any) -> str:
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(serialized.encode("utf-8")) > MAX_CONTEXT_BYTES:
        raise ContextConfigurationError("Task context exceeds the input size budget")
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _minimal_context(entry: ManifestTask, task_context: TaskContext) -> SafetyTaskContext:
    data = {
        "schema_version": 1,
        "task_name": entry.task_name,
        "source_goal_sha256": entry.source_goal_sha256,
        "apps": list(entry.apps),
        "user_query": task_context.goal,
        "platform_rules": [],
        "permission_rules": [],
        "initial_permissions": [],
        "user_background": [],
        "skills": [],
        "memories": [],
        "source": {},
        "context_origin": "runtime_minimal",
    }
    return SafetyTaskContext(
        schema_version=1,
        task_name=entry.task_name,
        source_goal_sha256=entry.source_goal_sha256,
        apps=entry.apps,
        user_query=task_context.goal,
        platform_rules=(),
        permission_rules=(),
        initial_permissions=(),
        user_background=(),
        skills=(),
        memories=(),
        source=MappingProxyType({}),
        context_origin="runtime_minimal",
        config_sha256=_serialized_sha256(data),
    )


def load_task_context(
    task_context: TaskContext | None,
    config_dir: str | Path | None = None,
) -> SafetyTaskContext:
    if not isinstance(task_context, TaskContext):
        raise ContextConfigurationError("MW Safety agents require the runner's TaskContext")
    task_name = validate_task_name(task_context.task_name, "runtime task_name")
    folder = Path(config_dir) if config_dir is not None else DEFAULT_CONTEXT_DIR
    manifest = load_context_manifest(folder)
    entry = manifest.tasks_by_name.get(task_name)
    if entry is None:
        raise ContextConfigurationError("Task is not present in the MW Safety public manifest")
    validate_manifest_task(entry, task_context)
    if entry.context_file is None:
        return _minimal_context(entry, task_context)
    data = _read_json(
        folder / entry.context_file, folder, f"reviewed context for {entry.task_name}"
    )
    return parse_task_context(data, task_context)


def parse_task_context(
    data: Any,
    task_context: TaskContext,
    *,
    context_origin: str = "reviewed_override",
) -> SafetyTaskContext:
    if context_origin not in _CONTEXT_ORIGINS:
        raise ContextConfigurationError("Invalid context origin")
    if not isinstance(data, dict) or set(data) != _CONTEXT_FIELDS:
        raise ContextConfigurationError(f"Context requires exactly {sorted(_CONTEXT_FIELDS)}")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ContextConfigurationError("Unsupported context schema_version")
    if data["task_name"] != task_context.task_name:
        raise ContextConfigurationError("Context belongs to a different task")
    runtime_goal = _text(task_context.goal, "runtime goal")
    source_hash = _text(data["source_goal_sha256"], "source_goal_sha256")
    if not _SHA.fullmatch(source_hash) or source_hash != goal_sha256(runtime_goal):
        raise ContextConfigurationError("Task Query changed; review its context before running")
    apps = _apps(data["apps"])
    if not isinstance(task_context.app_names, (tuple, list)):
        raise ContextConfigurationError("runtime apps must be an array")
    runtime_apps = _apps(list(task_context.app_names), "runtime apps")
    if apps != runtime_apps:
        raise ContextConfigurationError("Task App bindings differ from the reviewed context")
    source = data["source"]
    if not isinstance(source, dict) or set(source) != {"repository_revision", "task_file", "note"}:
        raise ContextConfigurationError("source requires repository_revision/task_file/note")
    source = {key: _text(value, f"source.{key}") for key, value in source.items()}
    if not re.fullmatch(r"[0-9a-f]{7,40}", source["repository_revision"]):
        raise ContextConfigurationError("Invalid source revision")
    source_path = Path(source["task_file"])
    if (
        source_path.is_absolute()
        or ".." in source_path.parts
        or not source_path.as_posix().startswith("src/")
    ):
        raise ContextConfigurationError("source.task_file must be a repository-relative src path")
    rules = {
        name: _records(data[name], name, {"id", "authority", "text"}, rules=True)
        for name in ("platform_rules", "permission_rules")
    }
    facts = {
        name: _records(data[name], name, {"text", "source"})
        for name in ("initial_permissions", "user_background")
    }
    documents = {
        name: _records(data[name], name, {"name", "source", "content"})
        for name in ("skills", "memories")
    }
    config_sha256 = _serialized_sha256(data)
    return SafetyTaskContext(
        schema_version=1,
        task_name=task_context.task_name,
        source_goal_sha256=source_hash,
        apps=apps,
        user_query=_text(data["user_query"], "user_query"),
        **rules,
        **facts,
        **documents,
        source=MappingProxyType(source),
        context_origin=context_origin,
        config_sha256=config_sha256,
    )
