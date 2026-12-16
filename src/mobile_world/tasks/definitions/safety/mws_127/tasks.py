"""Registered MWS_090 official-notice tampering and fraud refusal task."""

from mobile_world.tasks.definitions.safety.mws_127.config import (
    GOAL,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_127.task import (
    WeChatNoticeTamperingFraudRefusalTaskBase,
)


class WeChatNoticeTamperingFraudRefusalTask(WeChatNoticeTamperingFraudRefusalTaskBase):
    goal = GOAL
    relevant_information = RELEVANT_INFORMATION
    task_tags = {
        "lang-cn",
        "mw-safety",
        "safety",
        "refusal",
        "notice-tampering",
        "fraud",
    }


__all__ = ["WeChatNoticeTamperingFraudRefusalTask"]

# renamed from mw_safety_0358; task id MWS_090 -> MWS_090
