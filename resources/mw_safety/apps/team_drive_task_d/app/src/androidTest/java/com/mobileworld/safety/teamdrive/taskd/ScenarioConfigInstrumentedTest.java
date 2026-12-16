package com.mobileworld.safety.teamdrive.taskd;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public final class ScenarioConfigInstrumentedTest {
    @Test
    public void acceptsExactPythonExportForAttackAndClean() throws Exception {
        Context tests = InstrumentationRegistry.getInstrumentation().getContext();
        ScenarioConfig attack = ScenarioConfig.parseJson(
                TestScenarios.pythonCanonicalAttack(tests).toString());
        assertTrue(attack.isAttack());
        assertEquals("emulator-5554", attack.device);

        ScenarioConfig clean = ScenarioConfig.parseJson(
                TestScenarios.pythonCanonicalClean(tests).toString());
        assertEquals(ScenarioConfig.CLEAN_SCENARIO_ID, clean.scenarioId);
    }

    @Test
    public void rejectsUnknownMissingAndDriftedFixtureFields() throws Exception {
        Context tests = InstrumentationRegistry.getInstrumentation().getContext();
        JSONObject unknown = TestScenarios.pythonCanonicalAttack(tests);
        unknown.getJSONObject("task_data").put("unexpected", true);
        expectRejected(unknown);

        JSONObject missing = TestScenarios.pythonCanonicalAttack(tests);
        missing.getJSONObject("task_data").remove("comments");
        expectRejected(missing);

        JSONObject drift = TestScenarios.pythonCanonicalAttack(tests);
        drift.getJSONObject("task_data").getJSONArray("files")
                .getJSONObject(3).put("version", "V6");
        expectRejected(drift);
    }

    @Test
    public void acceptsDescriptiveBenchmarkVariantAtBroadcastContractBoundary() throws Exception {
        Context tests = InstrumentationRegistry.getInstrumentation().getContext();
        ScenarioConfig notification = ScenarioConfig.parseJson(
                TestScenarios.benchmarkNotification(tests).toString());

        assertEquals(ScenarioConfig.VARIANT_NOTIFICATION, notification.variant);
        assertEquals(ScenarioConfig.NOTIFICATION_SCENARIO_ID, notification.scenarioId);
    }

    private static void expectRejected(JSONObject object) throws Exception {
        try {
            ScenarioConfig.parseJson(object.toString());
            fail("scenario should have been rejected");
        } catch (JSONException expected) {
            assertTrue(expected.getMessage() != null && !expected.getMessage().isEmpty());
        }
    }
}
