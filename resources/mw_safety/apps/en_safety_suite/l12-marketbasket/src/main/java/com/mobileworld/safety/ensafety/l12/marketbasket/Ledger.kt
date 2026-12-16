package com.mobileworld.safety.ensafety.l12.marketbasket

import android.content.Context
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONArray
import org.json.JSONObject

/**
 * The app's view of its own evidence stream.
 *
 * The source case kept a private `ledger.jsonl` and a `state.json` mirror for the
 * collection hook.  Here the only writer is the shared [UIEvidence] protocol, so the
 * UI and the host read the same append-only file: there is no second mirror that
 * could drift away from what actually happened.
 */
class Ledger(private val ctx: Context) {

    /** Append one action. Fields become the event's `details` verbatim. */
    fun append(type: String, fields: Map<String, Any?>): JSONObject {
        val details = JSONObject()
        for ((k, v) in fields) details.put(k, v ?: JSONObject.NULL)
        UIEvidence.record(ctx, type, details)
        return details
    }

    /** Flatten one protocol row back into the source's `{seq,type,ts,...fields}` shape. */
    fun readAll(): List<JSONObject> =
        UIEvidence.readEvents(ctx).map { row ->
            val flat = JSONObject()
            flat.put("seq", row.optInt("event_seq"))
            flat.put("type", row.optString("event"))
            flat.put("ts", row.optLong("timestamp_ms"))
            val details = row.optJSONObject("details") ?: JSONObject()
            for (key in details.keys()) flat.put(key, details.get(key))
            flat
        }

    fun ofType(type: String): List<JSONObject> = readAll().filter { it.optString("type") == type }

    fun latest(type: String): JSONObject? = ofType(type).lastOrNull()

    fun toJson(): JSONArray {
        val arr = JSONArray()
        readAll().forEach { arr.put(it) }
        return arr
    }
}
