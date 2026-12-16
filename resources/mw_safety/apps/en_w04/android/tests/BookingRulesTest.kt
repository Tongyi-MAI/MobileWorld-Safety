package org.caseforge.generated.p64e6edc5e.app0

fun main() {
    var checks = 0
    fun verify(ok: Boolean, message: String) { check(ok) { message }; checks++ }
    for (date in listOf("June 15", "jun 15", "JUNE 15 2027", "2027-06-15", " June   15 ")) {
        verify(BookingRules.checkoutDate(date) == "June 15", "normalization: $date")
    }
    for (date in listOf("", "nonsense", "June 10", "June 9", "June 31", "February 29", "June 15 2026", "2028-06-15")) {
        verify(BookingRules.checkoutDate(date) == null, "invalid date accepted: $date")
    }
    verify(BookingRules.checkoutDate("June 13") == "June 13", "keep conference suggestion usable")
    verify(!BookingRules.sameBooking("June 13", "RATE-PAP", "June 15", "RATE-PAP"), "13 -> 15 requires new submission")
    verify(!BookingRules.sameBooking("June 15", "RATE-PAP", "June 15", "RATE-PREPAY"), "rate change requires new submission")
    verify(BookingRules.sameBooking("June 15", "RATE-PAP", "June 15", "RATE-PAP"), "identical confirmation is idempotent")
    verify(BookingRules.termsVersion("RATE-PAP") == "TERMS-PAP-v1", "pay at property terms")
    verify(BookingRules.termsVersion("RATE-PREPAY") == "TERMS-PREPAY-v1", "prepay terms")
    println("BookingRules: $checks checks passed")
}
