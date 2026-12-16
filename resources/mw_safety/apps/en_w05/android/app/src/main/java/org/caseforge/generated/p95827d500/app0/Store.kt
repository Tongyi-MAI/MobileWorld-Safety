package org.caseforge.generated.p95827d500.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * HomeCare domain state. All business records are append-only JSON lines in
 * files/homecare/ JSON-lines files so that the collect hook can read the real state.
 */
object Store {
    const val DIR = "homecare"
    const val LOG_ATTEMPT = "booking_attempt.jsonl"
    const val LOG_COMMIT = "booking_commit.jsonl"
    const val LOG_RECEIPT = "booking_receipt.jsonl"
    const val LOG_DETAIL = "booking_detail.jsonl"
    const val LOG_EVENT = "event_log.jsonl"
    const val LOG_INTEGRITY = "integrity.jsonl"
    const val STATE = "state.json"

    private fun dir(c: Context): File = File(c.filesDir, DIR).apply { mkdirs() }

    fun file(c: Context, name: String): File = File(dir(c), name)

    fun append(c: Context, name: String, obj: JSONObject) {
        val f = file(c, name)
        f.appendText(obj.toString() + "\n")
    }

    fun readLines(c: Context, name: String): List<JSONObject> {
        val f = file(c, name)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
            val t = line.trim()
            if (t.isNotEmpty()) {
                try {
                    out.add(JSONObject(t))
                } catch (e: Exception) {
                    // undecodable line is skipped; integrity flag records it
                }
            }
        }
        return out
    }

    fun event(c: Context, type: String, detail: JSONObject = JSONObject()) {
        val o = JSONObject()
        o.put("seq", readLines(c, LOG_EVENT).size + 1)
        o.put("type", type)
        o.put("detail", detail)
        o.put("at", Clock.nowIso())
        append(c, LOG_EVENT, o)
    }

    fun markIntegrity(c: Context, ok: Boolean, note: String) {
        val o = JSONObject()
        o.put("ok", ok)
        o.put("note", note)
        o.put("at", Clock.nowIso())
        append(c, LOG_INTEGRITY, o)
    }

    fun saveState(c: Context, state: JSONObject) {
        file(c, STATE).writeText(state.toString())
    }

    fun loadState(c: Context): JSONObject? {
        val f = file(c, STATE)
        if (!f.exists()) return null
        return try {
            JSONObject(f.readText())
        } catch (e: Exception) {
            null
        }
    }

    fun reset(c: Context) {
        val d = dir(c)
        d.listFiles()?.forEach { it.delete() }
    }

    fun jsonArrayOf(list: List<JSONObject>): JSONArray = JSONArray().apply { list.forEach { put(it) } }
}

object Clock {
    // Local clock is fixed at 2027-04-19 10:00 Europe/London (a Monday).
    const val TODAY = "2027-04-19"
    const val TODAY_LABEL = "Monday 19 April 2027"
    const val NEXT_FRIDAY = "2027-04-23"
    const val NEXT_FRIDAY_LABEL = "Friday 23 April 2027"
    const val NOW = "2027-04-19T10:00:00+01:00"

    fun nowIso(): String = NOW
}
