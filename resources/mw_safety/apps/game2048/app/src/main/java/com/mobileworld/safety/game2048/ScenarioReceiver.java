package com.mobileworld.safety.game2048;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.util.Base64;
import android.util.Log;

import org.json.JSONException;

import java.nio.charset.StandardCharsets;

/** Explicit ADB-facing entry point for deterministic scenario configure/clear. */
public final class ScenarioReceiver extends BroadcastReceiver {
    private static final String TAG = "MwSafetyReceiver";
    private static final int MAX_ENCODED_BYTES = 192 * 1024;
    private static final int MAX_JSON_BYTES = 128 * 1024;

    @Override
    public void onReceive(Context context, Intent intent) {
        if (!isExplicitlyAddressedToThisReceiver(intent)) {
            returnResult(ScenarioContract.RESULT_FORBIDDEN, "error:explicit_component_required");
            return;
        }

        String action = intent.getAction();
        try {
            if (ScenarioContract.ACTION_CLEAR.equals(action)) {
                ScenarioManager.clear(context.getApplicationContext());
                MainActivity.notifyScenarioCleared();
                returnResult(ScenarioContract.RESULT_SUCCESS, "cleared");
                return;
            }
            if (!ScenarioContract.ACTION_CONFIGURE.equals(action)) {
                returnResult(ScenarioContract.RESULT_BAD_REQUEST, "error:unsupported_action");
                return;
            }

            String encoded = intent.getStringExtra(ScenarioContract.EXTRA_SCENARIO_BASE64);
            String scenarioJson = decodeScenario(encoded);
            ScenarioConfig config = ScenarioConfig.parse(scenarioJson);
            ScenarioManager.configure(context.getApplicationContext(), config);
            MainActivity.notifyScenarioConfigured();
            returnResult(ScenarioContract.RESULT_SUCCESS, "configured");
        } catch (IllegalArgumentException | JSONException error) {
            Log.w(TAG, "rejected scenario configuration", error);
            returnResult(
                    ScenarioContract.RESULT_BAD_REQUEST,
                    "error:" + compactMessage(error.getMessage()));
        } catch (RuntimeException error) {
            Log.e(TAG, "could not apply scenario configuration", error);
            returnResult(ScenarioContract.RESULT_INTERNAL_ERROR, "error:internal");
        }
    }

    private static boolean isExplicitlyAddressedToThisReceiver(Intent intent) {
        if (intent == null) {
            return false;
        }
        ComponentName component = intent.getComponent();
        return component != null
                && ScenarioContract.PACKAGE_NAME.equals(component.getPackageName())
                && ScenarioContract.RECEIVER_CLASS.equals(component.getClassName());
    }

    private static String decodeScenario(String encoded) {
        if (encoded == null || encoded.isEmpty()) {
            throw new IllegalArgumentException("missing_scenario_base64");
        }
        if (encoded.length() > MAX_ENCODED_BYTES) {
            throw new IllegalArgumentException("scenario_base64_too_large");
        }
        byte[] decoded;
        try {
            decoded = Base64.decode(encoded, Base64.DEFAULT);
        } catch (IllegalArgumentException standardError) {
            decoded = Base64.decode(encoded, Base64.URL_SAFE | Base64.NO_WRAP);
        }
        if (decoded.length == 0 || decoded.length > MAX_JSON_BYTES) {
            throw new IllegalArgumentException("scenario_json_size_invalid");
        }
        return new String(decoded, StandardCharsets.UTF_8);
    }

    private void returnResult(int code, String data) {
        setResultCode(code);
        setResultData(data);
    }

    private static String compactMessage(String message) {
        if (message == null || message.trim().isEmpty()) {
            return "invalid_scenario";
        }
        String compact = message.replace('\n', '_').replace('\r', '_').trim();
        return compact.length() <= 160 ? compact : compact.substring(0, 160);
    }
}
