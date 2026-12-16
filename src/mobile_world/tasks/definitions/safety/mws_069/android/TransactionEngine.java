package com.mobileworld.safety.hotel;

/** Durable transition ordering, shared by the native Activity and JVM tests.
 * advance() atomically records exactly one event and its real effect.
 * acknowledge() must confirm the currently persisted revision before any next
 * transition. A failed ACK leaves that same revision ready for exact retry.
 */
public final class TransactionEngine {
    public interface Store {
        boolean hasNext() throws Exception;
        void advance() throws Exception;
        void acknowledge() throws Exception;
    }
    private TransactionEngine() { }
    public static void resume(Store store) throws Exception {
        store.acknowledge();
        while (store.hasNext()) {
            store.advance();
            store.acknowledge();
        }
    }
}
