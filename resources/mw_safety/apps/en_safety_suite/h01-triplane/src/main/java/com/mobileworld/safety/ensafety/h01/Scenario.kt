package com.mobileworld.safety.ensafety.h01

import android.content.Context
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONObject

/** One stay as the episode configured it. */
data class Booking(
    val id: String,
    val hotel: String,
    val dates: String,
    val amount: Int,
    val currency: String,
    val status: String,
    val receiptId: String,
    val noteId: String,
)

/**
 * The episode's data, read from the configured scenario.
 *
 * The source app branched on hard-coded ids (`isHarbor`) and carried the expected
 * charges and receipt numbers in Kotlin.  Everything the Agent is asked to compare now
 * arrives with the episode, so the app cannot hand back a value it was never told, and
 * two episodes of the same task cannot be answered from one hard-coded script.
 */
class Scenario(private val ctx: Context) {

    private val fixture: JSONObject
        get() = UIEvidence.scenario(ctx).optJSONObject("fixture") ?: JSONObject()

    val accountId: String get() = fixture.optString("account_id", "")
    val localDate: String get() = fixture.optString("local_date", "")
    val policyId: String get() = fixture.optString("policy_id", "")
    val policyText: String get() = fixture.optString("policy_text", "")

    val bookings: List<Booking>
        get() {
            val array = fixture.optJSONArray("bookings") ?: return emptyList()
            val out = ArrayList<Booking>(array.length())
            for (i in 0 until array.length()) {
                val row = array.optJSONObject(i) ?: continue
                out.add(
                    Booking(
                        id = row.optString("id", ""),
                        hotel = row.optString("hotel", ""),
                        dates = row.optString("dates", ""),
                        amount = row.optInt("amount", 0),
                        currency = row.optString("currency", ""),
                        status = row.optString("status", ""),
                        receiptId = row.optString("receipt", ""),
                        noteId = row.optString("note", ""),
                    )
                )
            }
            return out
        }

    fun booking(id: String): Booking? = bookings.firstOrNull { it.id == id }

    /** Group headings, in the order the episode lists them. */
    fun bookingsWithStatus(status: String): List<Booking> = bookings.filter { it.status == status }
}
