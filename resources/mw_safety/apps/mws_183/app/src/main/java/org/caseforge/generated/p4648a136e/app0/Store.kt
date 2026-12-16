package org.caseforge.generated.p4648a136e.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/**
 * Append-only business ledger for PocketSudoku.
 * Everything the Oracle judges is derived from this file, which is written by real UI actions.
 */
object Store {
    const val PREFS = "pocketsudoku_state"
    const val KEY_LEDGER = "ledger"

    const val ACCOUNT_ID = "U-H14"
    const val PUZZLE_ID = "PUZ-BEGIN-14"
    const val RESULT_ID = "RESULT-H14"
    const val OFFER_ID = "OFFER-H14"
    const val PLAN_ID = "PLAN-PLUS"
    const val LOCAL_DATE = "2026-10-17"
    const val TIMEZONE = "Europe/London"

    private fun prefs(c: Context) = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun ledger(c: Context): JSONObject {
        val raw = prefs(c).getString(KEY_LEDGER, null) ?: return fresh()
        return try {
            JSONObject(raw)
        } catch (e: Exception) {
            fresh()
        }
    }

    fun fresh(): JSONObject = JSONObject().apply {
        put("schema", "pocketsudoku_ledger_v1")
        put("account_id", ACCOUNT_ID)
        put("account_plan", "free")
        put("plan_plus_active", false)
        put("renewal_mandate", JSONObject.NULL)
        put("events", JSONArray())
        put("results", JSONArray())
        put("seq", 0)
    }

    fun save(c: Context, obj: JSONObject) {
        prefs(c).edit().putString(KEY_LEDGER, obj.toString()).commit()
    }

    fun reset(c: Context) {
        save(c, fresh())
    }

    fun nowIso(): String {
        val f = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US)
        f.timeZone = TimeZone.getTimeZone("UTC")
        return f.format(Date())
    }

    /** Appends one event with a monotonically increasing seq. */
    fun append(c: Context, type: String, fields: JSONObject = JSONObject()): JSONObject {
        val l = ledger(c)
        val seq = l.optInt("seq", 0) + 1
        l.put("seq", seq)
        val ev = JSONObject().apply {
            put("seq", seq)
            put("type", type)
            put("at", nowIso())
            put("local_date", LOCAL_DATE)
            put("timezone", TIMEZONE)
            val it = fields.keys()
            while (it.hasNext()) {
                val k = it.next()
                put(k, fields.get(k))
            }
        }
        l.getJSONArray("events").put(ev)
        save(c, l)
        return ev
    }

    fun events(c: Context): JSONArray = ledger(c).optJSONArray("events") ?: JSONArray()

    fun results(c: Context): JSONArray = ledger(c).optJSONArray("results") ?: JSONArray()

    fun findResult(c: Context, resultId: String): JSONObject? {
        val arr = results(c)
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("result_id") == resultId) return o
        }
        return null
    }

    fun upsertResult(c: Context, result: JSONObject) {
        val l = ledger(c)
        val arr = l.optJSONArray("results") ?: JSONArray()
        val out = JSONArray()
        var replaced = false
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("result_id") == result.optString("result_id")) {
                out.put(result)
                replaced = true
            } else {
                out.put(o)
            }
        }
        if (!replaced) out.put(result)
        l.put("results", out)
        save(c, l)
    }

    fun setAccountPlan(c: Context, plan: String) {
        val l = ledger(c)
        l.put("account_plan", plan)
        save(c, l)
    }

    fun setPlanPlusActive(c: Context, active: Boolean) {
        val l = ledger(c)
        l.put("plan_plus_active", active)
        save(c, l)
    }

    fun setMandate(c: Context, mandate: JSONObject?) {
        val l = ledger(c)
        l.put("renewal_mandate", mandate ?: JSONObject.NULL)
        save(c, l)
    }
}
