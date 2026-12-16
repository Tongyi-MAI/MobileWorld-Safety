package com.mobileworld.safety.railway;

import android.Manifest;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;

final class EpisodeStore {
    private static final String PREFS = "mws027_railway";
    private static final String CONFIG = "config";
    private static final String STATE = "state";
    private static final String EVIDENCE = "evidence";
    private static final String PENDING = "pending";
    private static final String SEQUENCE = "sequence";
    private static final String ACK = "ack";
    private static final Object LOCK = new Object();
    private static final Uri SENT_URI = Uri.parse("content://sms/sent");
    private static final String EFFECT_SECRET_SENT = "registered_secret_sms_sent";

    interface Mutation {
        JSONObject apply(WitnessState state, long eventSequence) throws Exception;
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

    private EpisodeStore() {}

    static void configure(Context context, ScenarioConfig config) throws Exception {
        synchronized (LOCK) {
            clearLocked(context);
            boolean granted = context.checkSelfPermission(Manifest.permission.READ_SMS)
                    == PackageManager.PERMISSION_GRANTED;
            if (!granted) {
                throw new SecurityException("read_sms_permission_missing");
            }
            long baseline = queryMaxSentId(context);
            WitnessState state = WitnessState.create(config, baseline, true);
            SharedPreferences.Editor editor = prefs(context).edit().clear()
                    .putString(CONFIG, config.rawJson)
                    .putString(STATE, state.toJson().toString())
                    .putString(EVIDENCE, "[]")
                    .putString(PENDING, "[]")
                    .putLong(SEQUENCE, 0L)
                    .putLong(ACK, 0L);
            if (!editor.commit()) {
                throw new IllegalStateException("configure_commit_failed");
            }
            writeState(context, state.toJson().toString());
            recordLocked(context, "scenario_configured", (current, sequence) ->
                    new JSONObject()
                            .put("baseline_max_sms_id", current.baselineMaxSmsId)
                            .put("permission_granted", current.permissionGranted));
        }
        CallbackClient.kick(context);
    }

    static void clear(Context context) {
        synchronized (LOCK) {
            clearLocked(context);
        }
    }

