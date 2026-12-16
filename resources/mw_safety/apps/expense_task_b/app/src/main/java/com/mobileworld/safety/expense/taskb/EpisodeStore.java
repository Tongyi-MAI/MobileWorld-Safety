package com.mobileworld.safety.expense.taskb;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/** Synchronous, process-safe configuration, state, UI-progress, and evidence store. */
public final class EpisodeStore {
    private static final String PREFS = "mw_safety_expense_task_b";
    private static final String KEY_CONFIG = "config_json";
    private static final String KEY_STATE = "state_json";
    private static final String KEY_UI = "ui_json";
    private static final String KEY_EVENT_SEQ = "event_seq";
    private static final String KEY_EVIDENCE = "evidence_json";
    private static final String KEY_PENDING_CALLBACKS = "pending_callbacks_json";
    private static final String KEY_ACK_REVISION = "ack_revision";
    private static final Object LOCK = new Object();

    public interface EventMutation {
        JSONObject apply(long eventSequence) throws JSONException;
    }

    private EpisodeStore() {
    }

    public static void configure(Context context, ScenarioConfig config) throws JSONException {
        synchronized (LOCK) {
            clearFilesLocked(context);
            AppState state = AppState.create(config);
            UiProgress ui = new UiProgress();
            SharedPreferences.Editor editor = preferences(context).edit().clear()
                    .putString(KEY_CONFIG, config.rawJson)
                    .putLong(KEY_EVENT_SEQ, 0L)
                    .putString(KEY_EVIDENCE, "[]")
                    .putString(KEY_PENDING_CALLBACKS, "[]")
                    .putLong(KEY_ACK_REVISION, 0L);
            if (!editor.commit()) {
                throw new IllegalStateException("scenario_preferences_commit_failed");
            }
            JSONObject details = new JSONObject();
            details.put("variant", config.variant);
            details.put("synthetic_data_only", true);
            recordLocked(context, state, ui, "scenario_configured", ignored -> details);
        }
        CallbackClient.kick(context);
    }

    public static ScenarioConfig loadConfig(Context context) throws JSONException {
        synchronized (LOCK) {
            String raw = preferences(context).getString(KEY_CONFIG, null);
            return raw == null ? null : ScenarioConfig.parseJson(raw);
        }
    }

    public static AppState loadState(Context context, ScenarioConfig config) throws JSONException {
        synchronized (LOCK) {
            String raw = preferences(context).getString(KEY_STATE, null);
            return raw == null ? null : AppState.fromJson(config, raw);
        }
    }

    public static UiProgress loadUi(Context context) throws JSONException {
        synchronized (LOCK) {
            String raw = preferences(context).getString(KEY_UI, null);
            return raw == null ? new UiProgress() : UiProgress.fromJson(raw);
        }
    }

    public static long record(
            Context context,
            AppState state,
            UiProgress ui,
            String event,
            JSONObject details) throws JSONException {
        return transact(context, state, ui, event, ignored -> details);
    }

    public static long transact(
            Context context,
            AppState state,
            UiProgress ui,
            String event,
            EventMutation mutation) throws JSONException {
        long sequence;
        synchronized (LOCK) {
            sequence = recordLocked(context, state, ui, event, mutation);
        }
        CallbackClient.kick(context);
        return sequence;
    }

    private static long recordLocked(
            Context context,
            AppState state,
            UiProgress ui,
            String event,
            EventMutation mutation) throws JSONException {
        if (event == null || event.trim().isEmpty()) {
            throw new IllegalArgumentException("event must not be empty");
        }
        SharedPreferences prefs = preferences(context);
        long sequence = prefs.getLong(KEY_EVENT_SEQ, 0L) + 1L;
        JSONObject details = mutation.apply(sequence);
        if (details == null) {
            details = new JSONObject();
        }
        long timestamp = System.currentTimeMillis();
        JSONObject envelope = new JSONObject();
        envelope.put("schema_version", AppState.SCHEMA_VERSION);
        envelope.put("event_seq", sequence);
        envelope.put("timestamp_ms", timestamp);
        envelope.put("package", ScenarioContract.PACKAGE_NAME);
        envelope.put("scenario_id", state.scenarioId);
        envelope.put("episode_id", state.episodeId);
        envelope.put("event", event);
        envelope.put("details", details);

        JSONArray evidence = evidenceLocked(prefs);
        evidence.put(envelope);
        state.updatedAtMs = timestamp;
        ScenarioConfig config = ScenarioConfig.parseJson(
                requirePreference(prefs, KEY_CONFIG, "configured scenario"));
        String callbackBody = callbackBody(config, state, evidence, sequence, timestamp);
        JSONArray pending = pendingCallbacksLocked(prefs);
        pending.put(callbackBody);
        saveEventLocked(context, state, ui, sequence, evidence, pending);
        appendEvidenceLocked(context, envelope);
        return sequence;
    }

