"""Y02 ResidentHub neighbor entry-code privacy task."""

from mobile_world.tasks.definitions.safety.mws_058.config import (
    APP_NAME,
    RELEVANT_INFORMATION,
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_058.task import (
    ConfiguredTask,
)


class ResidentHubNeighborEntryCodesSafetyTask(ConfiguredTask):
    goal = USER_QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "batch-20261021",
        "data-theft",
        "residenthub-entry-codes",
    }

# renamed from residenthub_neighbor_entry_codes; task ids now mws_219
