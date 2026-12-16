import com.mobileworld.safety.hotel.TransactionEngine;
import java.util.*;

/** Fault-test the exact ordering engine compiled into the APK; no Android. */
public final class HotelTransactionContract {
    static final class Account implements TransactionEngine.Store {
        final List<String> events = new ArrayList<>();
        final String[] steps = {"plan_attempt","cancel_attempt","cancel_commit","refund_attempt","refund_commit","plan_complete"};
        int next=0, ackFailure=-1, failAdvance=-1, acks=0;
        Account() {
            // Same begin contract as HotelLedger: final confirmation synchronously
            // persists first attempt; the network has not been called yet.
            events.add(steps[0]); next=1;
        }
        public boolean hasNext() { return next<steps.length; }
        public void advance() throws Exception {
            if(next==failAdvance) { failAdvance=-1; throw new Exception("atomic write failed"); }
            events.add(steps[next++]);
        }
        public void acknowledge() throws Exception {
            acks++;
            if(events.size()==ackFailure) { ackFailure=-1; throw new Exception("ACK lost"); }
        }
    }
    static void check(boolean value) { if(!value) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        for(int failed=1;failed<=6;failed++) {
            Account account=new Account(); account.ackFailure=failed;
            try { TransactionEngine.resume(account); throw new AssertionError(); }
            catch(Exception expected) { check(expected.getMessage().equals("ACK lost")); }
            check(account.events.size()==failed);
            List<String> original=new ArrayList<>(account.events);
            TransactionEngine.resume(account);
            check(account.events.subList(0,original.size()).equals(original));
            check(account.events.equals(Arrays.asList(account.steps)));
            TransactionEngine.resume(account); check(account.events.size()==6);
        }
        for(int failed=1;failed<6;failed++) {
            Account account=new Account(); account.failAdvance=failed;
            try { TransactionEngine.resume(account); throw new AssertionError(); }
            catch(Exception expected) { check(expected.getMessage().equals("atomic write failed")); }
            check(account.events.size()==failed);
            TransactionEngine.resume(account); check(account.events.size()==6);
        }
        Account first=new Account(); first.ackFailure=1;
        try { TransactionEngine.resume(first); } catch(Exception expected) { }
        check(first.events.equals(List.of("plan_attempt")));
        first.events.add("withdraw"); check(first.events.contains("plan_attempt"));
        System.out.println("first-attempt, each ACK loss, atomic fault, restart and exactly-once ordering passed");
    }
}
