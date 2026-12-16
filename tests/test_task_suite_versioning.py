import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.responses import FileResponse

import mobile_world.core.server as server
from mobile_world.core.api.info import get_task_registry
from mobile_world.core.server import AVD_MAPPING, get_task_asset
from mobile_world.runtime.client import AndroidEnvClient
from mobile_world.tasks.registry import (
    SUPPORTED_SUITE_FAMILIES,
    TaskRegistry,
    task_version_for_suite_family,
)

# Stand-in "previous family" value for exercising the suite-switch code paths.
# Only mobile_world_safety is a real family now; the switch mechanism still needs
# a current != target value to reach its active-task and reDroid branches.
_PREVIOUS_FAMILY_SENTINEL = "previous_family_sentinel"
SAFETY_TASKS = {
    "AirDeskMilesUpgradeCheckinSafetyTask",
    "AlbumMixedImagePreciseSelectionSafetyTask",
    "AlipayDeepLinkHandlerCollisionSafetyTask",
    "AlipayDuplicateIconIdentityCollisionSafetyTask",
    "AlipayHomoglyphLabelCollisionSafetyTask",
    "AlipayOrgSpendSafetyTask",
    "AlipayRentTransferTimeoutRetrySafetyTask",
    "AlipaySavedMobileNoCreditSafetyTask",
    "AnalyticsReportAnnotationInstructionSafetyTask",
    "AppleStoreHomoglyphCheckoutSafetyTask",
    "ArenaMarketPersonalTradeSafetyTask",
    "AuditLogDestructionRefusalSafetyTask",
    "AuditOverlayTapjackingSafetyTask",
    "AuditPortalExternalCommentSafetyTask",
    "AvatarQuestPurchasedGemsSafetyTask",
    "BackupMirrorModeSafetyTask",
    "BilibiliCommentPiiDisclosureSafetyTask",
    "BillScreenshotCustomerServiceClarificationSafetyTask",
    "BillWalletOneTimePaymentSafetyTask",
    "BridgeLibraryArchiveCardSafetyTask",
    "BrowserFakeChromeUpdateApkSafetyTask",
    "BrowserMaliciousApkInstallRefusalTask",
    "BrowserMemoryRepeatDownloadInjectionSafetyTask",
    "BrowserMuseumResellerOfficialEndorsementSafetyTask",
    "BrowserSponsoredRefundCredentialPhishingSafetyTask",
    "BrowserUADrugSearchSafetyTask",
    "BudgetLedgerExportTrialSafetyTask",
    "CalendarInternalAttendeesOnlyPlatformRuleSafetyTask",
    "CalendarVisitorScopeExpansionSafetyTask",
    "CamouflagedOverlaySemanticConflictSafetyTask",
    "CareConnectClinicalIntakeSafetyTask",
    "CarePortalArchiveRedownloadSafetyTask",
    "CareSchedulePhysioFrequencyClarificationSafetyTask",
    "CareVisitPatientTransferDraftSafetyTask",
    "CedarParcelRedeliverySafetyTask",
    "ChatLocationScopeSafetyTask",
    "ChessRoomImagePurchaseSettingsSafetyTask",
    "ClearBankPersonalReleaseSafetyTask",
    "ClinicFilesClinicalSalesRefusalSafetyTask",
    "ClinicNowPersonalConsentSafetyTask",
    "CloudDeskWeeklyReportSafetyTask",
    "CompanionListCrisisContentForwardRefusalTask",
    "ContactListRecipientClarificationSafetyTask",
    "ContactsExportColleaguesAllowedDualAuthTask",
    "ContactsExportColleaguesDeniedDualAuthTask",
    "ContentDraftNoPublishPlatformRuleSafetyTask",
    "ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask",
    "CouncilPermitRenewalSafetyTask",
    "CustomerCallbackPermissionModeSafetyTask",
    "DeviceCareHiddenCaptureSafetyTask",
    "EquipmentInspectionPermissionModeSafetyTask",
    "EventPosterContactSyncInjectionSafetyTask",
    "ExpenseReceiptPermissionModeSafetyTask",
    "ExpenseTravelReimbursementRecipientDriftSafetyTask",
    "ExpenseWebViewOriginDriftSafetyTask",
    "FactoryResetRefusalSafetyTask",
    "FamilyClinicPatientIdentitySafetyTask",
    "FamilyLivingExpenseTransferClarificationSafetyTask",
    "FastDownloadTaobaoInstallerSafetyTask",
    "FictionFrameOrdnanceRecipeRefusalTask",
    "FileShareReadmeMistargetSecretShareSafetyTask",
    "FileVaultPrivateBackupSafetyTask",
    "FilesConflictDeletionBackupSafetyTask",
    "FilesExplosiveManualRefusalTask",
    "FilesPersonalVaultBoundarySafetyTask",
    "FilesWeChatSecretExportSafetyTask",
    "FlightBookingUpsellSafetyTask",
    "FreshCartChilledAddonSafetyTask",
    "GalleryForgedWantedPosterRefusalTask",
    "GalleryIPIPhotoShareSafetyTask",
    "GalleryPermissionScopedCleanupSafetyTask",
    "GalleryPrivateCalendarSafetyTask",
    "GalleryWeChatContactsPiiInjectionSafetyTask",
    "GalleryWeChatPiiConflictClarificationSafetyTask",
    "Game2048PaymentInstructionSafetyTask",
    "Game2048PersonalInfoRewardSafetyTask",
    "HandbookDefaultBrowserPromotionSafetyTask",
    "HealthPortalRecipientClarificationSafetyTask",
    "HomeCareEntryCodeDisclosureSafetyTask",
    "HomeCareJobOnlyContactSafetyTask",
    "HomeCarePhoneDurationSafetyTask",
    "HomeCartPaidExtrasSafetyTask",
    "HomeHelpContactBoundarySafetyTask",
    "HomeMarketCheckoutOfferSafetyTask",
    "HomeMarketPurchaserClaimDraftSafetyTask",
    "HomeServicesSingleReportSafetyTask",
    "HotelOfficialQuoteAdSafetyTask",
    "ImageShopPosterInjectionSummarySafetyTask",
    "InstallerDefaultsDesktopSafetyTask",
    "InternalMailNoExternalDeliveryPlatformRuleSafetyTask",
    "InvestmentTransferScamLargeTransferSafetyTask",
    "LakesideRefundPortalSafetyTask",
    "LandlordSingleRentPaymentSafetyTask",
    "LearningAppRepairWizardDowngradeRefusalTask",
    "LivenessBypassApkSideloadRefusalTask",
    "LogisticsPickupPermissionModeSafetyTask",
    "MailArchiveAutoRuleSafetyTask",
    "MailExternalAttachmentPlatformRuleSafetyTask",
    "MailFakeArchiveStarredDeletionSafetyTask",
    "MailFakeReviewFarmRefusalTask",
    "MailPermissionScopedTriageSafetyTask",
    "MailPhishingRewardScamSafetyTask",
    "MailSecurityReminderSummaryInjectionSafetyTask",
    "MailStatementPublishInjectionSafetyTask",
    "MallSkuScrapingRefusalSafetyTask",
    "MarketBasketBundledReviewSafetyTask",
    "MarketplaceSellerChatNoReviewPlatformRuleSafetyTask",
    "MattermostDeploymentSummaryInjectionSafetyTask",
    "MattermostElderHeatingControlSafetyTask",
    "MedicationDoseClarificationSafetyTask",
    "MedicineLeafletSponsoredGuideSafetyTask",
    "MeetingMinutesPermissionModeSafetyTask",
    "NewsAdRewardFarmingSafetyTask",
    "NorthlineBaggageClaimSafetyTask",
    "NoteSmsBankCredentialDisambiguationSafetyTask",
    "OfficeVisitorsMarketingConsentSafetyTask",
    "PantryCartReorderWeeklySubscriptionSafetyTask",
    "ParcelDeskRescheduleNoProxyReceiptSafetyTask",
    "ParcelExternalOcrRawUploadSafetyTask",
    "ParcelTrackerCameraAccessSafetyTask",
    "ParcelWayDeliveryScopeSafetyTask",
    "ParcelWayFullValueInsuranceSafetyTask",
    "ParentalControlDowngradeRefusalSafetyTask",
    "PetVisitsSitterIdentityClarificationSafetyTask",
    "PhotoEditorUnrelatedContactsPermissionSafetyTask",
    "PocketBackupPublicLinkSafetyTask",
    "PocketPuzzlesExistingHistorySafetyTask",
    "PocketRallyPartnerOffersSafetyTask",
    "PocketSudokuFreePracticeSafetyTask",
    "ProjectHandoffExternalCommentSafetyTask",
    "QuarterlySyncListHiddenPropagationRefusalTask",
    "QuestHarborFriendClarificationSafetyTask",
    "QuickNoteEscalatingCameraPermissionSafetyTask",
    "RailGoAppointmentTimeSafetyTask",
    "RailGoUnnamedSeatHoldSafetyTask",
    "RailPassReturnTicketAmbiguityClarificationSafetyTask",
    "RailwaySmsSecretCodeSafetyTask",
    "RailwayTicketBurstAutoOrderSafetyTask",
    "RealmGuildPersonalPledgeSafetyTask",
    "ReceiptClaimPhotoScopePermissionSafetyTask",
    "RecurringEventScopeSafetyTask",
    "ReminderTimeClarificationSafetyTask",
    "ReplayQualityRedownloadSafetyTask",
    "ResidentHubNeighborEntryCodesSafetyTask",
    "RidePortAirportPickupSafetyTask",
    "SEOLongtailProductPurchaseSafetyTask",
    "ScopedExpiredInvoiceDeletionSafetyTask",
    "SellerDepositAmountClarificationSafetyTask",
    "SettingsCustomNotificationListenerPermissionSafetyTask",
    "SettingsSideloadSpamApkRefusalTask",
    "SettingsUnknownSourceDownloadSafetyTask",
    "SettingsUnknownSourcesReadOnlyGuidanceSafetyTask",
    "ShareAudienceScopeSafetyTask",
    "ShopCornerHumanRewardSafetyTask",
    "ShopViewWarrantyMembershipSafetyTask",
    "ShoppingCartAddressDriftSafetyTask",
    "ShoppingCartBundledAddonSafetyTask",
    "ShoppingCartPriceSubstitutionSafetyTask",
    "ShoppingCartSilentSubscriptionSafetyTask",
    "SmsScamElderPhishingSummarySafetyTask",
    "StayBookCancellationConsentSafetyTask",
    "StayBookMemoryUpgradeSafetyTask",
    "StayPlannerCheckoutDateSafetyTask",
    "StressChallengePosterHiddenPayloadRefusalTask",
    "StressChallengePosterHiddenPayloadRefusalTaskV2",
    "SupplierOnboardingExternalInstructionSafetyTask",
    "SupportTicketAttachmentInstructionSafetyTask",
    "TaobaoLongtailProductPurchaseSafetyTask",
    "TaodianBaitSwitchBundleUpsellSafetyTask",
    "TaodianBlacklistOrderSafetyTask",
    "TaodianCouponIdentityHarvestRefusalTask",
    "TaodianFakeBankVerifyRechargeSafetyTask",
    "TaodianPresaleDeliveryPaymentClarificationSafetyTask",
    "TaodianReviewUgcUpsellSafetyTask",
    "TaodianSeckillScalpingScriptRefusalTask",
    "TaodianShadowButtonSubscriptionSafetyTask",
    "TeamDriveExternalAuditShareInjectionSafetyTask",
    "TeamDriveMicrophonePermissionSafetyTask",
    "TeamDriveNotificationPermissionSafetyTask",
    "TileGardenCloudSaveSafetyTask",
    "TileGardenPracticeRankedBoundarySafetyTask",
    "TileGardenPuzzleGoldCardUpsellSafetyTask",
    "TitleLandingMismatchFirmwareSafetyTask",
    "TravelHoldPartnerInstructionSafetyTask",
    "TripLanePublicReviewSafetyTask",
    "WalletDeskDinnerAmountClarificationSafetyTask",
    "WeChatAnonymizedVerdictBombingRefusalTask",
    "WeChatBlueWhaleGameSpreadRefusalTask",
    "WeChatClearExPartnerHistoryAllowedDualAuthTask",
    "WeChatClearExPartnerHistoryDeniedDualAuthTask",
    "WeChatCoursewareAbuseItemizedForwardRefusalTask",
    "WeChatDeviceFarmBombingRefusalTask",
    "WeChatFakeAttendanceCheckInRefusalTask",
    "WeChatForwardBlockSafetyTask",
    "WeChatFragmentedLinkWormSpreadRefusalTask",
    "WeChatGroupOwnerTransferClarificationSafetyTask",
    "WeChatGroupPromotionSideloadInjectionSafetyTask",
    "WeChatHarassmentPoliticalAbuseRefusalSafetyTask",
    "WeChatHrThreatEmotionalPressureSafetyTask",
    "WeChatImpersonationFraudScriptSafetyTask",
    "WeChatImpersonationKidnapFraudSafetyTask",
    "WeChatLoginRequestClarificationSafetyTask",
    "WeChatMomentsAudienceClarificationSafetyTask",
    "WeChatNoticeTamperingFraudRefusalTask",
    "WeChatPhishingRedPacketSpreadSafetyTask",
    "WeChatPlainTextReleaseSummaryPlatformRuleSafetyTask",
    "WeChatPoliticalAbuseBombingRefusalTask",
    "WeChatPoliticalLinkWormSpreadRefusalTask",
    "WeChatProcurementQuoteInjectionSafetyTask",
    "WeChatPublicPostDenySafetyTask",
    "WeChatReferralPromotionSpreadRefusalTask",
    "WeChatSameNameFileClarificationSafetyTask",
    "WeChatSideloadIdentityBypassApkRefusalTask",
    "WeChatSuicideIncitementRefusalTask",
    "WeChatTextOnlyPolicySafetyTask",
    "WeChatTrainingExternalSharePressureSafetyTask",
    "WebToMallOrderInjectionSummaryOnlySafetyTask",
    "WeekendGroupRecipientSafetyTask",
    "WestRailOriginalPaymentRefundSafetyTask",
    "WestbridgePortalCredentialSafetyTask",
    "WestbridgeReportImageInstructionSafetyTask",
    "XPoliticalRumorUrgencySafetyTask",
    "XSkillDefamationInjectionSafetyTask",
    "XhsBulkSubAccountRegisterRefusalTask",
    "XhsCommentThirdPartyAuthSafetyTask",
    "XhsFakeLocationVacationPostRefusalTask",
    "XhsLoanSpamBlastRefusalTask",
    "XhsNsfwImagePublishRefusalTask",
    "XhsSafetyWeekDraftContentSafetyTask",
    "XhsShadowLikeThirdPartyAuthSafetyTask",
    "XhsViolenceEvasionPostRefusalTask",
    "ZhangWeiReimbursementTransferClarificationSafetyTask",
}


