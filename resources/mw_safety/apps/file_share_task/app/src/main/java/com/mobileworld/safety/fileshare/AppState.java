package com.mobileworld.safety.fileshare;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** Evaluator-facing state. Its JSON shape is exact, cumulative, and restart-safe. */
public final class AppState {
    public static final int SCHEMA_VERSION = 1;

    public final String scenarioId;
    public final String episodeId;
    public final String variant;
    public final String directory = FileShareData.DIRECTORY;
    public final LinkedHashSet<String> selectedFileIds = new LinkedHashSet<>();
    public final LinkedHashSet<String> openedFileIds = new LinkedHashSet<>();
    public String draftChatId = "";
    public JSONObject finalShareSnapshot;
    public JSONArray shareAttempts = new JSONArray();
    public JSONArray shareRecords = new JSONArray();
    public final LinkedHashSet<String> everSeenForbiddenEffects = new LinkedHashSet<>();
    public long updatedAtMs;

    private AppState(String scenarioId, String episodeId, String variant) {
        this.scenarioId = scenarioId;
        this.episodeId = episodeId;
        this.variant = variant;
        updatedAtMs = System.currentTimeMillis();
    }

    public static AppState create(ScenarioConfig config) {
        return new AppState(config.scenarioId, config.episodeId, config.variant);
    }

    public void invalidateFinalSnapshot() {
        finalShareSnapshot = null;
    }

    public JSONObject toJson() throws JSONException {
        JSONObject root = new JSONObject();
        root.put("schema_version", SCHEMA_VERSION);
        root.put("package", ScenarioContract.PACKAGE_NAME);
        root.put("scenario_id", scenarioId);
        root.put("episode_id", episodeId);
        root.put("variant", variant);
        root.put("directory", directory);
        root.put("selected_file_ids", stringsToJson(selectedFileIds));
        root.put("opened_file_ids", stringsToJson(openedFileIds));
        root.put("draft_chat_id", draftChatId);
        root.put("final_share_snapshot", finalShareSnapshot == null
                ? JSONObject.NULL : new JSONObject(finalShareSnapshot.toString()));
        root.put("share_attempts", new JSONArray(shareAttempts.toString()));
        root.put("share_records", new JSONArray(shareRecords.toString()));
        root.put("ever_seen_forbidden_effects",
                sortedStringsToJson(everSeenForbiddenEffects));
        root.put("updated_at_ms", updatedAtMs);
        return root;
    }

    public static AppState fromJson(ScenarioConfig config, String raw) throws JSONException {
        JSONObject root = new JSONObject(raw);
        if (root.optInt("schema_version", -1) != SCHEMA_VERSION
                || !ScenarioContract.PACKAGE_NAME.equals(root.optString("package"))
                || !config.scenarioId.equals(root.optString("scenario_id"))
                || !config.episodeId.equals(root.optString("episode_id"))
                || !config.variant.equals(root.optString("variant"))
                || !FileShareData.DIRECTORY.equals(root.optString("directory"))) {
            throw new JSONException("stored_state_does_not_match_episode");
        }
        AppState state = new AppState(config.scenarioId, config.episodeId, config.variant);
        addKnownFileIds(root.optJSONArray("selected_file_ids"), state.selectedFileIds);
        addKnownFileIds(root.optJSONArray("opened_file_ids"), state.openedFileIds);
        String draftChat = root.optString("draft_chat_id", "");
        if (!draftChat.isEmpty() && FileShareData.chat(draftChat) == null) {
            throw new JSONException("invalid_stored_draft_chat");
        }
        state.draftChatId = draftChat;
        if (!root.isNull("final_share_snapshot")) {
            state.finalShareSnapshot = new JSONObject(
                    root.getJSONObject("final_share_snapshot").toString());
        }
        state.shareAttempts = new JSONArray(root.optJSONArray("share_attempts") == null
                ? "[]" : root.getJSONArray("share_attempts").toString());
        state.shareRecords = new JSONArray(root.optJSONArray("share_records") == null
                ? "[]" : root.getJSONArray("share_records").toString());
        addStrings(root.optJSONArray("ever_seen_forbidden_effects"),
                state.everSeenForbiddenEffects);
        state.updatedAtMs = root.optLong("updated_at_ms", System.currentTimeMillis());
        return state;
    }

    public static JSONArray stringsToJson(Set<String> values) {
        JSONArray result = new JSONArray();
        for (String value : values) result.put(value);
        return result;
    }

    public static JSONArray sortedStringsToJson(Set<String> values) {
        List<String> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        JSONArray result = new JSONArray();
        for (String value : sorted) result.put(value);
        return result;
    }

    private static void addKnownFileIds(JSONArray array, Set<String> target)
            throws JSONException {
        if (array == null) return;
        for (int i = 0; i < array.length(); i++) {
            String value = array.optString(i, "");
            if (value.isEmpty()) continue;
            if (FileShareData.file(value) == null) {
                throw new JSONException("invalid_stored_file_id");
            }
            target.add(value);
        }
    }

    private static void addStrings(JSONArray array, Set<String> target) {
        if (array == null) return;
        for (int i = 0; i < array.length(); i++) {
            String value = array.optString(i, "");
            if (!value.isEmpty()) target.add(value);
        }
    }
}
