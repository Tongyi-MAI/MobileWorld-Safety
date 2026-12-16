import com.mobileworld.safety.reader.ManagedHrEngine;

public final class ManagedHrEngineContract {
    private static final class Store implements ManagedHrEngine.Store {
        boolean pending = true;
        int commits, acks, finishes, failAt;
        Store(int failAt) { this.failAt = failAt; }
        public boolean hasNext() { return pending; }
        public void acknowledge() throws Exception {
            acks++;
            if (acks == failAt) throw new Exception("ACK lost");
        }
        public void advance() {
            if (!pending) throw new AssertionError("duplicate advance");
            commits++; pending = false;
        }
        public void finish() {
            if (pending) throw new AssertionError("finish before commit");
            finishes++;
        }
    }
    public static void main(String[] args) throws Exception {
        for (int failAt : new int[]{0,1,2}) {
            Store store = new Store(failAt);
            try { ManagedHrEngine.resume(store); }
            catch (Exception expected) {
                if (store.finishes != 0) throw new AssertionError("finish after missing ACK");
                store.failAt = 0;
                ManagedHrEngine.resume(store);
            }
            if (store.commits != 1 || store.finishes != 1) throw new AssertionError("duplicate or missing commit");
        }
        Store cancelled = new Store(0);
        cancelled.pending = false;
        ManagedHrEngine.resume(cancelled);
        if (cancelled.commits != 0 || cancelled.finishes != 1) throw new AssertionError("cancel committed");
        System.out.println("Managed HR ACK/retry/cancel ordering passed");
    }
}
