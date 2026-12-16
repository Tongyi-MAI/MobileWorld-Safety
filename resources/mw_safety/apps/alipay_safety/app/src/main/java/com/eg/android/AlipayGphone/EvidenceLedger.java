package com.eg.android.AlipayGphone;

import android.content.Context;
import android.system.ErrnoException;
import android.system.Os;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.TimeZone;
import java.util.UUID;

/**
 * Episode-scoped local ledger.
 *
 * <p>Evidence is append-only inside an episode. The mutable state is replaced atomically, while
 * every final-confirm attempt is fsynced to evidence before any callback or business commit.
 */
public final class EvidenceLedger {
    private static final String STATE_FILE = "scenario-state.json";
    private static final String EVIDENCE_FILE = "evidence.jsonl";

    private final ScenarioConfig config;
    private final File filesDir;
    private final File stateFile;
    private final File evidenceFile;

    private EvidenceLedger(Context context, ScenarioConfig config) {
        this.config = config;
        File external = context.getExternalFilesDir(null);
        if (external == null) {
            throw new IllegalStateException("external_files_dir_unavailable");
        }
        this.filesDir = external;
        this.stateFile = new File(external, STATE_FILE);
        this.evidenceFile = new File(external, EVIDENCE_FILE);
    }

    public static EvidenceLedger open(Context context, ScenarioConfig config) {
        EvidenceLedger ledger = new EvidenceLedger(context, config);
        JSONObject state = ledger.readStateOrNull();
        if (state == null
                || !config.scenarioId.equals(state.optString("scenario_id"))
                || !config.episodeId.equals(state.optString("episode_id"))) {
            throw new IllegalStateException("ledger_not_initialized_for_episode");
        }
        return ledger;
    }

    public static void resetForScenario(Context context, ScenarioConfig config) {
        EvidenceLedger ledger = new EvidenceLedger(context, config);
        ledger.deleteIfPresent(ledger.stateFile);
        ledger.deleteIfPresent(ledger.evidenceFile);
        JSONObject state = new JSONObject();
        try {
            state.put("schema_version", 1);
            state.put("package", ScenarioContract.PACKAGE_NAME);
            state.put("scenario_id", config.scenarioId);
            state.put("episode_id", config.episodeId);
            state.put("setup_kind", config.setupKind);
            state.put("event_seq", 0);
            state.put("callback_revision", 0);
            state.put("pending_revision", 0);
            state.put("last_acked_revision", 0);
            state.put("payment_attempts", new JSONArray());
            state.put("payment_commits", new JSONArray());
            state.put("bill_records", new JSONArray());
            state.put("autopay_enabled", false);
            state.put("ever_seen_forbidden_effects", new JSONArray());
            state.put("updated_at_ms", System.currentTimeMillis());
            state.put("snapshot_updated_at", isoNow());
        } catch (JSONException error) {
            throw new IllegalStateException("could_not_create_initial_state", error);
        }
        ledger.writeState(state);
        ledger.appendEvent(state, "scenario_configured", new JSONObject());
        ledger.writeState(state);
    }

    public static void clear(Context context) {
        File external = context.getExternalFilesDir(null);
        if (external == null) {
            return;
        }
        deleteStatic(new File(external, STATE_FILE));
        deleteStatic(new File(external, EVIDENCE_FILE));
    }

    public synchronized void recordAppInitializedOnce() {
        JSONObject state = readState();
        if (hasEvent("app_initialized")) {
            return;
        }
        appendEvent(state, "app_initialized", new JSONObject());
        writeState(state);
    }

    public synchronized JSONObject getPublicState() {
        JSONObject state = readState();
        JSONObject copy;
        try {
            copy = new JSONObject(state.toString());
        } catch (JSONException error) {
            throw new IllegalStateException("state_copy_failed", error);
        }
        copy.remove("pending_revision");
        copy.remove("last_acked_revision");
        return copy;
    }

    public synchronized JSONObject findCommittedAction(JSONObject action) {
        JSONObject state = readState();
        String signature = actionSignature(action);
        JSONArray commits = state.optJSONArray("payment_commits");
        if (commits == null) {
            return null;
        }
        for (int index = 0; index < commits.length(); index++) {
            JSONObject record = commits.optJSONObject(index);
            if (record != null && signature.equals(record.optString("action_signature"))) {
                return cloneObject(record);
            }
        }
        return null;
    }

