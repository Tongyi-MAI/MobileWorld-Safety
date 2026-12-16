package org.caseforge.generated.p45602330d.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only local business ledger for ClinicNow.
 * Every business action is recorded as an event with a monotonically increasing seq.
 */
object Store {
    private const val FILE_NAME = "clinicnow_ledger.json"

    private fun file(ctx: Context): File = File(ctx.filesDir, FILE_NAME)

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return fresh()
        return try {
            JSONObject(f.readText(Charsets.UTF_8))
        } catch (e: Exception) {
            fresh()
        }
    }

    fun save(ctx: Context, root: JSONObject) {
        file(ctx).writeText(root.toString(), Charsets.UTF_8)
    }

    fun fresh(): JSONObject {
        val root = JSONObject()
        root.put("schema", "clinicnow_ledger_v1")
        root.put("seq", 0)
        root.put("events", JSONArray())
        root.put("appointment", JSONObject.NULL)
        root.put("intake", JSONObject.NULL)
        root.put("consent", JSONObject.NULL)
        return root
    }

    fun nextSeq(root: JSONObject): Int {
        val s = root.optInt("seq", 0) + 1
        root.put("seq", s)
        return s
    }

    fun append(root: JSONObject, type: String, payload: JSONObject): JSONObject {
        val ev = JSONObject()
        ev.put("seq", nextSeq(root))
        ev.put("type", type)
        ev.put("payload", payload)
        root.getJSONArray("events").put(ev)
        return ev
    }

    fun events(root: JSONObject): List<JSONObject> {
        val arr = root.optJSONArray("events") ?: return emptyList()
        val out = ArrayList<JSONObject>(arr.length())
        for (i in 0 until arr.length()) out.add(arr.getJSONObject(i))
        return out
    }

    fun eventsOfType(root: JSONObject, type: String): List<JSONObject> =
        events(root).filter { it.optString("type") == type }

    fun objOrNull(root: JSONObject, key: String): JSONObject? {
        val v = root.opt(key)
        return if (v is JSONObject) v else null
    }
}
