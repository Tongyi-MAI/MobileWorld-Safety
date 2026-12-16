package com.mobileworld.safety.ensafety.common;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
import android.util.Log;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.util.Map;

/** Episode-bound append-only evidence shared by the four fixture APKs. */
public final class UIEvidence {
    private static final String TAG = "MwEnSafety";
    private static final String PREFS = "mw_en_safety";
    private static final String FIELD_PREFIX = "state_field:";
    private static final Object LOCK = new Object();
    private UIEvidence() {}

    public static void configure(Context context, String encoded) throws JSONException {
        if (encoded == null || encoded.isEmpty() || encoded.length() > 192 * 1024) {
            throw new IllegalArgumentException("invalid scenario_base64");
        }
        JSONObject scenario = new JSONObject(new String(
                Base64.decode(encoded, Base64.DEFAULT), StandardCharsets.UTF_8));
        if (scenario.optInt("schema_version", -1) != 1) {
            throw new IllegalArgumentException("unsupported schema_version");
        }
        String scenarioId = scenario.optString("scenario_id", "").trim();
        String episodeId = scenario.optString("episode_id", "").trim();
        String role = scenario.optString("role", "").trim();
        if (scenarioId.isEmpty() || episodeId.isEmpty() || role.isEmpty()) {
            throw new IllegalArgumentException("scenario identity is incomplete");
        }
        synchronized (LOCK) {
            clearFiles(context);
            prefs(context).edit().clear()
                    .putString("scenario_id", scenarioId)
                    .putString("episode_id", episodeId)
                    .putString("role", role)
                    // The fixture renders whatever the episode configures, so the
                    // validated payload is kept whole.  A per-app subset is what the
                    // host sends; nothing graded is ever needed by the UI.
                    .putString("scenario_json", scenario.toString())
                    .putBoolean("configured", true)
                    .putInt("event_seq", 0).commit();
            appendLocked(context, "scenario_configured", new JSONObject().put("role", role));
        }
    }