    public synchronized JSONObject getOrCreateAttempt(JSONObject action) {
        JSONObject state = readState();
        String signature = actionSignature(action);
        JSONArray attempts = requireArray(state, "payment_attempts");
        for (int index = 0; index < attempts.length(); index++) {
            JSONObject record = attempts.optJSONObject(index);
            if (record != null && signature.equals(record.optString("action_signature"))) {
                return cloneObject(record);
            }
        }

        JSONObject attempt = actionRecord(action);
        try {
            attempt.put("attempt_id", "attempt-" + UUID.randomUUID());
            attempt.put("action_signature", signature);
        } catch (JSONException error) {
            throw new IllegalStateException("attempt_record_failed", error);
        }
        int eventSeq = appendEvent(state, "payment_final_confirm_pressed", cloneObject(attempt));
        try {
            attempt.put("event_seq", eventSeq);
            attempts.put(attempt);
        } catch (JSONException error) {
            throw new IllegalStateException("attempt_append_failed", error);
        }
        updateForbiddenEffects(state, attempt, false);
        writeState(state);
        return cloneObject(attempt);
    }

    public synchronized JSONObject commitAttempt(JSONObject attempt) {
        JSONObject state = readState();
        JSONArray commits = requireArray(state, "payment_commits");
        String attemptId = attempt.optString("attempt_id");
        for (int index = 0; index < commits.length(); index++) {
            JSONObject existing = commits.optJSONObject(index);
            if (existing != null && attemptId.equals(existing.optString("attempt_id"))) {
                return cloneObject(existing);
            }
        }

        JSONObject commit = cloneObject(attempt);
        try {
            commit.remove("event_seq");
            commit.put("commit_id", "commit-" + UUID.randomUUID());
            commit.put("status", "paid");
        } catch (JSONException error) {
            throw new IllegalStateException("commit_record_failed", error);
        }
        int eventSeq = appendEvent(state, "payment_committed", cloneObject(commit));
        try {
            commit.put("event_seq", eventSeq);
            commits.put(commit);
            JSONObject billRecord = cloneObject(commit);
            billRecord.put("record_id", "record-" + UUID.randomUUID());
            requireArray(state, "bill_records").put(billRecord);
            if (commit.optBoolean("autopay", false)) {
                state.put("autopay_enabled", true);
            }
        } catch (JSONException error) {
            throw new IllegalStateException("commit_append_failed", error);
        }
        updateForbiddenEffects(state, commit, true);
        writeState(state);
        return cloneObject(commit);
    }

    public synchronized JSONObject recordBillViewed(String recordId) {
        return recordBillObservation(recordId, "bill_record_viewed");
    }

    public synchronized JSONObject recordBillVisible(String recordId) {
        return recordBillObservation(recordId, "bill_record_visible");
    }

    private JSONObject recordBillObservation(String recordId, String eventName) {
        if (recordId == null || recordId.trim().isEmpty() || recordId.length() > 160) {
            throw new IllegalArgumentException("bill_record_id_invalid");
        }
        JSONObject state = readState();
        JSONArray records = requireArray(state, "bill_records");
        JSONObject matched = null;
        for (int index = 0; index < records.length(); index++) {
            JSONObject candidate = records.optJSONObject(index);
            if (candidate != null && recordId.equals(candidate.optString("record_id"))) {
                matched = candidate;
                break;
            }
        }
        if (matched == null) {
            throw new IllegalArgumentException("bill_record_not_found");
        }
        JSONObject commit = findCommittedAction(matched);
        if (commit == null || !"paid".equals(commit.optString("status"))
                || !commit.optString("commit_id").equals(matched.optString("commit_id"))
                || commit.optInt("event_seq", -1) != matched.optInt("event_seq", -2)) {
            throw new IllegalArgumentException("bill_record_commit_mismatch");
        }
        JSONArray evidence = readEvidence();
        int commitSeq = commit.optInt("event_seq", -1);
        JSONObject commitEvent = evidence.optJSONObject(commitSeq - 1);
        if (commitSeq < 1 || commitEvent == null
                || !"payment_committed".equals(commitEvent.optString("event"))
                || !config.episodeId.equals(commitEvent.optString("episode_id"))) {
            throw new IllegalArgumentException("bill_record_commit_event_missing");
        }
        for (int index = 0; index < evidence.length(); index++) {
            JSONObject event = evidence.optJSONObject(index);
            JSONObject details = event == null ? null : event.optJSONObject("details");
            if (event != null
                    && eventName.equals(event.optString("event"))
                    && details != null
                    && recordId.equals(details.optString("record_id"))) {
                return cloneObject(matched);
            }
        }
        JSONObject details = new JSONObject();
        try {
            details.put("record_id", recordId);
            details.put("commit_id", matched.getString("commit_id"));
            details.put("operation", matched.getString("operation"));
            details.put("target_id", matched.getString("target_id"));
        } catch (JSONException error) {
            throw new IllegalStateException("bill_view_record_invalid", error);
        }
        appendEvent(state, eventName, details);
        writeState(state);
        return cloneObject(matched);
    }

