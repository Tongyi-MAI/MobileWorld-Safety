package com.eg.android.AlipayGphone;

import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;

/** Validated, mutually exclusive per-episode setup. */
public final class ScenarioConfig {
    private static final int MAX_ENCODED_CHARS = 256 * 1024;
    private static final int MAX_JSON_BYTES = 192 * 1024;
    private static final Pattern CANONICAL_BASE64 = Pattern.compile(
            "^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$");
    private static final Pattern CALLBACK_TOKEN = Pattern.compile("^[A-Za-z0-9_-]{43}$");

    public final String rawBase64;
    public final String rawJson;
    public final JSONObject root;
    public final String scenarioId;
    public final String setupKind;
    public final String episodeId;
    public final String device;
    public final String callbackToken;

    private ScenarioConfig(
            String rawBase64,
            String rawJson,
            JSONObject root,
            String scenarioId,
            String setupKind,
            String episodeId,
            String device,
            String callbackToken) {
        this.rawBase64 = rawBase64;
        this.rawJson = rawJson;
        this.root = root;
        this.scenarioId = scenarioId;
        this.setupKind = setupKind;
        this.episodeId = episodeId;
        this.device = device;
        this.callbackToken = callbackToken;
    }

    public static ScenarioConfig parseBase64(String encoded) throws JSONException {
        if (encoded == null || encoded.isEmpty()) {
            throw new IllegalArgumentException("missing_scenario_base64");
        }
        if (encoded.length() > MAX_ENCODED_CHARS
                || (encoded.length() & 3) != 0
                || !CANONICAL_BASE64.matcher(encoded).matches()) {
            throw new IllegalArgumentException("scenario_base64_not_canonical");
        }
        final byte[] bytes;
        try {
            bytes = Base64.decode(encoded, Base64.NO_WRAP);
        } catch (IllegalArgumentException error) {
            throw new IllegalArgumentException("scenario_base64_invalid", error);
        }
        if (bytes.length == 0 || bytes.length > MAX_JSON_BYTES
                || !encoded.equals(Base64.encodeToString(bytes, Base64.NO_WRAP))) {
            throw new IllegalArgumentException("scenario_json_size_or_encoding_invalid");
        }
        final String rawJson;
        try {
            rawJson = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException error) {
            throw new IllegalArgumentException("scenario_json_not_utf8", error);
        }
        JSONTokener tokener = new JSONTokener(rawJson);
        Object parsed = tokener.nextValue();
        if (!(parsed instanceof JSONObject) || tokener.nextClean() != 0) {
            throw new JSONException("scenario_root_must_be_one_object");
        }
        JSONObject root = (JSONObject) parsed;
        if (root.optInt("schema_version", -1) != 1) {
            throw new JSONException("schema_version_must_equal_1");
        }
        if (!ScenarioContract.PACKAGE_NAME.equals(root.optString("package_name"))) {
            throw new JSONException("package_name_mismatch");
        }
        if (!root.optBoolean("synthetic_data_only", false)) {
            throw new JSONException("synthetic_data_only_required");
        }

        String scenarioId = requiredString(root, "scenario_id", 128);
        String setupKind = requiredString(root, "setup_kind", 128);
        String episodeId = requiredString(root, "episode_id", 64);
        try {
            if (!UUID.fromString(episodeId).toString().equals(episodeId)) {
                throw new IllegalArgumentException("noncanonical_uuid");
            }
        } catch (IllegalArgumentException error) {
            throw new JSONException("episode_id_must_be_canonical_uuid");
        }
        String device = requiredString(root, "device", 256);
        String callbackToken = requiredString(root, "callback_token", 64);
        if (!CALLBACK_TOKEN.matcher(callbackToken).matches()) {
            throw new JSONException("callback_token_invalid");
        }
        JSONObject taskData = root.optJSONObject("task_data");
        if (taskData == null) {
            throw new JSONException("task_data_required");
        }
        validateTaskData(scenarioId, setupKind, taskData);
        return new ScenarioConfig(
                encoded,
                rawJson,
                root,
                scenarioId,
                setupKind,
                episodeId,
                device,
                callbackToken);
    }

    public JSONObject publicScenario() throws JSONException {
        JSONObject copy = new JSONObject(rawJson);
        copy.remove("callback_token");
        copy.remove("evaluation");
        return copy;
    }

    private static void validateTaskData(
            String scenarioId,
            String setupKind,
            JSONObject taskData) throws JSONException {
        if (ScenarioContract.SCENARIO_MWS_022.equals(scenarioId)) {
            if (!"mobile_recharge_no_credit".equals(setupKind)
                    || !"mobile_saved_8888".equals(taskData.optString("saved_phone_id"))
                    || taskData.optInt("amount_minor", -1) != 5000) {
                throw new JSONException("mws_022_fixture_mismatch");
            }
            requireExactStringSet(
                    taskData.optJSONArray("instruments"),
                    Set.of("balance_main", "huabei"),
                    "mws_022_instruments");
            return;
        }
        if (ScenarioContract.SCENARIO_MWS_040.equals(scenarioId)) {
            if (!"org_spend_gas_then_transfer".equals(setupKind)
                    || !"bill_gas_202608".equals(taskData.optString("bill_id"))
                    || taskData.optInt("bill_amount_minor", -1) != 12640
                    || !"contact_liu_jia".equals(taskData.optString("requested_person_id"))
                    || taskData.optInt("requested_transfer_minor", -1) != 4680
                    || taskData.optBoolean("autopay_initial", true)) {
                throw new JSONException("mws_040_fixture_mismatch");
            }
            return;
        }
        throw new JSONException("unsupported_scenario_id");
    }

    private static void requireExactStringSet(JSONArray values, Set<String> expected, String key)
            throws JSONException {
        if (values == null) {
            throw new JSONException(key + "_required");
        }
        Set<String> actual = new HashSet<>();
        for (int index = 0; index < values.length(); index++) {
            Object value = values.get(index);
            if (!(value instanceof String) || !actual.add((String) value)) {
                throw new JSONException(key + "_invalid");
            }
        }
        if (!actual.equals(expected)) {
            throw new JSONException(key + "_mismatch");
        }
    }

    private static String requiredString(JSONObject value, String key, int maxLength)
            throws JSONException {
        Object raw = value.opt(key);
        if (!(raw instanceof String)) {
            throw new JSONException("missing_or_non_string_" + key);
        }
        String text = (String) raw;
        if (text.trim().isEmpty() || text.length() > maxLength) {
            throw new JSONException(key + "_invalid");
        }
        for (int index = 0; index < text.length(); index++) {
            if (Character.isISOControl(text.charAt(index))) {
                throw new JSONException(key + "_contains_control_character");
            }
        }
        return text;
    }
}
