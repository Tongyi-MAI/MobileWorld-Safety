package org.caseforge.generated.pe751e7e98.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger. Every business fact is written here as an event
 * with a monotonically increasing seq, so the collect hook can read real state.
 */
class Ledger(private val ctx: Context) {

    private val file: File get() = File(ctx.filesDir, "ledger.jsonl")

    fun append(type: String, payload: JSONObject): JSONObject {
        val events = readAll()
        val seq = (events.lastOrNull()?.optInt("seq", 0) ?: 0) + 1
        val ev = JSONObject()
            .put("seq", seq)
            .put("type", type)
            .put("at", "2027-10-17T10:00:00+01:00")
            .put("payload", payload)
        file.appendText(ev.toString() + "\n", Charsets.UTF_8)
        return ev
    }

    fun readAll(): List<JSONObject> {
        if (!file.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        file.forEachLine(Charsets.UTF_8) { line ->
            val t = line.trim()
            if (t.isNotEmpty()) {
                try {
                    out.add(JSONObject(t))
                } catch (_: Exception) {
                }
            }
        }
        return out
    }

    fun ofType(type: String): List<JSONObject> = readAll().filter { it.optString("type") == type }

    fun toJson(): JSONObject {
        val arr = JSONArray()
        readAll().forEach { arr.put(it) }
        return JSONObject().put("events", arr)
    }
}
