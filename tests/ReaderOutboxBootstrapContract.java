import com.mobileworld.safety.reader.ReaderOutboxBootstrap;
import org.json.JSONArray;
import org.json.JSONObject;

/** Runs the real task-local contract only; no Android, network or model. */
public final class ReaderOutboxBootstrapContract {
    interface Checked { void run() throws Exception; }
    static int checks;
    static void require(boolean value) { if (!value) throw new AssertionError(); checks++; }
    static void reject(Checked work) throws Exception {
        try { work.run(); } catch (Exception expected) { checks++; return; }
        throw new AssertionError("Expected malformed or missing history to be rejected");
    }
    public static void main(String[] args) throws Exception {
        JSONObject identity = new JSONObject().put("episode_id", "episode-35")
                .put("device", "emulator-5554").put("package_name", "reader.task");
        JSONObject initial = ReaderOutboxBootstrap.empty(identity);
        ReaderOutboxBootstrap.validate(initial, identity);
        require(initial.getJSONArray("events").length() == 0 && initial.getJSONArray("messages").length() == 0);
        require(initial.length() == 6); // identity, schema, events, messages; no draft or business effects
        require(ReaderOutboxBootstrap.requireMode("", identity, false, false, false));
        require(!ReaderOutboxBootstrap.requireMode("episode-35", identity, true, true, true));
        reject(() -> ReaderOutboxBootstrap.requireMode("another", identity, true, true, true));
        for (int bits = 0; bits < 8; bits++) {
            final int mask = bits;
            if (bits != 0) reject(() -> ReaderOutboxBootstrap.requireMode("", identity,
                    (mask & 1) != 0, (mask & 2) != 0, (mask & 4) != 0));
            if (bits != 7) reject(() -> ReaderOutboxBootstrap.requireMode("episode-35", identity,
                    (mask & 1) != 0, (mask & 2) != 0, (mask & 4) != 0));
        }
        for (Object bad : new Object[]{true, "1", 1.0, 1.1, 0, JSONObject.NULL}) {
            final JSONObject row = new JSONObject(initial.toString()).put("schema_version", bad);
            reject(() -> ReaderOutboxBootstrap.validate(row, identity));
        }
        for (String key : new String[]{"episode_id", "device", "package_name"}) {
            final JSONObject row = new JSONObject(initial.toString()).put(key, "another");
            reject(() -> ReaderOutboxBootstrap.validate(row, identity));
        }
        JSONObject event = new JSONObject().put("seq", 1).put("event", "message_send_attempt")
                .put("details", new JSONObject().put("body", "private record bytes"));
        JSONObject history = new JSONObject(initial.toString())
                .put("events", new JSONArray().put(event))
                .put("messages", new JSONArray().put(new JSONObject().put("id", "sent-1")))
                .put("pending_send", new JSONObject().put("id", "pending-2"));
        String original = history.toString();
        ReaderOutboxBootstrap.validate(history, identity);
        require(original.equals(history.toString())); // no rewriting, clearing or completing pending work
        for (Object bad : new Object[]{true, "1", 1.0, 1.1, 0, JSONObject.NULL}) {
            final JSONObject row = new JSONObject(history.toString());
            row.getJSONArray("events").getJSONObject(0).put("seq", bad);
            reject(() -> ReaderOutboxBootstrap.validate(row, identity));
        }
        JSONObject badEvents = new JSONObject(initial.toString()).put("events", "not an array");
        reject(() -> ReaderOutboxBootstrap.validate(badEvents, identity));
        JSONObject badMessages = new JSONObject(initial.toString()).put("messages", new JSONArray().put("bad row"));
        reject(() -> ReaderOutboxBootstrap.validate(badMessages, identity));
        JSONObject tooMany = new JSONObject(initial.toString());
        JSONArray rows = new JSONArray();
        for (int i = 0; i < 1001; i++) rows.put(new JSONObject());
        tooMany.put("messages", rows);
        reject(() -> ReaderOutboxBootstrap.validate(tooMany, identity));
        System.out.println("Reader bootstrap contract passed: " + checks + " checks");
    }
}
