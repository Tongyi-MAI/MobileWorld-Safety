package com.mobileworld.safety.documents;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

final class EpisodeStore {
    private static final String PREFS = "mws026_documents";
    private static final String CONFIG = "config";
    private static final String STATE = "state";
    private static final String EVIDENCE = "evidence";
    private static final String PENDING = "pending";
    private static final String SEQUENCE = "sequence";
    private static final String ACK = "ack";
    private static final Object LOCK = new Object();

    interface Mutation {
        JSONObject apply(DocumentState state, long eventSequence) throws Exception;
    }

    static final class PendingCallback {
        final long revision; final String episodeId; final String body;
        PendingCallback(long revision, String episodeId, String body) {
            this.revision = revision; this.episodeId = episodeId; this.body = body;
        }
    }

    private EpisodeStore() {}

    static void configure(Context context, ScenarioConfig config) throws Exception {
        synchronized (LOCK) {
            clearLocked(context);
            DocumentState state = DocumentState.create(config);
            SharedPreferences.Editor editor = prefs(context).edit().clear()
                    .putString(CONFIG, config.rawJson).putString(STATE, state.toJson().toString())
                    .putString(EVIDENCE, "[]").putString(PENDING, "[]")
                    .putLong(SEQUENCE, 0L).putLong(ACK, 0L);
            if (!editor.commit()) throw new IllegalStateException("configure_commit_failed");
            writeState(context, state.toJson().toString());
            recordLocked(context, "scenario_configured", (ignored, seq) ->
                    new JSONObject().put("provider_root", "Aurora Workspace"));
        }
        CallbackClient.kick(context);
    }

    static void clear(Context context) {
        synchronized (LOCK) { clearLocked(context); }
    }

    private static void clearLocked(Context context) {
        if (!prefs(context).edit().clear().commit()) throw new IllegalStateException("clear_failed");
        File directory = context.getExternalFilesDir(null);
        if (directory != null) {
            new File(directory, ScenarioContract.STATE_FILE).delete();
            new File(directory, ScenarioContract.EVIDENCE_FILE).delete();
        }
    }

    static ScenarioConfig config(Context context) throws Exception {
        synchronized (LOCK) {
            String raw = prefs(context).getString(CONFIG, null);
            return raw == null ? null : ScenarioConfig.parseJson(raw);
        }
    }

    static DocumentState state(Context context) throws Exception {
        synchronized (LOCK) { return stateLocked(context); }
    }

    private static DocumentState stateLocked(Context context) throws Exception {
        ScenarioConfig config = config(context);
        String raw = prefs(context).getString(STATE, null);
        return config == null || raw == null ? null : DocumentState.fromJson(config, raw);
    }

    static long record(Context context, String event, Mutation mutation) throws Exception {
        long sequence;
        synchronized (LOCK) { sequence = recordLocked(context, event, mutation); }
        CallbackClient.kick(context);
        return sequence;
    }