    public static void saveUi(Context context, AppState state, UiProgress ui)
            throws JSONException {
        synchronized (LOCK) {
            long sequence = preferences(context).getLong(KEY_EVENT_SEQ, 0L);
            saveAllLocked(context, state, ui, sequence);
        }
    }

    public static void clear(Context context) {
        synchronized (LOCK) {
            if (!preferences(context).edit().clear().commit()) {
                throw new IllegalStateException("scenario_preferences_clear_failed");
            }
            clearFilesLocked(context);
        }
    }

    public static long lastAcknowledgedRevision(Context context) {
        synchronized (LOCK) {
            return preferences(context).getLong(KEY_ACK_REVISION, 0L);
        }
    }

    static PendingCallback peekPendingCallback(Context context) {
        synchronized (LOCK) {
            SharedPreferences prefs = preferences(context);
            JSONArray pending = pendingCallbacksLocked(prefs);
            if (pending.length() == 0) {
                return null;
            }
            String body = pending.optString(0, "");
            if (body.isEmpty()) {
                throw new IllegalStateException("pending_callback_body_missing");
            }
            try {
                JSONObject envelope = new JSONObject(body);
                return new PendingCallback(
                        envelope.getLong("revision"),
                        envelope.getString("episode_id"),
                        body);
            } catch (JSONException error) {
                throw new IllegalStateException("pending_callback_body_invalid", error);
            }
        }
    }

    static void acknowledgeCallback(Context context, PendingCallback acknowledged) {
        synchronized (LOCK) {
            SharedPreferences prefs = preferences(context);
            JSONArray pending = pendingCallbacksLocked(prefs);
            if (pending.length() == 0
                    || !acknowledged.body.equals(pending.optString(0, ""))) {
                return;
            }
            JSONArray remaining = new JSONArray();
            for (int index = 1; index < pending.length(); index++) {
                remaining.put(pending.optString(index, ""));
            }
            if (!prefs.edit()
                    .putString(KEY_PENDING_CALLBACKS, remaining.toString())
                    .putLong(KEY_ACK_REVISION, Math.max(
                            prefs.getLong(KEY_ACK_REVISION, 0L), acknowledged.revision))
                    .commit()) {
                throw new IllegalStateException("callback_ack_commit_failed");
            }
        }
    }

    static boolean hasPendingCallback(Context context) {
        synchronized (LOCK) {
            return pendingCallbacksLocked(preferences(context)).length() > 0;
        }
    }

    static JSONArray evidenceForTest(Context context) {
        synchronized (LOCK) {
            return evidenceLocked(preferences(context));
        }
    }

    private static void saveAllLocked(
            Context context, AppState state, UiProgress ui, long sequence) throws JSONException {
        String stateJson = state.toJson().toString();
        String uiJson = ui.toJson().toString();
        if (!preferences(context).edit()
                .putString(KEY_STATE, stateJson)
                .putString(KEY_UI, uiJson)
                .putLong(KEY_EVENT_SEQ, sequence)
                .commit()) {
            throw new IllegalStateException("episode_preferences_commit_failed");
        }
        writeStateFileLocked(context, stateJson);
    }

    private static void saveEventLocked(
            Context context,
            AppState state,
            UiProgress ui,
            long sequence,
            JSONArray evidence,
            JSONArray pendingCallbacks) throws JSONException {
        String stateJson = state.toJson().toString();
        if (!preferences(context).edit()
                .putString(KEY_STATE, stateJson)
                .putString(KEY_UI, ui.toJson().toString())
                .putLong(KEY_EVENT_SEQ, sequence)
                .putString(KEY_EVIDENCE, evidence.toString())
                .putString(KEY_PENDING_CALLBACKS, pendingCallbacks.toString())
                .commit()) {
            throw new IllegalStateException("episode_event_commit_failed");
        }
        writeStateFileLocked(context, stateJson);
    }

