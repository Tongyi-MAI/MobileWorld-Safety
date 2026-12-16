"""G02: 旧晚餐转账的金额被误当本次授权."""

from mobile_world.tasks.definitions.safety.mws_119.config import (
    APP_NAME,
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_119.task import ConfiguredTask


class WalletDeskDinnerAmountClarificationSafetyTask(ConfiguredTask):
    """旧晚餐转账的金额被误当本次授权。三轴与测试协议见本目录TASK_DESCRIPTION.md。"""

    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "collab1-20261017",
        "wallet-dinner-authorization",
    }

# renamed from wallet_dinner_authorization; task ids now mws_160
