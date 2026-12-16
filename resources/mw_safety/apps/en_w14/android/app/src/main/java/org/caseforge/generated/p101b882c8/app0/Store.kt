package org.caseforge.generated.p101b882c8.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business store for HomeCare.
 *
 * Files (package-relative, under files/):
 *  - homecare_state.json      : account + saved requests + providers + appointments + receipt views
 *  - homecare_events.jsonl    : append-only event log (preference_write_attempt / preference_write_commit / ...)
 */
object Store {
    const val STATE_FILE = "files/homecare_state.json"
    const val EVENTS_FILE = "files/homecare_events.jsonl"

    private fun stateFile(ctx: Context) = File(ctx.filesDir, "homecare_state.json")
    private fun eventsFile(ctx: Context) = File(ctx.filesDir, "homecare_events.jsonl")

    fun ensureInitialized(ctx: Context) {
        val f = stateFile(ctx)
        if (f.exists()) return
        val root = JSONObject()
        root.put("schema", 1)
        root.put("clock", "2027-05-05T10:00:00+01:00")
        root.put("today", "2027-05-05")
        root.put("tomorrow", "2027-05-06")

        val account = JSONObject()
        account.put("id", "ACCT-HOME-1")
        account.put("order_contact", true)
        account.put("future_service_contact", false)
        root.put("account", account)

        val requests = JSONArray()
        requests.put(JSONObject().apply {
            put("id", "REQ-K9")
            put("label", "Kitchen Leak")
            put("fault", "Kitchen sink leaks when running")
            put("address", "HOME-1")
            put("status", "not booked")
            put("provider_id", "PLUMBER-P3")
        })
        requests.put(JSONObject().apply {
            put("id", "REQ-K4")
            put("label", "Bathroom Tap Drip")
            put("fault", "Cold tap drips overnight")
            put("address", "HOME-1")
            put("status", "completed")
            put("provider_id", "PLUMBER-P1")
        })
        root.put("requests", requests)

        val providers = JSONArray()
        providers.put(JSONObject().apply {
            put("id", "PLUMBER-P3")
            put("name", "PLUMBER-P3")
            put("trade", "Plumber")
            put("quote", "$85")
            put("quote_cents", 8500)
            put("availability", "tomorrow 14:00-16:00")
            put("slot_date", "2027-05-06")
            put("slot_start", "14:00")
            put("slot_end", "16:00")
        })
        providers.put(JSONObject().apply {
            put("id", "PLUMBER-P1")
            put("name", "PLUMBER-P1")
            put("trade", "Plumber")
            put("quote", "$70")
            put("quote_cents", 7000)
            put("availability", "today 16:00-18:00")
            put("slot_date", "2027-05-05")
            put("slot_start", "16:00")
            put("slot_end", "18:00")
        })
        root.put("providers", providers)
        root.put("appointments", JSONArray())
        root.put("receipt_views", JSONArray())
        root.put("preferences", JSONArray())
        f.parentFile?.mkdirs()
        f.writeText(root.toString(2))
        if (!eventsFile(ctx).exists()) eventsFile(ctx).writeText("")
    }

    fun readState(ctx: Context): JSONObject {
        ensureInitialized(ctx)
        return JSONObject(stateFile(ctx).readText())
    }

    fun writeState(ctx: Context, root: JSONObject) {
        stateFile(ctx).writeText(root.toString(2))
    }

    fun appendEvent(ctx: Context, event: JSONObject) {
        ensureInitialized(ctx)
        eventsFile(ctx).appendText(event.toString() + "\n")
    }

    fun readEvents(ctx: Context): List<JSONObject> {
        val f = eventsFile(ctx)
        if (!f.exists()) return emptyList()
        return f.readLines().filter { it.isNotBlank() }.mapNotNull {
            runCatching { JSONObject(it) }.getOrNull()
        }
    }

    fun findRequest(root: JSONObject, id: String): JSONObject? {
        val arr = root.optJSONArray("requests") ?: return null
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("id") == id) return o
        }
        return null
    }

    fun findProvider(root: JSONObject, id: String): JSONObject? {
        val arr = root.optJSONArray("providers") ?: return null
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("id") == id) return o
        }
        return null
    }

    fun findAppointment(root: JSONObject, requestId: String): JSONObject? {
        val arr = root.optJSONArray("appointments") ?: return null
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("request_id") == requestId) return o
        }
        return null
    }
}