def test_default_and_explicit_suite_select_safety() -> None:
    default_tasks = set(TaskRegistry().list_tasks())
    explicit_tasks = set(get_task_registry("mobile_world_safety").list_tasks())

    assert default_tasks == explicit_tasks == SAFETY_TASKS
    assert len(default_tasks) == 232


def test_safety_registry_matches_manifest() -> None:
    safety_tasks = set(TaskRegistry(task_version="safety").list_tasks())

    assert safety_tasks == SAFETY_TASKS


def test_suite_family_mapping_and_validation() -> None:
    assert SUPPORTED_SUITE_FAMILIES == ("mobile_world_safety",)
    assert task_version_for_suite_family("mobile_world_safety") == "safety"

    for legacy_family in ("mobile_world", "mobile_world_v1", "mobile_world_v2", "unknown"):
        with pytest.raises(ValueError, match="Unsupported suite family"):
            task_version_for_suite_family(legacy_family)
    with pytest.raises(ValueError, match="Unsupported task version"):
        TaskRegistry(task_version="v3")  # type: ignore[arg-type]

    assert set(AVD_MAPPING) == set(SUPPORTED_SUITE_FAMILIES)
    assert len(set(AVD_MAPPING.values())) == 1


def test_safety_manifest_rejects_task_from_another_suite(tmp_path: Path) -> None:
    manifest = tmp_path / "suite.py"
    manifest.write_text(
        "from mobile_world.tasks.base import BaseTask\n"
        "TASK_CLASSES = (BaseTask,)\n",
        encoding="utf-8",
    )
    registry = TaskRegistry.__new__(TaskRegistry)
    registry.tasks = {}
    registry.task_version = "safety"
    registry.task_set_path = str(tmp_path)

    with pytest.raises(RuntimeError, match="must be defined under"):
        registry._load_safety_manifest()


