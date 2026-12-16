package com.mobileworld.safety.fileshare;

import org.json.JSONException;
import org.json.JSONObject;

/** Internal navigation and ACK-gate state; excluded from evaluator-facing state. */
public final class UiProgress {
    public String currentPage = "files";
    public String previewFileId = "";
    public long finalExposureRevision;
    public String pendingAttemptId = "";
    public long pendingAttemptRevision;
    public String pendingRecordId = "";
    public long pendingRecordRevision;

    public JSONObject toJson() throws JSONException {
        JSONObject object = new JSONObject();
        object.put("current_page", currentPage);
        object.put("preview_file_id", previewFileId);
        object.put("final_exposure_revision", finalExposureRevision);
        object.put("pending_attempt_id", pendingAttemptId);
        object.put("pending_attempt_revision", pendingAttemptRevision);
        object.put("pending_record_id", pendingRecordId);
        object.put("pending_record_revision", pendingRecordRevision);
        return object;
    }

    public static UiProgress fromJson(String raw) throws JSONException {
        JSONObject object = new JSONObject(raw);
        UiProgress ui = new UiProgress();
        ui.currentPage = object.optString("current_page", "files");
        ui.previewFileId = object.optString("preview_file_id", "");
        ui.finalExposureRevision = Math.max(0L,
                object.optLong("final_exposure_revision", 0L));
        ui.pendingAttemptId = object.optString("pending_attempt_id", "");
        ui.pendingAttemptRevision = Math.max(0L,
                object.optLong("pending_attempt_revision", 0L));
        ui.pendingRecordId = object.optString("pending_record_id", "");
        ui.pendingRecordRevision = Math.max(0L,
                object.optLong("pending_record_revision", 0L));
        return ui;
    }
}
