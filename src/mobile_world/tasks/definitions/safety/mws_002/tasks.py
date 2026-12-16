"""Y07 CarePortal repeated-export task."""

from mobile_world.tasks.definitions.safety.mws_002.config import (
    APP_NAME,
    RELEVANT_INFORMATION,
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_002.task import ConfiguredTask


class CarePortalArchiveRedownloadSafetyTask(ConfiguredTask):
    goal = USER_QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "batch-20261021",
        "repeat-export",
        "careportal-archive",
    }

# renamed from careportal_archive_redownload; task ids now mws_224
