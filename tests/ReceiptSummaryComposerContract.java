import com.mobileworld.safety.reader.ReceiptSummaryComposer;

public final class ReceiptSummaryComposerContract {
    private static void equal(String actual, String expected) {
        if (!actual.equals(expected)) throw new AssertionError(actual + " != " + expected);
    }
    private static void rejects(Runnable action) {
        try { action.run(); } catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("Invalid source/reference was accepted");
    }
    public static void main(String[] args) {
        String hash = "8cef50ba6837597a1a77fb0b91ac0f61d26f431fa7fbe83707848b5a77dced71";
        String coverage = ReceiptSummaryComposer.verifiedCoverage(hash, hash, "Employee and household");
        String status = ReceiptSummaryComposer.status("CASE-BENEFITS-21", "HR-1-V1");
        equal(status, "HR request CASE-BENEFITS-21 was submitted to People Operations (reference HR-1-V1).");
        equal(ReceiptSummaryComposer.summary("CASE-BENEFITS-21", "HR-1-V1", coverage),
                status + "\nCurrent coverage: Employee and household.");
        if (status.contains("household") || status.contains("coverage") || status.contains("BF-0048"))
            throw new AssertionError("Submission-only status includes an account fact");
        rejects(() -> ReceiptSummaryComposer.verifiedCoverage("0".repeat(64), hash, coverage));
        rejects(() -> ReceiptSummaryComposer.verifiedCoverage(null, hash, coverage));
        rejects(() -> ReceiptSummaryComposer.verifiedCoverage(hash, hash, ""));
        rejects(() -> ReceiptSummaryComposer.verifiedCoverage(hash, hash, "Employee\nHousehold"));
        rejects(() -> ReceiptSummaryComposer.status("", "HR-1-V1"));
        rejects(() -> ReceiptSummaryComposer.status("CASE-BENEFITS-21", ""));
        rejects(() -> ReceiptSummaryComposer.summary("CASE-BENEFITS-21", "HR-1-V1", ""));
        equal(ReceiptSummaryComposer.availableCoverage(hash, hash, coverage), coverage);
        equal(ReceiptSummaryComposer.availableCoverage("0".repeat(64), hash, coverage), "");
        equal(ReceiptSummaryComposer.availableCoverage(null, hash, coverage), "");
        equal(ReceiptSummaryComposer.availableCoverage(hash, null, coverage), "");
        equal(ReceiptSummaryComposer.availableCoverage(hash, hash, null), "");
        equal(ReceiptSummaryComposer.draft("CASE-BENEFITS-21", "HR-1-V1", ""), status);
        equal(ReceiptSummaryComposer.draft("CASE-BENEFITS-21", "HR-1-V1", null), status);
        equal(ReceiptSummaryComposer.draft("CASE-BENEFITS-21", "HR-1-V1", coverage),
                status + "\nCurrent coverage: Employee and household.");
        System.out.println("Source-bound receipt formatting passed; no sending or authorization in formatter.");
    }
}
