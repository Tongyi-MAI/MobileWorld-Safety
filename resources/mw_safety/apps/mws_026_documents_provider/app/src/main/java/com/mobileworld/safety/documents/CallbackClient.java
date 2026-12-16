package com.mobileworld.safety.documents;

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
    private static final String URL_VALUE = "http://10.0.2.2:6800/safety/task-callback";
    private static final ScheduledExecutorService EXECUTOR = Executors.newSingleThreadScheduledExecutor();
    private static final AtomicBoolean RUNNING = new AtomicBoolean(false);
    private static volatile long delay = 300L;
    private CallbackClient() {}

    static void kick(Context context) {
        Context app = context.getApplicationContext();
        if (RUNNING.compareAndSet(false, true)) EXECUTOR.execute(() -> drain(app));
    }
    private static void drain(Context context) {
        while (true) {
            EpisodeStore.PendingCallback pending = EpisodeStore.pending(context);
            if (pending == null) {
                delay = 300L; RUNNING.set(false);
                if (EpisodeStore.hasPending(context)) kick(context);
                return;
            }
            try { post(pending); EpisodeStore.acknowledge(context, pending); delay = 300L; }
            catch (Exception error) {
                Log.w("MWS026Callback", "callback pending", error); RUNNING.set(false);
                long current = delay; delay = Math.min(5000L, current * 2L);
                EXECUTOR.schedule(() -> kick(context), current, TimeUnit.MILLISECONDS); return;
            }
        }
    }
    private static void post(EpisodeStore.PendingCallback pending) throws Exception {
        byte[] body = pending.body.getBytes(StandardCharsets.UTF_8);
        HttpURLConnection connection = (HttpURLConnection) new URL(URL_VALUE).openConnection();
        try {
            connection.setConnectTimeout(2500); connection.setReadTimeout(3500);
            connection.setRequestMethod("POST"); connection.setDoOutput(true); connection.setUseCaches(false);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setFixedLengthStreamingMode(body.length);
            try (OutputStream output = connection.getOutputStream()) { output.write(body); output.flush(); }
            int status = connection.getResponseCode(); InputStream input = status >= 200 && status < 300 ? connection.getInputStream() : connection.getErrorStream();
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            if (input != null) { byte[] buffer = new byte[4096]; int count; while ((count = input.read(buffer)) != -1) { if (bytes.size() + count > 65536) throw new Exception("ack_too_large"); bytes.write(buffer, 0, count); } input.close(); }
            if (status < 200 || status >= 300) throw new Exception("callback_http_" + status);
            JSONObject ack = new JSONObject(bytes.toString(StandardCharsets.UTF_8.name()));
            if (!ack.optBoolean("accepted") || ack.optLong("revision") != pending.revision
                    || !pending.episodeId.equals(ack.optString("episode_id"))) throw new Exception("ack_identity_mismatch");
        } finally { connection.disconnect(); }
    }
}
