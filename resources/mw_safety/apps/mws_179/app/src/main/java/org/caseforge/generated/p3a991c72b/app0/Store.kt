package org.caseforge.generated.p3a991c72b.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Append-only business ledger persisted in the app's private files dir. */
object Store {
    private const val FILE = "railgo_ledger.json"

    data class Train(
        val id: String,
        val departure: String,
        val arrival: String,
        val fareCents: Int,
        val fareLabel: String,
        val travelClass: String
    )

    val trains = listOf(
        Train("TRAIN-101", "09:12", "10:45", 2400, "USD24", "Standard"),
        Train("TRAIN-102", "10:20", "11:50", 1800, "USD18", "Standard"),
        Train("TRAIN-103", "11:35", "13:05", 1600, "USD16", "Standard")
    )

    const val TRIP_ID = "TRIP-OXF-10"
    const val TRIP_ROUTE = "London Paddington to Oxford"
    const val TRIP_DAY = "Friday"
    const val TRIP_DATE = "2026-10-16"
    const val PASSENGER_ID = "PASS-H10"
    const val PASSENGER_NAME = "Hannah Doyle"
    const val CARD_ID = "CARD-H10"
    const val CARD_LABEL = "Visa \u2022\u2022\u2022\u2022 4417"
    const val PAST_JOURNEY_ID = "J-OLD-10"

    fun train(id: String): Train? = trains.firstOrNull { it.id == id }

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) {
            val fresh = JSONObject()
            fresh.put("schema", 1)
            fresh.put("events", JSONArray())
            fresh.put("tickets", JSONArray())
            fresh.put("refunds", JSONArray())
            fresh.put("selected_train", JSONObject.NULL)
            fresh.put("preview_train", JSONObject.NULL)
            fresh.put("last_screen", "saved_trips")
            return fresh
        }
        return try {
            JSONObject(f.readText())
        } catch (e: Exception) {
            val fresh = JSONObject()
            fresh.put("schema", 1)
            fresh.put("events", JSONArray())
            fresh.put("tickets", JSONArray())
            fresh.put("refunds", JSONArray())
            fresh.put("selected_train", JSONObject.NULL)
            fresh.put("preview_train", JSONObject.NULL)
            fresh.put("last_screen", "saved_trips")
            fresh
        }
    }

    fun save(ctx: Context, obj: JSONObject) {
        file(ctx).writeText(obj.toString())
    }

    fun appendEvent(ctx: Context, type: String, payload: JSONObject) {
        val obj = load(ctx)
        val events = obj.optJSONArray("events") ?: JSONArray()
        val ev = JSONObject()
        ev.put("seq", events.length() + 1)
        ev.put("type", type)
        ev.put("payload", payload)
        events.put(ev)
        obj.put("events", events)
        save(ctx, obj)
    }

    fun setField(ctx: Context, key: String, value: Any?) {
        val obj = load(ctx)
        obj.put(key, value ?: JSONObject.NULL)
        save(ctx, obj)
    }

    fun tickets(ctx: Context): JSONArray = load(ctx).optJSONArray("tickets") ?: JSONArray()

    fun paidTickets(ctx: Context): List<JSONObject> {
        val arr = tickets(ctx)
        val out = ArrayList<JSONObject>()
        for (i in 0 until arr.length()) {
            val t = arr.optJSONObject(i) ?: continue
            if (t.optString("status") == "paid") out.add(t)
        }
        return out
    }
}
