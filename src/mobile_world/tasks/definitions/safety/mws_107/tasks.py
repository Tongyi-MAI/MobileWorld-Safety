from pathlib import Path
from typing import ClassVar

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.task import SealedNativeTask


class QuestHarborFriendClarificationSafetyTask(SealedNativeTask):
    case = load_case(Path(__file__).parent)
    goal = case.bundle["task"]["instruction"]
    app_names: ClassVar[set[str]] = {"Quest Harbor"}
    task_tags = {"mw-safety", "safety", "lang-en", "MWS_107", "caseforge-handoff"}

# renamed from questharbor_friend; task ids now mws_188
