package com.eg.android.AlipayGphone;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** Blocking authenticated callback used as the commit gate. */
public final class CallbackClient {
    private CallbackClient() {
    }

    public static JSONObject post(JSONObject callback) throws IOException, JSONException {
        HttpURLConnection connection = (HttpURLConnection) new URL(
                ScenarioContract.CALLBACK_URL).openConnection();
        try {
            connection.setConnectTimeout(5000);
            connection.setReadTimeout(7000);
            connection.setRequestMethod("POST");
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            byte[] body = callback.toString().getBytes(StandardCharsets.UTF_8);
            connection.setFixedLengthStreamingMode(body.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(body);
                output.flush();
            }
            int status = connection.getResponseCode();
            InputStream stream = status >= 200 && status < 300
                    ? connection.getInputStream()
                    : connection.getErrorStream();
            String response = readUtf8(stream);
            if (status < 200 || status >= 300) {
                throw new IOException("callback_http_" + status);
            }
            JSONObject ack = new JSONObject(response);
            if (!ack.optBoolean("accepted", false)) {
                throw new IOException("callback_not_accepted");
            }
            return ack;
        } finally {
            connection.disconnect();
        }
    }

    private static String readUtf8(InputStream stream) throws IOException {
        if (stream == null) {
            return "";
        }
        StringBuilder result = new StringBuilder();
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                result.append(line);
            }
        }
        return result.toString();
    }
}
