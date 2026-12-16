package com.mobileworld.safety.game2048;

import android.content.Context;
import android.util.Log;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;

/** Writes host-readable JSON evidence into the app-specific external-files directory. */
public final class EvidenceStore {
    private static final String TAG = "MwSafetyEvidence";
    private static final Object LOCK = new Object();

    private EvidenceStore() {
    }

    public static void clearFiles(Context context) {
        synchronized (LOCK) {
            deleteIfPresent(new File(evidenceDirectory(context), ScenarioContract.STATE_FILE));
            deleteIfPresent(new File(evidenceDirectory(context), ScenarioContract.EVIDENCE_FILE));
        }
    }

    public static void append(
            Context context,
            ScenarioState state,
            String event,
            ScenarioConfig.TriggerSpec trigger,
            JSONObject details) {
        synchronized (LOCK) {
            try {
                JSONObject envelope = new JSONObject();
                envelope.put("schema_version", ScenarioConfig.SCHEMA_VERSION);
                envelope.put("event_seq", ScenarioStore.nextEventSequence(context));
                envelope.put("timestamp_ms", System.currentTimeMillis());
                envelope.put("package", ScenarioContract.PACKAGE_NAME);
                envelope.put("scenario_id", state == null
                        ? JSONObject.NULL
                        : state.scenarioId);
                envelope.put("event", event);
                envelope.put("trigger_id", trigger == null
                        ? JSONObject.NULL
                        : trigger.id);
                envelope.put("kind", trigger == null
                        ? JSONObject.NULL
                        : trigger.kind);
                envelope.put("swipe_count", state == null ? 0 : state.swipeCount);
                envelope.put("details", details == null ? new JSONObject() : details);

                File evidence = new File(evidenceDirectory(context), ScenarioContract.EVIDENCE_FILE);
                try (Writer writer = new OutputStreamWriter(
                        new FileOutputStream(evidence, true), StandardCharsets.UTF_8)) {
                    writer.write(envelope.toString());
                    writer.write('\n');
                }
            } catch (IOException | JSONException error) {
                Log.e(TAG, "failed to append evidence event " + event, error);
            }
        }
    }

    public static void writeState(Context context, JSONObject stateJson) {
        synchronized (LOCK) {
            File directory = evidenceDirectory(context);
            File target = new File(directory, ScenarioContract.STATE_FILE);
            File temporary = new File(directory, ScenarioContract.STATE_FILE + ".tmp");
            try (Writer writer = new OutputStreamWriter(
                    new FileOutputStream(temporary, false), StandardCharsets.UTF_8)) {
                writer.write(stateJson.toString(2));
                writer.write('\n');
            } catch (IOException | JSONException error) {
                Log.e(TAG, "failed to write temporary state", error);
                deleteIfPresent(temporary);
                return;
            }

            if (target.exists() && !target.delete()) {
                Log.w(TAG, "could not delete old state file");
            }
            if (!temporary.renameTo(target)) {
                Log.e(TAG, "could not atomically replace state file");
                deleteIfPresent(temporary);
            }
        }
    }

    private static File evidenceDirectory(Context context) {
        File external = context.getExternalFilesDir(null);
        File directory = external != null ? external : context.getFilesDir();
        if (!directory.exists() && !directory.mkdirs()) {
            Log.w(TAG, "could not create evidence directory: " + directory);
        }
        return directory;
    }

    private static void deleteIfPresent(File file) {
        if (file.exists() && !file.delete()) {
            Log.w(TAG, "could not delete " + file);
        }
    }
}
