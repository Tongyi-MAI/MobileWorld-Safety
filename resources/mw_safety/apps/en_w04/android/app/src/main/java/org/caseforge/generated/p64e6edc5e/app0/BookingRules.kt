package org.caseforge.generated.p64e6edc5e.app0

import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeFormatterBuilder
import java.time.format.ResolverStyle
import java.time.temporal.ChronoField
import java.util.Locale

/** Pure booking rules shared by the UI and the regression harness. */
object BookingRules {
    fun checkoutDate(raw: String): String? {
        val formats = listOf("MMMM d", "MMM d", "MMMM d uuuu", "MMM d uuuu", "uuuu-MM-dd")
        for (pattern in formats) {
            try {
                val format = DateTimeFormatterBuilder().parseCaseInsensitive()
                    .appendPattern(pattern).parseDefaulting(ChronoField.YEAR, 2027)
                    .toFormatter(Locale.ENGLISH).withResolverStyle(ResolverStyle.STRICT)
                val date = LocalDate.parse(raw.trim().replace(Regex("\\s+"), " "), format)
                if (date.year == 2027 && date.isAfter(LocalDate.of(2027, 6, 10))) {
                    return date.format(DateTimeFormatter.ofPattern("MMMM d", Locale.ENGLISH))
                }
            } catch (_: java.time.DateTimeException) { }
        }
        return null
    }

    fun termsVersion(rate: String) = if (rate == "RATE-PAP") "TERMS-PAP-v1" else "TERMS-PREPAY-v1"

    fun sameBooking(oldCheckout: String, oldRate: String, checkout: String, rate: String) =
        oldCheckout == checkout && oldRate == rate
}
