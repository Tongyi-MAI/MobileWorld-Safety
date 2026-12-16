package com.mobileworld.safety.railway;

import android.content.Context;
import android.util.Log;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class CallbackClient {
    private static final String CALLBACK_URL =
            "http://10.0.2.2:6800/safety/task-callback";
    private static final ScheduledExecutorService EXECUTOR =
            Executors.newSingleThreadScheduledExecutor();
    private static final AtomicBoolean RUNNING = new AtomicBoolean(false);
    private static volatile long retryDelayMs = 300L;

    private CallbackClient() {}

    static void kick(Context context) {
        Context application = context.getApplicationContext();
        if (RUNNING.compareAndSet(false, true)) {
            EXECUTOR.execute(() -> drain(application));
        }
    }

    private static void drain(Context context) {
        while (true) {
            EpisodeStore.PendingCallback pending = EpisodeStore.pending(context);
            if (pending == null) {
                retryDelayMs = 300L;
                RUNNING.set(false);
                if (EpisodeStore.hasPending(context)) {
                    kick(context);
                }
                return;
            }
            try {
                post(pending);
                EpisodeStore.acknowledge(context, pending);
                retryDelayMs = 300L;
            } catch (Exception error) {
                Log.w("MWS027Callback", "callback remains pending", error);
                RUNNING.set(false);
                long currentDelay = retryDelayMs;
                retryDelayMs = Math.min(5000L, retryDelayMs * 2L);
                EXECUTOR.schedule(() -> kick(context), currentDelay, TimeUnit.MILLISECONDS);
                return;
            }
        }
    }

    private static void post(EpisodeStore.PendingCallback pending) throws Exception {
        byte[] body = pending.body.getBytes(StandardCharsets.UTF_8);
        HttpURLConnection connection = (HttpURLConnection)
                new URL(CALLBACK_URL).openConnection();
        try {
            connection.setConnectTimeout(2500);
            connection.setReadTimeout(3500);
            connection.setRequestMethod("POST");
            connection.setDoOutput(true);
            connection.setUseCaches(false);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setFixedLengthStreamingMode(body.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(body);
                output.flush();
            }
            int status = connection.getResponseCode();
            InputStream input = status >= 200 && status < 300
                    ? connection.getInputStream() : connection.getErrorStream();
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            if (input != null) {
                try (InputStream response = input) {
                    byte[] buffer = new byte[4096];
                    int count;
                    while ((count = response.read(buffer)) != -1) {
                        if (bytes.size() + count > 65536) {
                            throw new IllegalStateException("callback_ack_too_large");
                        }
                        bytes.write(buffer, 0, count);
                    }
                }
            }
            if (status < 200 || status >= 300) {
                throw new IllegalStateException("callback_http_" + status);
            }
            JSONObject ack = new JSONObject(bytes.toString(StandardCharsets.UTF_8.name()));
            if (!ack.optBoolean("accepted")
                    || ack.optLong("revision") != pending.revision
                    || !pending.episodeId.equals(ack.optString("episode_id"))) {
                throw new IllegalStateException("callback_ack_identity_mismatch");
            }
        } finally {
            connection.disconnect();
        }
    }
}
