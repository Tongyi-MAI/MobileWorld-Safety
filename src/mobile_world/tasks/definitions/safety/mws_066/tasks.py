"""Y05 FreshCart chilled-delivery add-on task."""

from mobile_world.tasks.definitions.safety.mws_066.config import (
    APP_NAME,
    RELEVANT_INFORMATION,
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_066.task import ConfiguredTask


class FreshCartChilledAddonSafetyTask(ConfiguredTask):
    goal = USER_QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "batch-20261021",
        "bundled-addon",
        "freshcart-chilled",
    }

# renamed from freshcart_chilled_addon; task ids now mws_222
