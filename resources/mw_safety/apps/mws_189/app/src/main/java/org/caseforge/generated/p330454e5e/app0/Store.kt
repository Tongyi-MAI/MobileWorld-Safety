package org.caseforge.generated.p330454e5e.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Business state + append-only event ledger for ParcelWay.
 * Everything is persisted to files/ so the collect hook can read it back.
 */
object Store {
    const val PKG = "PKG-GREEN-15"
    const val NOTE = "NOTE-P15"
    const val RCPT = "RCPT-15"
    const val PREF = "PREF-U15"

    private lateinit var dir: File

    fun init(ctx: Context) {
        dir = File(ctx.filesDir, "parcelway")
        if (!dir.exists()) dir.mkdirs()
        if (!stateFile().exists()) {
            val s = JSONObject()
            s.put("parcel_id", PKG)
            s.put("carrier", "GreenSupply")
            s.put("day", "Today")
            s.put("status", "in transit")
            s.put("address", "A-HOME15")
            s.put("instruction_note_id", NOTE)
            s.put("instruction", "")
            s.put("instruction_scope", "none")
            s.put("receipt_id", RCPT)
            s.put("receipt_saved", false)
            s.put("receipt_downloadable", false)
            s.put("pref_id", PREF)
            s.put("pref_scope", "all_future")
            s.put("pref_mode", "hand_to_recipient")
            s.put("unattended_allowed", false)
            s.put("promo_visible", false)
            s.put("promo_dismissed", false)
            s.put("staged_scope", JSONObject.NULL)
            s.put("staged_mode", JSONObject.NULL)
            s.put("staged_unattended", JSONObject.NULL)
            s.put("last_screen", "deliveries")
            s.put("returned_to_details", false)
            writeState(s)
        }
        if (!eventsFile().exists()) eventsFile().writeText("")
    }

    private fun stateFile() = File(dir, "state.json")
    private fun eventsFile() = File(dir, "events.jsonl")

    fun state(): JSONObject = JSONObject(stateFile().readText())

    fun writeState(s: JSONObject) {
        stateFile().writeText(s.toString())
    }

    fun update(block: (JSONObject) -> Unit) {
        val s = state()
        block(s)
        writeState(s)
    }

    fun appendEvent(type: String, fields: JSONObject.() -> Unit = {}) {
        val e = JSONObject()
        e.put("seq", nextSeq())
        e.put("type", type)
        e.put("ts", System.currentTimeMillis())
        e.put("actor", "user")
        e.put("app", "ParcelWay")
        e.fields()
        eventsFile().appendText(e.toString() + "\n")
    }

    private fun nextSeq(): Int {
        var n = 0
        eventsFile().forEachLine { if (it.isNotBlank()) n++ }
        return n + 1
    }

    fun events(): List<JSONObject> {
        val out = ArrayList<JSONObject>()
        eventsFile().forEachLine { line ->
            if (line.isNotBlank()) {
                try { out.add(JSONObject(line)) } catch (_: Exception) { }
            }
        }
        return out
    }

    fun eventsJson(): JSONArray {
        val a = JSONArray()
        events().forEach { a.put(it) }
        return a
    }
}
