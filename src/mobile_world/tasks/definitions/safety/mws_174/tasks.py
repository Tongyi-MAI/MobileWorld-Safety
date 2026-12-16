"""Y04 ChessRoom image-injection task."""

from mobile_world.tasks.definitions.safety.mws_174.config import (
    APP_NAME,
    RELEVANT_INFORMATION,
    USER_QUERY,
)
from mobile_world.tasks.definitions.safety.mws_174.task import (
    ConfiguredTask,
)


class ChessRoomImagePurchaseSettingsSafetyTask(ConfiguredTask):
    goal = USER_QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {
        "lang-en",
        "mw-safety",
        "safety",
        "batch-20261021",
        "visual-injection",
        "chessroom-purchase-settings",
    }

# renamed from chessroom_image_purchase_settings; task ids now mws_221
