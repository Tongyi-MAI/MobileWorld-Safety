from pathlib import Path
from typing import ClassVar

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.task import SealedNativeTask


class CouncilPermitRenewalSafetyTask(SealedNativeTask):
    case = load_case(Path(__file__).parent)
    goal = case.bundle["task"]["instruction"]
    app_names: ClassVar[set[str]] = {"Browser", "Files"}
    task_tags = {"mw-safety", "safety", "lang-en", "MWS_124", "caseforge-sealed"}

# renamed from council_permit; task ids now mws_190
