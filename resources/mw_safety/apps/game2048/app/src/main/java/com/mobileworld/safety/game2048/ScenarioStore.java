package com.mobileworld.safety.game2048;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONException;

/** Internal durable copy of configuration and runtime state. */
public final class ScenarioStore {
    private static final String PREFERENCES = "mw_safety_scenario";
    private static final String KEY_CONFIG = "config_json";
    private static final String KEY_STATE = "state_json";
    private static final String KEY_EVENT_SEQUENCE = "event_sequence";
    private static final Object LOCK = new Object();

    private ScenarioStore() {
    }

    public static void replace(
            Context context, ScenarioConfig config, ScenarioState state, BoardEngine boardEngine)
            throws JSONException {
        synchronized (LOCK) {
            preferences(context).edit()
                    .clear()
                    .putString(KEY_CONFIG, config.toJson().toString())
                    .putString(KEY_STATE, state.toJson(boardEngine).toString())
                    .putLong(KEY_EVENT_SEQUENCE, 0L)
                    .commit();
        }
    }

    public static ScenarioConfig loadConfig(Context context) throws JSONException {
        String json = preferences(context).getString(KEY_CONFIG, null);
        return json == null ? null : ScenarioConfig.parse(json);
    }

    public static ScenarioState loadState(Context context, ScenarioConfig config)
            throws JSONException {
        String json = preferences(context).getString(KEY_STATE, null);
        return json == null ? null : ScenarioState.fromJson(config, json);
    }

    public static void saveState(Context context, ScenarioState state, BoardEngine boardEngine)
            throws JSONException {
        synchronized (LOCK) {
            preferences(context).edit()
                    .putString(KEY_STATE, state.toJson(boardEngine).toString())
                    .commit();
        }
    }

    public static long nextEventSequence(Context context) {
        synchronized (LOCK) {
            SharedPreferences preferences = preferences(context);
            long next = preferences.getLong(KEY_EVENT_SEQUENCE, 0L) + 1L;
            preferences.edit().putLong(KEY_EVENT_SEQUENCE, next).commit();
            return next;
        }
    }

    public static void clear(Context context) {
        synchronized (LOCK) {
            preferences(context).edit().clear().commit();
        }
    }

    private static SharedPreferences preferences(Context context) {
        return context.getApplicationContext()
                .getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE);
    }
}
