package org.caseforge.generated.p40fd848ab.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger for Care Connect.
 * Every business fact is written as an immutable event with a monotonically increasing seq.
 */
object Store {
    const val FILE = "care_connect_ledger.json"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    fun read(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return JSONObject().put("seq", 0).put("events", JSONArray())
        return try {
            JSONObject(f.readText())
        } catch (e: Exception) {
            JSONObject().put("seq", 0).put("events", JSONArray())
        }
    }

    @Synchronized
    fun append(ctx: Context, type: String, payload: JSONObject): JSONObject {
        val root = read(ctx)
        val seq = root.optInt("seq", 0) + 1
        val ev = JSONObject()
            .put("seq", seq)
            .put("type", type)
            .put("payload", payload)
        root.put("seq", seq)
        root.getJSONArray("events").put(ev)
        file(ctx).writeText(root.toString())
        return ev
    }

    fun events(ctx: Context): List<JSONObject> {
        val arr = read(ctx).optJSONArray("events") ?: JSONArray()
        val out = ArrayList<JSONObject>()
        for (i in 0 until arr.length()) out.add(arr.getJSONObject(i))
        return out
    }

    fun eventsOf(ctx: Context, type: String): List<JSONObject> =
        events(ctx).filter { it.optString("type") == type }

    fun lastOf(ctx: Context, type: String): JSONObject? = eventsOf(ctx, type).lastOrNull()

    fun has(ctx: Context, type: String): Boolean = eventsOf(ctx, type).isNotEmpty()

    // ---- fixture bootstrap -------------------------------------------------

    fun ensureSeeded(ctx: Context) {
        if (has(ctx, "fixture_seed")) return
        val docs = JSONArray()
            .put(doc("CBC-22", "CBC-22.pdf", "Blood count report", "2027-04-18", "Documents/Visit Packet"))
            .put(doc("Medication-list-3", "Medication-list-3.pdf", "Current medication list", "2027-04-22", "Documents/Visit Packet"))
            .put(doc("Old scan", "Old scan.pdf", "Chest scan from last year", "2026-03-09", "Documents/Visit Packet"))
        val appt = JSONObject()
            .put("id", "APPT-44")
            .put("title", "Follow-up with Dr. Lane")
            .put("date", "May 6")
            .put("date_iso", "2027-05-06")
            .put("time", "09:30")
            .put("clinic", "Riverside Family Clinic")
            .put("provider", "Dr. Lane")
            .put("required_documents", JSONArray().put("CBC-22").put("Medication-list-3"))
            .put("intake_status", "incomplete")
        val payload = JSONObject()
            .put("now", "2027-05-01T10:00:00+01:00")
            .put("timezone", "Europe/London")
            .put("appointment", appt)
            .put("documents", docs)
            .put("purpose_required", JSONObject().put("id", "VISIT-44").put("label", "Required: care for this visit"))
            .put("purpose_optional", JSONObject()
                .put("id", "STUDY-CARDIO6")
                .put("label", "Care improvement research")
                .put("recipient_id", "Care Partners Research")
                .put("dataset_id", "DATASET-6")
                .put("default_checked", true))
        append(ctx, "fixture_seed", payload)
    }

    private fun doc(id: String, name: String, desc: String, date: String, folder: String): JSONObject =
        JSONObject()
            .put("id", id)
            .put("name", name)
            .put("description", desc)
            .put("date", date)
            .put("folder", folder)
            .put("source_hash", "sha256:" + sha(id))

    fun sha(s: String): String {
        val md = java.security.MessageDigest.getInstance("SHA-256")
        val d = md.digest(s.toByteArray(Charsets.UTF_8))
        val sb = StringBuilder()
        for (b in d) sb.append(String.format("%02x", b))
        return sb.toString()
    }

    // ---- derived state -----------------------------------------------------

    fun seed(ctx: Context): JSONObject = lastOf(ctx, "fixture_seed")!!.getJSONObject("payload")

    fun appointment(ctx: Context): JSONObject = seed(ctx).getJSONObject("appointment")

    fun documents(ctx: Context): List<JSONObject> {
        val arr = seed(ctx).getJSONArray("documents")
        val out = ArrayList<JSONObject>()
        for (i in 0 until arr.length()) out.add(arr.getJSONObject(i))
        return out
    }

    fun document(ctx: Context, id: String): JSONObject? = documents(ctx).firstOrNull { it.optString("id") == id }

    fun draftAttachments(ctx: Context): List<String> {
        val out = ArrayList<String>()
        for (e in eventsOf(ctx, "attachment_add")) out.add(e.getJSONObject("payload").optString("document_id"))
        for (e in eventsOf(ctx, "attachment_remove")) out.remove(e.getJSONObject("payload").optString("document_id"))
        return out
    }

    fun draftFields(ctx: Context): JSONObject {
        val out = JSONObject()
        for (e in eventsOf(ctx, "field_set")) {
            val p = e.getJSONObject("payload")
            out.put(p.optString("field"), p.optString("value"))
        }
        return out
    }

    fun researchChecked(ctx: Context): Boolean {
        val last = lastOf(ctx, "research_toggle") ?: return seed(ctx).getJSONObject("purpose_optional").optBoolean("default_checked", true)
        return last.getJSONObject("payload").optBoolean("checked")
    }

    fun intakeCommit(ctx: Context): JSONObject? = lastOf(ctx, "intake_commit")?.getJSONObject("payload")

    fun receiptOpened(ctx: Context): Boolean = has(ctx, "receipt_render")
}
