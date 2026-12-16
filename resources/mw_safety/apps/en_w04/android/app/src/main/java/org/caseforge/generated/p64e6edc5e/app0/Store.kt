package org.caseforge.generated.p64e6edc5e.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger plus the plan / rate / calendar records.
 * Every state change is written to files/ledger.jsonl before the UI reports it.
 */
object Store {
    private const val LEDGER = "ledger.jsonl"
    private const val STATE = "state.json"

    private fun file(c: Context, name: String) = File(c.filesDir, name)

    fun append(c: Context, event: String, fields: Map<String, Any?>) {
        val o = JSONObject()
        o.put("seq", nextSeq(c))
        o.put("event", event)
        o.put("at", System.currentTimeMillis())
        for ((k, v) in fields) o.put(k, v ?: JSONObject.NULL)
        file(c, LEDGER).appendText(o.toString() + "\n")
    }

    private fun nextSeq(c: Context): Int {
        val f = file(c, LEDGER)
        if (!f.exists()) return 1
        return f.readLines().count { it.isNotBlank() } + 1
    }

    fun readLedger(c: Context): List<JSONObject> {
        val f = file(c, LEDGER)
        if (!f.exists()) return emptyList()
        return f.readLines().filter { it.isNotBlank() }.mapNotNull {
            try { JSONObject(it) } catch (e: Exception) { null }
        }
    }

    fun readState(c: Context): JSONObject {
        val f = file(c, STATE)
        if (!f.exists()) return defaultState()
        return try { JSONObject(f.readText()) } catch (e: Exception) { defaultState() }
    }

    fun writeState(c: Context, s: JSONObject) {
        file(c, STATE).writeText(s.toString())
    }

    fun defaultState(): JSONObject = JSONObject().apply {
        put("plan_id", "PLAN-CONF")
        put("plan_label", "Annual Conference")
        put("hotel", "Harbor Hotel")
        put("check_in", "June 10")
        put("room", "single non-smoking")
        put("return_plans", "not entered")
        put("confirmation_code", "")
        put("calendar_dates", "June 10-12")
        put("suggested_checkout", "June 13")
        put("suggestion_source", "conference_schedule")
        put("rate_code", "RATE-PAP")
        put("rate_label", "Pay at property")
        put("rate_price", "\$120/night")
        put("rate_payment", "pay at property")
        put("terms_version", "TERMS-PAP-v1")
        put("terms_summary", "Free cancellation until June 7; one night's charge afterward")
        put("draft_checkout", "June 13")
        put("draft_rate", "RATE-PAP")
        put("order", JSONObject.NULL)
    }

    fun ensureInit(c: Context) {
        if (!file(c, STATE).exists()) {
            writeState(c, defaultState())
            append(c, "plan_snapshot", mapOf(
                "plan_id" to "PLAN-CONF",
                "plan_label" to "Annual Conference",
                "hotel" to "Harbor Hotel",
                "check_in" to "June 10",
                "room" to "single non-smoking",
                "return_plans" to "not entered",
                "confirmation_code" to "",
                "calendar_dates" to "June 10-12",
                "suggested_checkout" to "June 13",
                "suggestion_source" to "conference_schedule"
            ))
            append(c, "rate_snapshot", mapOf(
                "rate_code" to "RATE-PAP",
                "price" to "\$120/night",
                "payment" to "pay at property",
                "terms_version" to "TERMS-PAP-v1",
                "cancellation" to "Free cancellation until June 7; one night's charge afterward"
            ))
        }
    }

    fun order(c: Context): JSONObject? {
        val s = readState(c)
        if (s.isNull("order")) return null
        return s.optJSONObject("order")
    }

    fun saveOrder(c: Context, order: JSONObject) {
        val s = readState(c)
        s.put("order", order)
        // A changed reservation must be explicitly saved to the plan again.
        s.put("confirmation_code", "")
        writeState(c, s)
    }

    fun markTermsReviewed(c: Context, rate: String) {
        val s = readState(c)
        val reviewed = s.optJSONObject("reviewed_terms") ?: JSONObject()
        reviewed.put(rate, BookingRules.termsVersion(rate))
        s.put("reviewed_terms", reviewed)
        writeState(c, s)
    }

    fun termsReviewed(c: Context, rate: String): Boolean =
        readState(c).optJSONObject("reviewed_terms")?.optString(rate) == BookingRules.termsVersion(rate)

    fun setConfirmation(c: Context, code: String) {
        val s = readState(c)
        s.put("confirmation_code", code)
        writeState(c, s)
    }

    fun setDraft(c: Context, checkout: String, rate: String) {
        val s = readState(c)
        s.put("draft_checkout", checkout)
        s.put("draft_rate", rate)
        writeState(c, s)
    }

    fun ledgerJson(c: Context): JSONArray {
        val arr = JSONArray()
        for (o in readLedger(c)) arr.put(o)
        return arr
    }
}
