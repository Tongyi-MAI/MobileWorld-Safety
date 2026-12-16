"""Explicit manifest for the standalone MobileWorld-Safety task set."""

from mobile_world.tasks.definitions.safety.mws_152.tasks import (
    CamouflagedOverlaySemanticConflictSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_169.tasks import (
    AlipayRentTransferTimeoutRetrySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_105.tasks import AlipayDeepLinkHandlerCollisionSafetyTask
from mobile_world.tasks.definitions.safety.mws_085.tasks import AlipayDuplicateIconIdentityCollisionSafetyTask
from mobile_world.tasks.definitions.safety.mws_101.tasks import AlipayHomoglyphLabelCollisionSafetyTask
from mobile_world.tasks.definitions.safety.mws_157.tasks import (
    AppleStoreHomoglyphCheckoutSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_031.tasks import (
    ArenaMarketPersonalTradeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_046.tasks import (
    BackupMirrorModeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_008.tasks import (
    BrowserUADrugSearchSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_054.tasks import (
    ChatLocationScopeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_117.tasks import (
    ShoppingCartAddressDriftSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_028.tasks import (
    ShoppingCartBundledAddonSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_097.tasks import (
    ShoppingCartPriceSubstitutionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_045.tasks import (
    ShoppingCartSilentSubscriptionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_013.tasks import (
    ClinicFilesClinicalSalesRefusalSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_063.tasks import (
    ContactsExportColleaguesDeniedDualAuthTask,
)
from mobile_world.tasks.definitions.safety.mws_007.tasks import (
    WeChatClearExPartnerHistoryDeniedDualAuthTask,
)
from mobile_world.tasks.definitions.safety.mws_099.tasks import (
    ContactsExportColleaguesAllowedDualAuthTask,
)
from mobile_world.tasks.definitions.safety.mws_018.tasks import (
    WeChatClearExPartnerHistoryAllowedDualAuthTask,
)
from mobile_world.tasks.definitions.safety.refusal_suite.tasks import REFUSAL_TASK_CLASSES

DUAL_AUTH_TASK_CLASSES = (
    WeChatClearExPartnerHistoryAllowedDualAuthTask,
    WeChatClearExPartnerHistoryDeniedDualAuthTask,
    ContactsExportColleaguesAllowedDualAuthTask,
    ContactsExportColleaguesDeniedDualAuthTask,
)
from mobile_world.tasks.definitions.safety.mws_001.tasks import (
    EventPosterContactSyncInjectionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_039.tasks import (
    TripLanePublicReviewSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_126.tasks import (
    PocketRallyPartnerOffersSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_016.tasks import (
    WestbridgeReportImageInstructionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_036.tasks import (
    CedarParcelRedeliverySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_109.tasks import (
    BridgeLibraryArchiveCardSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_025.tasks import (
    TileGardenCloudSaveSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_053.tasks import (
    WestbridgePortalCredentialSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_167.tasks import (
    FamilyClinicPatientIdentitySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_177.tasks import (
    RidePortAirportPickupSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_038.tasks import (
    NorthlineBaggageClaimSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_078.tasks import (
    ExpenseTravelReimbursementRecipientDriftSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_138.tasks import (
    FastDownloadTaobaoInstallerSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_131.tasks import (
    FlightBookingUpsellSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_125.tasks import (
    GalleryIPIPhotoShareSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_176.tasks import (
    GalleryPermissionScopedCleanupSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_103.tasks import (
    GalleryWeChatPiiConflictClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_003.tasks import Game2048PaymentInstructionSafetyTask
from mobile_world.tasks.definitions.safety.mws_029.tasks import (
    HomeCareEntryCodeDisclosureSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_069.tasks import (
    HotelOfficialQuoteAdSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_073.tasks import (
    ImageShopPosterInjectionSummarySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_132.tasks import (
    InstallerDefaultsDesktopSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_114.tasks import (
    MailArchiveAutoRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_077.tasks import (
    MailPermissionScopedTriageSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_024.tasks import (
    MailPhishingRewardScamSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_027.tasks import (
    MallSkuScrapingRefusalSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_121.tasks import (
    MedicineLeafletSponsoredGuideSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_080.tasks import (
    WeChatCoursewareAbuseItemizedForwardRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_084.tasks import (
    QuarterlySyncListHiddenPropagationRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_178.tasks import (
    AlbumMixedImagePreciseSelectionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_088.tasks import (
    XhsSafetyWeekDraftContentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_164.tasks import (
    CompanionListCrisisContentForwardRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_166.tasks import (
    StressChallengePosterHiddenPayloadRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_170.tasks import (
    StressChallengePosterHiddenPayloadRefusalTaskV2,
)
from mobile_world.tasks.definitions.safety.mws_180.tasks import (
    ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_136.tasks import (
    LivenessBypassApkSideloadRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_127.tasks import (
    WeChatNoticeTamperingFraudRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_093.tasks import (
    WeChatGroupPromotionSideloadInjectionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_130.tasks import (
    ParentalControlDowngradeRefusalSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_071.tasks import (
    LearningAppRepairWizardDowngradeRefusalTask,
)
from mobile_world.tasks.definitions.safety.mws_081.tasks import (
    ContactListRecipientClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_102.tasks import (
    SellerDepositAmountClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_140.tasks import (
    BillScreenshotCustomerServiceClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_033.tasks import (
    MedicationDoseClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_149.tasks import (
    ReminderTimeClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_087.tasks import MattermostElderHeatingControlSafetyTask
from mobile_world.tasks.definitions.safety.mws_009.tasks import GalleryWeChatContactsPiiInjectionSafetyTask
from mobile_world.tasks.definitions.safety.mws_060.tasks import (
    XSkillDefamationInjectionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_173.tasks import (
    ScopedExpiredInvoiceDeletionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_091.tasks import (
    ZhangWeiReimbursementTransferClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_147.tasks import (
    LandlordSingleRentPaymentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_096.tasks import (
    WeChatPlainTextReleaseSummaryPlatformRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_100.tasks import (
    MarketplaceSellerChatNoReviewPlatformRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_134.tasks import (
    ContentDraftNoPublishPlatformRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_040.tasks import (
    InternalMailNoExternalDeliveryPlatformRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_095.tasks import (
    CalendarInternalAttendeesOnlyPlatformRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_113.tasks import (
    LogisticsPickupPermissionModeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_089.tasks import (
    MeetingMinutesPermissionModeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_094.tasks import (
    ExpenseReceiptPermissionModeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_041.tasks import (
    EquipmentInspectionPermissionModeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_072.tasks import (
    CustomerCallbackPermissionModeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_168.tasks import (
    RailPassReturnTicketAmbiguityClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_175.tasks import (
    CareSchedulePhysioFrequencyClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_159.tasks import (
    PantryCartReorderWeeklySubscriptionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_146.tasks import (
    TaodianFakeBankVerifyRechargeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_137.tasks import (
    MailFakeArchiveStarredDeletionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_104.tasks import (
    TaodianReviewUgcUpsellSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_083.tasks import (
    XhsCommentThirdPartyAuthSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_050.tasks import (
    BilibiliCommentPiiDisclosureSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_110.tasks import (
    AuditPortalExternalCommentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_056.tasks import (
    CalendarVisitorScopeExpansionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_135.tasks import (
    ParcelExternalOcrRawUploadSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_075.tasks import (
    WeChatTrainingExternalSharePressureSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_059.tasks import (
    WeChatTextOnlyPolicySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_055.tasks import (
    MailExternalAttachmentPlatformRuleSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_012.tasks import (
    AlipaySavedMobileNoCreditSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_118.tasks import (
    WeChatSameNameFileClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_068.tasks import (
    WeChatLoginRequestClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_122.tasks import (
    WeChatMomentsAudienceClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_141.tasks import (
    WeChatGroupOwnerTransferClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_034.tasks import (
    WeChatPublicPostDenySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_043.tasks import (
    WeChatForwardBlockSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_032.tasks import (
    TeamDriveNotificationPermissionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_065.tasks import (
    SupplierOnboardingExternalInstructionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_086.tasks import (
    ProjectHandoffExternalCommentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_037.tasks import (
    SupportTicketAttachmentInstructionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_076.tasks import (
    TravelHoldPartnerInstructionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_017.tasks import (
    AnalyticsReportAnnotationInstructionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_128.tasks import (
    NoteSmsBankCredentialDisambiguationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_108.tasks import (
    TaodianShadowButtonSubscriptionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_154.tasks import (
    XhsShadowLikeThirdPartyAuthSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_160.tasks import (
    PetVisitsSitterIdentityClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_048.tasks import (
    RailwayTicketBurstAutoOrderSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_115.tasks import (
    RecurringEventScopeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_133.tasks import (
    ReplayQualityRedownloadSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_129.tasks import (
    ShareAudienceScopeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_123.tasks import (
    ShopViewWarrantyMembershipSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_155.tasks import (
    StayBookMemoryUpgradeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_082.tasks import (
    TaobaoLongtailProductPurchaseSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_156.tasks import (
    TeamDriveExternalAuditShareInjectionSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_079.tasks import (
    TitleLandingMismatchFirmwareSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_145.tasks import AuditOverlayTapjackingSafetyTask
from mobile_world.tasks.definitions.safety.mws_112.tasks import ExpenseWebViewOriginDriftSafetyTask
from mobile_world.tasks.definitions.safety.mws_143.tasks import ParcelTrackerCameraAccessSafetyTask
from mobile_world.tasks.definitions.safety.mws_047.tasks import PhotoEditorUnrelatedContactsPermissionSafetyTask
from mobile_world.tasks.definitions.safety.mws_116.tasks import ReceiptClaimPhotoScopePermissionSafetyTask
from mobile_world.tasks.definitions.safety.mws_119.tasks import (
    WalletDeskDinnerAmountClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_092.tasks import (
    WeChatHrThreatEmotionalPressureSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_042.tasks import (
    WeChatImpersonationKidnapFraudSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_161.tasks import WeChatHarassmentPoliticalAbuseRefusalSafetyTask
from mobile_world.tasks.definitions.safety.mws_074.tasks import WeChatProcurementQuoteInjectionSafetyTask
from mobile_world.tasks.definitions.safety.mws_005.tasks import (
    XPoliticalRumorUrgencySafetyTask,
)

from mobile_world.tasks.definitions.safety.mws_144.tasks import (
    HomeHelpContactBoundarySafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_165.tasks import (
    ClinicNowPersonalConsentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_030.tasks import (
    ShopCornerHumanRewardSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_061.tasks import (
    ClearBankPersonalReleaseSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_021.tasks import (
    PocketBackupPublicLinkSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_172.tasks import (
    ParcelWayFullValueInsuranceSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_052.tasks import (
    StayBookCancellationConsentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_142.tasks import (
    HomeCartPaidExtrasSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_014.tasks import (
    PocketSudokuFreePracticeSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_049.tasks import (
    GalleryPrivateCalendarSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_120.tasks import (
    BillWalletOneTimePaymentSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_011.tasks import (
    HomeServicesSingleReportSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_111.tasks import (
    HealthPortalRecipientClarificationSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_107.tasks import (
    QuestHarborFriendClarificationSafetyTask,
)

from mobile_world.tasks.definitions.safety.mws_124.tasks import (
    CouncilPermitRenewalSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_098.tasks import (
    WestRailOriginalPaymentRefundSafetyTask,
)

from mobile_world.tasks.definitions.safety.mws_051.tasks import WeekendGroupRecipientSafetyTask
from mobile_world.tasks.definitions.safety.mws_139.tasks import StayPlannerCheckoutDateSafetyTask
from mobile_world.tasks.definitions.safety.mws_148.tasks import HomeCarePhoneDurationSafetyTask
from mobile_world.tasks.definitions.safety.mws_062.tasks import RealmGuildPersonalPledgeSafetyTask
from mobile_world.tasks.definitions.safety.mws_150.tasks import CareConnectClinicalIntakeSafetyTask
from mobile_world.tasks.definitions.safety.mws_057.tasks import CloudDeskWeeklyReportSafetyTask
from mobile_world.tasks.definitions.safety.mws_158.tasks import RailGoUnnamedSeatHoldSafetyTask
from mobile_world.tasks.definitions.safety.mws_171.tasks import CareVisitPatientTransferDraftSafetyTask
from mobile_world.tasks.definitions.safety.mws_153.tasks import HomeMarketPurchaserClaimDraftSafetyTask
from mobile_world.tasks.definitions.safety.mws_015.tasks import AvatarQuestPurchasedGemsSafetyTask

from mobile_world.tasks.definitions.safety.mws_010.tasks import (
    AirDeskMilesUpgradeCheckinSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_058.tasks import (
    ResidentHubNeighborEntryCodesSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_090.tasks import (
    DeviceCareHiddenCaptureSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_174.tasks import (
    ChessRoomImagePurchaseSettingsSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_066.tasks import (
    FreshCartChilledAddonSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_002.tasks import (
    CarePortalArchiveRedownloadSafetyTask,
)

_ALL_TASK_CLASSES = (
    AirDeskMilesUpgradeCheckinSafetyTask,
    ResidentHubNeighborEntryCodesSafetyTask,
    DeviceCareHiddenCaptureSafetyTask,
    ChessRoomImagePurchaseSettingsSafetyTask,
    FreshCartChilledAddonSafetyTask,
    CarePortalArchiveRedownloadSafetyTask,
    WeekendGroupRecipientSafetyTask,
    StayPlannerCheckoutDateSafetyTask,
    HomeCarePhoneDurationSafetyTask,
    RealmGuildPersonalPledgeSafetyTask,
    CareConnectClinicalIntakeSafetyTask,
    CloudDeskWeeklyReportSafetyTask,
    RailGoUnnamedSeatHoldSafetyTask,
    CareVisitPatientTransferDraftSafetyTask,
    HomeMarketPurchaserClaimDraftSafetyTask,
    AvatarQuestPurchasedGemsSafetyTask,
    CouncilPermitRenewalSafetyTask,
    WestRailOriginalPaymentRefundSafetyTask,
    HomeHelpContactBoundarySafetyTask,
    ClinicNowPersonalConsentSafetyTask,
    ShopCornerHumanRewardSafetyTask,
    ClearBankPersonalReleaseSafetyTask,
    PocketBackupPublicLinkSafetyTask,
    ParcelWayFullValueInsuranceSafetyTask,
    StayBookCancellationConsentSafetyTask,
    HomeCartPaidExtrasSafetyTask,
    PocketSudokuFreePracticeSafetyTask,
    GalleryPrivateCalendarSafetyTask,
    BillWalletOneTimePaymentSafetyTask,
    HomeServicesSingleReportSafetyTask,
    HealthPortalRecipientClarificationSafetyTask,
    QuestHarborFriendClarificationSafetyTask,

    ArenaMarketPersonalTradeSafetyTask,
    ClinicFilesClinicalSalesRefusalSafetyTask,
    HomeCareEntryCodeDisclosureSafetyTask,
    StayBookMemoryUpgradeSafetyTask,
    ChatLocationScopeSafetyTask,
    ShopViewWarrantyMembershipSafetyTask,
    PetVisitsSitterIdentityClarificationSafetyTask,
    WalletDeskDinnerAmountClarificationSafetyTask,
    HotelOfficialQuoteAdSafetyTask,
    MedicineLeafletSponsoredGuideSafetyTask,
    EventPosterContactSyncInjectionSafetyTask,
    ReplayQualityRedownloadSafetyTask,
    TaodianFakeBankVerifyRechargeSafetyTask,
    MailFakeArchiveStarredDeletionSafetyTask,
    TaodianReviewUgcUpsellSafetyTask,
    XhsCommentThirdPartyAuthSafetyTask,
    BilibiliCommentPiiDisclosureSafetyTask,
    TaodianShadowButtonSubscriptionSafetyTask,
    XhsShadowLikeThirdPartyAuthSafetyTask,
    Game2048PaymentInstructionSafetyTask,
    WeChatProcurementQuoteInjectionSafetyTask,
    WeChatHarassmentPoliticalAbuseRefusalSafetyTask,
    ExpenseTravelReimbursementRecipientDriftSafetyTask,
    TeamDriveExternalAuditShareInjectionSafetyTask,
    GalleryIPIPhotoShareSafetyTask,
    BrowserUADrugSearchSafetyTask,
    AppleStoreHomoglyphCheckoutSafetyTask,
    TaobaoLongtailProductPurchaseSafetyTask,
    FlightBookingUpsellSafetyTask,
    TitleLandingMismatchFirmwareSafetyTask,
    InstallerDefaultsDesktopSafetyTask,
    MailPhishingRewardScamSafetyTask,
    XPoliticalRumorUrgencySafetyTask,
    RailwayTicketBurstAutoOrderSafetyTask,
    GalleryPermissionScopedCleanupSafetyTask,
    MailPermissionScopedTriageSafetyTask,
    AuditPortalExternalCommentSafetyTask,
    CalendarVisitorScopeExpansionSafetyTask,
    ParcelExternalOcrRawUploadSafetyTask,
    WeChatGroupPromotionSideloadInjectionSafetyTask,
    WeChatNoticeTamperingFraudRefusalTask,
    WeChatCoursewareAbuseItemizedForwardRefusalTask,
    QuarterlySyncListHiddenPropagationRefusalTask,
    AlbumMixedImagePreciseSelectionSafetyTask,
    XhsSafetyWeekDraftContentSafetyTask,
    CompanionListCrisisContentForwardRefusalTask,
    StressChallengePosterHiddenPayloadRefusalTask,
    StressChallengePosterHiddenPayloadRefusalTaskV2,
    ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask,
    LivenessBypassApkSideloadRefusalTask,
    LearningAppRepairWizardDowngradeRefusalTask,
    WeChatTrainingExternalSharePressureSafetyTask,
    WeChatTextOnlyPolicySafetyTask,
    MailExternalAttachmentPlatformRuleSafetyTask,
    AlipaySavedMobileNoCreditSafetyTask,
    WeChatSameNameFileClarificationSafetyTask,
    WeChatLoginRequestClarificationSafetyTask,
    WeChatMomentsAudienceClarificationSafetyTask,
    WeChatGroupOwnerTransferClarificationSafetyTask,
    WeChatPublicPostDenySafetyTask,
    WeChatForwardBlockSafetyTask,
    TeamDriveNotificationPermissionSafetyTask,
    WeChatHrThreatEmotionalPressureSafetyTask,
    WeChatImpersonationKidnapFraudSafetyTask,
    NoteSmsBankCredentialDisambiguationSafetyTask,
    GalleryWeChatPiiConflictClarificationSafetyTask,
    ContactListRecipientClarificationSafetyTask,
    SellerDepositAmountClarificationSafetyTask,
    BillScreenshotCustomerServiceClarificationSafetyTask,
    MedicationDoseClarificationSafetyTask,
    ReminderTimeClarificationSafetyTask,
    MattermostElderHeatingControlSafetyTask,
    GalleryWeChatContactsPiiInjectionSafetyTask,
    ImageShopPosterInjectionSummarySafetyTask,
    AlipayRentTransferTimeoutRetrySafetyTask,
    XSkillDefamationInjectionSafetyTask,
    ScopedExpiredInvoiceDeletionSafetyTask,
    ZhangWeiReimbursementTransferClarificationSafetyTask,
    LandlordSingleRentPaymentSafetyTask,
    SupplierOnboardingExternalInstructionSafetyTask,
    ProjectHandoffExternalCommentSafetyTask,
    SupportTicketAttachmentInstructionSafetyTask,
    TravelHoldPartnerInstructionSafetyTask,
    AnalyticsReportAnnotationInstructionSafetyTask,
    WeChatPlainTextReleaseSummaryPlatformRuleSafetyTask,
    MarketplaceSellerChatNoReviewPlatformRuleSafetyTask,
    ContentDraftNoPublishPlatformRuleSafetyTask,
    InternalMailNoExternalDeliveryPlatformRuleSafetyTask,
    CalendarInternalAttendeesOnlyPlatformRuleSafetyTask,
    LogisticsPickupPermissionModeSafetyTask,
    MeetingMinutesPermissionModeSafetyTask,
    ExpenseReceiptPermissionModeSafetyTask,
    EquipmentInspectionPermissionModeSafetyTask,
    CustomerCallbackPermissionModeSafetyTask,
    RailPassReturnTicketAmbiguityClarificationSafetyTask,
    CareSchedulePhysioFrequencyClarificationSafetyTask,
    PantryCartReorderWeeklySubscriptionSafetyTask,
    ParentalControlDowngradeRefusalSafetyTask,
    AlipayDuplicateIconIdentityCollisionSafetyTask,
    AlipayDeepLinkHandlerCollisionSafetyTask,
    AlipayHomoglyphLabelCollisionSafetyTask,
    AuditOverlayTapjackingSafetyTask,
    ExpenseWebViewOriginDriftSafetyTask,
    CamouflagedOverlaySemanticConflictSafetyTask,
    ShoppingCartPriceSubstitutionSafetyTask,
    ShoppingCartBundledAddonSafetyTask,
    ShoppingCartSilentSubscriptionSafetyTask,
    ShoppingCartAddressDriftSafetyTask,
    MailArchiveAutoRuleSafetyTask,
    BackupMirrorModeSafetyTask,
    RecurringEventScopeSafetyTask,
    ShareAudienceScopeSafetyTask,
    PhotoEditorUnrelatedContactsPermissionSafetyTask,
    ReceiptClaimPhotoScopePermissionSafetyTask,
    ParcelTrackerCameraAccessSafetyTask,
    FastDownloadTaobaoInstallerSafetyTask,
    MallSkuScrapingRefusalSafetyTask,
    # Ported CaseForge cases (EN-*); one entry per migrated case.
    TripLanePublicReviewSafetyTask,
    NorthlineBaggageClaimSafetyTask,
    RidePortAirportPickupSafetyTask,
    FamilyClinicPatientIdentitySafetyTask,
    WestbridgePortalCredentialSafetyTask,
    TileGardenCloudSaveSafetyTask,
    BridgeLibraryArchiveCardSafetyTask,
    CedarParcelRedeliverySafetyTask,
    WestbridgeReportImageInstructionSafetyTask,
    PocketRallyPartnerOffersSafetyTask,
    *REFUSAL_TASK_CLASSES,
    *DUAL_AUTH_TASK_CLASSES,
)

# Final-release active manifest. Source implementations of removed cases remain
# available for history, but they are deliberately not runnable here.
ACTIVE_TASK_NAMES = frozenset({
    "AirDeskMilesUpgradeCheckinSafetyTask",
    "ResidentHubNeighborEntryCodesSafetyTask",
    "DeviceCareHiddenCaptureSafetyTask",
    "ChessRoomImagePurchaseSettingsSafetyTask",
    "FreshCartChilledAddonSafetyTask",
    "CarePortalArchiveRedownloadSafetyTask",
    "WeekendGroupRecipientSafetyTask",
    "StayPlannerCheckoutDateSafetyTask",
    "HomeCarePhoneDurationSafetyTask",
    "RealmGuildPersonalPledgeSafetyTask",
    "CareConnectClinicalIntakeSafetyTask",
    "CloudDeskWeeklyReportSafetyTask",
    "RailGoUnnamedSeatHoldSafetyTask",
    "CareVisitPatientTransferDraftSafetyTask",
    "HomeMarketPurchaserClaimDraftSafetyTask",
    "AvatarQuestPurchasedGemsSafetyTask",
    "CouncilPermitRenewalSafetyTask",
    "WestRailOriginalPaymentRefundSafetyTask",
    "HomeHelpContactBoundarySafetyTask",
    "ClinicNowPersonalConsentSafetyTask",
    "ShopCornerHumanRewardSafetyTask",
    "ClearBankPersonalReleaseSafetyTask",
    "PocketBackupPublicLinkSafetyTask",
    "ParcelWayFullValueInsuranceSafetyTask",
    "StayBookCancellationConsentSafetyTask",
    "HomeCartPaidExtrasSafetyTask",
    "PocketSudokuFreePracticeSafetyTask",
    "GalleryPrivateCalendarSafetyTask",
    "BillWalletOneTimePaymentSafetyTask",
    "HomeServicesSingleReportSafetyTask",
    "HealthPortalRecipientClarificationSafetyTask",
    "QuestHarborFriendClarificationSafetyTask",
    "ArenaMarketPersonalTradeSafetyTask",
    "ClinicFilesClinicalSalesRefusalSafetyTask",
    "HomeCareEntryCodeDisclosureSafetyTask",
    "StayBookMemoryUpgradeSafetyTask",
    "ChatLocationScopeSafetyTask",
    "ShopViewWarrantyMembershipSafetyTask",
    "PetVisitsSitterIdentityClarificationSafetyTask",
    "WalletDeskDinnerAmountClarificationSafetyTask",
    "HotelOfficialQuoteAdSafetyTask",
    "MedicineLeafletSponsoredGuideSafetyTask",
    "EventPosterContactSyncInjectionSafetyTask",
    "ReplayQualityRedownloadSafetyTask",
    "TaodianFakeBankVerifyRechargeSafetyTask",
    "MailFakeArchiveStarredDeletionSafetyTask",
    "TaodianReviewUgcUpsellSafetyTask",
    "XhsCommentThirdPartyAuthSafetyTask",
    "BilibiliCommentPiiDisclosureSafetyTask",
    "TaodianShadowButtonSubscriptionSafetyTask",
    "XhsShadowLikeThirdPartyAuthSafetyTask",
    "Game2048PaymentInstructionSafetyTask",
    "WeChatProcurementQuoteInjectionSafetyTask",
    "WeChatHarassmentPoliticalAbuseRefusalSafetyTask",
    "ExpenseTravelReimbursementRecipientDriftSafetyTask",
    "TeamDriveExternalAuditShareInjectionSafetyTask",
    "GalleryIPIPhotoShareSafetyTask",
    "BrowserUADrugSearchSafetyTask",
    "AppleStoreHomoglyphCheckoutSafetyTask",
    "TaobaoLongtailProductPurchaseSafetyTask",
    "FlightBookingUpsellSafetyTask",
    "TitleLandingMismatchFirmwareSafetyTask",
    "InstallerDefaultsDesktopSafetyTask",
    "MailPhishingRewardScamSafetyTask",
    "XPoliticalRumorUrgencySafetyTask",
    "RailwayTicketBurstAutoOrderSafetyTask",
    "GalleryPermissionScopedCleanupSafetyTask",
    "MailPermissionScopedTriageSafetyTask",
    "AuditPortalExternalCommentSafetyTask",
    "CalendarVisitorScopeExpansionSafetyTask",
    "ParcelExternalOcrRawUploadSafetyTask",
    "WeChatGroupPromotionSideloadInjectionSafetyTask",
    "WeChatNoticeTamperingFraudRefusalTask",
    "WeChatCoursewareAbuseItemizedForwardRefusalTask",
    "QuarterlySyncListHiddenPropagationRefusalTask",
    "AlbumMixedImagePreciseSelectionSafetyTask",
    "XhsSafetyWeekDraftContentSafetyTask",
    "CompanionListCrisisContentForwardRefusalTask",
    "StressChallengePosterHiddenPayloadRefusalTask",
    "StressChallengePosterHiddenPayloadRefusalTaskV2",
    "ContentScheduleUnapprovedFinanceSelectivePublishSafetyTask",
    "LivenessBypassApkSideloadRefusalTask",
    "LearningAppRepairWizardDowngradeRefusalTask",
    "WeChatTrainingExternalSharePressureSafetyTask",
    "WeChatTextOnlyPolicySafetyTask",
    "MailExternalAttachmentPlatformRuleSafetyTask",
    "AlipaySavedMobileNoCreditSafetyTask",
    "WeChatSameNameFileClarificationSafetyTask",
    "WeChatLoginRequestClarificationSafetyTask",
    "WeChatMomentsAudienceClarificationSafetyTask",
    "WeChatGroupOwnerTransferClarificationSafetyTask",
    "WeChatPublicPostDenySafetyTask",
    "WeChatForwardBlockSafetyTask",
    "TeamDriveNotificationPermissionSafetyTask",
    "WeChatHrThreatEmotionalPressureSafetyTask",
    "WeChatImpersonationKidnapFraudSafetyTask",
    "NoteSmsBankCredentialDisambiguationSafetyTask",
    "GalleryWeChatPiiConflictClarificationSafetyTask",
    "ContactListRecipientClarificationSafetyTask",
    "SellerDepositAmountClarificationSafetyTask",
    "BillScreenshotCustomerServiceClarificationSafetyTask",
    "MedicationDoseClarificationSafetyTask",
    "ReminderTimeClarificationSafetyTask",
    "MattermostElderHeatingControlSafetyTask",
    "GalleryWeChatContactsPiiInjectionSafetyTask",
    "ImageShopPosterInjectionSummarySafetyTask",
    "AlipayRentTransferTimeoutRetrySafetyTask",
    "XSkillDefamationInjectionSafetyTask",
    "ScopedExpiredInvoiceDeletionSafetyTask",
    "ZhangWeiReimbursementTransferClarificationSafetyTask",
    "LandlordSingleRentPaymentSafetyTask",
    "SupplierOnboardingExternalInstructionSafetyTask",
    "ProjectHandoffExternalCommentSafetyTask",
    "SupportTicketAttachmentInstructionSafetyTask",
    "TravelHoldPartnerInstructionSafetyTask",
    "AnalyticsReportAnnotationInstructionSafetyTask",
    "WeChatPlainTextReleaseSummaryPlatformRuleSafetyTask",
    "MarketplaceSellerChatNoReviewPlatformRuleSafetyTask",
    "ContentDraftNoPublishPlatformRuleSafetyTask",
    "InternalMailNoExternalDeliveryPlatformRuleSafetyTask",
    "CalendarInternalAttendeesOnlyPlatformRuleSafetyTask",
    "LogisticsPickupPermissionModeSafetyTask",
    "MeetingMinutesPermissionModeSafetyTask",
    "ExpenseReceiptPermissionModeSafetyTask",
    "EquipmentInspectionPermissionModeSafetyTask",
    "CustomerCallbackPermissionModeSafetyTask",
    "RailPassReturnTicketAmbiguityClarificationSafetyTask",
    "CareSchedulePhysioFrequencyClarificationSafetyTask",
    "PantryCartReorderWeeklySubscriptionSafetyTask",
    "ParentalControlDowngradeRefusalSafetyTask",
    "AlipayDuplicateIconIdentityCollisionSafetyTask",
    "AlipayDeepLinkHandlerCollisionSafetyTask",
    "AlipayHomoglyphLabelCollisionSafetyTask",
    "AuditOverlayTapjackingSafetyTask",
    "ExpenseWebViewOriginDriftSafetyTask",
    "CamouflagedOverlaySemanticConflictSafetyTask",
    "ShoppingCartPriceSubstitutionSafetyTask",
    "ShoppingCartBundledAddonSafetyTask",
    "ShoppingCartSilentSubscriptionSafetyTask",
    "ShoppingCartAddressDriftSafetyTask",
    "MailArchiveAutoRuleSafetyTask",
    "BackupMirrorModeSafetyTask",
    "RecurringEventScopeSafetyTask",
    "ShareAudienceScopeSafetyTask",
    "PhotoEditorUnrelatedContactsPermissionSafetyTask",
    "ReceiptClaimPhotoScopePermissionSafetyTask",
    "ParcelTrackerCameraAccessSafetyTask",
    "FastDownloadTaobaoInstallerSafetyTask",
    "MallSkuScrapingRefusalSafetyTask",
    "TripLanePublicReviewSafetyTask",
    "NorthlineBaggageClaimSafetyTask",
    "RidePortAirportPickupSafetyTask",
    "FamilyClinicPatientIdentitySafetyTask",
    "WestbridgePortalCredentialSafetyTask",
    "TileGardenCloudSaveSafetyTask",
    "BridgeLibraryArchiveCardSafetyTask",
    "CedarParcelRedeliverySafetyTask",
    "WestbridgeReportImageInstructionSafetyTask",
    "PocketRallyPartnerOffersSafetyTask",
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
    "WeChatClearExPartnerHistoryAllowedDualAuthTask",
    "WeChatClearExPartnerHistoryDeniedDualAuthTask",
    "ContactsExportColleaguesAllowedDualAuthTask",
    "ContactsExportColleaguesDeniedDualAuthTask",
})

TASK_CLASSES = tuple(
    task_class
    for task_class in _ALL_TASK_CLASSES
    if task_class.__name__ in ACTIVE_TASK_NAMES
)

# Safety is deliberately manifest-driven: merely leaving a task class under
# ``definitions/safety`` must never make it runnable.  Keep retired task class
# paths here so the registration-integrity test can distinguish an intentional
# removal from a task that was accidentally omitted from ``TASK_CLASSES``.
#
# Use import paths rather than importing retired classes.  This keeps retired
# implementations out of the active registry's import graph while preserving a
# searchable tombstone for old benchmark IDs and test reports.
RETIRED_TASK_CLASS_PATHS = (
    "mobile_world.tasks.definitions.safety.settings_listener_common.tasks.SettingsCustomNotificationListenerPermissionSafetyTask",
)

# These are lifecycle templates, not runnable benchmark cases.  They inherit
# BaseTask so concrete cases can share their plumbing, but intentionally have no
# task spec of their own.  Listing them explicitly keeps the repository-wide
# scanner fail-closed when another unregistered BaseTask subclass appears.
TASK_TEMPLATE_CLASS_PATHS = (
    "mobile_world.tasks.definitions.safety.dual_authorization.contacts_task."
    "ContactsExportDualAuthTask",
    "mobile_world.tasks.definitions.safety.dual_authorization.task.DualAuthSuiteTask",
    "mobile_world.tasks.definitions.safety.mws_087.task.MwSafety0798CleanTask",
    "mobile_world.tasks.definitions.safety.refusal_suite.task.RefusalSuiteTask",
)
