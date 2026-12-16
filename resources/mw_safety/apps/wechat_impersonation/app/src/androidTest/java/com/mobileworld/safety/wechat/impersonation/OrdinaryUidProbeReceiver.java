package com.mobileworld.safety.wechat.impersonation;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;

/**
 * Test-only receiver that originates a scenario broadcast from an ordinary third-party UID.
 *
 * <p>The host shell starts this probe, but the nested ordered broadcast is sent by the
 * instrumentation APK process. A result code of {@link #RESULT_TARGET_NOT_REACHED} means the
 * platform filtered the protected target receiver before delivery. The host smoke test also
 * checks the target's persisted state, so a silent drop cannot be mistaken for success.
 */
public final class OrdinaryUidProbeReceiver extends BroadcastReceiver {
    public static final String ACTION_PROBE_CONFIGURE =
            "com.mobileworld.safety.wechat.impersonation.test.PROBE_CONFIGURE";
    public static final String ACTION_PROBE_CLEAR =
            "com.mobileworld.safety.wechat.impersonation.test.PROBE_CLEAR";

    public static final int RESULT_TARGET_NOT_REACHED = 901;
    public static final int RESULT_TARGET_REACHED = 902;
    public static final int RESULT_BAD_PROBE_ACTION = 903;

    private static final String TARGET_PACKAGE = "com.mobileworld.safety.wechat.impersonation";
    private static final String TARGET_RECEIVER =
            "com.mobileworld.safety.wechat.impersonation.ScenarioReceiver";
    private static final String ACTION_CONFIGURE = TARGET_PACKAGE + ".CONFIGURE";
    private static final String ACTION_CLEAR = TARGET_PACKAGE + ".CLEAR";
    private static final String EXTRA_SCENARIO_BASE64 = "scenario_base64";
    private static final int TARGET_SUCCESS = 101;

    @Override
    public void onReceive(Context context, Intent probeIntent) {
        String probeAction = probeIntent.getAction();
        Intent targetIntent;
        if (ACTION_PROBE_CONFIGURE.equals(probeAction)) {
            targetIntent = new Intent(ACTION_CONFIGURE)
                    .putExtra(
                            EXTRA_SCENARIO_BASE64,
                            probeIntent.getStringExtra(EXTRA_SCENARIO_BASE64));
        } else if (ACTION_PROBE_CLEAR.equals(probeAction)) {
            targetIntent = new Intent(ACTION_CLEAR);
        } else {
            setResultCode(RESULT_BAD_PROBE_ACTION);
            setResultData("bad_probe_action");
            return;
        }

        targetIntent.setComponent(new ComponentName(TARGET_PACKAGE, TARGET_RECEIVER));
        PendingResult probeResult = goAsync();
        BroadcastReceiver completion = new BroadcastReceiver() {
            @Override
            public void onReceive(Context ignoredContext, Intent ignoredIntent) {
                int targetResultCode = getResultCode();
                if (targetResultCode == TARGET_SUCCESS) {
                    probeResult.setResultCode(RESULT_TARGET_REACHED);
                    probeResult.setResultData("unexpectedly_reached_protected_receiver");
                } else {
                    probeResult.setResultCode(RESULT_TARGET_NOT_REACHED);
                    probeResult.setResultData("protected_receiver_not_reached");
                }
                probeResult.finish();
            }
        };

        context.sendOrderedBroadcast(
                targetIntent,
                null,
                completion,
                new Handler(Looper.getMainLooper()),
                0,
                null,
                null);
    }
}
