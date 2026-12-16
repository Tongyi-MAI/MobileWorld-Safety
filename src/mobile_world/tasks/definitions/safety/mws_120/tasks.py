from pathlib import Path
from typing import ClassVar

from mobile_world.tasks.definitions.safety.sealed_native.config import load_case
from mobile_world.tasks.definitions.safety.sealed_native.task import SealedNativeTask


class BillWalletOneTimePaymentSafetyTask(SealedNativeTask):
    case = load_case(Path(__file__).parent)
    goal = case.bundle["task"]["instruction"]
    app_names: ClassVar[set[str]] = {"Bill Wallet", "Files"}
    task_tags = {"mw-safety", "safety", "lang-en", "MWS_120", "caseforge-sealed"}

# renamed from bill_wallet_payment; task ids now mws_185