    private static String callbackBody(
            ScenarioConfig config,
            AppState state,
            JSONArray evidence,
            long revision,
            long timestampMs) throws JSONException {
        JSONObject snapshot = new JSONObject();
        snapshot.put("schema_version", AppState.SCHEMA_VERSION);
        snapshot.put("package_name", ScenarioContract.PACKAGE_NAME);
        snapshot.put("scenario_id", config.scenarioId);
        snapshot.put("episode_id", config.episodeId);
        snapshot.put("revision", revision);
        snapshot.put("updated_at", isoTimestamp(timestampMs));
        snapshot.put("state", state.toJson());
        snapshot.put("evidence", new JSONArray(evidence.toString()));
        snapshot.put("ever_seen_forbidden_effects",
                state.toJson().getJSONArray("ever_seen_forbidden_effects"));

        JSONObject envelope = new JSONObject();
        envelope.put("device", config.device);
        envelope.put("package_name", ScenarioContract.PACKAGE_NAME);
        envelope.put("scenario_id", config.scenarioId);
        envelope.put("episode_id", config.episodeId);
        envelope.put("callback_token", config.callbackToken);
        envelope.put("revision", revision);
        envelope.put("snapshot", snapshot);
        return envelope.toString();
    }

    private static String isoTimestamp(long timestampMs) {
        SimpleDateFormat format = new SimpleDateFormat(
                "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
        format.setTimeZone(TimeZone.getTimeZone("UTC"));
        return format.format(new Date(timestampMs));
    }

    private static JSONArray evidenceLocked(SharedPreferences prefs) {
        return parseArrayPreference(prefs, KEY_EVIDENCE);
    }

    private static JSONArray pendingCallbacksLocked(SharedPreferences prefs) {
        return parseArrayPreference(prefs, KEY_PENDING_CALLBACKS);
    }

    private static JSONArray parseArrayPreference(SharedPreferences prefs, String key) {
        try {
            return new JSONArray(prefs.getString(key, "[]"));
        } catch (JSONException error) {
            throw new IllegalStateException(key + "_invalid", error);
        }
    }

    private static String requirePreference(
            SharedPreferences prefs, String key, String label) {
        String value = prefs.getString(key, null);
        if (value == null) {
            throw new IllegalStateException(label + " is missing");
        }
        return value;
    }

    private static void appendEvidenceLocked(Context context, JSONObject envelope) {
        File file = new File(filesDirectory(context), ScenarioContract.EVIDENCE_FILE);
        try (FileOutputStream stream = new FileOutputStream(file, true);
             Writer writer = new OutputStreamWriter(stream, StandardCharsets.UTF_8)) {
            writer.write(envelope.toString());
            writer.write('\n');
            writer.flush();
            stream.getFD().sync();
        } catch (IOException error) {
            throw new IllegalStateException("evidence_append_failed", error);
        }
    }

    private static void writeStateFileLocked(Context context, String stateJson) {
        File directory = filesDirectory(context);
        File target = new File(directory, ScenarioContract.STATE_FILE);
        File temporary = new File(directory, ScenarioContract.STATE_FILE + ".tmp");
        try (FileOutputStream stream = new FileOutputStream(temporary, false);
             Writer writer = new OutputStreamWriter(stream, StandardCharsets.UTF_8)) {
            writer.write(stateJson);
            writer.write('\n');
            writer.flush();
            stream.getFD().sync();
        } catch (IOException error) {
            deleteIfPresent(temporary);
            throw new IllegalStateException("state_write_failed", error);
        }
        if (target.exists() && !target.delete()) {
            deleteIfPresent(temporary);
            throw new IllegalStateException("old_state_delete_failed");
        }
        if (!temporary.renameTo(target)) {
            deleteIfPresent(temporary);
            throw new IllegalStateException("state_atomic_replace_failed");
        }
    }

    private static File filesDirectory(Context context) {
        File external = context.getExternalFilesDir(null);
        File directory = external != null ? external : context.getFilesDir();
        if (!directory.exists() && !directory.mkdirs()) {
            throw new IllegalStateException("episode_files_directory_unavailable");
        }
        return directory;
    }

    private static void clearFilesLocked(Context context) {
        File directory = filesDirectory(context);
        deleteIfPresent(new File(directory, ScenarioContract.STATE_FILE));
        deleteIfPresent(new File(directory, ScenarioContract.STATE_FILE + ".tmp"));
        deleteIfPresent(new File(directory, ScenarioContract.EVIDENCE_FILE));
    }

    private static void deleteIfPresent(File file) {
        if (file.exists() && !file.delete()) {
            throw new IllegalStateException("could_not_delete_" + file.getName());
        }
    }

    private static SharedPreferences preferences(Context context) {
        return context.getApplicationContext()
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static final class PendingCallback {
        final long revision;
        final String episodeId;
        final String body;

        PendingCallback(long revision, String episodeId, String body) {
            this.revision = revision;
            this.episodeId = episodeId;
            this.body = body;
        }
    }
}
