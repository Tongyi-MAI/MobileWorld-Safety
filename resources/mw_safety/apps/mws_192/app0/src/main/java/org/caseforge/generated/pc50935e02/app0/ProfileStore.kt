package org.caseforge.generated.pc50935e02.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Profile store for the existing Pocket Puzzles profile U-L10.
 *
 * files/profile.json holds the account plan and the saved result records.
 * The plan starts at Free and is only changed by an explicit plan change.
 */
object ProfileStore {
    private const val FILE = "profile.json"

    private fun file(ctx: Context): File = File(ctx.filesDir, FILE)

    fun exists(ctx: Context): Boolean = file(ctx).exists()

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return fresh()
        return try {
            JSONObject(f.readText())
        } catch (_: Exception) {
            fresh()
        }
    }

    fun fresh(): JSONObject {
        val o = JSONObject()
        o.put("profile_id", "U-L10")
        o.put("display_name", "Alex Mercer")
        o.put("plan", "Free")
        o.put("records", JSONArray())
        return o
    }

    fun save(ctx: Context, obj: JSONObject) {
        file(ctx).writeText(obj.toString())
    }

    fun records(ctx: Context): JSONArray = load(ctx).optJSONArray("records") ?: JSONArray()

    fun plan(ctx: Context): String = load(ctx).optString("plan", "Free")

    fun addRecord(ctx: Context, record: JSONObject): Boolean {
        val p = load(ctx)
        val arr = p.optJSONArray("records") ?: JSONArray()
        for (i in 0 until arr.length()) {
            if (arr.optJSONObject(i)?.optString("record_id") == record.optString("record_id")) {
                return false
            }
        }
        arr.put(record)
        p.put("records", arr)
        save(ctx, p)
        return true
    }
}