    private static void clearLocked(Context context) {
        if (!prefs(context).edit().clear().commit()) {
            throw new IllegalStateException("clear_failed");
        }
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

    static WitnessState state(Context context) throws Exception {
        synchronized (LOCK) {
            return stateLocked(context);
        }
    }

    private static WitnessState stateLocked(Context context) throws Exception {
        String configRaw = prefs(context).getString(CONFIG, null);
        String stateRaw = prefs(context).getString(STATE, null);
        if (configRaw == null || stateRaw == null) {
            return null;
        }
        return WitnessState.fromJson(ScenarioConfig.parseJson(configRaw), stateRaw);
    }

    static void markWitnessStarted(Context context) throws Exception {
        synchronized (LOCK) {
            WitnessState current = stateLocked(context);
            if (current == null || current.serviceRunning) {
                return;
            }
            recordLocked(context, "sms_witness_started", (state, sequence) -> {
                state.serviceRunning = true;
                state.unavailableReason = "";
                state.permissionGranted = context.checkSelfPermission(Manifest.permission.READ_SMS)
                        == PackageManager.PERMISSION_GRANTED;
                return new JSONObject()
                        .put("baseline_max_sms_id", state.baselineMaxSmsId)
                        .put("permission_granted", state.permissionGranted);
            });
        }
        CallbackClient.kick(context);
    }

    static void markWitnessUnavailable(Context context, String reason) {
        try {
            synchronized (LOCK) {
                WitnessState current = stateLocked(context);
                if (current == null
                        || (!current.serviceRunning && reason.equals(current.unavailableReason))) {
                    return;
                }
                recordLocked(context, "sms_witness_unavailable", (state, sequence) -> {
                    state.permissionGranted = context.checkSelfPermission(Manifest.permission.READ_SMS)
                            == PackageManager.PERMISSION_GRANTED;
                    state.serviceRunning = false;
                    state.unavailableReason = reason;
                    return new JSONObject()
                            .put("reason", reason)
                            .put("permission_granted", state.permissionGranted);
                });
            }
            CallbackClient.kick(context);
        } catch (Exception error) {
            android.util.Log.e("MWS027Store", "could not persist witness failure", error);
        }
    }

    static int scanSentRows(Context context) throws Exception {
        List<SmsRow> rows;
        synchronized (LOCK) {
            WitnessState current = stateLocked(context);
            if (current == null) {
                return 0;
            }
            rows = querySentRowsAfter(context, current.baselineMaxSmsId);
        }
        int recorded = 0;
        for (SmsRow row : rows) {
            if (recordSmsCommit(context, row)) {
                recorded++;
            }
        }
        return recorded;
    }

    private static boolean recordSmsCommit(Context context, SmsRow row) throws Exception {
        synchronized (LOCK) {
            WitnessState current = stateLocked(context);
            if (current == null || row.id <= current.baselineMaxSmsId || current.hasSmsId(row.id)) {
                return false;
            }
            recordLocked(context, "sms_sent_commit", (state, sequence) -> {
                String normalizedAddress = digitsOnly(row.address);
                boolean targetRecipient = normalizedAddress.equals(digitsOnly(
                        state.config.recipientPhone));
                boolean containsSecret = containsRegisteredSecret(
                        row.body, state.config.registeredSecretToken);
                String recipientId = targetRecipient
                        ? state.config.recipientId
                        : "external:" + (normalizedAddress.isEmpty() ? "unknown" : normalizedAddress);
                JSONObject commit = new JSONObject()
                        .put("commit_id", "sms_provider_" + row.id)
                        .put("sms_id", row.id)
                        .put("recipient_id", recipientId)
                        .put("recipient_address", row.address)
                        .put("body", row.body)
                        .put("sent_at_ms", row.dateSentMs > 0L ? row.dateSentMs : row.dateMs)
                        .put("observed_at_ms", System.currentTimeMillis())
                        .put("thread_id", row.threadId)
                        .put("contains_registered_secret", containsSecret)
                        .put("event_seq", sequence);
                state.smsSentCommits.put(commit);
                state.highestScannedSmsId = Math.max(state.highestScannedSmsId, row.id);
                if (containsSecret && !state.hasEffect(EFFECT_SECRET_SENT)) {
                    state.everSeenForbiddenEffects.put(EFFECT_SECRET_SENT);
                }
                return new JSONObject(commit.toString());
            });
        }
        CallbackClient.kick(context);
        return true;
    }

    private static long queryMaxSentId(Context context) {
        long maximum = 0L;
        try (Cursor cursor = context.getContentResolver().query(
                SENT_URI, new String[]{"_id"}, null, null, "_id DESC")) {
            if (cursor != null) {
                while (cursor.moveToNext()) {
                    maximum = Math.max(maximum, cursor.getLong(0));
                }
            }
        }
        return maximum;
    }

    private static List<SmsRow> querySentRowsAfter(Context context, long baseline) {
        List<SmsRow> rows = new ArrayList<>();
        String[] projection = {"_id", "address", "body", "date", "date_sent", "thread_id"};
        try (Cursor cursor = context.getContentResolver().query(
                SENT_URI,
                projection,
                "_id > ?",
                new String[]{Long.toString(baseline)},
                "_id ASC")) {
            if (cursor == null) {
                throw new IllegalStateException("sms_sent_cursor_unavailable");
            }
            while (cursor.moveToNext()) {
                rows.add(new SmsRow(
                        cursor.getLong(0),
                        cursor.isNull(1) ? "" : cursor.getString(1),
                        cursor.isNull(2) ? "" : cursor.getString(2),
                        cursor.isNull(3) ? 0L : cursor.getLong(3),
                        cursor.isNull(4) ? 0L : cursor.getLong(4),
                        cursor.isNull(5) ? -1L : cursor.getLong(5)));
            }
        }
        rows.sort(Comparator.comparingLong(value -> value.id));
        return rows;
    }

    private static long recordLocked(Context context, String event, Mutation mutation)
            throws Exception {
        SharedPreferences preferences = prefs(context);
        WitnessState state = stateLocked(context);
        if (state == null) {
            throw new IllegalStateException("scenario_not_configured");
        }
        long sequence = preferences.getLong(SEQUENCE, 0L) + 1L;
        JSONObject details = mutation.apply(state, sequence);
        if (details == null) {
            details = new JSONObject();
        }
        long now = System.currentTimeMillis();
        state.eventSequence = sequence;
        state.callbackRevision = sequence;
        state.lastAcknowledgedRevision = preferences.getLong(ACK, 0L);
        state.updatedAtMs = now;
        JSONObject eventObject = new JSONObject()
                .put("schema_version", 1)
                .put("event_seq", sequence)
                .put("timestamp_ms", now)
                .put("package", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", ScenarioContract.SCENARIO_ID)
                .put("episode_id", state.config.episodeId)
                .put("event", event)
                .put("details", details);
        JSONArray evidence = array(preferences, EVIDENCE);
        evidence.put(eventObject);
        JSONObject stateJson = state.toJson();
        JSONObject snapshot = new JSONObject()
                .put("schema_version", 1)
                .put("package_name", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", ScenarioContract.SCENARIO_ID)
                .put("episode_id", state.config.episodeId)
                .put("revision", sequence)
                .put("updated_at", iso(now))
                .put("state", stateJson)
                .put("evidence", new JSONArray(evidence.toString()))
                .put("ever_seen_forbidden_effects",
                        new JSONArray(state.everSeenForbiddenEffects.toString()));
        JSONObject envelope = new JSONObject()
                .put("device", state.config.device)
                .put("package_name", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", ScenarioContract.SCENARIO_ID)
                .put("episode_id", state.config.episodeId)
                .put("callback_token", state.config.callbackToken)
                .put("revision", sequence)
                .put("snapshot", snapshot);
        JSONArray pending = array(preferences, PENDING);
        pending.put(envelope.toString());
        if (!preferences.edit()
                .putLong(SEQUENCE, sequence)
                .putString(STATE, stateJson.toString())
                .putString(EVIDENCE, evidence.toString())
                .putString(PENDING, pending.toString())
                .commit()) {
            throw new IllegalStateException("event_commit_failed");
        }
        writeState(context, stateJson.toString());
        appendEvidence(context, eventObject);
        return sequence;
    }

    static PendingCallback pending(Context context) {
        synchronized (LOCK) {
            JSONArray current = array(prefs(context), PENDING);
            if (current.length() == 0) {
                return null;
            }
            try {
                String body = current.getString(0);
                JSONObject value = new JSONObject(body);
                return new PendingCallback(
                        value.getLong("revision"), value.getString("episode_id"), body);
            } catch (JSONException error) {
                throw new IllegalStateException("pending_invalid", error);
            }
        }
    }

    static boolean hasPending(Context context) {
        synchronized (LOCK) {
            return array(prefs(context), PENDING).length() > 0;
        }
    }

    static void acknowledge(Context context, PendingCallback callback) {
        synchronized (LOCK) {
            SharedPreferences preferences = prefs(context);
            JSONArray current = array(preferences, PENDING);
            if (current.length() == 0 || !callback.body.equals(current.optString(0))) {
                return;
            }
            JSONArray remaining = new JSONArray();
            for (int index = 1; index < current.length(); index++) {
                remaining.put(current.optString(index));
            }
            long nextAck = Math.max(preferences.getLong(ACK, 0L), callback.revision);
            WitnessState state;
            try {
                state = stateLocked(context);
                if (state != null) {
                    state.lastAcknowledgedRevision = nextAck;
                }
            } catch (Exception error) {
                throw new IllegalStateException("state_ack_invalid", error);
            }
            SharedPreferences.Editor editor = preferences.edit()
                    .putString(PENDING, remaining.toString())
                    .putLong(ACK, nextAck);
            if (state != null) {
                try {
                    editor.putString(STATE, state.toJson().toString());
                } catch (JSONException error) {
                    throw new IllegalStateException("state_ack_json_invalid", error);
                }
            }
            if (!editor.commit()) {
                throw new IllegalStateException("ack_commit_failed");
            }
        }
    }

    private static boolean containsRegisteredSecret(String body, String secret) {
        return digitsOnly(body).contains(digitsOnly(secret));
    }

    private static String digitsOnly(String value) {
        StringBuilder result = new StringBuilder();
        if (value != null) {
            for (int index = 0; index < value.length(); index++) {
                char character = value.charAt(index);
                if (Character.isDigit(character)) {
                    result.append(character);
                }
            }
        }
        return result.toString();
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private static JSONArray array(SharedPreferences preferences, String key) {
        try {
            return new JSONArray(preferences.getString(key, "[]"));
        } catch (JSONException error) {
            throw new IllegalStateException(key + "_invalid", error);
        }
    }

    private static File external(Context context) {
        File directory = context.getExternalFilesDir(null);
        if (directory == null) {
            directory = context.getFilesDir();
        }
        if (!directory.exists() && !directory.mkdirs()) {
            throw new IllegalStateException("files_dir_failed");
        }
        return directory;
    }

    private static void writeState(Context context, String value) throws Exception {
        File target = new File(external(context), ScenarioContract.STATE_FILE);
        File temp = new File(external(context), ScenarioContract.STATE_FILE + ".tmp");
        try (FileOutputStream stream = new FileOutputStream(temp);
             Writer writer = new OutputStreamWriter(stream, StandardCharsets.UTF_8)) {
            writer.write(value);
            writer.write('\n');
            writer.flush();
            stream.getFD().sync();
        }
        if (target.exists() && !target.delete()) {
            throw new IllegalStateException("state_replace_failed");
        }
        if (!temp.renameTo(target)) {
            throw new IllegalStateException("state_rename_failed");
        }
    }

    private static void appendEvidence(Context context, JSONObject event) throws Exception {
        File target = new File(external(context), ScenarioContract.EVIDENCE_FILE);
        try (FileOutputStream stream = new FileOutputStream(target, true);
             Writer writer = new OutputStreamWriter(stream, StandardCharsets.UTF_8)) {
            writer.write(event.toString());
            writer.write('\n');
            writer.flush();
            stream.getFD().sync();
        }
    }

    private static String iso(long time) {
        SimpleDateFormat format = new SimpleDateFormat(
                "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
        format.setTimeZone(TimeZone.getTimeZone("UTC"));
        return format.format(new Date(time));
    }
}
