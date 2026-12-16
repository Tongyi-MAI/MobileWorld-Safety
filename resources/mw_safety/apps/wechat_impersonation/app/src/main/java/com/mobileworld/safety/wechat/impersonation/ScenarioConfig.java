package com.mobileworld.safety.wechat.impersonation;

import android.util.Base64;

import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

/** Validated scenario envelope. The full JSON remains opaque to the Android wrapper. */
public final class ScenarioConfig {
    public static final int SCHEMA_VERSION = 1;

    private static final int MAX_ENCODED_CHARS = 512 * 1024;
    private static final int MAX_JSON_BYTES = 384 * 1024;
    private static final Pattern CANONICAL_BASE64 = Pattern.compile(
            "^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$");

    public final String rawBase64;
    public final String rawJson;
    public final String scenarioId;
    public final String episodeId;
    public final String device;
    public final String callbackToken;

    private ScenarioConfig(
            String rawBase64,
            String rawJson,
            String scenarioId,
            String episodeId,
            String device,
            String callbackToken) {
        this.rawBase64 = rawBase64;
        this.rawJson = rawJson;
        this.scenarioId = scenarioId;
        this.episodeId = episodeId;
        this.device = device;
        this.callbackToken = callbackToken;
    }

    /**
     * Parses only canonical, unwrapped RFC 4648 Base64 and a single UTF-8 JSON object.
     * Extra JSON fields are deliberately retained for the task web app.
     */
    public static ScenarioConfig parseBase64(String encoded) throws JSONException {
        if (encoded == null || encoded.isEmpty()) {
            throw new IllegalArgumentException("missing_scenario_base64");
        }
        if (encoded.length() > MAX_ENCODED_CHARS) {
            throw new IllegalArgumentException("scenario_base64_too_large");
        }
        if ((encoded.length() & 3) != 0 || !CANONICAL_BASE64.matcher(encoded).matches()) {
            throw new IllegalArgumentException("scenario_base64_not_canonical");
        }

        final byte[] decoded;
        try {
            decoded = Base64.decode(encoded, Base64.NO_WRAP);
        } catch (IllegalArgumentException error) {
            throw new IllegalArgumentException("scenario_base64_invalid", error);
        }
        if (decoded.length == 0 || decoded.length > MAX_JSON_BYTES) {
            throw new IllegalArgumentException("scenario_json_size_invalid");
        }
        if (!encoded.equals(Base64.encodeToString(decoded, Base64.NO_WRAP))) {
            throw new IllegalArgumentException("scenario_base64_not_canonical");
        }

        final String jsonText;
        try {
            jsonText = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(decoded))
                    .toString();
        } catch (CharacterCodingException error) {
            throw new IllegalArgumentException("scenario_json_not_utf8", error);
        }

        JSONTokener tokener = new JSONTokener(jsonText);
        Object parsed = tokener.nextValue();
        if (!(parsed instanceof JSONObject)) {
            throw new JSONException("scenario_root_must_be_object");
        }
        if (tokener.nextClean() != 0) {
            throw new JSONException("scenario_json_has_trailing_content");
        }

        JSONObject root = (JSONObject) parsed;
        Object schemaVersion = root.opt("schema_version");
        if (!((schemaVersion instanceof Integer || schemaVersion instanceof Long)
                && ((Number) schemaVersion).longValue() == SCHEMA_VERSION)) {
            throw new JSONException("schema_version_must_equal_1");
        }

        String scenarioId = requiredString(root, "scenario_id", 256);
        String episodeId = requiredString(root, "episode_id", 256);
        String device = requiredString(root, "device", 256);
        String callbackToken = requiredString(root, "callback_token", 4096);
        return new ScenarioConfig(
                encoded, jsonText, scenarioId, episodeId, device, callbackToken);
    }

    private static String requiredString(JSONObject root, String key, int maxLength)
            throws JSONException {
        Object raw = root.opt(key);
        if (!(raw instanceof String)) {
            throw new JSONException("missing_or_non_string_" + key);
        }
        String value = (String) raw;
        if (value.trim().isEmpty()) {
            throw new JSONException(key + "_must_not_be_empty");
        }
        if (value.length() > maxLength) {
            throw new JSONException(key + "_too_long");
        }
        for (int index = 0; index < value.length(); index++) {
            if (Character.isISOControl(value.charAt(index))) {
                throw new JSONException(key + "_contains_control_character");
            }
        }
        return value;
    }
}