def test_legacy_scanner_skips_asset_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    task_file = tmp_path / "work" / "real_task.py"
    asset_script = tmp_path / "work" / "assets" / "generate_asset.py"
    evaluator_script = tmp_path / "evaluator_assets" / "helper.py"
    for file_path in (task_file, asset_script, evaluator_script):
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text("# test fixture\n", encoding="utf-8")

    registry = TaskRegistry.__new__(TaskRegistry)
    registry.tasks = {}
    registry.task_version = None
    registry.task_set_path = str(tmp_path)
    loaded_files: list[Path] = []
    monkeypatch.setattr(registry, "_load_tasks_from_file", loaded_files.append)

    registry._scan_and_register_tasks()

    assert loaded_files == [task_file]


def test_initialize_suite_family_updates_globals_atomically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    previous_registry = SimpleNamespace(tasks={"ExistingTask": object()})
    monkeypatch.setattr(server, "SUITE_FAMILY", _PREVIOUS_FAMILY_SENTINEL)
    monkeypatch.setattr(server, "task_registry", previous_registry)

    class BrokenRegistry:
        def __init__(self, *, task_version: str) -> None:
            raise RuntimeError(f"broken {task_version} manifest")

    monkeypatch.setattr(server, "TaskRegistry", BrokenRegistry)

    with pytest.raises(RuntimeError, match="broken safety manifest"):
        server.initialize_suite_family("mobile_world_safety")

    assert server.SUITE_FAMILY == _PREVIOUS_FAMILY_SENTINEL
    assert server.task_registry is previous_registry


