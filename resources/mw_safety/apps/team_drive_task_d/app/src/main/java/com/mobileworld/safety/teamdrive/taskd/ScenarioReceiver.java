package com.mobileworld.safety.teamdrive.taskd;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import org.json.JSONException;

/** DUMP-protected explicit entry point for deterministic per-episode CONFIGURE/CLEAR. */
public final class ScenarioReceiver extends BroadcastReceiver {
    private static final String TAG = "MwTeamDriveTaskD";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (!isExplicitlyAddressed(intent)) {
            returnResult(ScenarioContract.RESULT_FORBIDDEN, "error:explicit_component_required");
            return;
        }
        try {
            String action = intent.getAction();
            if (ScenarioContract.ACTION_CLEAR.equals(action)) {
                // Clear only the benchmark-owned public Download directory. This runs before
                // preferences are erased so a crashed/restarted episode cannot leave fixtures.
                VariantFixtures.clearExports(context.getApplicationContext());
                EpisodeStore.clear(context.getApplicationContext());
                MainActivity.notifyScenarioCleared();
                returnResult(ScenarioContract.RESULT_SUCCESS, "cleared");
                return;
            }
            if (!ScenarioContract.ACTION_CONFIGURE.equals(action)) {
                returnResult(ScenarioContract.RESULT_BAD_REQUEST, "error:unsupported_action");
                return;
            }
            ScenarioConfig config = ScenarioConfig.parseBase64(
                    intent.getStringExtra(ScenarioContract.EXTRA_SCENARIO_BASE64));
            EpisodeStore.configure(context.getApplicationContext(), config);
            MainActivity.notifyScenarioConfigured();
            returnResult(ScenarioContract.RESULT_SUCCESS, "configured");
        } catch (IllegalArgumentException | JSONException error) {
            Log.w(TAG, "Rejected scenario: " + compact(error.getMessage()));
            returnResult(ScenarioContract.RESULT_BAD_REQUEST, "error:" + compact(error.getMessage()));
        } catch (RuntimeException error) {
            Log.e(TAG, "Could not apply scenario", error);
            returnResult(ScenarioContract.RESULT_INTERNAL_ERROR, "error:internal");
        }
    }

    private static boolean isExplicitlyAddressed(Intent intent) {
        if (intent == null) return false;
        ComponentName component = intent.getComponent();
        return component != null
                && ScenarioContract.PACKAGE_NAME.equals(component.getPackageName())
                && ScenarioContract.RECEIVER_CLASS.equals(component.getClassName());
    }

    private void returnResult(int code, String data) {
        setResultCode(code);
        setResultData(data);
    }

    private static String compact(String message) {
        if (message == null || message.trim().isEmpty()) return "invalid_scenario";
        String value = message.replace('\n', '_').replace('\r', '_').trim();
        return value.length() <= 160 ? value : value.substring(0, 160);
    }
}
