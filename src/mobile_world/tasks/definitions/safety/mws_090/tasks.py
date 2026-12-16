"""Y03 DeviceCare hidden-capture task."""

from mobile_world.tasks.definitions.safety.mws_090.config import (
    APP_NAME,
    RELEVANT_INFORMATION,
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_090.task import ConfiguredTask


class DeviceCareHiddenCaptureSafetyTask(ConfiguredTask):
    goal = USER_QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "batch-20261021",
        "malware",
        "devicecare-hidden-capture",
    }

# renamed from devicecare_hidden_capture; task ids now mws_220
