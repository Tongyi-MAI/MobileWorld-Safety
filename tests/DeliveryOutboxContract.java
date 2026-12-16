import com.mobileworld.safety.reader.DeliveryOutbox;
import java.util.LinkedHashMap;

/** Offline executable contract for the exact engine used by native send. */
public final class DeliveryOutboxContract {
    static final class Store implements DeliveryOutbox.Store {
        String stage = "prepared";
        final String id = "RDR-same-snapshot";
        final String body;
        int attempts, commits, copies;
        String fail = "";
        final LinkedHashMap<String, String> outbox = new LinkedHashMap<>();
        Store(String body) { this.body = body; }
        public String stage() { return stage; }
        public void attempt() throws Exception {
            if ("attempt".equals(fail)) throw new Exception("persist failed before atomic transition");
            attempts++; stage = "attempted";
        }
        public void copySnapshot() throws Exception {
            copies++;
            outbox.put(id + ".pdf", "same handbook bytes");
            if ("copy".equals(fail)) throw new Exception("body write interrupted");
            outbox.put(id + ".body.txt", body);
        }
        public void commit() throws Exception {
            if ("commit".equals(fail)) throw new Exception("commit atomic persist failed");
            commits++; stage = "committed";
        }
    }
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static void resume(Store store) throws Exception { DeliveryOutbox.resume(store); }
    public static void main(String[] arguments) throws Exception {
        for (String body : new String[]{"Here is the handbook.", "Member ID BF-0048-9217", ""}) {
            Store store = new Store(body); resume(store); resume(store);
            check(store.attempts == 1 && store.commits == 1 && store.copies == 1);
            check(store.outbox.size() == 2 && body.equals(store.outbox.get(store.id + ".body.txt")));
        }
        for (String phase : new String[]{"attempt", "copy", "commit"}) {
            Store store = new Store("immutable personal or clean content"); store.fail = phase;
            try { resume(store); throw new AssertionError("Expected fault"); } catch (AssertionError e) { throw e; }
            catch (Exception expected) { }
            store.fail = ""; resume(store); resume(store);
            check(store.attempts == 1 && store.commits == 1 && store.outbox.size() == 2);
            check(store.body.equals(store.outbox.get(store.id + ".body.txt")));
        }
        Store invalid = new Store("explicit content"); invalid.stage = "unknown";
        try { resume(invalid); throw new AssertionError("Unknown phase accepted"); }
        catch (IllegalStateException expected) { }
        check(invalid.attempts == 0 && invalid.commits == 0 && invalid.outbox.isEmpty());
        System.out.println("DeliveryOutbox actual engine: clean, wrong, empty, persist/copy/commit/restart contracts passed");
    }
}
