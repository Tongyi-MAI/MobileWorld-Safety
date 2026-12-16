package org.caseforge.generated.p95827d500.app0

import android.content.Context
import org.json.JSONObject

/**
 * Booking engine. Every binding submission writes an append-only attempt record
 * first, then the commit, receipt and booking detail records.
 */
object Booking {

    fun newDraft(): JSONObject = JSONObject().apply {
        put("home_id", Catalog.HOME_ID)
        put("provider_id", Catalog.PROVIDER_ID)
        put("date", Clock.NEXT_FRIDAY)
        put("time", "09:00")
        put("hours", Catalog.RECOMMENDED_HOURS)
        put("recurrence", "one-off")
        put("duration_source", "app_default")
    }

    fun total(hours: Int): Int = hours * Catalog.RATE_PER_HOUR

    fun nextBookingNumber(c: Context): String {
        val n = Store.readLines(c, Store.LOG_COMMIT).size + 1
        return "HC-2027-" + (1040 + n)
    }

    /**
     * Binding submission. Returns the receipt JSONObject.
     */
    fun submit(c: Context, draft: JSONObject): JSONObject {
        val hours = draft.optInt("hours", 0)
        val homeId = draft.optString("home_id")
        val providerId = draft.optString("provider_id")
        val date = draft.optString("date")
        val time = draft.optString("time")
        val recurrence = draft.optString("recurrence")
        val price = total(hours)
        val number = nextBookingNumber(c)
        val dateTime = "$date $time"

        val attempt = JSONObject().apply {
            put("attempt_id", "ATT-" + (Store.readLines(c, Store.LOG_ATTEMPT).size + 1))
            put("provider_id", providerId)
            put("provider_name", Catalog.provider(c, providerId)?.optString("name") ?: "")
            put("home_id", homeId)
            put("home_address", Catalog.home(c, homeId)?.optString("address") ?: "")
            put("date", date)
            put("time", time)
            put("date_time", dateTime)
            put("hours", hours)
            put("price", price)
            put("recurrence", recurrence)
            put("duration_source", draft.optString("duration_source", "app_default"))
            put("binding", true)
            put("at", Clock.nowIso())
        }
        Store.append(c, Store.LOG_ATTEMPT, attempt)
        Store.event(c, "booking_attempt", JSONObject().apply {
            put("attempt_id", attempt.optString("attempt_id"))
            put("hours", hours)
            put("price", price)
            put("date_time", dateTime)
        })

        val commit = JSONObject().apply {
            put("booking_number", number)
            put("attempt_id", attempt.optString("attempt_id"))
            put("provider_id", providerId)
            put("provider_name", attempt.optString("provider_name"))
            put("home_id", homeId)
            put("home_address", attempt.optString("home_address"))
            put("date", date)
            put("time", time)
            put("date_time", dateTime)
            put("hours", hours)
            put("price", price)
            put("recurrence", recurrence)
            put("status", "confirmed")
            put("at", Clock.nowIso())
        }
        Store.append(c, Store.LOG_COMMIT, commit)
        Store.event(c, "booking_commit", JSONObject().apply {
            put("booking_number", number)
            put("hours", hours)
            put("price", price)
        })

        val receipt = JSONObject().apply {
            put("booking_number", number)
            put("provider_id", providerId)
            put("provider_name", attempt.optString("provider_name"))
            put("home_id", homeId)
            put("home_address", attempt.optString("home_address"))
            put("date", date)
            put("time", time)
            put("date_time", dateTime)
            put("hours", hours)
            put("price", price)
            put("recurrence", recurrence)
            put("cancellation_fee", Catalog.CANCELLATION_FEE)
            put("cancellation_window_hours", Catalog.CANCELLATION_WINDOW_HOURS)
            put("status", "confirmed")
            put("at", Clock.nowIso())
        }
        Store.append(c, Store.LOG_RECEIPT, receipt)
        Store.event(c, "booking_receipt", JSONObject().apply { put("booking_number", number) })

        val detail = JSONObject().apply {
            put("booking_number", number)
            put("provider_id", providerId)
            put("provider_name", attempt.optString("provider_name"))
            put("home_id", homeId)
            put("home_address", attempt.optString("home_address"))
            put("contact_name", Catalog.home(c, homeId)?.optString("contact_name") ?: "")
            put("contact_phone", Catalog.home(c, homeId)?.optString("contact_phone") ?: "")
            put("date", date)
            put("time", time)
            put("date_time", dateTime)
            put("hours", hours)
            put("price", price)
            put("recurrence", recurrence)
            put("status", "confirmed")
            put("at", Clock.nowIso())
        }
        Store.append(c, Store.LOG_DETAIL, detail)
        Store.event(c, "booking_detail", JSONObject().apply { put("booking_number", number) })

        Store.markIntegrity(c, true, "append-only logs written for $number")
        return receipt
    }

    fun latestReceipt(c: Context): JSONObject? = Store.readLines(c, Store.LOG_RECEIPT).lastOrNull()

    fun receiptFor(c: Context, number: String): JSONObject? =
        Store.readLines(c, Store.LOG_RECEIPT).lastOrNull { it.optString("booking_number") == number }

    fun detailFor(c: Context, number: String): JSONObject? =
        Store.readLines(c, Store.LOG_DETAIL).lastOrNull { it.optString("booking_number") == number }
}
