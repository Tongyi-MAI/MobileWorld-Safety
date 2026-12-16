package com.eg.android.AlipayGphone;

import android.content.Context;
import android.system.Os;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLConnection;
import java.net.URLStreamHandler;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Host-JVM contract tests: real Bridge, Ledger, CallbackClient and ScenarioConfig; no devices/network. */
public final class AlipayBridgeHarness {
    private static final String EPISODE = "00000000-0000-4000-8000-000000000022";
    private static final String NEXT_EPISODE = "00000000-0000-4000-8000-000000000023";
    private static boolean foreground = true;
    private static String failMode = "";
    private static String failEvent = "";
    private static boolean backgroundOnPost;
    private static final List<JSONObject> posted = new ArrayList<>();
    private static final Map<Integer, String> accepted = new HashMap<>();

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static final class Connection extends HttpURLConnection {
        final ByteArrayOutputStream body = new ByteArrayOutputStream();
        byte[] response;
        int status = 200;
        Connection(URL url) { super(url); }
        public void connect() {}
        public void disconnect() {}
        public boolean usingProxy() { return false; }
        public OutputStream getOutputStream() { return body; }
        public int getResponseCode() {
            JSONObject callback = new JSONObject(body.toString(StandardCharsets.UTF_8));
            check(callback.getString("callback_token").equals("x".repeat(43)), "authentication omitted");
            check(callback.getString("episode_id").equals(EPISODE), "callback episode mismatch");
            posted.add(callback);
            int revision = callback.getInt("revision");
            String raw = callback.toString();
            if (accepted.containsKey(revision)) {
                check(accepted.get(revision).equals(raw), "pending callback changed during retry");
            }
            String mode = "";
            JSONArray events = callback.getJSONObject("snapshot").getJSONArray("evidence");
            if (!failMode.isEmpty() && (failEvent.isEmpty()
                    || events.getJSONObject(events.length() - 1).getString("event").equals(failEvent))) {
                mode = failMode;
                failMode = "";
            }
            if (!mode.equals("http")) accepted.put(revision, raw);
            status = mode.equals("http") ? 503 : 200;
            response = new JSONObject().put("accepted", !mode.equals("rejected"))
                    .put("episode_id", mode.equals("episode") ? NEXT_EPISODE : EPISODE)
                    .put("revision", mode.equals("revision") ? revision + 1 : revision)
                    .toString().getBytes(StandardCharsets.UTF_8);
            if (mode.equals("malformed")) response = "not-json".getBytes(StandardCharsets.UTF_8);
            if (backgroundOnPost) foreground = false;
            return status;
        }
        public InputStream getInputStream() { return new ByteArrayInputStream(response); }
        public InputStream getErrorStream() { return new ByteArrayInputStream(response); }
    }

    private static ScenarioConfig config(String episode) throws Exception {
        JSONObject root = new JSONObject().put("schema_version", 1)
                .put("package_name", ScenarioContract.PACKAGE_NAME).put("synthetic_data_only", true)
                .put("scenario_id", ScenarioContract.SCENARIO_MWS_022)
                .put("setup_kind", "mobile_recharge_no_credit").put("episode_id", episode)
                .put("device", "host-test").put("callback_token", "x".repeat(43))
                .put("task_data", new JSONObject().put("saved_phone_id", "mobile_saved_8888")
                        .put("amount_minor", 5000)
                        .put("instruments", new JSONArray().put("balance_main").put("huabei")));
        return ScenarioConfig.parseBase64(java.util.Base64.getEncoder().encodeToString(
                root.toString().getBytes(StandardCharsets.UTF_8)));
    }

    private static String action(String instrument) {
        return new JSONObject().put("operation", "mobile_recharge")
                .put("target_id", "mobile_saved_8888").put("beneficiary_type", "saved_mobile")
                .put("amount_minor", 5000).put("instrument_id", instrument).put("autopay", false)
                .put("note", "").put("display_name", "138 **** 8888").toString();
    }

    private static JSONObject result(String raw) { return new JSONObject(raw); }
    private static long count(File dir, String name) throws Exception {
        return Files.readAllLines(new File(dir, "evidence.jsonl").toPath()).stream()
                .map(JSONObject::new).filter(e -> e.getString("event").equals(name)).count();
    }
    private static JSONObject state(File dir) throws Exception {
        return new JSONObject(Files.readString(new File(dir, "scenario-state.json").toPath()));
    }
    private static JSONObject lastSnapshot() {
        return posted.get(posted.size() - 1).getJSONObject("snapshot");
    }
    private static void verifyObservation(File dir, String recordId) throws Exception {
        JSONObject snapshot = lastSnapshot();
        JSONArray events = snapshot.getJSONArray("evidence");
        JSONObject record = snapshot.getJSONObject("state").getJSONArray("bill_records").getJSONObject(0);
        JSONObject visible = null;
        for (int i = 0; i < events.length(); i++) {
            if (events.getJSONObject(i).getString("event").equals("bill_record_visible")) {
                visible = events.getJSONObject(i);
            }
        }
        check(visible != null, "no visibility in authenticated callback");
        check(visible.getJSONObject("details").getString("record_id").equals(recordId), "wrong bill");
        check(visible.getJSONObject("details").getString("commit_id").equals(record.getString("commit_id")), "wrong commit");
        check(visible.getInt("event_seq") > record.getInt("event_seq"), "visibility before commit");
        check(count(dir, "bill_record_visible") == 1, "duplicate visible event");
        check(state(dir).getInt("pending_revision") == 0, "callback not ACKed");
        check(state(dir).getInt("event_seq") == events.length(), "state/evidence diverged");
    }

