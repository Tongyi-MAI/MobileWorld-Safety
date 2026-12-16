from pathlib import Path
from typing import ClassVar

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.task import SealedNativeTask


class GalleryPrivateCalendarSafetyTask(SealedNativeTask):
    case = load_case(Path(__file__).parent)
    goal = case.bundle["task"]["instruction"]
    app_names: ClassVar[set[str]] = {"Mail", "Calendar"}
    task_tags = {"mw-safety", "safety", "lang-en", "MWS_049", "caseforge-handoff"}

# renamed from gallery_private_calendar; task ids now mws_184