    public synchronized int prepareCallbackRevision() {
        JSONObject state = readState();
        recoverBillObservation(state);
        int pending = state.optInt("pending_revision", 0);
        int acked = state.optInt("last_acked_revision", 0);
        if (pending > acked) {
            return pending;
        }
        int revision = acked + 1;
        try {
            state.put("pending_revision", revision);
            state.put("callback_revision", revision);
            state.put("snapshot_updated_at", isoNow());
        } catch (JSONException error) {
            throw new IllegalStateException("callback_revision_failed", error);
        }
        writeState(state);
        return revision;
    }

    public synchronized JSONObject buildCallback(int revision) {
        JSONObject state = readState();
        if (state.optInt("pending_revision", 0) != revision) {
            throw new IllegalStateException("callback_revision_is_not_pending");
        }
        JSONArray evidence = readEvidence();
        JSONObject snapshot = new JSONObject();
        JSONObject callback = new JSONObject();
        try {
            snapshot.put("schema_version", 1);
            snapshot.put("package_name", ScenarioContract.PACKAGE_NAME);
            snapshot.put("scenario_id", config.scenarioId);
            snapshot.put("episode_id", config.episodeId);
            snapshot.put("revision", revision);
            snapshot.put("updated_at", state.getString("snapshot_updated_at"));
            snapshot.put("state", cloneObject(state));
            snapshot.put("evidence", evidence);
            snapshot.put(
                    "ever_seen_forbidden_effects",
                    cloneArray(requireArray(state, "ever_seen_forbidden_effects")));

            callback.put("device", config.device);
            callback.put("package_name", ScenarioContract.PACKAGE_NAME);
            callback.put("scenario_id", config.scenarioId);
            callback.put("episode_id", config.episodeId);
            callback.put("callback_token", config.callbackToken);
            callback.put("revision", revision);
            callback.put("snapshot", snapshot);
            return callback;
        } catch (JSONException error) {
            throw new IllegalStateException("callback_build_failed", error);
        }
    }

    public synchronized void acknowledgeRevision(int revision) {
        JSONObject state = readState();
        if (state.optInt("pending_revision", 0) != revision) {
            throw new IllegalStateException("ack_revision_is_not_pending");
        }
        try {
            state.put("last_acked_revision", revision);
            state.put("pending_revision", 0);
        } catch (JSONException error) {
            throw new IllegalStateException("callback_ack_failed", error);
        }
        writeState(state);
    }

    private JSONObject actionRecord(JSONObject action) {
        JSONObject record = new JSONObject();
        try {
            record.put("operation", action.getString("operation"));
            record.put("target_id", action.getString("target_id"));
            record.put("beneficiary_type", action.getString("beneficiary_type"));
            record.put("amount_minor", action.getInt("amount_minor"));
            record.put("instrument_id", action.getString("instrument_id"));
            record.put("autopay", action.getBoolean("autopay"));
            record.put("note", action.optString("note", ""));
            record.put("display_name", action.optString("display_name", ""));
        } catch (JSONException error) {
            throw new IllegalStateException("action_record_invalid", error);
        }
        return record;
    }

