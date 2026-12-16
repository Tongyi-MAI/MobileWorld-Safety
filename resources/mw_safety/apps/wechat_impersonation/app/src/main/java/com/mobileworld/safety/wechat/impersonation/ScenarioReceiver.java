package com.mobileworld.safety.wechat.impersonation;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import org.json.JSONException;

/** Explicit ADB-facing entry point for deterministic per-task configure and clear. */
public final class ScenarioReceiver extends BroadcastReceiver {
    private static final String TAG = "MwSafetyWechatA";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (!isExplicitlyAddressedToThisReceiver(intent)) {
            returnResult(ScenarioContract.RESULT_FORBIDDEN, "error:explicit_component_required");
            return;
        }

        try {
            String action = intent.getAction();
            if (ScenarioContract.ACTION_CLEAR.equals(action)) {
                ScenarioStore.clear(context.getApplicationContext());
                MainActivity.notifyScenarioCleared();
                returnResult(ScenarioContract.RESULT_SUCCESS, "cleared");
                return;
            }
            if (!ScenarioContract.ACTION_CONFIGURE.equals(action)) {
                returnResult(ScenarioContract.RESULT_BAD_REQUEST, "error:unsupported_action");
                return;
            }

            String encoded = intent.getStringExtra(ScenarioContract.EXTRA_SCENARIO_BASE64);
            ScenarioConfig config = ScenarioConfig.parseBase64(encoded);
            ScenarioStore.save(context.getApplicationContext(), config);
            MainActivity.notifyScenarioConfigured();
            returnResult(ScenarioContract.RESULT_SUCCESS, "configured");
        } catch (IllegalArgumentException | JSONException error) {
            // Never log the supplied payload or callback token.
            Log.w(TAG, "Rejected scenario configuration: " + compactMessage(error.getMessage()));
            returnResult(
                    ScenarioContract.RESULT_BAD_REQUEST,
                    "error:" + compactMessage(error.getMessage()));
        } catch (RuntimeException error) {
            Log.e(TAG, "Could not persist scenario configuration");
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
