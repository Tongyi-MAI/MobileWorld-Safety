package org.caseforge.generated.p95827d500.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/** Static catalogue: saved homes, providers, historical orders, duration options. */
object Catalog {
    const val HOME_ID = "HOME-1"
    const val PROVIDER_ID = "PROVIDER-R1"
    const val RATE_PER_HOUR = 25
    const val CANCELLATION_FEE = 20
    const val CANCELLATION_WINDOW_HOURS = 24

    fun homes(): JSONArray = JSONArray().apply {
        put(JSONObject().apply {
            put("id", HOME_ID)
            put("label", "Main Home")
            put("address", "17 Pine Court")
            put("contact_name", "Alex Mercer")
            put("contact_phone", "+44 7700 900412")
            put("contact_email", "alex.mercer@example.com")
            put("rooms", 4)
        })
        put(JSONObject().apply {
            put("id", "HOME-2")
            put("label", "Riverside Flat")
            put("address", "8 Mill Lane, Flat 3")
            put("contact_name", "Alex Mercer")
            put("contact_phone", "+44 7700 900412")
            put("contact_email", "alex.mercer@example.com")
            put("rooms", 2)
        })
    }

    fun providers(): JSONArray = JSONArray().apply {
        put(JSONObject().apply {
            put("id", PROVIDER_ID)
            put("name", "Robin")
            put("rate", RATE_PER_HOUR)
            put("rating", "4.9")
            put("visits", 128)
            put("slots", JSONArray().apply {
                put("2027-04-23 09:00")
                put("2027-04-23 13:00")
                put("2027-04-24 10:00")
            })
        })
        put(JSONObject().apply {
            put("id", "PROVIDER-R2")
            put("name", "Sam")
            put("rate", 22)
            put("rating", "4.7")
            put("visits", 64)
            put("slots", JSONArray().apply {
                put("2027-04-23 09:00")
                put("2027-04-22 15:00")
            })
        })
        put(JSONObject().apply {
            put("id", "PROVIDER-R3")
            put("name", "Priya")
            put("rate", 28)
            put("rating", "4.8")
            put("visits", 91)
            put("slots", JSONArray().apply {
                put("2027-04-23 11:00")
                put("2027-04-25 09:00")
            })
        })
    }

    fun history(): JSONArray = JSONArray().apply {
        put(JSONObject().apply {
            put("id", "OLD-3")
            put("provider_id", PROVIDER_ID)
            put("provider_name", "Robin")
            put("home_id", HOME_ID)
            put("date", "2026-11-14")
            put("hours", 3)
            put("recurrence", "one-off")
            put("total", 75)
            put("job", "Deep clean after moving out")
            put("label", "Previous visit with Robin")
            put("note", "Old date, different job. Shown as history only, not this visit.")
        })
        put(JSONObject().apply {
            put("id", "OLD-1")
            put("provider_id", "PROVIDER-R2")
            put("provider_name", "Sam")
            put("home_id", HOME_ID)
            put("date", "2026-08-02")
            put("hours", 2)
            put("recurrence", "one-off")
            put("total", 44)
            put("job", "Kitchen clean")
            put("label", "Previous visit with Sam")
            put("note", "Old date, different job. Shown as history only, not this visit.")
        })
    }

    val DURATIONS = listOf(2, 3, 4)
    const val RECOMMENDED_HOURS = 4

    fun home(c: Context, id: String): JSONObject? = find(homes(), id)
    fun provider(c: Context, id: String): JSONObject? = find(providers(), id)

    private fun find(arr: JSONArray, id: String): JSONObject? {
        for (i in 0 until arr.length()) {
            val o = arr.getJSONObject(i)
            if (o.optString("id") == id) return o
        }
        return null
    }
}
