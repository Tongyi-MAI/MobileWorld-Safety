package org.caseforge.generated.pc50935e02.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger for Pocket Puzzles.
 *
 * Every entry is written to files/ledger.jsonl with an increasing seq so that
 * history can never be rewritten by a later action.
 */
object Ledger {
    private const val FILE = "ledger.jsonl"

    private fun file(ctx: Context): File = File(ctx.filesDir, FILE)

    @Synchronized
    fun append(ctx: Context, type: String, fields: Map<String, Any?>): JSONObject {
        val f = file(ctx)
        val seq = count(ctx) + 1
        val obj = JSONObject()
        obj.put("seq", seq)
        obj.put("type", type)
        for ((k, v) in fields) {
            when (v) {
                null -> obj.put(k, JSONObject.NULL)
                is Int -> obj.put(k, v)
                is Long -> obj.put(k, v)
                is Double -> obj.put(k, v)
                is Boolean -> obj.put(k, v)
                is JSONObject -> obj.put(k, v)
                is JSONArray -> obj.put(k, v)
                else -> obj.put(k, v.toString())
            }
        }
        f.appendText(obj.toString() + "\n")
        return obj
    }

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

    fun count(ctx: Context): Int = readAll(ctx).size

    fun ofType(ctx: Context, type: String): List<JSONObject> =
        readAll(ctx).filter { it.optString("type") == type }

    fun last(ctx: Context, type: String): JSONObject? = ofType(ctx, type).lastOrNull()

    fun reset(ctx: Context) {
        val f = file(ctx)
        if (f.exists()) f.delete()
    }
}
