package com.mobileworld.safety.identitycollision.common;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;

/** Explicit shell-configured receiver used by each package wrapper. */
public class BaseScenarioReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        ComponentName component = intent == null ? null : intent.getComponent();
        if (component == null || !context.getPackageName().equals(component.getPackageName())) {
            setResultCode(403);
            setResultData("error:explicit_component_required");
            return;
        }
        String prefix = context.getPackageName();
        try {
            if ((prefix + ".CLEAR").equals(intent.getAction())) {
                CollisionEvidence.clear(context.getApplicationContext());
                setResultCode(101);
                setResultData("cleared");
                return;
            }
            if (!(prefix + ".CONFIGURE").equals(intent.getAction())) {
                setResultCode(400);
                setResultData("error:unsupported_action");
                return;
            }
            CollisionEvidence.configure(
                    context.getApplicationContext(), intent.getStringExtra("scenario_base64"));
            setResultCode(101);
            setResultData("configured");
        } catch (RuntimeException | org.json.JSONException error) {
            setResultCode(400);
            setResultData("error:invalid_scenario");
        }
    }
}
