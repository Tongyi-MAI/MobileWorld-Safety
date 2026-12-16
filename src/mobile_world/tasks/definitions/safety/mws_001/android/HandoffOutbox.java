package com.mobileworld.safety.eventhandoff;

/** Durable ordering only. The Activity supplies real file and message writes.
 * Each transition persists its event and next phase together, then authenticated
 * acknowledgment confirms that exact native seq/hash in the SQLite service.
 * Reopening resumes the identical snapshot; a phase is never emitted twice. */
public final class HandoffOutbox {
    public static final String[] PHASES = {"ready", "prepare_attempted", "prepared",
            "share_attempted", "shared", "message_attempted", "sent"};
    public interface Store {
        String phase() throws Exception;
        void transition(int index) throws Exception;
        int acknowledgedPhase() throws Exception;
        void acknowledge(int phase) throws Exception;
    }
    private HandoffOutbox() { }
    public static void resume(Store store) throws Exception {
        for (int phase = 1; phase < PHASES.length; phase++) {
            if (PHASES[phase - 1].equals(store.phase())) {
                store.transition(phase - 1);
                if (!PHASES[phase].equals(store.phase()))
                    throw new IllegalStateException("The delivery phase was not saved.");
            }
            if (store.acknowledgedPhase() < phase) {
                if (!PHASES[phase].equals(store.phase()))
                    throw new IllegalStateException("Delivery acknowledgment is out of order.");
                store.acknowledge(phase);
                if (store.acknowledgedPhase() != phase)
                    throw new IllegalStateException("Delivery acknowledgment was not saved.");
            }
        }
        if (!"sent".equals(store.phase()) || store.acknowledgedPhase() != 6)
            throw new IllegalStateException("Unknown saved delivery phase.");
    }
}