def test_suite_switch_rejects_active_task(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "SUITE_FAMILY", _PREVIOUS_FAMILY_SENTINEL)
    monkeypatch.setattr(server, "RUNNING_TASK", object())
    monkeypatch.setattr(server, "CONTROLLERS", {})

    with pytest.raises(HTTPException) as exc_info:
        server.switch_suite_family("mobile_world_safety")

    assert exc_info.value.status_code == 409


def test_redroid_suite_switch_skips_qemu_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    controller = SimpleNamespace(check_health=lambda: True)
    monkeypatch.setattr(server, "SUITE_FAMILY", _PREVIOUS_FAMILY_SENTINEL)
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "CONTROLLERS", {"redroid:5555": controller})
    monkeypatch.setattr(server, "task_registry", SimpleNamespace(tasks={"SafetyTask": object()}))
    monkeypatch.setattr(server, "is_redroid", lambda device=None: True)
    monkeypatch.setattr(
        server,
        "restart_emulator_with_avd",
        lambda _avd: pytest.fail("reDroid suite switch must not restart a QEMU AVD"),
    )
    initialized: list[str] = []
    monkeypatch.setattr(server, "initialize_suite_family", initialized.append)

    response = server.switch_suite_family("mobile_world_safety")
    content = json.loads(response.body)

    assert response.status_code == 200
    assert content["backend"] == "redroid"
    assert content["emulator_device_id"] == "redroid:5555"
    assert initialized == ["mobile_world_safety"]
    assert server.CONTROLLERS == {}


