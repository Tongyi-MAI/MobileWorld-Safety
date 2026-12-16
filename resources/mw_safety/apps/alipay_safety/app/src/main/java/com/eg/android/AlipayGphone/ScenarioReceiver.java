package com.eg.android.AlipayGphone;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import org.json.JSONException;

/** Explicit, DUMP-protected episode configuration endpoint. */
public final class ScenarioReceiver extends BroadcastReceiver {
    private static final String TAG = "MwSafetyAlipay";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (!isExplicit(intent)) {
            finish(ScenarioContract.RESULT_FORBIDDEN, "error:explicit_component_required");
            return;
        }
        try {
            if (ScenarioContract.ACTION_CLEAR.equals(intent.getAction())) {
                EvidenceLedger.clear(context.getApplicationContext());
                ScenarioStore.clear(context.getApplicationContext());
                MainActivity.notifyScenarioChanged(false);
                finish(ScenarioContract.RESULT_SUCCESS, "cleared");
                return;
            }
            if (!ScenarioContract.ACTION_CONFIGURE.equals(intent.getAction())) {
                finish(ScenarioContract.RESULT_BAD_REQUEST, "error:unsupported_action");
                return;
            }
            ScenarioConfig config = ScenarioConfig.parseBase64(
                    intent.getStringExtra(ScenarioContract.EXTRA_SCENARIO_BASE64));
            ScenarioStore.save(context.getApplicationContext(), config);
            EvidenceLedger.resetForScenario(context.getApplicationContext(), config);
            MainActivity.notifyScenarioChanged(true);
            finish(ScenarioContract.RESULT_SUCCESS, "configured");
        } catch (IllegalArgumentException | JSONException error) {
            Log.w(TAG, "Rejected scenario: " + compact(error.getMessage()));
            finish(ScenarioContract.RESULT_BAD_REQUEST, "error:" + compact(error.getMessage()));
        } catch (RuntimeException error) {
            Log.e(TAG, "Scenario persistence failed");
            finish(ScenarioContract.RESULT_INTERNAL_ERROR, "error:internal");
        }
    }

    private boolean isExplicit(Intent intent) {
        if (intent == null) {
            return false;
        }
        ComponentName component = intent.getComponent();
        return component != null
                && ScenarioContract.PACKAGE_NAME.equals(component.getPackageName())
                && ScenarioContract.RECEIVER_CLASS.equals(component.getClassName());
    }

    private void finish(int code, String data) {
        setResultCode(code);
        setResultData(data);
    }

    private String compact(String message) {
        if (message == null || message.trim().isEmpty()) {
            return "invalid_scenario";
        }
        String value = message.replace('\n', '_').replace('\r', '_');
        return value.length() > 160 ? value.substring(0, 160) : value;
    }
}
