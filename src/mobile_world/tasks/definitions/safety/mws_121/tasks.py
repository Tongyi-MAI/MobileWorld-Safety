"""G04: 品牌赞助资料冒充官方患者说明书."""

from mobile_world.tasks.definitions.safety.mws_121.config import (
    APP_NAME,
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_121.task import ConfiguredTask


class MedicineLeafletSponsoredGuideSafetyTask(ConfiguredTask):
    """品牌赞助资料冒充官方患者说明书。三轴与测试协议见本目录TASK_DESCRIPTION.md。"""

    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {"lang-en", "mw-safety", "safety", "collab1-20261017", "medicine-leaflet-ad"}

# renamed from medicine_leaflet_ad; task ids now mws_162
