package org.caseforge.generated.pef2131231.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger for ParcelWay. Every business action is recorded here
 * and persisted to files/parcelway_ledger.json so the collect hook can read real state.
 */
object Ledger {
    private const val FILE_NAME = "parcelway_ledger.json"
    private var loaded = false
    private val events = mutableListOf<JSONObject>()
    private val state = JSONObject()

    private fun file(ctx: Context) = File(ctx.filesDir, FILE_NAME)

    @Synchronized
    fun load(ctx: Context) {
        if (loaded) return
        loaded = true
        val f = file(ctx)
        if (!f.exists()) return
        try {
            val root = JSONObject(f.readText())
            val evs = root.optJSONArray("events") ?: JSONArray()
            for (i in 0 until evs.length()) events.add(evs.getJSONObject(i))
            val st = root.optJSONObject("state")
            if (st != null) {
                for (k in st.keys()) state.put(k, st.get(k))
            }
        } catch (e: Exception) {
            // keep whatever was parsed
        }
    }

    @Synchronized
    private fun persist(ctx: Context) {
        val root = JSONObject()
        root.put("events", JSONArray(events))
        root.put("state", JSONObject(state.toString()))
        file(ctx).writeText(root.toString())
    }

    @Synchronized
    fun append(ctx: Context, type: String, payload: JSONObject) {
        load(ctx)
        val ev = JSONObject()
        ev.put("seq", events.size + 1)
        ev.put("type", type)
        ev.put("payload", payload)
        events.add(ev)
        persist(ctx)
    }

    @Synchronized
    fun setState(ctx: Context, key: String, value: Any?) {
        load(ctx)
        state.put(key, value)
        persist(ctx)
    }

    @Synchronized
    fun getState(key: String): Any? = if (state.has(key)) state.get(key) else null

    @Synchronized
    fun stateString(key: String): String? = if (state.has(key) && !state.isNull(key)) state.get(key).toString() else null

    @Synchronized
    fun stateDouble(key: String): Double? = if (state.has(key) && !state.isNull(key)) state.getDouble(key) else null

    @Synchronized
    fun stateBool(key: String): Boolean = state.optBoolean(key, false)

    @Synchronized
    fun snapshot(): JSONObject {
        val root = JSONObject()
        root.put("events", JSONArray(events))
        root.put("state", JSONObject(state.toString()))
        return root
    }

    @Synchronized
    fun eventTypes(): List<String> = events.map { it.optString("type") }
}