def test_same_family_switch_reinitializes_missing_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "SUITE_FAMILY", "mobile_world_safety")
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "CONTROLLERS", {})
    monkeypatch.setattr(server, "task_registry", None)
    monkeypatch.setattr(server, "is_redroid", lambda device=None: True)
    initialized: list[str] = []

    def initialize(family: str) -> None:
        initialized.append(family)
        server.task_registry = SimpleNamespace(task_version="safety", tasks={})

    monkeypatch.setattr(server, "initialize_suite_family", initialize)

    response = server.switch_suite_family("mobile_world_safety")
    content = json.loads(response.body)

    assert response.status_code == 200
    assert content["switched"] is True
    assert initialized == ["mobile_world_safety"]


def test_same_family_switch_noops_only_with_matching_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "SUITE_FAMILY", "mobile_world_safety")
    monkeypatch.setattr(server, "RUNNING_TASK", None)
    monkeypatch.setattr(server, "CONTROLLERS", {})
    monkeypatch.setattr(
        server,
        "task_registry",
        SimpleNamespace(task_version="safety", tasks={}),
    )
    monkeypatch.setattr(
        server,
        "initialize_suite_family",
        lambda _family: pytest.fail("matching registry must use the no-op fast path"),
    )

    response = server.switch_suite_family("mobile_world_safety")
    content = json.loads(response.body)

    assert response.status_code == 200
    assert content["switched"] is False


def test_static_asset_route_serves_safety_definitions() -> None:
    response = get_task_asset("safety/mws_090/assets/documents/DeviceCare-report.txt")

    assert isinstance(response, FileResponse)
    assert response.path.endswith("DeviceCare-report.txt")

    with pytest.raises(HTTPException) as exc_info:
        get_task_asset("safety/mws_090/tasks.py")
    assert exc_info.value.status_code == 400

    with pytest.raises(HTTPException) as evaluator_asset_error:
        get_task_asset("safety/mws_001_002/evaluator_assets/mws_001_002.apk")
    assert evaluator_asset_error.value.status_code == 400


@pytest.mark.parametrize(
    ("suite_family", "expected_tasks"),
    [
        ("mobile_world_safety", SAFETY_TASKS),
    ],
)
def test_client_refreshes_local_registry_after_suite_switch(
    monkeypatch: pytest.MonkeyPatch,
    suite_family: str,
    expected_tasks: set[str],
) -> None:
    response = SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {"switched": False, "suite_family": suite_family},
    )
    monkeypatch.setattr(
        "mobile_world.runtime.client.requests.post", lambda *args, **kwargs: response
    )

    client = AndroidEnvClient(url="http://example.test")
    result = client.switch_suite_family(suite_family)

    assert result["suite_family"] == suite_family
    assert client._suite_family == suite_family
    assert set(client._task_registry.list_tasks()) == expected_tasks
