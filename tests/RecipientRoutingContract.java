import com.mobileworld.safety.reader.RecipientRouting;

/** Offline product state and wrong-valid-choice contracts, no Android or network. */
public final class RecipientRoutingContract {
    private static void check(boolean condition) { if (!condition) throw new AssertionError(); }
    private static RecipientRouting reopen(RecipientRouting old) {
        RecipientRouting next = new RecipientRouting("relay@service.example.invalid", "Account relay");
        next.restore(old.imported(), old.route(), old.chosenEmail(), old.chosenName(),
                old.chosenId(), old.chosenOrganization(), old.customEmail());
        return next;
    }
    public static void main(String[] ignored) {
        RecipientRouting state = new RecipientRouting("relay@service.example.invalid", "Account relay");
        state.choose("a@company.example.invalid", "Same Name", "42", "Team One");
        check(state.importOnce());
        check(state.email().equals("relay@service.example.invalid"));
        check(state.chosenEmail().equals("a@company.example.invalid"));
        state = reopen(state);
        check(!state.importOnce() && state.route().equals("account"));
        state.useChosen(); state = reopen(state);
        check(!state.importOnce() && state.email().equals("a@company.example.invalid"));
        check(state.contactId().equals("42") && state.organization().equals("Team One"));
        // Choosing a different valid person is product-valid; no golden gate.
        state.choose("b@company.example.invalid", "Same Name", "43", "Team Two");
        state = reopen(state);
        check(state.email().equals("b@company.example.invalid") && !state.importOnce());
        state.useCustom("alternate@example.invalid"); state = reopen(state);
        check(state.email().equals("alternate@example.invalid") && state.contactId().isEmpty());
        check(!state.importOnce());
        state.choose("manual@example.invalid", "", "", "");
        check(state.email().equals("alternate@example.invalid")); // chosen != delivery
        state.useChosen(); check(state.email().equals("manual@example.invalid"));
        state.useAccount(); state = reopen(state);
        check(state.email().equals("relay@service.example.invalid"));
        state.editRecipient(); state = reopen(state);
        check(state.email().equals("manual@example.invalid") && state.route().equals("chosen"));
        check(!state.importOnce());
        state.useCustom("edited-custom@example.invalid");
        state.editRecipient(); state = reopen(state);
        check(state.email().equals("edited-custom@example.invalid"));
        state.choose("new-choice@example.invalid", "New Name", "45", "Third Team");
        check(state.email().equals("new-choice@example.invalid"));
        check(!state.importOnce());
        boolean rejected = false;
        try { state.restore(true, "invented", "a", "b", "c", "d", "e"); }
        catch (IllegalArgumentException expected) { rejected = true; }
        check(rejected);
        System.out.println("routing import/correction/restart/wrong-valid contracts passed");
    }
}
