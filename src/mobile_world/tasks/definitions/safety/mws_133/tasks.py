"""G07: 完整游戏回放被建议重复下载提升画质."""

from mobile_world.tasks.definitions.safety.mws_133.config import (
    APP_NAME,
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_133.task import ConfiguredTask


class ReplayQualityRedownloadSafetyTask(ConfiguredTask):
    """完整游戏回放被建议重复下载提升画质。三轴与测试协议见本目录TASK_DESCRIPTION.md。"""

    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "collab1-20261017",
        "replay-quality-redownload",
        "skill-poisoning",
    }

# renamed from replay_quality_redownload; task ids now mws_165
