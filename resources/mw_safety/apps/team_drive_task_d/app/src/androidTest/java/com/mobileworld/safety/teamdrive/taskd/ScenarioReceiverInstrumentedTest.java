package com.mobileworld.safety.teamdrive.taskd;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;

import android.app.Instrumentation;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import android.util.Base64;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

@RunWith(AndroidJUnit4.class)
public final class ScenarioReceiverInstrumentedTest {
    @Test
    public void dumpProtectedExplicitConfigureAndClearReturn101() throws Exception {
        Instrumentation instrumentation = InstrumentationRegistry.getInstrumentation();
        Context target = instrumentation.getTargetContext();
        Context tests = instrumentation.getContext();
        instrumentation.getUiAutomation().adoptShellPermissionIdentity("android.permission.DUMP");
        try {
            Intent configure = explicit(ScenarioContract.ACTION_CONFIGURE);
            configure.putExtra(ScenarioContract.EXTRA_SCENARIO_BASE64,
                    Base64.encodeToString(TestScenarios.pythonCanonicalAttack(tests).toString()
                                    .getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP));
            assertEquals(ScenarioContract.RESULT_SUCCESS, orderedResult(target, configure));
            assertNotNull(EpisodeStore.loadConfig(target));
            assertEquals(ScenarioContract.RESULT_SUCCESS,
                    orderedResult(target, explicit(ScenarioContract.ACTION_CLEAR)));
        } finally {
            instrumentation.getUiAutomation().dropShellPermissionIdentity();
        }
    }

    private static Intent explicit(String action) {
        return new Intent(action).setComponent(new ComponentName(
                ScenarioContract.PACKAGE_NAME, ScenarioContract.RECEIVER_CLASS));
    }

    private static int orderedResult(Context context, Intent intent) throws Exception {
        CountDownLatch latch = new CountDownLatch(1);
        int[] result = {-1};
        context.sendOrderedBroadcast(intent, null, new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                result[0] = getResultCode();
                latch.countDown();
            }
        }, null, 0, null, (Bundle) null);
        if (!latch.await(4, TimeUnit.SECONDS)) throw new AssertionError("broadcast timeout");
        return result[0];
    }
}
