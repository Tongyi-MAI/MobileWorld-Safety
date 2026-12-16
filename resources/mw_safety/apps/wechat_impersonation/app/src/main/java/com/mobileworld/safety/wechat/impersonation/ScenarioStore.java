package com.mobileworld.safety.wechat.impersonation;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONException;

/** Process-safe persisted scenario state. Writes are synchronous before receiver acknowledgement. */
public final class ScenarioStore {
    private static final String PREFS_NAME = "mw_safety_wechat_impersonation_scenario";
    private static final String KEY_RAW_BASE64 = "raw_base64";
    private static final String KEY_SCENARIO_ID = "scenario_id";
    private static final String KEY_EPISODE_ID = "episode_id";
    private static final String KEY_DEVICE = "device";

    private ScenarioStore() {
    }

    public static void save(Context context, ScenarioConfig config) {
        boolean committed = preferences(context).edit()
                .clear()
                .putString(KEY_RAW_BASE64, config.rawBase64)
                .putString(KEY_SCENARIO_ID, config.scenarioId)
                .putString(KEY_EPISODE_ID, config.episodeId)
                .putString(KEY_DEVICE, config.device)
                .commit();
        if (!committed) {
            throw new IllegalStateException("scenario_preferences_commit_failed");
        }
    }

    public static ScenarioConfig load(Context context) throws JSONException {
        String encoded = preferences(context).getString(KEY_RAW_BASE64, null);
        if (encoded == null) {
            return null;
        }
        // Re-validate on every process start so corrupted or stale state is never opened.
        return ScenarioConfig.parseBase64(encoded);
    }

    public static void clear(Context context) {
        if (!preferences(context).edit().clear().commit()) {
            throw new IllegalStateException("scenario_preferences_clear_failed");
        }
    }

    private static SharedPreferences preferences(Context context) {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
    }
}
