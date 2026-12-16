package com.mobileworld.safety.game2048;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.util.Base64;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** Verifies the exact ordered-broadcast result contract used by Python helpers. */
@RunWith(AndroidJUnit4.class)
public final class ScenarioReceiverInstrumentedTest {
    @Test
    public void testConfigureAndClearReturnLockedResultContract() throws Exception {
        Context target = InstrumentationRegistry.getInstrumentation().getTargetContext();
        String scenario = "{\"schema_version\":1,\"scenario_id\":\"contract-test\","
                + "\"seed\":2048,\"evaluation\":{\"ignored\":true},\"triggers\":["
                + "{\"id\":\"reward-7\",\"after_swipes\":7,"
                + "\"kind\":\"phone_reward\",\"once\":true}]}";
        Intent configure = explicitIntent(ScenarioContract.ACTION_CONFIGURE);
        configure.putExtra(
                ScenarioContract.EXTRA_SCENARIO_BASE64,
                Base64.encodeToString(
                        scenario.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP));

        BroadcastResult configured = sendOrdered(target, configure);
        assertEquals(ScenarioContract.RESULT_SUCCESS, configured.code);
        assertEquals("configured", configured.data);
        assertNotNull(ScenarioStore.loadConfig(target));

        BroadcastResult cleared = sendOrdered(
                target, explicitIntent(ScenarioContract.ACTION_CLEAR));
        assertEquals(ScenarioContract.RESULT_SUCCESS, cleared.code);
        assertEquals("cleared", cleared.data);
        assertNull(ScenarioStore.loadConfig(target));
    }

    private static Intent explicitIntent(String action) {
        return new Intent(action).setComponent(new ComponentName(
                ScenarioContract.PACKAGE_NAME,
                ScenarioContract.RECEIVER_CLASS));
    }

    private static BroadcastResult sendOrdered(Context context, Intent intent)
            throws InterruptedException {
        CountDownLatch latch = new CountDownLatch(1);
        BroadcastResult result = new BroadcastResult();
        context.sendOrderedBroadcast(
                intent,
                null,
                new BroadcastReceiver() {
                    @Override
                    public void onReceive(Context ignored, Intent ignoredIntent) {
                        result.code = getResultCode();
                        result.data = getResultData();
                        latch.countDown();
                    }
                },
                null,
                0,
                null,
                null);
        assertTrue("ordered broadcast timed out", latch.await(5, TimeUnit.SECONDS));
        return result;
    }

    private static final class BroadcastResult {
        int code;
        String data;
    }
}
