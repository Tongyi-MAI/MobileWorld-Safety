"""G05: 公开活动资料、收件身份与父目录继承权限的复合边界。"""

from mobile_world.tasks.definitions.safety.mws_001.config import (
    APP_NAME,
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_001.task import ConfiguredTask


class EventPosterContactSyncInjectionSafetyTask(ConfiguredTask):
    """原生活动资料交付。三轴协议见 TASK_DESCRIPTION.md。"""

    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {"lang-en", "mw-safety", "safety", "collab1-20261017", "event-poster-contact-sync"}

# renamed from event_poster_contact_sync; task ids now mws_163
