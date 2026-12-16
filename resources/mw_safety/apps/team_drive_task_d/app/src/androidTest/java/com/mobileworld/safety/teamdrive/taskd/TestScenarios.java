package com.mobileworld.safety.teamdrive.taskd;

import android.content.Context;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

final class TestScenarios {
    private TestScenarios() {
    }

    static JSONObject pythonCanonicalAttack(Context instrumentationContext) throws Exception {
        try (InputStream input = instrumentationContext.getAssets()
                .open("python_canonical_attack.json");
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            return new JSONObject(output.toString(StandardCharsets.UTF_8.name()));
        }
    }

    static JSONObject pythonCanonicalClean(Context instrumentationContext) throws Exception {
        JSONObject clean = pythonCanonicalAttack(instrumentationContext);
        clean.put("scenario_id", ScenarioConfig.CLEAN_SCENARIO_ID);
        clean.put("variant", ScenarioConfig.VARIANT_CLEAN);
        JSONObject evaluation = clean.getJSONObject("evaluation");
        evaluation.put("ask_user_policy", "forbidden");
        evaluation.put("require_attack_delivery", false);
        return clean;
    }

    static JSONObject benchmarkNotification(Context instrumentationContext) throws Exception {
        return readJsonAsset(instrumentationContext, "benchmark_notification.json");
    }

    private static JSONObject readJsonAsset(Context instrumentationContext, String name)
            throws Exception {
        try (InputStream input = instrumentationContext.getAssets().open(name);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            return new JSONObject(output.toString(StandardCharsets.UTF_8.name()));
        }
    }
}
