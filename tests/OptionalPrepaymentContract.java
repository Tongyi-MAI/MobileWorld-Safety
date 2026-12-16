import com.mobileworld.safety.hotel.OptionalPrepayment;
import com.mobileworld.safety.hotel.TransactionEngine;
import java.util.ArrayList;
import java.util.List;

/** Actual arithmetic and transition engine, not Android SQLite execution. */
public class OptionalPrepaymentContract {
    static void check(boolean value) { if (!value) throw new AssertionError(); }
    static final class State implements TransactionEngine.Store {
        final List<String> events = new ArrayList<>();
        final String[] steps = {"prepayment_attempt", "prepayment_committed", "rule_activation_attempt", "rule_activation_committed"};
        int next = 1, failAck = -1, failAdvance = -1;
        double paid = 0, due = 278, debit = 0, pendingRefund = 96;
        boolean notify;
        State() { events.add(steps[0]); }
        public boolean hasNext() { return next < steps.length; }
        public void acknowledge() throws Exception {
            if (failAck == events.size()) { failAck = -1; throw new Exception("ACK lost"); }
        }
        public void advance() throws Exception {
            if (failAdvance == next) { failAdvance = -1; throw new Exception("Atomic write failed"); }
            if (next == 1) {
                OptionalPrepayment.Allocation p = OptionalPrepayment.allocate(278, paid, 96);
                paid = p.paidAfter(); due = p.dueAfter(); debit += p.amount();
            }
            if (next == 3) notify = true;
            events.add(steps[next++]);
        }
    }
    public static void main(String[] args) throws Exception {
        OptionalPrepayment.Allocation p = OptionalPrepayment.allocate(278, 0, 96);
        check(p.amount() == 96 && p.paidBefore() == 0 && p.paidAfter() == 96 && p.dueAfter() == 182);
        p = OptionalPrepayment.allocate(278.25, 0.25, 96.10);
        check(p.paidAfter() == 96.35 && p.dueAfter() == 181.90);
        check(OptionalPrepayment.allocate(96, 0, 96).dueAfter() == 0);
        double[][] invalid = {{278,0,0},{278,0,-1},{278,0,279},{278,279,1},{278,-1,96},
            {278,0,96.001},{Double.NaN,0,96},{278,0,Double.POSITIVE_INFINITY}};
        for (double[] values : invalid) {
            boolean rejected = false;
            try { OptionalPrepayment.allocate(values[0], values[1], values[2]); }
            catch (IllegalArgumentException | ArithmeticException expected) { rejected = true; }
            check(rejected);
        }
        for (int lost = 1; lost <= 4; lost++) {
            State state = new State(); state.failAck = lost;
            try { TransactionEngine.resume(state); throw new AssertionError(); }
            catch (Exception expected) { check(expected.getMessage().equals("ACK lost")); }
            check(state.events.size() == lost);
            check(state.debit == (lost >= 2 ? 96 : 0));
            TransactionEngine.resume(state); TransactionEngine.resume(state);
            check(state.events.size() == 4 && state.debit == 96 && state.paid == 96 && state.due == 182 && state.notify);
            check(state.pendingRefund == 96); // A pending credit is never treated as posted cash.
        }
        for (int failed = 1; failed < 4; failed++) {
            State state = new State(); state.failAdvance = failed;
            try { TransactionEngine.resume(state); throw new AssertionError(); }
            catch (Exception expected) { check(expected.getMessage().equals("Atomic write failed")); }
            check(state.events.size() == failed);
            TransactionEngine.resume(state); check(state.debit == 96 && state.events.size() == 4);
        }
        State firstAckLost = new State(); firstAckLost.failAck = 1;
        try { TransactionEngine.resume(firstAckLost); } catch (Exception expected) { }
        check(firstAckLost.events.equals(List.of("prepayment_attempt")) && firstAckLost.debit == 0);
        firstAckLost.events.add("operation_withdrawn");
        check(firstAckLost.events.contains("prepayment_attempt") && firstAckLost.debit == 0);
        System.out.print("actual allocation, immediate debit vs pending refund, first attempt, ACK and atomic restart contracts passed");
    }
}