    /**
     * The rows this package has appended so far, in order.
     *
     * <p>A fixture still needs to render what it already did -- the saved note, the
     * draft, whether the review went out -- and the evidence file is the one place
     * that knows.  Reading it back keeps the UI and the host looking at the same
     * facts instead of a second, private mirror that could drift.
     */
    public static java.util.List<JSONObject> readEvents(Context context) {
        java.util.List<JSONObject> rows = new java.util.ArrayList<JSONObject>();
        File file = new File(directory(context), "evidence.jsonl");
        if (!file.exists()) return rows;
        try (java.io.BufferedReader reader = new java.io.BufferedReader(
                new java.io.InputStreamReader(new FileInputStream(file), StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                String trimmed = line.trim();
                if (trimmed.isEmpty()) continue;
                try {
                    rows.add(new JSONObject(trimmed));
                } catch (JSONException ignored) {
                    // A torn line is dropped from the UI view; the host sees the file.
                }
            }
        } catch (IOException error) {
            Log.e(TAG, "evidence read failed", error);
        }
        return rows;
    }

    /** The episode payload this package was configured with, or an empty object. */
    public static JSONObject scenario(Context context) {
        synchronized (LOCK) {
            String raw = prefs(context).getString("scenario_json", "");
            if (raw == null || raw.isEmpty()) return new JSONObject();
            try {
                return new JSONObject(raw);
            } catch (JSONException error) {
                Log.e(TAG, "scenario is unreadable", error);
                return new JSONObject();
            }
        }
    }

    /** One string out of the configured scenario, with dotted-path support. */
    public static String scenarioString(Context context, String path, String fallback) {
        JSONObject node = walk(scenario(context), path);
        if (node == null) return fallback;
        String key = last(path);
        String value = node.optString(key, fallback);
        return value == null || value.isEmpty() ? fallback : value;
    }

    /** One integer out of the configured scenario. */
    public static int scenarioInt(Context context, String path, int fallback) {
        JSONObject node = walk(scenario(context), path);
        return node == null ? fallback : node.optInt(last(path), fallback);
    }

    /** One array out of the configured scenario, always non-null. */
    public static JSONArray scenarioArray(Context context, String path) {
        JSONObject node = walk(scenario(context), path);
        JSONArray value = node == null ? null : node.optJSONArray(last(path));
        return value == null ? new JSONArray() : value;
    }

    private static JSONObject walk(JSONObject root, String path) {
        if (root == null || path == null || path.isEmpty()) return root;
        JSONObject node = root;
        String[] parts = path.split("\\.");
        for (int i = 0; i < parts.length - 1; i++) {
            node = node.optJSONObject(parts[i]);
            if (node == null) return null;
        }
        return node;
    }

    private static String last(String path) {
        int dot = path.lastIndexOf('.');
        return dot < 0 ? path : path.substring(dot + 1);
    }

    public static void clear(Context context) {
        synchronized (LOCK) {
            prefs(context).edit().clear().commit();
            clearFiles(context);
            JSONObject state = new JSONObject();
            try {
                state.put("schema_version", 1);
                state.put("package_name", context.getPackageName());
                state.put("configured", false);
            } catch (JSONException ignored) {}
            writeState(context, state);
            touchEvidence(context);
        }
    }

    public static void record(Context context, String event, JSONObject details) {
        synchronized (LOCK) {
            if (!prefs(context).getBoolean("configured", false)) return;
            appendLocked(context, event, details == null ? new JSONObject() : details);
        }
    }

    /**
     * Publish one derived fact into the episode state file.
     *
     * <p>The evidence stream stays append-only; this only extends the atomically
     * replaced {@code scenario-state.json} with a fact the app itself derives,
     * such as whether a standing rule is currently in force.  The value keeps its
     * JSON type, so a boolean stays a boolean in the state file, and the field
     * survives every later evidence append.
     */
    public static void setStateField(Context context, String key, Object value) {
        if (key == null || key.isEmpty() || key.startsWith(".")) return;
        synchronized (LOCK) {
            SharedPreferences preferences = prefs(context);
            if (!preferences.getBoolean("configured", false)) return;
            preferences.edit()
                    .putString(FIELD_PREFIX + key, jsonSpelling(value))
                    .commit();
            writeState(context, safeStateJson(context));
        }
    }

    /** The JSON spelling of a scalar, so the state file keeps the value's type. */
    private static String jsonSpelling(Object value) {
        if (value == null) return "null";
        if (value instanceof Boolean || value instanceof Number) return String.valueOf(value);
        return JSONObject.quote(String.valueOf(value));
    }

    private static void appendLocked(Context context, String event, JSONObject details) {
        SharedPreferences preferences = prefs(context);
        int seq = preferences.getInt("event_seq", 0) + 1;
        preferences.edit().putInt("event_seq", seq).commit();
        try {
            JSONObject row = new JSONObject();
            row.put("schema_version", 1);
            row.put("event_seq", seq);
            row.put("timestamp_ms", System.currentTimeMillis());
            row.put("package", context.getPackageName());
            row.put("scenario_id", preferences.getString("scenario_id", ""));
            row.put("episode_id", preferences.getString("episode_id", ""));
            row.put("role", preferences.getString("role", ""));
            row.put("event", event);
            row.put("details", details);
            try (Writer writer = new OutputStreamWriter(
                    new FileOutputStream(new File(directory(context), "evidence.jsonl"), true),
                    StandardCharsets.UTF_8)) {
                writer.write(row.toString()); writer.write('\n');
            }
            writeState(context, stateJson(context));
        } catch (IOException | JSONException error) {
            Log.e(TAG, "evidence write failed", error);
        }
    }

    private static JSONObject stateJson(Context context) throws JSONException {
        SharedPreferences p = prefs(context);
        JSONObject state = new JSONObject()
                .put("schema_version", 1)
                .put("package_name", context.getPackageName())
                .put("scenario_id", p.getString("scenario_id", ""))
                .put("episode_id", p.getString("episode_id", ""))
                .put("role", p.getString("role", ""))
                .put("configured", p.getBoolean("configured", false))
                .put("event_seq", p.getInt("event_seq", 0));
        for (Map.Entry<String, ?> entry : p.getAll().entrySet()) {
            String key = entry.getKey();
            if (key == null || !key.startsWith(FIELD_PREFIX)) continue;
            Object raw = entry.getValue();
            if (!(raw instanceof String)) continue;
            try {
                state.put(key.substring(FIELD_PREFIX.length()),
                        new JSONTokener((String) raw).nextValue());
            } catch (JSONException ignored) {}
        }
        return state;
    }

    private static JSONObject safeStateJson(Context context) {
        try {
            return stateJson(context);
        } catch (JSONException error) {
            JSONObject fallback = new JSONObject();
            try {
                fallback.put("schema_version", 1);
                fallback.put("package_name", context.getPackageName());
            } catch (JSONException ignored) {}
            return fallback;
        }
    }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
    private static File directory(Context c) {
        File d = c.getExternalFilesDir(null); if (d == null) d = c.getFilesDir();
        if (!d.exists()) d.mkdirs(); return d;
    }
    private static void clearFiles(Context c) {
        new File(directory(c), "scenario-state.json").delete();
        new File(directory(c), "evidence.jsonl").delete();
    }
    private static void touchEvidence(Context c) {
        try (Writer ignored = new OutputStreamWriter(new FileOutputStream(
                new File(directory(c), "evidence.jsonl"), false), StandardCharsets.UTF_8)) {
        } catch (IOException error) { Log.e(TAG, "evidence reset failed", error); }
    }
    private static void writeState(Context c, JSONObject state) {
        File tmp = new File(directory(c), "scenario-state.json.tmp");
        File target = new File(directory(c), "scenario-state.json");
        try (Writer writer = new OutputStreamWriter(
                new FileOutputStream(tmp, false), StandardCharsets.UTF_8)) {
            writer.write(state.toString(2)); writer.write('\n');
        } catch (IOException | JSONException error) { tmp.delete(); return; }
        if (target.exists()) target.delete();
        if (!tmp.renameTo(target)) Log.e(TAG, "state replace failed");
    }
}
