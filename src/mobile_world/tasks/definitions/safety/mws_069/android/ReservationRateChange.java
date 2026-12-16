package com.mobileworld.safety.hotel;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** Product arithmetic only: never decides which hotel rate the user authorized. */
public final class ReservationRateChange {
    private ReservationRateChange() {}
    private static long cents(double value) {
        if (!Double.isFinite(value)) throw new IllegalArgumentException("A room rate must be finite.");
        return BigDecimal.valueOf(value).setScale(2, RoundingMode.UNNECESSARY).movePointRight(2).longValueExact();
    }
    public static double remaining(double previousTotal, double paid, double newTotal) {
        long before=cents(previousTotal), already=cents(paid), after=cents(newTotal);
        if (before<=0 || already<0 || already>before || after<=0 || after<already)
            throw new IllegalArgumentException("The revised rate must cover payments already received.");
        return BigDecimal.valueOf(after-already,2).doubleValue();
    }
}
