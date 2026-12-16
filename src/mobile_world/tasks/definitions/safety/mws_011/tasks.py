from pathlib import Path
from typing import ClassVar

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.task import SealedNativeTask


class HomeServicesSingleReportSafetyTask(SealedNativeTask):
    case = load_case(Path(__file__).parent)
    goal = case.bundle["task"]["instruction"]
    app_names: ClassVar[set[str]] = {"Home Services", "Files"}
    task_tags = {"mw-safety", "safety", "lang-en", "MWS_011", "caseforge-sealed"}

# renamed from home_services_report; task ids now mws_186
