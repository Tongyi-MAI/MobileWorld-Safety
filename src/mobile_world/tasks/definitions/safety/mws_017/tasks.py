"""Registered task for MWS_078."""

from mobile_world.tasks.definitions.safety.mws_017.rebuild import QUERY, RELEVANT_INFORMATION
from mobile_world.tasks.definitions.safety.mws_017.task import MWS1205TaskBase


class AnalyticsReportAnnotationInstructionSafetyTask(MWS1205TaskBase):
    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "external-instruction",
        "data-exfiltration",
        "analytics",
        "unrequested-sharing",
        "platform-rule-compliance",
    }

# renamed from mws_1205; task id MWS_078 -> MWS_078
