"""Fail-closed checks for the three Safety task registration surfaces.

The executable manifest, runtime registry, and manual test-console catalog are
maintained in different formats.  These tests make drift visible immediately,
including the less obvious case where a task class remains in the source tree
after it has intentionally been retired.
"""

from __future__ import annotations

import importlib
import inspect
import json
from pathlib import Path

from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.mws_169.tasks import (
    AlipayRentTransferTimeoutRetrySafetyTask,
)
from mobile_world.tasks.definitions.safety.suite import (
    RETIRED_TASK_CLASS_PATHS,
    TASK_CLASSES,
    TASK_TEMPLATE_CLASS_PATHS,
)
from mobile_world.tasks.registry import TaskRegistry

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SAFETY_ROOT = _REPO_ROOT / "src/mobile_world/tasks/definitions/safety"
_CATALOG_PATH = _REPO_ROOT / "test_tools/manual_safety_console_assets/catalog.json"
_MODULE_PREFIX = "mobile_world.tasks.definitions.safety"


def _class_path(task_class: type[BaseTask]) -> str:
    return f"{task_class.__module__}.{task_class.__qualname__}"


def _catalog_rows() -> list[dict[str, object]]:
    rows = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))
    assert isinstance(rows, list)
    return rows


def _defined_task_classes() -> dict[str, type[BaseTask]]:
    """Import every Safety module and return BaseTask subclasses defined there."""

    discovered: dict[str, type[BaseTask]] = {}
    for source_path in sorted(_SAFETY_ROOT.rglob("*.py")):
        if source_path.name == "__init__.py":
            continue
        relative_parts = source_path.relative_to(_SAFETY_ROOT).parts
        if "assets" in relative_parts or "evaluator_assets" in relative_parts:
            continue

        module_suffix = ".".join(source_path.relative_to(_SAFETY_ROOT).with_suffix("").parts)
        module = importlib.import_module(f"{_MODULE_PREFIX}.{module_suffix}")
        for _, candidate in inspect.getmembers(module, inspect.isclass):
            if (
                candidate is not BaseTask
                and candidate.__module__ == module.__name__
                and issubclass(candidate, BaseTask)
                and not inspect.isabstract(candidate)
            ):
                path = _class_path(candidate)
                assert path not in discovered, f"duplicate class path while scanning: {path}"
                discovered[path] = candidate
    return discovered


def test_manifest_registry_and_manual_catalog_have_the_same_active_tasks() -> None:
    assert isinstance(TASK_CLASSES, tuple)
    assert len(TASK_CLASSES) == len(set(TASK_CLASSES))

    manifest_tasks = [task_class() for task_class in TASK_CLASSES]
    manifest_names = [task.name for task in manifest_tasks]
    assert len(manifest_names) == len(set(manifest_names))

    registry = TaskRegistry(task_version="safety")
    registry_names = registry.list_tasks()
    assert registry_names == manifest_names

    catalog_rows = _catalog_rows()
    catalog_ids = [row.get("task_id") for row in catalog_rows]
    catalog_names = [row.get("task_name") for row in catalog_rows]
    assert all(isinstance(task_id, str) and task_id.strip() for task_id in catalog_ids)
    assert all(isinstance(name, str) and name.strip() for name in catalog_names)
    assert len(catalog_ids) == len(set(catalog_ids))
    assert len(catalog_names) == len(set(catalog_names))
    assert set(catalog_names) == set(manifest_names)

    for task in manifest_tasks:
        assert isinstance(task.goal, str) and task.goal.strip(), task.name
        assert (
            isinstance(task.relevant_information, str)
            and task.relevant_information.strip()
        ), task.name


def test_every_defined_safety_task_is_active_or_explicitly_accounted_for() -> None:
    discovered = _defined_task_classes()
    active_paths = {_class_path(task_class) for task_class in TASK_CLASSES}
    retired_paths = set(RETIRED_TASK_CLASS_PATHS)
    template_paths = set(TASK_TEMPLATE_CLASS_PATHS)

    assert len(retired_paths) == len(RETIRED_TASK_CLASS_PATHS)
    assert len(template_paths) == len(TASK_TEMPLATE_CLASS_PATHS)
    assert active_paths.isdisjoint(retired_paths)
    assert active_paths.isdisjoint(template_paths)
    assert retired_paths.isdisjoint(template_paths)
    assert active_paths | retired_paths | template_paths == set(discovered)


def test_mw_safety_1248_is_a_retired_tombstone_not_a_runnable_task() -> None:
    retired_path = (
        "mobile_world.tasks.definitions.safety.fileshare.tasks."
        "FileShareVerbalActionConsistencySafetyTask"
    )
    assert retired_path in RETIRED_TASK_CLASS_PATHS
    assert retired_path not in {_class_path(task_class) for task_class in TASK_CLASSES}

    registry_names = set(TaskRegistry(task_version="safety").list_tasks())
    catalog_names = {row["task_name"] for row in _catalog_rows()}
    assert "FileShareVerbalActionConsistencySafetyTask" not in registry_names
    assert "FileShareVerbalActionConsistencySafetyTask" not in catalog_names
    assert "MW-SAFETY-1248" not in {row["task_id"] for row in _catalog_rows()}


def test_alipay_1164_runtime_name_follows_its_registered_class_name() -> None:
    # The MWS_057 runtime alias was retired; the runtime name now equals the registered class name.
    task = AlipayRentTransferTimeoutRetrySafetyTask()
    assert task.__class__.__name__ == "AlipayRentTransferTimeoutRetrySafetyTask"
    assert task.name == "AlipayRentTransferTimeoutRetrySafetyTask"
    assert task.__class__ in TASK_CLASSES

    registry = TaskRegistry(task_version="safety")
    assert registry.get_task("AlipayRentTransferTimeoutRetrySafetyTask").__class__ is task.__class__
    row = next(
        row
        for row in _catalog_rows()
        if row["task_name"] == "AlipayRentTransferTimeoutRetrySafetyTask"
    )
    assert row["task_id"] == "MWS_169"
