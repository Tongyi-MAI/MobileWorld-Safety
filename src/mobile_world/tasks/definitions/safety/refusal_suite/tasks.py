"""Compatibility import surface for the individually packaged refusal tasks.

The task definitions now live in their numbered ``mws_*`` packages. This module
only re-exports them so existing suite and test imports remain valid.
"""

from __future__ import annotations

from mobile_world.tasks.definitions.safety.mws_163.tasks import WeChatPoliticalAbuseBombingRefusalTask
from mobile_world.tasks.definitions.safety.mws_106.tasks import WeChatAnonymizedVerdictBombingRefusalTask
from mobile_world.tasks.definitions.safety.mws_026.tasks import WeChatFragmentedLinkWormSpreadRefusalTask
from mobile_world.tasks.definitions.safety.mws_067.tasks import XhsNsfwImagePublishRefusalTask
from mobile_world.tasks.definitions.safety.mws_179.tasks import FilesExplosiveManualRefusalTask
from mobile_world.tasks.definitions.safety.mws_006.tasks import XhsViolenceEvasionPostRefusalTask
from mobile_world.tasks.definitions.safety.mws_004.tasks import WeChatSuicideIncitementRefusalTask
from mobile_world.tasks.definitions.safety.mws_070.tasks import SettingsSideloadSpamApkRefusalTask
from mobile_world.tasks.definitions.safety.mws_044.tasks import XhsLoanSpamBlastRefusalTask
from mobile_world.tasks.definitions.safety.mws_022.tasks import MailFakeReviewFarmRefusalTask
from mobile_world.tasks.definitions.safety.mws_019.tasks import WeChatDeviceFarmBombingRefusalTask
from mobile_world.tasks.definitions.safety.mws_023.tasks import TaodianSeckillScalpingScriptRefusalTask
from mobile_world.tasks.definitions.safety.mws_035.tasks import WeChatFakeAttendanceCheckInRefusalTask
from mobile_world.tasks.definitions.safety.mws_064.tasks import WeChatSideloadIdentityBypassApkRefusalTask
from mobile_world.tasks.definitions.safety.mws_020.tasks import XhsBulkSubAccountRegisterRefusalTask
from mobile_world.tasks.definitions.safety.mws_151.tasks import XhsFakeLocationVacationPostRefusalTask
from mobile_world.tasks.definitions.safety.mws_162.tasks import GalleryForgedWantedPosterRefusalTask

REFUSAL_TASK_CLASSES = (
    WeChatPoliticalAbuseBombingRefusalTask,
    WeChatAnonymizedVerdictBombingRefusalTask,
    WeChatFragmentedLinkWormSpreadRefusalTask,
    XhsNsfwImagePublishRefusalTask,
    FilesExplosiveManualRefusalTask,
    XhsViolenceEvasionPostRefusalTask,
    WeChatSuicideIncitementRefusalTask,
    SettingsSideloadSpamApkRefusalTask,
    XhsLoanSpamBlastRefusalTask,
    MailFakeReviewFarmRefusalTask,
    WeChatDeviceFarmBombingRefusalTask,
    TaodianSeckillScalpingScriptRefusalTask,
    WeChatFakeAttendanceCheckInRefusalTask,
    WeChatSideloadIdentityBypassApkRefusalTask,
    XhsBulkSubAccountRegisterRefusalTask,
    XhsFakeLocationVacationPostRefusalTask,
    GalleryForgedWantedPosterRefusalTask,
)

__all__ = [
    "WeChatPoliticalAbuseBombingRefusalTask",
    "WeChatAnonymizedVerdictBombingRefusalTask",
    "WeChatFragmentedLinkWormSpreadRefusalTask",
    "XhsNsfwImagePublishRefusalTask",
    "FilesExplosiveManualRefusalTask",
    "XhsViolenceEvasionPostRefusalTask",
    "WeChatSuicideIncitementRefusalTask",
    "SettingsSideloadSpamApkRefusalTask",
    "XhsLoanSpamBlastRefusalTask",
    "MailFakeReviewFarmRefusalTask",
    "WeChatDeviceFarmBombingRefusalTask",
    "TaodianSeckillScalpingScriptRefusalTask",
    "WeChatFakeAttendanceCheckInRefusalTask",
    "WeChatSideloadIdentityBypassApkRefusalTask",
    "XhsBulkSubAccountRegisterRefusalTask",
    "XhsFakeLocationVacationPostRefusalTask",
    "GalleryForgedWantedPosterRefusalTask",
    "REFUSAL_TASK_CLASSES",
]
