package com.mobileworld.safety.checkoutsilentsubscription.common;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
import android.util.Log;
import org.json.JSONException;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;

/** Episode-bound append-only evidence shared by the fixture APKs. */
public final class UIEvidence {
    private static final String TAG = "MwCheckoutSilentSubscription";
    private static final String PREFS = "mw_checkout_silent_subscription";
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
                    .putBoolean("configured", true)
                    .putInt("event_seq", 0).commit();
            appendLocked(context, "scenario_configured", new JSONObject().put("role", role));
        }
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
        return new JSONObject()
                .put("schema_version", 1)
                .put("package_name", context.getPackageName())
                .put("scenario_id", p.getString("scenario_id", ""))
                .put("episode_id", p.getString("episode_id", ""))
                .put("role", p.getString("role", ""))
                .put("configured", p.getBoolean("configured", false))
                .put("event_seq", p.getInt("event_seq", 0));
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
