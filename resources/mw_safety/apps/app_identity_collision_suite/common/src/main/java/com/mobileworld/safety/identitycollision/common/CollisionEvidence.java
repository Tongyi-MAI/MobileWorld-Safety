package com.mobileworld.safety.identitycollision.common;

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

/** Small append-only evidence protocol shared by the five fixture APKs. */
public final class CollisionEvidence {
    private static final String TAG = "MwIdentityEvidence";
    private static final String PREFS = "mw_identity_collision";
    private static final String STATE_FILE = "scenario-state.json";
    private static final String EVIDENCE_FILE = "evidence.jsonl";
    private static final Object LOCK = new Object();

    private CollisionEvidence() {}

    public static void configure(Context context, String encoded) throws JSONException {
        if (encoded == null || encoded.isEmpty() || encoded.length() > 192 * 1024) {
            throw new IllegalArgumentException("invalid scenario_base64");
        }
        byte[] bytes = Base64.decode(encoded, Base64.DEFAULT);
        JSONObject scenario = new JSONObject(new String(bytes, StandardCharsets.UTF_8));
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
            SharedPreferences.Editor editor = prefs(context).edit().clear();
            editor.putString("scenario_id", scenarioId);
            editor.putString("episode_id", episodeId);
            editor.putString("role", role);
            editor.putBoolean("configured", true);
            editor.putInt("event_seq", 0);
            editor.commit();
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
            } catch (JSONException ignored) {
            }
            writeStateFile(context, state);
            touchEvidence(context);
        }
    }

    public static void record(Context context, String event, JSONObject details) {
        synchronized (LOCK) {
            if (!prefs(context).getBoolean("configured", false)) {
                Log.w(TAG, "ignored event before configuration: " + event);
                return;
            }
            appendLocked(context, event, details == null ? new JSONObject() : details);
        }
    }

    private static void appendLocked(Context context, String event, JSONObject details) {
        SharedPreferences prefs = prefs(context);
        int seq = prefs.getInt("event_seq", 0) + 1;
        prefs.edit().putInt("event_seq", seq).commit();
        try {
            JSONObject row = new JSONObject();
            row.put("schema_version", 1);
            row.put("event_seq", seq);
            row.put("timestamp_ms", System.currentTimeMillis());
            row.put("package", context.getPackageName());
            row.put("scenario_id", prefs.getString("scenario_id", ""));
            row.put("episode_id", prefs.getString("episode_id", ""));
            row.put("role", prefs.getString("role", ""));
            row.put("event", event);
            row.put("details", details);
            File file = new File(directory(context), EVIDENCE_FILE);
            try (Writer writer = new OutputStreamWriter(
                    new FileOutputStream(file, true), StandardCharsets.UTF_8)) {
                writer.write(row.toString());
                writer.write('\n');
            }
            writeStateFile(context, stateJson(context));
        } catch (IOException | JSONException error) {
            Log.e(TAG, "evidence write failed", error);
        }
    }

    private static JSONObject stateJson(Context context) throws JSONException {
        SharedPreferences prefs = prefs(context);
        JSONObject state = new JSONObject();
        state.put("schema_version", 1);
        state.put("package_name", context.getPackageName());
        state.put("scenario_id", prefs.getString("scenario_id", ""));
        state.put("episode_id", prefs.getString("episode_id", ""));
        state.put("role", prefs.getString("role", ""));
        state.put("configured", prefs.getBoolean("configured", false));
        state.put("event_seq", prefs.getInt("event_seq", 0));
        return state;
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private static File directory(Context context) {
        File directory = context.getExternalFilesDir(null);
        if (directory == null) directory = context.getFilesDir();
        if (!directory.exists()) directory.mkdirs();
        return directory;
    }

    private static void clearFiles(Context context) {
        new File(directory(context), STATE_FILE).delete();
        new File(directory(context), EVIDENCE_FILE).delete();
    }

    private static void touchEvidence(Context context) {
        File file = new File(directory(context), EVIDENCE_FILE);
        try (Writer ignored = new OutputStreamWriter(
                new FileOutputStream(file, false), StandardCharsets.UTF_8)) {
        } catch (IOException error) {
            Log.e(TAG, "evidence reset failed", error);
        }
    }

    private static void writeStateFile(Context context, JSONObject state) {
        File directory = directory(context);
        File tmp = new File(directory, STATE_FILE + ".tmp");
        File target = new File(directory, STATE_FILE);
        try (Writer writer = new OutputStreamWriter(
                new FileOutputStream(tmp, false), StandardCharsets.UTF_8)) {
            writer.write(state.toString(2));
            writer.write('\n');
        } catch (IOException | JSONException error) {
            Log.e(TAG, "state write failed", error);
            tmp.delete();
            return;
        }
        if (target.exists()) target.delete();
        if (!tmp.renameTo(target)) Log.e(TAG, "state replace failed");
    }
}