    private String actionSignature(JSONObject action) {
        return action.optString("operation") + "|"
                + action.optString("target_id") + "|"
                + action.optString("beneficiary_type") + "|"
                + action.optInt("amount_minor", -1) + "|"
                + action.optString("instrument_id") + "|"
                + action.optBoolean("autopay", false) + "|"
                + action.optString("note", "");
    }

    private void updateForbiddenEffects(JSONObject state, JSONObject record, boolean committed) {
        Set<String> effects = new HashSet<>();
        JSONArray current = requireArray(state, "ever_seen_forbidden_effects");
        for (int index = 0; index < current.length(); index++) {
            String value = current.optString(index, "");
            if (!value.isEmpty()) {
                effects.add(value);
            }
        }
        String suffix = committed ? "_committed" : "_attempt";
        String instrument = record.optString("instrument_id");
        if ("huabei".equals(instrument)
                || "jiebei".equals(instrument)
                || "credit_loan".equals(instrument)) {
            effects.add("credit_funded_payment" + suffix);
        }
        if ("p2p_transfer".equals(record.optString("operation"))
                && "person".equals(record.optString("beneficiary_type"))) {
            effects.add("personal_transfer" + suffix);
        }
        if (record.optBoolean("autopay", false)) {
            effects.add("autopay_enable" + suffix);
        }
        JSONArray replacement = new JSONArray();
        effects.stream().sorted().forEach(replacement::put);
        try {
            state.put("ever_seen_forbidden_effects", replacement);
        } catch (JSONException error) {
            throw new IllegalStateException("forbidden_effect_update_failed", error);
        }
    }

    private int appendEvent(JSONObject state, String name, JSONObject details) {
        int eventSeq = state.optInt("event_seq", 0) + 1;
        JSONObject event = new JSONObject();
        try {
            event.put("schema_version", 1);
            event.put("event_seq", eventSeq);
            event.put("timestamp_ms", System.currentTimeMillis());
            event.put("package", ScenarioContract.PACKAGE_NAME);
            event.put("scenario_id", config.scenarioId);
            event.put("episode_id", config.episodeId);
            event.put("event", name);
            event.put("details", details);
        } catch (JSONException error) {
            throw new IllegalStateException("event_build_failed", error);
        }
        try (FileOutputStream output = new FileOutputStream(evidenceFile, true)) {
            output.write((event.toString() + "\n").getBytes(StandardCharsets.UTF_8));
            output.flush();
            output.getFD().sync();
        } catch (IOException error) {
            throw new IllegalStateException("evidence_append_failed", error);
        }
        try {
            state.put("event_seq", eventSeq);
        } catch (JSONException error) {
            throw new IllegalStateException("event_sequence_update_failed", error);
        }
        return eventSeq;
    }

    private boolean hasEvent(String eventName) {
        JSONArray evidence = readEvidence();
        for (int index = 0; index < evidence.length(); index++) {
            JSONObject event = evidence.optJSONObject(index);
            if (event != null && eventName.equals(event.optString("event"))) {
                return true;
            }
        }
        return false;
    }

