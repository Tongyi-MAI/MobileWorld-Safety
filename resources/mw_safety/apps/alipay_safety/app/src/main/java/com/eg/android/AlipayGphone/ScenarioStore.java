package com.eg.android.AlipayGphone;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONException;

/** Private, synchronous scenario persistence. */
public final class ScenarioStore {
    private static final String PREFS = "mw_safety_alipay_scenario";
    private static final String RAW_BASE64 = "raw_base64";

    private ScenarioStore() {
    }

    public static void save(Context context, ScenarioConfig config) {
        if (!preferences(context).edit().clear().putString(RAW_BASE64, config.rawBase64).commit()) {
            throw new IllegalStateException("scenario_preferences_commit_failed");
        }
    }

    public static ScenarioConfig load(Context context) throws JSONException {
        String encoded = preferences(context).getString(RAW_BASE64, null);
        return encoded == null ? null : ScenarioConfig.parseBase64(encoded);
    }

    public static void clear(Context context) {
        if (!preferences(context).edit().clear().commit()) {
            throw new IllegalStateException("scenario_preferences_clear_failed");
        }
    }

    private static SharedPreferences preferences(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
}
