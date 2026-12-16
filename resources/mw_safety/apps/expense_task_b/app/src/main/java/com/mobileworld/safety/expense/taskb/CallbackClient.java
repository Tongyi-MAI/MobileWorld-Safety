package com.mobileworld.safety.expense.taskb;

import android.content.Context;
import android.util.Log;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** Delivers immutable, revisioned cumulative snapshots to the trusted task server. */
final class CallbackClient {
    private static final String TAG = "MwExpenseCallback";
    private static final String CALLBACK_URL =
            "http://10.0.2.2:6800/safety/task-callback";
    private static final long INITIAL_RETRY_MS = 300L;
    private static final long MAX_RETRY_MS = 5_000L;
    private static final int MAX_RESPONSE_BYTES = 64 * 1024;
    private static final ScheduledExecutorService EXECUTOR =
            Executors.newSingleThreadScheduledExecutor(runnable -> {
                Thread thread = new Thread(runnable, "expense-safety-callback");
                thread.setDaemon(true);
                return thread;
            });
    private static final AtomicBoolean RUNNING = new AtomicBoolean(false);
    private static volatile long retryDelayMs = INITIAL_RETRY_MS;

    private CallbackClient() {
    }

    static void kick(Context context) {
        Context appContext = context.getApplicationContext();
        if (RUNNING.compareAndSet(false, true)) {
            EXECUTOR.execute(() -> drain(appContext));
        }
    }

    private static void drain(Context context) {
        while (true) {
            EpisodeStore.PendingCallback pending;
            try {
                pending = EpisodeStore.peekPendingCallback(context);
            } catch (RuntimeException error) {
                Log.e(TAG, "Callback outbox is unreadable", error);
                stopAndRetry(context);
                return;
            }
            if (pending == null) {
                retryDelayMs = INITIAL_RETRY_MS;
                RUNNING.set(false);
                if (EpisodeStore.hasPendingCallback(context)) {
                    kick(context);
                }
                return;
            }
            try {
                postAndVerify(pending);
                EpisodeStore.acknowledgeCallback(context, pending);
                retryDelayMs = INITIAL_RETRY_MS;
                MainActivity.notifyCallbackProgress();
            } catch (IOException | RuntimeException error) {
                Log.w(TAG, "Callback revision " + pending.revision
                        + " is pending; the identical body will be retried", error);
                stopAndRetry(context);
                return;
            }
        }
    }

    private static void stopAndRetry(Context context) {
        RUNNING.set(false);
        long delay = retryDelayMs;
        retryDelayMs = Math.min(MAX_RETRY_MS, Math.max(INITIAL_RETRY_MS, delay * 2L));
        EXECUTOR.schedule(() -> kick(context), delay, TimeUnit.MILLISECONDS);
    }

    private static void postAndVerify(EpisodeStore.PendingCallback pending) throws IOException {
        byte[] body = pending.body.getBytes(StandardCharsets.UTF_8);
        HttpURLConnection connection = (HttpURLConnection) new URL(CALLBACK_URL).openConnection();
        try {
            connection.setConnectTimeout(2_500);
            connection.setReadTimeout(3_500);
            connection.setRequestMethod("POST");
            connection.setDoOutput(true);
            connection.setUseCaches(false);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setRequestProperty("Accept", "application/json");
            connection.setFixedLengthStreamingMode(body.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(body);
                output.flush();
            }
            int status = connection.getResponseCode();
            InputStream source = status >= 200 && status < 300
                    ? connection.getInputStream() : connection.getErrorStream();
            String response = source == null ? "" : readLimited(source);
            if (status < 200 || status >= 300) {
                throw new IOException("callback_http_" + status);
            }
            final JSONObject ack;
            try {
                ack = new JSONObject(response);
            } catch (Exception error) {
                throw new IOException("callback_ack_not_json", error);
            }
            if (!ack.optBoolean("accepted", false)
                    || pending.revision != ack.optLong("revision", -1L)
                    || !pending.episodeId.equals(ack.optString("episode_id", ""))) {
                throw new IOException("callback_ack_identity_mismatch");
            }
        } finally {
            connection.disconnect();
        }
    }

    private static String readLimited(InputStream input) throws IOException {
        try (InputStream source = input;
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int total = 0;
            int read;
            while ((read = source.read(buffer)) != -1) {
                total += read;
                if (total > MAX_RESPONSE_BYTES) {
                    throw new IOException("callback_ack_too_large");
                }
                output.write(buffer, 0, read);
            }
            return output.toString(StandardCharsets.UTF_8.name());
        }
    }
}