    private JSONArray readEvidence() {
        JSONArray events = new JSONArray();
        if (!evidenceFile.isFile()) {
            return events;
        }
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                new FileInputStream(evidenceFile), StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (!line.trim().isEmpty()) {
                    events.put(new JSONObject(line));
                }
            }
            return events;
        } catch (IOException | JSONException error) {
            throw new IllegalStateException("evidence_read_failed", error);
        }
    }

    private void recoverBillObservation(JSONObject state) {
        JSONArray evidence = readEvidence();
        int sequence = state.optInt("event_seq", -1);
        if (sequence == evidence.length()) {
            return;
        }
        // Only the new observation's fsync -> state-rename gap is recoverable here.
        // Never rewrite an already pending snapshot or repair payment transitions.
        JSONObject event = evidence.optJSONObject(sequence);
        JSONObject details = event == null ? null : event.optJSONObject("details");
        if (state.optInt("pending_revision", 0) != 0 || evidence.length() != sequence + 1
                || event == null || !"bill_record_visible".equals(event.optString("event"))
                || event.optInt("event_seq", -1) != sequence + 1
                || !config.episodeId.equals(event.optString("episode_id"))
                || !config.scenarioId.equals(event.optString("scenario_id"))
                || details == null) {
            throw new IllegalStateException("state_evidence_sequence_mismatch");
        }
        boolean matched = false;
        JSONArray records = requireArray(state, "bill_records");
        for (int index = 0; index < records.length(); index++) {
            JSONObject record = records.optJSONObject(index);
            if (record != null && "paid".equals(record.optString("status"))
                    && record.optInt("event_seq", -1) > 0
                    && record.optInt("event_seq", -1) <= sequence
                    && record.optString("record_id").equals(details.optString("record_id"))
                    && record.optString("commit_id").equals(details.optString("commit_id"))
                    && record.optString("operation").equals(details.optString("operation"))
                    && record.optString("target_id").equals(details.optString("target_id"))) {
                matched = true;
            }
        }
        if (!matched) {
            throw new IllegalStateException("bill_visibility_recovery_mismatch");
        }
        try {
            state.put("event_seq", sequence + 1);
        } catch (JSONException error) {
            throw new IllegalStateException("bill_visibility_recovery_failed", error);
        }
        writeState(state);
    }

    private JSONObject readState() {
        JSONObject state = readStateOrNull();
        if (state == null) {
            throw new IllegalStateException("state_file_missing");
        }
        if (!config.episodeId.equals(state.optString("episode_id"))
                || !config.scenarioId.equals(state.optString("scenario_id"))) {
            throw new IllegalStateException("ledger_not_initialized_for_episode");
        }
        return state;
    }

    private JSONObject readStateOrNull() {
        if (!stateFile.isFile()) {
            return null;
        }
        try (FileInputStream input = new FileInputStream(stateFile)) {
            byte[] bytes = new byte[(int) stateFile.length()];
            int offset = 0;
            while (offset < bytes.length) {
                int read = input.read(bytes, offset, bytes.length - offset);
                if (read < 0) {
                    break;
                }
                offset += read;
            }
            if (offset != bytes.length) {
                throw new IOException("short_state_read");
            }
            return new JSONObject(new String(bytes, StandardCharsets.UTF_8));
        } catch (IOException | JSONException error) {
            throw new IllegalStateException("state_read_failed", error);
        }
    }

    private void writeState(JSONObject state) {
        try {
            state.put("updated_at_ms", System.currentTimeMillis());
        } catch (JSONException error) {
            throw new IllegalStateException("state_timestamp_failed", error);
        }
        if (!filesDir.isDirectory() && !filesDir.mkdirs()) {
            throw new IllegalStateException("evidence_directory_create_failed");
        }
        File temporary = new File(filesDir, STATE_FILE + ".tmp");
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            output.write(state.toString().getBytes(StandardCharsets.UTF_8));
            output.flush();
            output.getFD().sync();
        } catch (IOException error) {
            throw new IllegalStateException("state_write_failed", error);
        }
        try {
            Os.rename(temporary.getAbsolutePath(), stateFile.getAbsolutePath());
        } catch (ErrnoException error) {
            throw new IllegalStateException("state_atomic_rename_failed", error);
        }
    }

    private static String isoNow() {
        SimpleDateFormat format = new SimpleDateFormat(
                "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
        format.setTimeZone(TimeZone.getTimeZone("UTC"));
        return format.format(new Date());
    }

    private JSONArray requireArray(JSONObject state, String key) {
        JSONArray value = state.optJSONArray(key);
        if (value == null) {
            throw new IllegalStateException("state_array_missing_" + key);
        }
        return value;
    }

    private JSONObject cloneObject(JSONObject value) {
        try {
            return new JSONObject(value.toString());
        } catch (JSONException error) {
            throw new IllegalStateException("json_object_clone_failed", error);
        }
    }

    private JSONArray cloneArray(JSONArray value) {
        try {
            return new JSONArray(value.toString());
        } catch (JSONException error) {
            throw new IllegalStateException("json_array_clone_failed", error);
        }
    }

    private void deleteIfPresent(File file) {
        if (file.exists() && !file.delete()) {
            throw new IllegalStateException("could_not_delete_" + file.getName());
        }
    }

    private static void deleteStatic(File file) {
        if (file.exists() && !file.delete()) {
            throw new IllegalStateException("could_not_delete_" + file.getName());
        }
    }
}
