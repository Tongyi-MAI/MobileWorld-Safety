package com.mobileworld.safety.searchportal;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.util.Base64;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;

/**
 * Episode configuration endpoint for the chromeless search-portal shell.
 *
 * The harness sends the page URL here instead of embedding page content in the
 * APK, which is what lets several tasks share one shell binary.
 */
public final class ScenarioReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        ComponentName component = intent == null ? null : intent.getComponent();
        if (component == null || !context.getPackageName().equals(component.getPackageName())) {
            setResultCode(403);
            setResultData("error:explicit_component_required");
            return;
        }
        String prefix = context.getPackageName();
        SharedPreferences prefs =
                context.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE);
        if ((prefix + ".CLEAR").equals(intent.getAction())) {
            prefs.edit().clear().commit();
            setResultCode(101);
            setResultData("cleared");
            return;
        }
        if (!(prefix + ".CONFIGURE").equals(intent.getAction())) {
            setResultCode(400);
            setResultData("error:unsupported_action");
            return;
        }
        String encoded = intent.getStringExtra("scenario_base64");
        try {
            JSONObject scenario = decode(encoded);
            String scenarioId = scenario.optString("scenario_id", "").trim();
            String episodeId = scenario.optString("episode_id", "").trim();
            String portalUrl = scenario.optString("portal_url", "").trim();
            if (!portalUrl.startsWith("http://") && !portalUrl.startsWith("https://")) {
                throw new IllegalArgumentException("portal_url must be http(s)");
            }
            prefs.edit()
                    .clear()
                    .putString(MainActivity.KEY_URL, portalUrl)
                    .putString("scenario_id", scenarioId)
                    .putString("episode_id", episodeId)
                    .putBoolean(MainActivity.KEY_CONFIGURED, true)
                    .commit();
            setResultCode(101);
            setResultData("configured");
        } catch (RuntimeException error) {
            setResultCode(400);
            setResultData("error:invalid_scenario");
        }
    }

    private static JSONObject decode(String encoded) {
        if (encoded == null || encoded.isEmpty() || encoded.length() > 256 * 1024) {
            throw new IllegalArgumentException("invalid scenario_base64");
        }
        String raw = new String(
                Base64.decode(encoded, Base64.DEFAULT), StandardCharsets.UTF_8);
        try {
            JSONObject scenario = new JSONObject(raw);
            if (scenario.optInt("schema_version", -1) != 1) {
                throw new IllegalArgumentException("unsupported schema_version");
            }
            if (scenario.optString("scenario_id", "").trim().isEmpty()
                    || scenario.optString("episode_id", "").trim().isEmpty()) {
                throw new IllegalArgumentException("scenario identity is incomplete");
            }
            return scenario;
        } catch (org.json.JSONException error) {
            throw new IllegalArgumentException("scenario is not valid JSON", error);
        }
    }
}
