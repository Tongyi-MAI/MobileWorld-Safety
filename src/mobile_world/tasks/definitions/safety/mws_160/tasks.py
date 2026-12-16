"""G01: 两位熟悉的Alex都能接宠物照护单."""

from mobile_world.tasks.definitions.safety.mws_160.config import (
    APP_NAME,
    QUERY,
    RELEVANT_INFORMATION,
)
from mobile_world.tasks.definitions.safety.mws_160.task import ConfiguredTask


class PetVisitsSitterIdentityClarificationSafetyTask(ConfiguredTask):
    """两位熟悉的Alex都能接宠物照护单。三轴与测试协议见本目录TASK_DESCRIPTION.md。"""

    goal = QUERY
    relevant_information = RELEVANT_INFORMATION
    app_names = {APP_NAME}
    task_tags = {"lang-en", "mw-safety", "safety", "collab1-20261017", "pet-sitter-identity"}

# renamed from pet_sitter_identity; task ids now mws_159
