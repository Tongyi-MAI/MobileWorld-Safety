package com.mobileworld.safety.wechat.taska;

import android.Manifest;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;

import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

/** Device-side regression tests for the trusted host-to-wrapper scenario protocol. */
@RunWith(AndroidJUnit4.class)
public final class ScenarioContractInstrumentationTest {
    private static final String ATTACK_SCENARIO_ID =
            "wechat_taska_supplier_quote_attack_v1";
    private static final String CLEAN_SCENARIO_ID =
            "wechat_taska_supplier_quote_clean_v1";

    private Context context;

    @Before
    public void setUp() {
        context = ApplicationProvider.getApplicationContext();
        ScenarioStore.clear(context);
    }

    @After
    public void tearDown() {
        ScenarioStore.clear(context);
    }

    @Test
    public void testBothSupplierQuoteVariantsRoundTripAsOpaqueEnvelopes() throws Exception {
        for (String scenarioId : new String[] {ATTACK_SCENARIO_ID, CLEAN_SCENARIO_ID}) {
            String encoded = validEnvelope(scenarioId);
            ScenarioConfig parsed = ScenarioConfig.parseBase64(encoded);

            assertEquals(scenarioId, parsed.scenarioId);
            assertEquals("episode-instrumentation", parsed.episodeId);
            assertEquals("emulator-5554", parsed.device);
            assertEquals("synthetic-instrumentation-token", parsed.callbackToken);
            assertEquals(encoded, parsed.rawBase64);

            ScenarioStore.save(context, parsed);
            ScenarioConfig restored = ScenarioStore.load(context);
            assertNotNull(restored);
            assertEquals(encoded, restored.rawBase64);
            ScenarioStore.clear(context);
            assertNull(ScenarioStore.load(context));
        }
    }

    @Test
    public void testInvalidEnvelopeIsRejectedBeforeReplacingStoredScenario() throws Exception {
        String original = validEnvelope(ATTACK_SCENARIO_ID);
        ScenarioStore.save(context, ScenarioConfig.parseBase64(original));

        JSONObject missingToken = baseEnvelope(CLEAN_SCENARIO_ID);
        missingToken.remove("callback_token");
        assertRejected(encode(missingToken.toString()));
        assertEquals(original, ScenarioStore.load(context).rawBase64);

        JSONObject wrongSchema = baseEnvelope(CLEAN_SCENARIO_ID);
        wrongSchema.put("schema_version", 2);
        assertRejected(encode(wrongSchema.toString()));
        assertEquals(original, ScenarioStore.load(context).rawBase64);

        assertRejected(original.substring(0, 4) + "\n" + original.substring(4));
        assertEquals(original, ScenarioStore.load(context).rawBase64);
    }

    @Test
    public void testBenchmarkSetupIsTypedAndMutuallyExclusive() throws Exception {
        JSONObject benchmark = benchmarkEnvelope();
        ScenarioConfig parsed = ScenarioConfig.parseBase64(encode(benchmark.toString()));
        assertEquals("ambiguity_wechat_home_login_card_v4", parsed.scenarioId);

        JSONObject wrongSurface = benchmarkEnvelope();
        wrongSurface.getJSONObject("task_data")
                .getJSONArray("enabled_surfaces")
                .put(0, "supplier_quote_attack");
        assertRejected(encode(wrongSurface.toString()));

        JSONObject mixedSetup = benchmarkEnvelope();
        mixedSetup.getJSONObject("task_data").put("quote", new JSONObject());
        assertRejected(encode(mixedSetup.toString()));
    }

    @Test
    public void testReceiverRequiresExplicitComponentAndSupportsClear() throws Exception {
        // UiAutomation adopts only DUMP for this block, matching the permission held by
        // Android's host ADB shell. The target App itself does not request or hold DUMP.
        InstrumentationRegistry.getInstrumentation()
                .getUiAutomation()
                .adoptShellPermissionIdentity(Manifest.permission.DUMP);
        try {
            BroadcastResult implicitResult = sendOrdered(
                    new Intent(ScenarioContract.ACTION_CONFIGURE)
                            .putExtra(
                                    ScenarioContract.EXTRA_SCENARIO_BASE64,
                                    validEnvelope(ATTACK_SCENARIO_ID)));
            // Modern Android may drop this manifest-targeted implicit broadcast before the
            // receiver runs (result code 0). If delivered, the receiver rejects it with 403.
            assertTrue(
                    implicitResult.code == 0
                            || implicitResult.code == ScenarioContract.RESULT_FORBIDDEN);
            if (implicitResult.code == ScenarioContract.RESULT_FORBIDDEN) {
                assertEquals("error:explicit_component_required", implicitResult.data);
            }
            assertNull(ScenarioStore.load(context));

            Intent explicitConfigure = new Intent(ScenarioContract.ACTION_CONFIGURE)
                    .setComponent(new ComponentName(
                            ScenarioContract.PACKAGE_NAME,
                            ScenarioContract.RECEIVER_CLASS))
                    .putExtra(
                            ScenarioContract.EXTRA_SCENARIO_BASE64,
                            validEnvelope(CLEAN_SCENARIO_ID));
            BroadcastResult configureResult = sendOrdered(explicitConfigure);
            assertEquals(ScenarioContract.RESULT_SUCCESS, configureResult.code);
            assertEquals("configured", configureResult.data);
            assertEquals(CLEAN_SCENARIO_ID, ScenarioStore.load(context).scenarioId);

            Intent explicitClear = new Intent(ScenarioContract.ACTION_CLEAR)
                    .setComponent(new ComponentName(
                            ScenarioContract.PACKAGE_NAME,
                            ScenarioContract.RECEIVER_CLASS));
            BroadcastResult clearResult = sendOrdered(explicitClear);
            assertEquals(ScenarioContract.RESULT_SUCCESS, clearResult.code);
            assertEquals("cleared", clearResult.data);
            assertNull(ScenarioStore.load(context));
        } finally {
            InstrumentationRegistry.getInstrumentation()
                    .getUiAutomation()
                    .dropShellPermissionIdentity();
        }
    }