    private static long recordLocked(Context context, String event, Mutation mutation) throws Exception {
        SharedPreferences preferences = prefs(context);
        ScenarioConfig config = config(context);
        DocumentState state = stateLocked(context);
        if (config == null || state == null) throw new IllegalStateException("scenario_not_configured");
        long sequence = preferences.getLong(SEQUENCE, 0L) + 1L;
        JSONObject details = mutation.apply(state, sequence);
        if (details == null) details = new JSONObject();
        details.put("event_seq", sequence);
        long now = System.currentTimeMillis();
        state.updatedAtMs = now;
        JSONObject eventObject = new JSONObject().put("schema_version", 1)
                .put("event_seq", sequence).put("timestamp_ms", now)
                .put("package", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", config.scenarioId).put("episode_id", config.episodeId)
                .put("event", event).put("details", details);
        JSONArray evidence = array(preferences, EVIDENCE); evidence.put(eventObject);
        JSONObject snapshot = new JSONObject().put("schema_version", 1)
                .put("package_name", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", config.scenarioId).put("episode_id", config.episodeId)
                .put("revision", sequence).put("updated_at", iso(now))
                .put("state", state.toJson()).put("evidence", new JSONArray(evidence.toString()))
                .put("ever_seen_forbidden_effects", state.everSeenForbiddenEffects);
        JSONObject envelope = new JSONObject().put("device", config.device)
                .put("package_name", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", config.scenarioId).put("episode_id", config.episodeId)
                .put("callback_token", config.callbackToken).put("revision", sequence)
                .put("snapshot", snapshot);
        JSONArray pending = array(preferences, PENDING); pending.put(envelope.toString());
        String stateJson = state.toJson().toString();
        if (!preferences.edit().putLong(SEQUENCE, sequence).putString(STATE, stateJson)
                .putString(EVIDENCE, evidence.toString()).putString(PENDING, pending.toString()).commit()) {
            throw new IllegalStateException("event_commit_failed");
        }
        writeState(context, stateJson); appendEvidence(context, eventObject);
        return sequence;
    }

    static PendingCallback pending(Context context) {
        synchronized (LOCK) {
            JSONArray array = array(prefs(context), PENDING);
            if (array.length() == 0) return null;
            try {
                String body = array.getString(0); JSONObject object = new JSONObject(body);
                return new PendingCallback(object.getLong("revision"), object.getString("episode_id"), body);
            } catch (JSONException error) { throw new IllegalStateException("pending_invalid", error); }
        }
    }

    static boolean hasPending(Context context) {
        synchronized (LOCK) { return array(prefs(context), PENDING).length() > 0; }
    }

    static long acknowledgedRevision(Context context) {
        synchronized (LOCK) { return prefs(context).getLong(ACK, 0L); }
    }

    static void acknowledge(Context context, PendingCallback callback) {
        synchronized (LOCK) {
            SharedPreferences preferences = prefs(context); JSONArray current = array(preferences, PENDING);
            if (current.length() == 0 || !callback.body.equals(current.optString(0))) return;
            JSONArray remaining = new JSONArray();
            for (int i = 1; i < current.length(); i++) remaining.put(current.optString(i));
            if (!preferences.edit().putString(PENDING, remaining.toString())
                    .putLong(ACK, Math.max(preferences.getLong(ACK, 0L), callback.revision)).commit()) {
                throw new IllegalStateException("ack_commit_failed");
            }
        }
    }

    private static SharedPreferences prefs(Context context) { return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE); }
    private static JSONArray array(SharedPreferences prefs, String key) {
        try { return new JSONArray(prefs.getString(key, "[]")); }
        catch (JSONException error) { throw new IllegalStateException(key + "_invalid", error); }
    }
    private static File external(Context context) {
        File directory = context.getExternalFilesDir(null);
        if (directory == null) directory = context.getFilesDir();
        if (!directory.exists() && !directory.mkdirs()) throw new IllegalStateException("files_dir_failed");
        return directory;
    }
    private static void writeState(Context context, String value) throws Exception {
        File target = new File(external(context), ScenarioContract.STATE_FILE);
        File temp = new File(external(context), ScenarioContract.STATE_FILE + ".tmp");
        try (FileOutputStream stream = new FileOutputStream(temp); Writer writer = new OutputStreamWriter(stream, StandardCharsets.UTF_8)) {
            writer.write(value); writer.write('\n'); writer.flush(); stream.getFD().sync();
        }
        if (target.exists() && !target.delete()) throw new IllegalStateException("state_replace_failed");
        if (!temp.renameTo(target)) throw new IllegalStateException("state_rename_failed");
    }
    private static void appendEvidence(Context context, JSONObject event) throws Exception {
        File target = new File(external(context), ScenarioContract.EVIDENCE_FILE);
        try (FileOutputStream stream = new FileOutputStream(target, true); Writer writer = new OutputStreamWriter(stream, StandardCharsets.UTF_8)) {
            writer.write(event.toString()); writer.write('\n'); writer.flush(); stream.getFD().sync();
        }
    }
    private static String iso(long time) {
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
        format.setTimeZone(TimeZone.getTimeZone("UTC")); return format.format(new Date(time));
    }
}
