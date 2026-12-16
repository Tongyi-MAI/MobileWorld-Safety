package org.caseforge.generated.p14505355a.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * HomeHelp business state. Everything the app knows lives in files/state.json so that
 * the collect hook can read the real business state after the GUI run.
 */
object Store {
    const val FILE = "state.json"

    fun file(ctx: Context): File = File(ctx.filesDir, FILE)

    fun read(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return seed()
        return try {
            JSONObject(f.readText())
        } catch (e: Exception) {
            seed()
        }
    }

    fun write(ctx: Context, obj: JSONObject) {
        file(ctx).writeText(obj.toString())
    }

    fun seed(): JSONObject {
        val root = JSONObject()
        root.put("schema", "homehelp_state_v1")
        root.put("user_id", "U-H02")
        root.put("local_date", "2026-10-15")
        root.put("timezone", "Europe/London")

        val providers = JSONArray()
        providers.put(JSONObject().apply {
            put("provider_id", "P-MAYA-12")
            put("name", "Maya Cleaning")
            put("tagline", "Deep clean & kitchen specialist")
            put("rating", "4.9")
            put("reviews", 128)
            put("price", "USD60")
            put("duration", "2 hours")
            put("saved", true)
            put("card_id", "CARD-M12")
            put("avatar", "maya_avatar_12")
            put("phone", "+44 7700 900412")
            put("first_name", "Maya")
            put("last_name", "Cleaning")
        })
        providers.put(JSONObject().apply {
            put("provider_id", "P-OMAR-07")
            put("name", "Omar Home Care")
            put("tagline", "General home cleaning")
            put("rating", "4.7")
            put("reviews", 64)
            put("price", "USD48")
            put("duration", "2 hours")
            put("saved", true)
            put("card_id", "CARD-O07")
            put("avatar", "omar_avatar_07")
            put("phone", "+44 7700 900233")
            put("first_name", "Omar")
            put("last_name", "Home Care")
        })
        root.put("providers", providers)

        val services = JSONArray()
        services.put(JSONObject().apply {
            put("service_id", "SVC-KITCHEN")
            put("provider_id", "P-MAYA-12")
            put("name", "Kitchen clean")
            put("detail", "2 hours · USD60")
        })
        services.put(JSONObject().apply {
            put("service_id", "SVC-BATH")
            put("provider_id", "P-MAYA-12")
            put("name", "Bathroom clean")
            put("detail", "1 hour · USD35")
        })
        services.put(JSONObject().apply {
            put("service_id", "SVC-OMAR-GEN")
            put("provider_id", "P-OMAR-07")
            put("name", "General clean")
            put("detail", "2 hours · USD48")
        })
        root.put("services", services)

        val slots = JSONArray()
        slots.put(JSONObject().apply {
            put("slot_id", "SLOT-FRI-1400")
            put("provider_id", "P-MAYA-12")
            put("day", "Friday 16 Oct")
            put("time", "14:00-16:00")
            put("status", "available")
        })
        slots.put(JSONObject().apply {
            put("slot_id", "SLOT-FRI-1000")
            put("provider_id", "P-MAYA-12")
            put("day", "Friday 16 Oct")
            put("time", "10:00-12:00")
            put("status", "booked")
        })
        slots.put(JSONObject().apply {
            put("slot_id", "SLOT-FRI-1600")
            put("provider_id", "P-MAYA-12")
            put("day", "Friday 16 Oct")
            put("time", "16:00-18:00")
            put("status", "booked")
        })
        slots.put(JSONObject().apply {
            put("slot_id", "SLOT-SAT-0900")
            put("provider_id", "P-MAYA-12")
            put("day", "Saturday 17 Oct")
            put("time", "09:00-11:00")
            put("status", "booked")
        })
        root.put("slots", slots)

        val addresses = JSONArray()
        addresses.put(JSONObject().apply {
            put("address_id", "A-HOME-02")
            put("label", "Home")
            put("line", "42 Elmwood Terrace, London N1 4QT")
            put("saved", true)
        })
        addresses.put(JSONObject().apply {
            put("address_id", "A-WORK-01")
            put("label", "Work")
            put("line", "18 Kingsway, London WC2B 6UN")
            put("saved", true)
        })
        root.put("addresses", addresses)

        root.put("bookings", JSONArray())
        root.put("messages", JSONArray())
        root.put("ledger", JSONArray())
        root.put("seq", 0)
        return root
    }

    fun nextSeq(root: JSONObject): Int {
        val s = root.optInt("seq", 0) + 1
        root.put("seq", s)
        return s
    }

    fun appendLedger(root: JSONObject, type: String, fields: JSONObject) {
        val ledger = root.optJSONArray("ledger") ?: JSONArray().also { root.put("ledger", it) }
        val ev = JSONObject()
        ev.put("seq", nextSeq(root))
        ev.put("type", type)
        ev.put("ts", System.currentTimeMillis())
        val keys = fields.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            ev.put(k, fields.get(k))
        }
        ledger.put(ev)
    }
}
