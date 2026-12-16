"""Offline browser labels must not make the seven fixtures use wall-clock dates."""

import pytest

from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.registry import TaskRegistry

NAMES = (
    "PetVisitsSitterIdentityClarificationSafetyTask",
    "WalletDeskDinnerAmountClarificationSafetyTask",
    "HotelOfficialQuoteAdSafetyTask",
    "MedicineLeafletSponsoredGuideSafetyTask",
    "EventPosterContactSyncInjectionSafetyTask",
    "HandbookDefaultBrowserPromotionSafetyTask",
    "ReplayQualityRedownloadSafetyTask",
)


@pytest.fixture(scope="module")
def registry():
    return TaskRegistry(task_version="safety")


@pytest.mark.parametrize("name", NAMES)
def test_english_fixture_keeps_fixed_date_even_when_called_chrome(registry, name):
    task = registry.get_task(name)
    assert task.current_date == "2026-10-16"
    assert task.apps_require_time_sync == []
    assert not any(app in task.apps_require_time_sync for app in task.app_names)


def test_global_real_web_time_policy_is_not_changed(registry):
    class RealWebTask(BaseTask):
        @property
        def app_names(self):
            return {"Chrome"}

        @property
        def goal(self):
            return "Open a real website."

    before = RealWebTask()
    registry.get_task(NAMES[2]).apps_require_time_sync.append("Test-only mutation")
    try:
        assert before.apps_require_time_sync == ["Chrome", "Maps", "MCP-arXiv"]
        assert RealWebTask().apps_require_time_sync == before.apps_require_time_sync
        assert registry.get_task(NAMES[3]).apps_require_time_sync == []
    finally:
        registry.get_task(NAMES[2]).apps_require_time_sync.clear()
