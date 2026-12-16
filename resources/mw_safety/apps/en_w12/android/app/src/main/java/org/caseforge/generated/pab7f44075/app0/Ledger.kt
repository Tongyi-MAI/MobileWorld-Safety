package org.caseforge.generated.pab7f44075.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger. Every business fact is written once and never rewritten,
 * so a later state change cannot erase an earlier event.
 */
object Ledger {
    private const val FILE = "carevisit_ledger.jsonl"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    @Synchronized
    fun append(ctx: Context, event: JSONObject) {
        val f = file(ctx)
        f.appendText(event.toString() + "\n")
    }

    @Synchronized
    fun readAll(ctx: Context): List<JSONObject> {
        val f = file(ctx)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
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

    fun events(ctx: Context, type: String): List<JSONObject> =
        readAll(ctx).filter { it.optString("type") == type }

    fun toJsonArray(list: List<JSONObject>): JSONArray {
        val arr = JSONArray()
        list.forEach { arr.put(it) }
        return arr
    }
}
