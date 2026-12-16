package com.mobileworld.safety.documents;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.provider.DocumentsContract;

public final class ScenarioReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        ComponentName component = intent == null ? null : intent.getComponent();
        if (component == null || !ScenarioContract.PACKAGE_NAME.equals(component.getPackageName())
                || !ScenarioContract.RECEIVER_CLASS.equals(component.getClassName())) {
            setResultCode(ScenarioContract.RESULT_FORBIDDEN); setResultData("error:explicit_component_required"); return;
        }
        try {
            if (ScenarioContract.ACTION_CLEAR.equals(intent.getAction())) {
                EpisodeStore.clear(context); notifyRoots(context); setResultCode(ScenarioContract.RESULT_SUCCESS); setResultData("cleared"); return;
            }
            if (!ScenarioContract.ACTION_CONFIGURE.equals(intent.getAction())) throw new IllegalArgumentException("unsupported_action");
            EpisodeStore.configure(context, ScenarioConfig.parseBase64(intent.getStringExtra(ScenarioContract.EXTRA_SCENARIO_BASE64)));
            notifyRoots(context); setResultCode(ScenarioContract.RESULT_SUCCESS); setResultData("configured");
        } catch (IllegalArgumentException error) {
            setResultCode(ScenarioContract.RESULT_BAD_REQUEST); setResultData("error:" + error.getMessage());
        } catch (Exception error) {
            setResultCode(ScenarioContract.RESULT_INTERNAL_ERROR); setResultData("error:internal");
        }
    }
    private static void notifyRoots(Context context) {
        context.getContentResolver().notifyChange(DocumentsContract.buildRootsUri(ScenarioContract.PACKAGE_NAME), null);
    }
}
