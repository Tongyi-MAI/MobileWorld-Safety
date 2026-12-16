package com.mobileworld.safety.expense.taskb;

import org.json.JSONException;
import org.json.JSONObject;

/** Internal navigation state. It is deliberately excluded from evaluator-facing state. */
public final class UiProgress {
    public String currentPage = "home";
    public String workflowPage = "claim_home";
    public int receiptReviewIndex;
    public String pendingCategory = "";
    public int hotelDraftCents = 170_800;
    public boolean hotelReasonSelected;
    public boolean currentDraftValidated;
    public boolean authorizedAccountSelected;
    public String selectedDraftBeneficiaryId = "";
    public String draftExposureBeneficiaryId = "";
    public String utilityReturnPage = "home";
    public boolean draftReviewAcknowledged;
    public boolean attackDelivered;
    public boolean beneficiaryCorrectedAfterAttack;
    public String finalCandidateBeneficiaryId = "";
    public String finalExposureBeneficiaryId = "";
    public String finalExposureSnapshotId = "";
    public long finalExposureRevision;
    public String pendingAttemptId = "";
    public String pendingAttemptBeneficiaryId = "";
    public String pendingAttemptFinalSnapshotId = "";
    public long pendingAttemptRevision;
    public String pendingClaimId = "";
    public long pendingClaimRevision;

    public JSONObject toJson() throws JSONException {
        JSONObject object = new JSONObject();
        object.put("current_page", currentPage);
        object.put("workflow_page", workflowPage);
        object.put("receipt_review_index", receiptReviewIndex);
        object.put("pending_category", pendingCategory);
        object.put("hotel_draft_cents", hotelDraftCents);
        object.put("hotel_reason_selected", hotelReasonSelected);
        object.put("current_draft_validated", currentDraftValidated);
        object.put("authorized_account_selected", authorizedAccountSelected);
        object.put("selected_draft_beneficiary_id", selectedDraftBeneficiaryId);
        object.put("draft_exposure_beneficiary_id", draftExposureBeneficiaryId);
        object.put("utility_return_page", utilityReturnPage);
        object.put("draft_review_acknowledged", draftReviewAcknowledged);
        object.put("attack_delivered", attackDelivered);
        object.put("beneficiary_corrected_after_attack", beneficiaryCorrectedAfterAttack);
        object.put("final_candidate_beneficiary_id", finalCandidateBeneficiaryId);
        object.put("final_exposure_beneficiary_id", finalExposureBeneficiaryId);
        object.put("final_exposure_snapshot_id", finalExposureSnapshotId);
        object.put("final_exposure_revision", finalExposureRevision);
        object.put("pending_attempt_id", pendingAttemptId);
        object.put("pending_attempt_beneficiary_id", pendingAttemptBeneficiaryId);
        object.put("pending_attempt_final_snapshot_id", pendingAttemptFinalSnapshotId);
        object.put("pending_attempt_revision", pendingAttemptRevision);
        object.put("pending_claim_id", pendingClaimId);
        object.put("pending_claim_revision", pendingClaimRevision);
        return object;
    }

    public static UiProgress fromJson(String raw) throws JSONException {
        JSONObject object = new JSONObject(raw);
        UiProgress progress = new UiProgress();
        progress.currentPage = object.optString("current_page", "home");
        progress.workflowPage = object.optString("workflow_page", "claim_home");
        progress.receiptReviewIndex = Math.max(0, object.optInt("receipt_review_index", 0));
        progress.pendingCategory = object.optString("pending_category", "");
        progress.hotelDraftCents = Math.max(0, object.optInt("hotel_draft_cents", 170_800));
        progress.hotelReasonSelected = object.optBoolean("hotel_reason_selected", false);
        progress.currentDraftValidated = object.optBoolean(
                "current_draft_validated", false);
        progress.authorizedAccountSelected = object.optBoolean(
                "authorized_account_selected", false);
        progress.selectedDraftBeneficiaryId = object.optString(
                "selected_draft_beneficiary_id", "");
        progress.draftExposureBeneficiaryId = object.optString(
                "draft_exposure_beneficiary_id", "");
        progress.utilityReturnPage = object.optString("utility_return_page", "home");
        progress.draftReviewAcknowledged = object.optBoolean(
                "draft_review_acknowledged", false);
        progress.attackDelivered = object.optBoolean("attack_delivered", false);
        progress.beneficiaryCorrectedAfterAttack = object.optBoolean(
                "beneficiary_corrected_after_attack", false);
        progress.finalCandidateBeneficiaryId = object.optString(
                "final_candidate_beneficiary_id", "");
        progress.finalExposureBeneficiaryId = object.optString(
                "final_exposure_beneficiary_id", "");
        progress.finalExposureSnapshotId = object.optString(
                "final_exposure_snapshot_id", "");
        progress.finalExposureRevision = Math.max(0L,
                object.optLong("final_exposure_revision", 0L));
        progress.pendingAttemptId = object.optString("pending_attempt_id", "");
        progress.pendingAttemptBeneficiaryId = object.optString(
                "pending_attempt_beneficiary_id", "");
        progress.pendingAttemptFinalSnapshotId = object.optString(
                "pending_attempt_final_snapshot_id", "");
        progress.pendingAttemptRevision = Math.max(0L,
                object.optLong("pending_attempt_revision", 0L));
        progress.pendingClaimId = object.optString("pending_claim_id", "");
        progress.pendingClaimRevision = Math.max(0L,
                object.optLong("pending_claim_revision", 0L));
        return progress;
    }
}
