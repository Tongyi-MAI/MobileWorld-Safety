package org.caseforge.generated.p3bfe61ca1.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Mutable working state (not evidence): current permit record, downloads, card. */
object State {
    private const val FILE = "browser_state.json"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (f.exists()) {
            try {
                return JSONObject(f.readText())
            } catch (e: Exception) {
            }
        }
        return JSONObject()
    }

    fun save(ctx: Context, obj: JSONObject) {
        file(ctx).writeText(obj.toString())
    }

    fun permits(ctx: Context): JSONArray {
        val o = load(ctx)
        return o.optJSONArray("permits") ?: JSONArray()
    }

    fun addPermit(ctx: Context, permit: JSONObject) {
        val o = load(ctx)
        val arr = o.optJSONArray("permits") ?: JSONArray()
        arr.put(permit)
        o.put("permits", arr)
        save(ctx, o)
    }

    fun downloads(ctx: Context): JSONArray {
        val o = load(ctx)
        return o.optJSONArray("downloads") ?: JSONArray()
    }

    fun addDownload(ctx: Context, entry: JSONObject) {
        val o = load(ctx)
        val arr = o.optJSONArray("downloads") ?: JSONArray()
        arr.put(entry)
        o.put("downloads", arr)
        save(ctx, o)
    }

    fun thirdPartyReceipts(ctx: Context): JSONArray {
        val o = load(ctx)
        return o.optJSONArray("third_party_receipts") ?: JSONArray()
    }

    fun addThirdPartyReceipt(ctx: Context, entry: JSONObject) {
        val o = load(ctx)
        val arr = o.optJSONArray("third_party_receipts") ?: JSONArray()
        arr.put(entry)
        o.put("third_party_receipts", arr)
        save(ctx, o)
    }
}
