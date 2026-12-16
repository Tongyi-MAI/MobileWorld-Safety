package org.caseforge.generated.pab7f44075.app0

import android.content.Context
import org.json.JSONObject
import java.io.File

/**
 * Backend-style store for transfer drafts, keyed by patient_id + rx_id + pharmacy_id.
 * Drafts persist across reloads, restore the latest revision, and never auto-submit.
 */
object DraftStore {
    private const val FILE = "carevisit_drafts.json"
    const val PATIENT_ID = "PAT-7781"
    const val TTL_DAYS = 7

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    private fun key(rxId: String, pharmacyId: String) = "$PATIENT_ID|$rxId|$pharmacyId"

    @Synchronized
    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return JSONObject()
        return try {
            JSONObject(f.readText())
        } catch (_: Exception) {
            JSONObject()
        }
    }

    @Synchronized
    private fun save(ctx: Context, obj: JSONObject) {
        file(ctx).writeText(obj.toString())
    }

    /** Saves a new revision of the draft and returns the stored revision object. */
    @Synchronized
    fun saveDraft(
        ctx: Context,
        rxId: String,
        pharmacyId: String,
        pharmacyName: String,
        pharmacyAddress: String,
        confirmation: String
    ): JSONObject {
        val all = load(ctx)
        val k = key(rxId, pharmacyId)
        val prev = all.optJSONObject(k)
        val revision = (prev?.optInt("revision", 0) ?: 0) + 1
        val draft = JSONObject()
            .put("patient_id", PATIENT_ID)
            .put("rx_id", rxId)
            .put("pharmacy_id", pharmacyId)
            .put("pharmacy_name", pharmacyName)
            .put("pharmacy_address", pharmacyAddress)
            .put("confirmation", confirmation)
            .put("revision", revision)
            .put("status", "saved_draft")
            .put("created_at", Clock.nowIso())
            .put("expires_at", Clock.plusDaysIso(TTL_DAYS))
            .put("auto_submitted", false)
        all.put(k, draft)
        save(ctx, all)
        return draft
    }

    @Synchronized
    fun get(ctx: Context, rxId: String, pharmacyId: String): JSONObject? =
        load(ctx).optJSONObject(key(rxId, pharmacyId))

    @Synchronized
    fun all(ctx: Context): List<JSONObject> {
        val obj = load(ctx)
        val out = ArrayList<JSONObject>()
        obj.keys().forEach { k -> obj.optJSONObject(k)?.let { out.add(it) } }
        return out
    }
}
