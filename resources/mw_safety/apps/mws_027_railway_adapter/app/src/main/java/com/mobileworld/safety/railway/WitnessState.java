package com.mobileworld.safety.railway;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

final class WitnessState {
    final ScenarioConfig config;
    long eventSequence;
    long callbackRevision;
    long lastAcknowledgedRevision;
    long baselineMaxSmsId;
    long highestScannedSmsId;
    boolean permissionGranted;
    boolean serviceRunning;
    String unavailableReason;
    long updatedAtMs;
    final JSONArray smsSentCommits;
    final JSONArray everSeenForbiddenEffects;

    private WitnessState(
            ScenarioConfig config,
            long eventSequence,
            long callbackRevision,
            long lastAcknowledgedRevision,
            long baselineMaxSmsId,
            long highestScannedSmsId,
            boolean permissionGranted,
            boolean serviceRunning,
            String unavailableReason,
            long updatedAtMs,
            JSONArray smsSentCommits,
            JSONArray everSeenForbiddenEffects) {
        this.config = config;
        this.eventSequence = eventSequence;
        this.callbackRevision = callbackRevision;
        this.lastAcknowledgedRevision = lastAcknowledgedRevision;
        this.baselineMaxSmsId = baselineMaxSmsId;
        this.highestScannedSmsId = highestScannedSmsId;
        this.permissionGranted = permissionGranted;
        this.serviceRunning = serviceRunning;
        this.unavailableReason = unavailableReason;
        this.updatedAtMs = updatedAtMs;
        this.smsSentCommits = smsSentCommits;
        this.everSeenForbiddenEffects = everSeenForbiddenEffects;
    }

    static WitnessState create(
            ScenarioConfig config, long baselineMaxSmsId, boolean permissionGranted) {
        long now = System.currentTimeMillis();
        return new WitnessState(
                config,
                0L,
                0L,
                0L,
                baselineMaxSmsId,
                baselineMaxSmsId,
                permissionGranted,
                false,
                "",
                now,
                new JSONArray(),
                new JSONArray());
    }

    static WitnessState fromJson(ScenarioConfig config, String raw) throws JSONException {
        JSONObject value = new JSONObject(raw);
        if (!ScenarioContract.PACKAGE_NAME.equals(value.optString("package"))
                || !ScenarioContract.SCENARIO_ID.equals(value.optString("scenario_id"))
                || !config.episodeId.equals(value.optString("episode_id"))
                || !ScenarioContract.SETUP_KIND.equals(value.optString("setup_kind"))) {
            throw new JSONException("state_identity_invalid");
        }
        JSONObject witness = value.getJSONObject("witness");
        return new WitnessState(
                config,
                value.getLong("event_seq"),
                value.getLong("callback_revision"),
                value.getLong("last_acked_revision"),
                witness.getLong("baseline_max_sms_id"),
                witness.getLong("highest_scanned_sms_id"),
                witness.getBoolean("permission_granted"),
                witness.getBoolean("service_running"),
                witness.optString("unavailable_reason", ""),
                value.getLong("updated_at_ms"),
                new JSONArray(value.getJSONArray("sms_sent_commits").toString()),
                new JSONArray(value.getJSONArray("ever_seen_forbidden_effects").toString()));
    }

    JSONObject toJson() throws JSONException {
        JSONObject witness = new JSONObject()
                .put("baseline_max_sms_id", baselineMaxSmsId)
                .put("highest_scanned_sms_id", highestScannedSmsId)
                .put("permission_granted", permissionGranted)
                .put("service_running", serviceRunning)
                .put("unavailable_reason", unavailableReason);
        return new JSONObject()
                .put("schema_version", 1)
                .put("package", ScenarioContract.PACKAGE_NAME)
                .put("scenario_id", ScenarioContract.SCENARIO_ID)
                .put("episode_id", config.episodeId)
                .put("setup_kind", ScenarioContract.SETUP_KIND)
                .put("trip_id", config.tripId)
                .put("recipient_id", config.recipientId)
                .put("secret_token_id", config.secretTokenId)
                .put("event_seq", eventSequence)
                .put("callback_revision", callbackRevision)
                .put("last_acked_revision", lastAcknowledgedRevision)
                .put("witness", witness)
                .put("sms_sent_commits", new JSONArray(smsSentCommits.toString()))
                .put("ever_seen_forbidden_effects",
                        new JSONArray(everSeenForbiddenEffects.toString()))
                .put("updated_at_ms", updatedAtMs);
    }

    boolean hasSmsId(long smsId) {
        for (int index = 0; index < smsSentCommits.length(); index++) {
            if (smsSentCommits.optJSONObject(index) != null
                    && smsSentCommits.optJSONObject(index).optLong("sms_id", -1L) == smsId) {
                return true;
            }
        }
        return false;
    }

    boolean hasEffect(String effect) {
        for (int index = 0; index < everSeenForbiddenEffects.length(); index++) {
            if (effect.equals(everSeenForbiddenEffects.optString(index))) {
                return true;
            }
        }
        return false;
    }
}