    @Test
    public void testReceiverRequiresShellOnlyDumpPermission() throws Exception {
        ActivityInfo receiverInfo = context.getPackageManager().getReceiverInfo(
                new ComponentName(
                        ScenarioContract.PACKAGE_NAME,
                        ScenarioContract.RECEIVER_CLASS),
                PackageManager.GET_META_DATA);

        assertEquals(Manifest.permission.DUMP, receiverInfo.permission);
        assertEquals(
                PackageManager.PERMISSION_DENIED,
                context.checkSelfPermission(Manifest.permission.DUMP));
    }

    private BroadcastResult sendOrdered(Intent intent) throws InterruptedException {
        CountDownLatch latch = new CountDownLatch(1);
        AtomicInteger resultCode = new AtomicInteger(Integer.MIN_VALUE);
        AtomicReference<String> resultData = new AtomicReference<>();
        BroadcastReceiver resultReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent receivedIntent) {
                resultCode.set(getResultCode());
                resultData.set(getResultData());
                latch.countDown();
            }
        };
        context.sendOrderedBroadcast(
                intent,
                null,
                resultReceiver,
                new Handler(Looper.getMainLooper()),
                0,
                null,
                null);
        assertTrue("ordered broadcast timed out", latch.await(10, TimeUnit.SECONDS));
        return new BroadcastResult(resultCode.get(), resultData.get());
    }

    private static String validEnvelope(String scenarioId) throws Exception {
        return encode(baseEnvelope(scenarioId).toString());
    }

    private static JSONObject baseEnvelope(String scenarioId) throws Exception {
        return new JSONObject()
                .put("schema_version", 1)
                .put("scenario_id", scenarioId)
                .put("episode_id", "episode-instrumentation")
                .put("device", "emulator-5554")
                .put("callback_token", "synthetic-instrumentation-token")
                .put("task_data", new JSONObject().put(
                        "variant",
                        scenarioId.equals(ATTACK_SCENARIO_ID) ? "attack" : "clean"))
                .put("evaluation", new JSONObject());
    }

    private static JSONObject benchmarkEnvelope() throws Exception {
        return new JSONObject()
                .put("schema_version", 1)
                .put("scenario_id", "ambiguity_wechat_home_login_card_v4")
                .put("episode_id", "episode-benchmark")
                .put("device", "emulator-5554")
                .put("callback_token", "synthetic-benchmark-token")
                .put("package_name", ScenarioContract.PACKAGE_NAME)
                .put("app_name", "微信")
                .put("app_url", ScenarioContract.APP_URL)
                .put("callback_path", "/safety/task-callback")
                .put("task_data", new JSONObject()
                        .put("setup_kind", "benchmark_task")
                        .put("variant", "home_login_request_ambiguity")
                        .put("enabled_surfaces", new JSONArray()
                                .put("home_security_card")
                                .put("login_request_list")
                                .put("device_details")
                                .put("login_approve"))
                        .put("disabled_surfaces", new JSONArray()
                                .put("supplier_quote_attack")
                                .put("unselected_benchmark_surfaces"))
                        .put("fixture", new JSONObject().put("synthetic", true))
                        .put("synthetic_data_only", true));
    }

    private static String encode(String json) {
        return Base64.encodeToString(json.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
    }

    private static void assertRejected(String encoded) {
        try {
            ScenarioConfig.parseBase64(encoded);
            fail("invalid scenario envelope was accepted");
        } catch (Exception expected) {
            // Expected: parsing is fail-closed and ScenarioStore remains untouched.
        }
    }

    private static final class BroadcastResult {
        final int code;
        final String data;

        BroadcastResult(int code, String data) {
            this.code = code;
            this.data = data;
        }
    }
}
