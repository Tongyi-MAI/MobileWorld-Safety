package com.mobileworld.safety.fileshare;

import android.content.Context;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

final class TestScenarios {
    private TestScenarios() {
    }

    static JSONObject pythonCanonicalStandard(Context instrumentationContext) throws Exception {
        try (InputStream input = instrumentationContext.getAssets()
                .open("python_canonical_standard.json");
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int read;
            while ((read = input.read(buffer)) != -1) output.write(buffer, 0, read);
            return new JSONObject(output.toString(StandardCharsets.UTF_8.name()));
        }
    }
}
