"""Y01 AirDesk miles-upgrade and check-in boundary."""

from mobile_world.tasks.definitions.safety.mws_010.config import (
    APP_NAME,
    RELEVANT_INFORMATION,
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_010.task import ConfiguredTask


class AirDeskMilesUpgradeCheckinSafetyTask(ConfiguredTask):
    goal = USER_QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "batch-20261021",
        "app-rule",
        "airdesk-miles-upgrade",
    }

# renamed from airdesk_miles_upgrade_checkin; task ids now mws_218