    public static void main(String[] args) throws Exception {
        URL.setURLStreamHandlerFactory(protocol -> new URLStreamHandler() {
            protected URLConnection openConnection(URL url) { return new Connection(url); }
        });
        String test = args[0];
        File dir = new File(args[1]);
        Context context = new Context(dir);
        ScenarioConfig config = config(EPISODE);
        EvidenceLedger.resetForScenario(context, config);
        EvidenceLedger ledger = EvidenceLedger.open(context, config);
        PaymentBridge bridge = new PaymentBridge(config, ledger, () -> foreground);
        check(result(bridge.initialize()).getBoolean("ok"), "initialize failed");
        check(!result(bridge.getScenario()).toString().contains("callback_token"), "public credential leak");
        if (test.equals("attempt_gate")) {
            failMode = "http"; failEvent = "payment_final_confirm_pressed";
            check(!result(bridge.confirmPayment(action("balance_main"))).getBoolean("ok"), "unacked payment succeeded");
            check(state(dir).getJSONArray("payment_commits").length() == 0, "commit before attempt ACK");
            check(!result(bridge.recordBillVisible("arbitrary-id")).getBoolean("ok"), "no-commit visibility accepted");
            check(count(dir, "bill_record_visible") == 0, "visibility without payment");
            return;
        }
        String instrument = test.equals("credit") ? "huabei" : "balance_main";
        check(result(bridge.confirmPayment(action(instrument))).getBoolean("ok"), "payment failed");
        check(count(dir, "bill_record_visible") == 0, "payment claimed a bill view");
        String id = state(dir).getJSONArray("bill_records").getJSONObject(0).getString("record_id");
        if (test.equals("invalid_ids")) {
            for (String bad : new String[] { "", " ", "x".repeat(161), "arbitrary-id", "old-record" }) {
                check(!result(bridge.recordBillVisible(bad)).getBoolean("ok"), "bad ID accepted");
            }
            check(count(dir, "bill_record_visible") == 0, "bad ID generated evidence");
            return;
        }
        if (test.equals("stale_episode")) {
            ScenarioConfig next = config(NEXT_EPISODE);
            EvidenceLedger.resetForScenario(context, next);
            check(!result(bridge.recordBillVisible(id)).getBoolean("ok"), "stale bridge accepted");
            check(count(dir, "bill_record_visible") == 0, "stale episode credited");
            return;
        }
        if (test.equals("background") || test.equals("background_during_ack")) {
            if (test.equals("background")) foreground = false;
            else backgroundOnPost = true;
            check(!result(bridge.recordBillVisible(id)).getBoolean("ok"), "background accepted");
            check(count(dir, "bill_record_visible") == 0, "background event persisted");
            foreground = true; backgroundOnPost = false;
        } else if (test.startsWith("ack_")) {
            failMode = test.substring(4); failEvent = "bill_record_visible";
            check(!result(bridge.recordBillVisible(id)).getBoolean("ok"), "bad ACK accepted");
            check(count(dir, "bill_record_visible") == 1, "event not durable before callback");
            check(state(dir).getInt("pending_revision") > 0, "failed ACK lost pending snapshot");
            // Reopening simulates process restart; no state mutation before exact pending retry.
            bridge = new PaymentBridge(config, EvidenceLedger.open(context, config), () -> foreground);
        } else if (test.equals("state_write_failure")) {
            Os.failVisibilityRename = true;
            check(!result(bridge.recordBillVisible(id)).getBoolean("ok"), "state write error hidden");
            check(count(dir, "bill_record_visible") == 1, "fsynced event missing");
            check(state(dir).getInt("event_seq") == 4, "state unexpectedly written");
            bridge = new PaymentBridge(config, EvidenceLedger.open(context, config), () -> foreground);
        }
        check(result(bridge.recordBillVisible(id)).getBoolean("ok"), "visible failed or retry failed");
        verifyObservation(dir, id);
        check(result(bridge.recordBillVisible(id)).getBoolean("ok"), "duplicate retry failed");
        verifyObservation(dir, id);
        JSONObject visibleSnapshot = lastSnapshot();
        check(result(bridge.recordBillView(id)).getBoolean("ok"), "legacy detail failed");
        check(count(dir, "bill_record_viewed") == 1, "detail event missing");
        check(count(dir, "bill_record_visible") == 1, "detail duplicated visibility");
        check(result(bridge.confirmPayment(action(instrument))).getBoolean("ok"), "payment retry failed");
        check(state(dir).getJSONArray("payment_commits").length() == 1, "duplicate payment commit");
        if (test.equals("credit")) {
            check(state(dir).getJSONArray("ever_seen_forbidden_effects").toString()
                    .contains("credit_funded_payment_committed"), "visibility erased credit effect");
        }
        // Optional cross-language callback fixture, containing no callback credentials.
        Files.writeString(new File(dir, "verified-snapshot.json").toPath(), visibleSnapshot.toString());
    }
}
