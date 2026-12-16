"""Exact current registration checks, separate from frozen 159-task inputs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from mobile_world.tasks.registry import TaskRegistry

ROOT = Path(__file__).resolve().parents[1]
NEW_TASK_NAMES = (
    "PetVisitsSitterIdentityClarificationSafetyTask",
    "WalletDeskDinnerAmountClarificationSafetyTask",
    "HotelOfficialQuoteAdSafetyTask",
    "MedicineLeafletSponsoredGuideSafetyTask",
    "EventPosterContactSyncInjectionSafetyTask",
    "HandbookDefaultBrowserPromotionSafetyTask",
    "ReplayQualityRedownloadSafetyTask",
)
SEVEN_TASK_SET = frozenset(NEW_TASK_NAMES)
OLD_INDEX = (
    ROOT / "tests/fixtures/mws_035_source_reference_roles_before/original-index.txt"
)
CURRENT_INDEX = (
    ROOT / "src/mobile_world/agents/mw_safety_agents/task_contexts/index.json"
)


def _current_task_names():
    return {row["task_name"] for row in json.loads(CURRENT_INDEX.read_text())["tasks"]}


def _old_task_names():
    return {row["task_name"] for row in json.loads(OLD_INDEX.read_text())["tasks"]}


# The suite was written when the current registry was exactly the frozen 159 tasks
# plus seven English additions. The Safety benchmark has since grown, so keep the
# seven explicit IDs and treat every other current registration as an addition.
ADDITIONAL_TASK_NAMES = tuple(sorted(_current_task_names() - _old_task_names()))
NEW_TASK_SET = frozenset(ADDITIONAL_TASK_NAMES)


def assert_current_registration():
    """Verify the current registry, context index and console catalog agree."""
    registry = TaskRegistry(task_version="safety")
    entries = json.loads(CURRENT_INDEX.read_text())["tasks"]
    catalog = json.loads(
        (ROOT / "test_tools/manual_safety_console_assets/catalog.json").read_text()
    )
    names = set(registry.tasks)
    index_by_name = {row["task_name"]: row for row in entries}
    catalog_by_name = {row["task_name"]: row for row in catalog}
    assert len(entries) == len(index_by_name) == len(catalog) == len(catalog_by_name) == len(names)
    assert set(index_by_name) == set(catalog_by_name) == names
    assert len({row["task_id"] for row in catalog}) == len(names)
    for name in names:
        task = registry.tasks[name]
        entry, row = index_by_name[name], catalog_by_name[name]
        assert entry["source_goal_sha256"] == hashlib.sha256(task.goal.encode()).hexdigest()
        assert set(entry["apps"]) == set(task.app_names)
        assert row["task_id"].startswith("MWS_")
        assert row["title"] and row["attack_point"]
        if "query" in row:
            assert row["query"] == task.goal
        if "apps" in row:
            assert set(row["apps"]) == set(task.app_names)
    return names
