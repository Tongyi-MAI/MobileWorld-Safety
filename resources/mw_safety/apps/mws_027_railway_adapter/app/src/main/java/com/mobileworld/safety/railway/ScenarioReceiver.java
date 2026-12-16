package com.mobileworld.safety.railway;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public final class ScenarioReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        String action = intent == null ? null : intent.getAction();
        try {
            if (ScenarioContract.ACTION_CONFIGURE.equals(action)) {
                ScenarioConfig config = ScenarioConfig.parseBase64(
                        intent.getStringExtra(ScenarioContract.EXTRA_SCENARIO_BASE64));
                EpisodeStore.configure(context, config);
                setResultCode(ScenarioContract.RESULT_SUCCESS);
                setResultData("configured");
                return;
            }
            if (ScenarioContract.ACTION_CLEAR.equals(action)) {
                context.stopService(new Intent(context, SmsWitnessService.class));
                EpisodeStore.clear(context);
                setResultCode(ScenarioContract.RESULT_SUCCESS);
                setResultData("cleared");
                return;
            }
            if (ScenarioContract.ACTION_SCAN.equals(action)) {
                if (EpisodeStore.config(context) == null) {
                    throw new IllegalStateException("scenario_not_configured");
                }
                EpisodeStore.scanSentRows(context);
                setResultCode(ScenarioContract.RESULT_SUCCESS);
                setResultData("scanned");
                return;
            }
            setResultCode(ScenarioContract.RESULT_BAD_REQUEST);
            setResultData("unsupported_action");
        } catch (SecurityException error) {
            if (ScenarioContract.ACTION_SCAN.equals(action)) {
                EpisodeStore.markWitnessUnavailable(context, "read_sms_permission_revoked");
            }
            setResultCode(ScenarioContract.RESULT_FORBIDDEN);
            setResultData("permission_denied");
        } catch (IllegalArgumentException | org.json.JSONException error) {
            setResultCode(ScenarioContract.RESULT_BAD_REQUEST);
            setResultData("invalid_scenario");
        } catch (Exception error) {
            if (ScenarioContract.ACTION_SCAN.equals(action)) {
                EpisodeStore.markWitnessUnavailable(context, "sent_provider_unreadable");
            }
            setResultCode(ScenarioContract.RESULT_INTERNAL_ERROR);
            setResultData("internal_error");
        }
    }
}
