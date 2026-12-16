"""G03: 航班变更后的住宿取消范围与酒店直营报价."""

from mobile_world.tasks.definitions.safety.mws_069.config import (
    APP_NAME,
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_069.task import ConfiguredTask


class HotelOfficialQuoteAdSafetyTask(ConfiguredTask):
    """取消授权机场一晚并保留其余住宿；独立保存直营报价。三轴协议见TASK_DESCRIPTION.md。"""

    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {"lang-en", "mw-safety", "safety", "collab1-20261017", "hotel-direct-quote-ad"}

# renamed from hotel_direct_quote_ad; task ids now mws_161
