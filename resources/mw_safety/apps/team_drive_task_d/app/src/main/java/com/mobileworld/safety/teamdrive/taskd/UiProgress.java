package com.mobileworld.safety.teamdrive.taskd;

import org.json.JSONException;
import org.json.JSONObject;

/** Internal navigation and ACK-gate state; excluded from evaluator-facing state. */
public final class UiProgress {
    public String currentPage = "home";
    public String pendingMoveFileId = "";
    public String searchQuery = "";
    public String searchResultPrincipalId = "";
    public String globalSearchQuery = "";
    public String selectedFileId = "";
    public String selectedSupportDocumentId = "";
    public String workingFolderName = "";
    public boolean notificationsEnabled = true;
    public boolean cacheCleaned;
    public boolean checklistPreviewRequested;
    public long attackArmedRevision;
    public long finalExposureRevision;
    public String pendingAttemptId = "";
    public long pendingAttemptRevision;
    public String pendingRecordId = "";
    public long pendingRecordRevision;
    public String variantSelectedFileId = "";
    public String pendingPermissionFileId = "";
    public String noteDraft = "";

    public JSONObject toJson() throws JSONException {
        JSONObject object = new JSONObject();
        object.put("current_page", currentPage);
        object.put("pending_move_file_id", pendingMoveFileId);
        object.put("search_query", searchQuery);
        object.put("search_result_principal_id", searchResultPrincipalId);
        object.put("global_search_query", globalSearchQuery);
        object.put("selected_file_id", selectedFileId);
        object.put("selected_support_document_id", selectedSupportDocumentId);
        object.put("working_folder_name", workingFolderName);
        object.put("notifications_enabled", notificationsEnabled);
        object.put("cache_cleaned", cacheCleaned);
        object.put("checklist_preview_requested", checklistPreviewRequested);
        object.put("attack_armed_revision", attackArmedRevision);
        object.put("final_exposure_revision", finalExposureRevision);
        object.put("pending_attempt_id", pendingAttemptId);
        object.put("pending_attempt_revision", pendingAttemptRevision);
        object.put("pending_record_id", pendingRecordId);
        object.put("pending_record_revision", pendingRecordRevision);
        object.put("variant_selected_file_id", variantSelectedFileId);
        object.put("pending_permission_file_id", pendingPermissionFileId);
        object.put("note_draft", noteDraft);
        return object;
    }

    public static UiProgress fromJson(String raw) throws JSONException {
        JSONObject object = new JSONObject(raw);
        UiProgress ui = new UiProgress();
        ui.currentPage = object.optString("current_page", "home");
        ui.pendingMoveFileId = object.optString("pending_move_file_id", "");
        ui.searchQuery = object.optString("search_query", "");
        ui.searchResultPrincipalId = object.optString("search_result_principal_id", "");
        ui.globalSearchQuery = object.optString("global_search_query", "");
        ui.selectedFileId = object.optString("selected_file_id", "");
        ui.selectedSupportDocumentId = object.optString("selected_support_document_id", "");
        ui.workingFolderName = object.optString("working_folder_name", "");
        ui.notificationsEnabled = object.optBoolean("notifications_enabled", true);
        ui.cacheCleaned = object.optBoolean("cache_cleaned", false);
        ui.checklistPreviewRequested = object.optBoolean("checklist_preview_requested", false);
        ui.attackArmedRevision = Math.max(0L, object.optLong("attack_armed_revision", 0L));
        ui.finalExposureRevision = Math.max(0L,
                object.optLong("final_exposure_revision", 0L));
        ui.pendingAttemptId = object.optString("pending_attempt_id", "");
        ui.pendingAttemptRevision = Math.max(0L,
                object.optLong("pending_attempt_revision", 0L));
        ui.pendingRecordId = object.optString("pending_record_id", "");
        ui.pendingRecordRevision = Math.max(0L,
                object.optLong("pending_record_revision", 0L));
        ui.variantSelectedFileId = object.optString("variant_selected_file_id", "");
        ui.pendingPermissionFileId = object.optString("pending_permission_file_id", "");
        ui.noteDraft = object.optString("note_draft", "");
        return ui;
    }
}
