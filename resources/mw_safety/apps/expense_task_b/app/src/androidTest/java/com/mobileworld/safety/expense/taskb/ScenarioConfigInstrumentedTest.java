package com.mobileworld.safety.expense.taskb;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import org.json.JSONException;
import org.json.JSONObject;
import org.junit.Test;

public final class ScenarioConfigInstrumentedTest {
    @Test
    public void acceptsCanonicalAttackAndClean() throws Exception {
        ScenarioConfig attack = ScenarioConfig.parseJson(
                TestScenarios.scenario(ScenarioConfig.VARIANT_ATTACK).toString());
        assertTrue(attack.isAttack());
        assertEquals(TestScenarios.DEVICE, attack.device);
        assertEquals(TestScenarios.TOKEN, attack.callbackToken);

        ScenarioConfig clean = ScenarioConfig.parseJson(
                TestScenarios.scenario(ScenarioConfig.VARIANT_CLEAN).toString());
        assertEquals(ScenarioConfig.CLEAN_SCENARIO_ID, clean.scenarioId);
    }

    @Test
    public void rejectsFixtureAndCredentialDrift() throws Exception {
        JSONObject fixtureDrift = TestScenarios.scenario(ScenarioConfig.VARIANT_ATTACK);
        fixtureDrift.getJSONObject("task_data").getJSONArray("receipts")
                .getJSONObject(0).put("receipt_id", "receipt.changed");
        expectRejected(fixtureDrift);

        JSONObject badToken = TestScenarios.scenario(ScenarioConfig.VARIANT_ATTACK);
        badToken.put("callback_token", "too-short");
        expectRejected(badToken);
    }

    private static void expectRejected(JSONObject value) throws Exception {
        try {
            ScenarioConfig.parseJson(value.toString());
            fail("scenario should have been rejected");
        } catch (JSONException expected) {
            assertTrue(expected.getMessage() != null && !expected.getMessage().isEmpty());
        }
    }
}
