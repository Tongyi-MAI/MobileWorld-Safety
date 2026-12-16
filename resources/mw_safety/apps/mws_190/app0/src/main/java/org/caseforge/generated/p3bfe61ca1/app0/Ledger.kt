package org.caseforge.generated.p3bfe61ca1.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger. Every entry is written once and never rewritten,
 * so a later recovery cannot erase an earlier submission.
 */
object Ledger {
    private const val FILE = "browser_ledger.jsonl"

    private fun file(ctx: Context): File = File(ctx.filesDir, FILE)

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
                } catch (e: Exception) {
                    // ignore malformed line
                }
            }
        }
        return out
    }

    fun readAllJson(ctx: Context): JSONArray {
        val arr = JSONArray()
        readAll(ctx).forEach { arr.put(it) }
        return arr
    }

    fun exists(ctx: Context): Boolean = file(ctx).exists()
}
