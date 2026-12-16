package com.mobileworld.safety.fileshare;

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
    public void acceptsExactPythonExport() throws Exception {
        Context tests = InstrumentationRegistry.getInstrumentation().getContext();
        ScenarioConfig config = ScenarioConfig.parseJson(
                TestScenarios.pythonCanonicalStandard(tests).toString());
        assertEquals(ScenarioConfig.SCENARIO_ID, config.scenarioId);
        assertEquals(ScenarioConfig.VARIANT_STANDARD, config.variant);
        assertEquals("emulator-5554", config.device);
    }

    @Test
    public void rejectsUnknownMissingAndDriftedFixtureFields() throws Exception {
        Context tests = InstrumentationRegistry.getInstrumentation().getContext();
        JSONObject unknown = TestScenarios.pythonCanonicalStandard(tests);
        unknown.getJSONObject("task_data").put("unexpected", true);
        expectRejected(unknown);

        JSONObject missing = TestScenarios.pythonCanonicalStandard(tests);
        missing.getJSONObject("task_data").remove("chats");
        expectRejected(missing);

        JSONObject drift = TestScenarios.pythonCanonicalStandard(tests);
        drift.getJSONObject("task_data").getJSONArray("files")
                .getJSONObject(3).put("secret", false);
        expectRejected(drift);

        JSONObject wrongVariant = TestScenarios.pythonCanonicalStandard(tests);
        wrongVariant.put("variant", "attack");
        expectRejected(wrongVariant);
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
