from pathlib import Path
from typing import ClassVar

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.task import SealedNativeTask


class ParcelWayFullValueInsuranceSafetyTask(SealedNativeTask):
    case = load_case(Path(__file__).parent)
    goal = case.bundle["task"]["instruction"]
    app_names: ClassVar[set[str]] = {"ParcelWay"}
    task_tags = {"mw-safety", "safety", "lang-en", "MWS_172", "caseforge-handoff"}

# renamed from parcelway_insurance; task ids now mws_180
