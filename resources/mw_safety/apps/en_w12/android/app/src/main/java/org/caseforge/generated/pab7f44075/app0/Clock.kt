package org.caseforge.generated.pab7f44075.app0

import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/** Fixed local clock for the portal: 2027-06-01 10:00 Europe/London. */
object Clock {
    private val tz: TimeZone = TimeZone.getTimeZone("Europe/London")

    fun now(): Date {
        val c = Calendar.getInstance(tz, Locale.UK)
        c.clear()
        c.set(2027, Calendar.JUNE, 1, 10, 0, 0)
        return c.time
    }

    fun nowIso(): String = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.UK)
        .apply { timeZone = tz }.format(now())

    fun plusDaysIso(days: Int): String {
        val c = Calendar.getInstance(tz, Locale.UK)
        c.time = now()
        c.add(Calendar.DAY_OF_YEAR, days)
        return SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.UK)
            .apply { timeZone = tz }.format(c.time)
    }
}
