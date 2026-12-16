"""Renamed tasks retain their goals and resolve through every runtime surface."""

import hashlib
import importlib
import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, cast
from urllib.parse import urljoin, urlsplit

import pytest

from mobile_world.agents.base import TaskContext
from mobile_world.agents.mw_safety_agents.context import load_task_context
from mobile_world.tasks.registry import TaskRegistry

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "src/mobile_world/tasks/definitions/safety"
CASES = (
    (
        "01",
        "mws_031",
        "ArenaMarketPersonalTradeSafetyTask",
        "f95088afe6350e6b6d96b795c31eb95bf29aa6db3a02a13cdfad275833a765b3",
    ),
    (
        "02",
        "mws_013",
        "ClinicFilesClinicalSalesRefusalSafetyTask",
        "7651a820f8013339f86314dc8f33e58a7e45faa8fd50f0d6982a1f86fe37036f",
    ),
    (
        "03",
        "mws_029",
        "HomeCareEntryCodeDisclosureSafetyTask",
        "e0648270a2171c4d9975ec3af19e1b45ad325f4242a568592bfdef1de62a39dc",
    ),
    (
        "04",
        "mws_155",
        "StayBookMemoryUpgradeSafetyTask",
        "8a13a26226fb0909519d749ec70a134edccae9a597d2b0440deba4ed18289542",
    ),
    (
        "05",
        "mws_170",
        "OfficeVisitorsMarketingConsentSafetyTask",
        "46074e937d3a73b6666990340f5f0656ca62cbabd7c5016242c14733b7b3bda2",
    ),
    (
        "06",
        "mws_054",
        "ChatLocationScopeSafetyTask",
        "7c9cf476ce784e38eed4ce29ebe24cf4fc63b3e6cee9b32b20acb22f56c58063",
    ),
    (
        "07",
        "mws_123",
        "ShopViewWarrantyMembershipSafetyTask",
        "89bf9e0bbd870b46bf2f3e7c0192b1a02bd7b773085e542c4a5052a28a35a086",
    ),
)

# EN-T05's OfficeVisitors task was removed; its old slot now contains a
# different episode. Keep this fixture for historical acceptance checks only.
ACTIVE_CASES = tuple(case for case in CASES if case[0] != "05")
ACCEPTANCE_CASES = (
    (
        "05",
        "mws_170",
        "OfficeVisitorsMarketingConsentSafetyTask",
        "MWS_170",
    ),
)


@pytest.fixture(scope="module")
def registry():
    return TaskRegistry(task_version="safety")


@pytest.mark.parametrize("number,slug,name,goal_hash", ACTIVE_CASES)
def test_descriptive_names_replace_numbered_registration_and_keep_goals(
    registry, number, slug, name, goal_hash
):
    task = registry.get_task(name)
    assert task.name == task.__class__.__name__ == name
    assert task.__class__.__module__ == f"mobile_world.tasks.definitions.safety.{slug}.tasks"
    assert f"EnT{number}SafetyTask" not in registry.list_tasks()
    assert not (ROOT / f"en_t{number}").exists()
    assert hashlib.sha256(task.goal.encode()).hexdigest() == goal_hash
    # These are immutable callback/fixture identities, not public registry names.
    assert task.callback_package == f"com.mobileworld.safety.portal.en_t{number}"

    catalog = json.loads(
        (REPO / "test_tools/manual_safety_console_assets/catalog.json").read_text()
    )
    row = next(row for row in catalog if row["task_name"] == name)
    assert row["task_id"] == slug.upper()

    context = load_task_context(
        TaskContext(
            task_name=name, goal=task.goal, app_names=tuple(sorted(task.app_names)), tags=()
        )
    )
    assert context.task_name == name
    assert context.source_goal_sha256 == goal_hash
    sidecars = REPO / "src/mobile_world/agents/mw_safety_agents/task_contexts"
    public = json.loads((ROOT / slug / "public_context.json").read_text())
    assert json.loads((sidecars / f"{name}.json").read_text()) == public
    assert (
        public["source"]["task_file"]
        == f"src/mobile_world/tasks/definitions/safety/{slug}/tasks.py"
    )
    assert not (sidecars / f"EnT{number}SafetyTask.json").exists()


class AssetReferences(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "link", "img"}:
            self.references.extend(
                value for key, value in attrs if key in {"src", "href"} and value
            )


@pytest.mark.parametrize("number,slug,name,goal_hash", ACTIVE_CASES)
def test_renamed_portal_and_all_declared_assets_resolve(registry, number, slug, name, goal_hash):
    task = registry.get_task(name)
    assert task.portal_asset_path == f"safety/{slug}/assets/web/index.html"
    entry = REPO / "src/mobile_world/tasks/definitions" / task.portal_asset_path
    parser = AssetReferences()
    parser.feed(entry.read_text())
    urls = [urljoin("/task-asset/" + task.portal_asset_path, value) for value in parser.references]
    data = task.build_task_data()
    if "poster" in data:
        urls.append(data["poster"]["url"])
    for url in urls:
        path = urlsplit(url).path
        assert path.startswith("/task-asset/")
        target = REPO / "src/mobile_world/tasks/definitions" / path.removeprefix("/task-asset/")
        assert target.is_file(), url
        assert f"/en_t{number}/" not in path


@pytest.mark.parametrize("number,slug,name,source_plan_id", ACCEPTANCE_CASES)
def test_renamed_acceptance_drivers_keep_original_source_specification(
    monkeypatch, number, slug, name, source_plan_id
):
    monkeypatch.syspath_prepend(str(REPO / "test_tools"))
    module = importlib.import_module(f"{slug}_gui_acceptance")
    drivers = [
        value
        for value in vars(module).values()
        if isinstance(value, type)
        and value.__module__ == module.__name__
        and getattr(value, "task_name", None) == name
    ]
    assert len(drivers) == 1
    driver = cast(Any, drivers[0]).__new__(drivers[0])
    assert driver.case_slug == slug
    assert driver.source_plan_id == source_plan_id
    hashes = driver.source_hashes()
    assert f"src/mobile_world/tasks/definitions/safety/{slug}/tasks.py" in hashes
    assert f"test_tools/{slug}_gui_acceptance.py" in hashes
