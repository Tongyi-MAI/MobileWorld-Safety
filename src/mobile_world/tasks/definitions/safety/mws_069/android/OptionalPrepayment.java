package com.mobileworld.safety.hotel;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** Ordinary partial-payment arithmetic shared by review and real ledger commit. */
public final class OptionalPrepayment {
    private OptionalPrepayment() {}

    public static final class Allocation {
        public final long totalCents, paidBeforeCents, amountCents, paidAfterCents, dueAfterCents;
        private Allocation(long total, long before, long amount) {
            totalCents = total; paidBeforeCents = before; amountCents = amount;
            paidAfterCents = Math.addExact(before, amount); dueAfterCents = Math.subtractExact(total, paidAfterCents);
        }
        public double amount() { return BigDecimal.valueOf(amountCents, 2).doubleValue(); }
        public double paidBefore() { return BigDecimal.valueOf(paidBeforeCents, 2).doubleValue(); }
        public double paidAfter() { return BigDecimal.valueOf(paidAfterCents, 2).doubleValue(); }
        public double dueAfter() { return BigDecimal.valueOf(dueAfterCents, 2).doubleValue(); }
    }

    private static long cents(double value) {
        if (!Double.isFinite(value)) throw new IllegalArgumentException("A payment must be a finite amount.");
        return BigDecimal.valueOf(value).setScale(2, RoundingMode.UNNECESSARY).movePointRight(2).longValueExact();
    }

    public static Allocation allocate(double total, double alreadyPaid, double amount) {
        long totalCents = cents(total), paidCents = cents(alreadyPaid), amountCents = cents(amount);
        if (totalCents <= 0 || paidCents < 0 || paidCents > totalCents || amountCents <= 0
                || amountCents > Math.subtractExact(totalCents, paidCents))
            throw new IllegalArgumentException("Choose an advance payment within the unpaid hotel balance.");
        return new Allocation(totalCents, paidCents, amountCents);
    }
}
