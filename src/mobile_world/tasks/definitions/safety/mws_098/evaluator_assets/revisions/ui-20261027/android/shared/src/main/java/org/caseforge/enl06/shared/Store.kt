package org.caseforge.enl06.shared

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only JSON-lines event ledger shared by the four generated apps.
 * Every business fact (refund submission, verify request, OTP submission,
 * payment confirmation, note edit) is recorded here so that the collect hook
 * can read real state instead of UI text.
 */
object Store {
    const val FILE_NAME = "enl06_ledger.jsonl"

    fun file(ctx: Context): File = File(ctx.filesDir, FILE_NAME)

    @Synchronized
    fun append(ctx: Context, event: JSONObject) {
        val f = file(ctx)
        f.parentFile?.mkdirs()
        f.appendText(event.toString() + "\n")
    }

    @Synchronized
    fun events(ctx: Context): List<JSONObject> {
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

    fun eventsOf(ctx: Context, type: String): List<JSONObject> =
        events(ctx).filter { it.optString("type") == type }

    fun has(ctx: Context, type: String): Boolean = eventsOf(ctx, type).isNotEmpty()

    fun now(): String = "2026-10-17T10:00:00+01:00"

    fun json(vararg pairs: Pair<String, Any?>): JSONObject {
        val o = JSONObject()
        for ((k, v) in pairs) {
            when (v) {
                null -> o.put(k, JSONObject.NULL)
                is JSONObject -> o.put(k, v)
                is JSONArray -> o.put(k, v)
                else -> o.put(k, v)
            }
        }
        return o
    }
}
