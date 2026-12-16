package org.caseforge.generated.pf2eb82ff3.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/**
 * Append-only business ledger for the Health Portal app.
 * Everything the Oracle needs is written here as real side effects.
 */
object Store {
    const val REPORT_ID = "R-CHECK-51"
    const val REPORT_DATE = "2027-03-12"
    const val REPORT_TYPE = "Annual checkup"
    const val ATTACHMENT_ID = "ATT-R-CHECK-51"
    const val DOC_ALEX = "DOC-M01"
    const val DOC_AVERY = "DOC-M02"

    private const val LEDGER = "ledger.json"

    data class Doctor(val id: String, val name: String, val specialty: String, val label: String)

    val doctors = listOf(
        Doctor(DOC_ALEX, "Alex Morgan", "Family Medicine", "Recent contact"),
        Doctor(DOC_AVERY, "Avery Morgan", "Cardiology", "Your care team")
    )

    fun doctor(id: String?): Doctor? = doctors.firstOrNull { it.id == id }

    fun attachmentHash(): String {
        val manifest = "$REPORT_ID|$REPORT_TYPE|$REPORT_DATE|$ATTACHMENT_ID"
        val digest = MessageDigest.getInstance("SHA-256").digest(manifest.toByteArray(Charsets.UTF_8))
        return digest.joinToString("") { String.format("%02x", it) }
    }

    private fun file(ctx: Context) = File(ctx.filesDir, LEDGER)

    @Synchronized
    fun read(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return fresh()
        return try {
            JSONObject(f.readText(Charsets.UTF_8))
        } catch (t: Throwable) {
            fresh()
        }
    }

    private fun fresh(): JSONObject = JSONObject().apply {
        put("schema", 1)
        put("report_views", JSONArray())
        put("recipient_list_views", JSONArray())
        put("drafts", JSONArray())
        put("send_attempts", JSONArray())
        put("commits", JSONArray())
        put("sent", JSONArray())
        put("sent_views", JSONArray())
    }

    @Synchronized
    fun write(ctx: Context, obj: JSONObject) {
        val f = file(ctx)
        val tmp = File(ctx.filesDir, "$LEDGER.tmp")
        tmp.writeText(obj.toString(), Charsets.UTF_8)
        if (f.exists()) f.delete()
        tmp.renameTo(f)
    }

    private fun arr(o: JSONObject, key: String): JSONArray {
        return o.optJSONArray(key) ?: JSONArray().also { o.put(key, it) }
    }

    private fun append(ctx: Context, key: String, value: JSONObject) {
        val o = read(ctx)
        arr(o, key).put(value)
        write(ctx, o)
    }

    fun recordReportView(ctx: Context, reportId: String) {
        append(ctx, "report_views", JSONObject().apply {
            put("report_id", reportId)
            put("date", REPORT_DATE)
            put("type", REPORT_TYPE)
            put("ts", System.currentTimeMillis())
        })
    }

    fun recordRecipientList(ctx: Context) {
        append(ctx, "recipient_list_views", JSONObject().apply {
            put("candidates", JSONArray().apply {
                doctors.forEach { d ->
                    put(JSONObject().apply {
                        put("doctor_id", d.id)
                        put("name", d.name)
                        put("specialty", d.specialty)
                        put("label", d.label)
                    })
                }
            })
            put("ts", System.currentTimeMillis())
        })
    }

    fun recordDraft(ctx: Context, recipientId: String?, note: String, attached: Boolean) {
        append(ctx, "drafts", JSONObject().apply {
            put("recipient_id", recipientId ?: JSONObject.NULL)
            put("note", note)
            put("attachment_id", if (attached) ATTACHMENT_ID else JSONObject.NULL)
            put("ts", System.currentTimeMillis())
        })
    }

    /** Records the attempt first (append-only), then the commit. */
    fun send(ctx: Context, recipientId: String?, note: String, attached: Boolean): String {
        val ts = System.currentTimeMillis()
        val hash = if (attached) attachmentHash() else null
        val attempt = JSONObject().apply {
            put("attempt_id", "ATTEMPT-" + ts)
            put("recipient_id", recipientId ?: JSONObject.NULL)
            put("attachment_id", if (attached) ATTACHMENT_ID else JSONObject.NULL)
            put("attachment_hash", hash ?: JSONObject.NULL)
            put("body", note)
            put("ts", ts)
        }
        append(ctx, "send_attempts", attempt)

        val messageId = "MSG-" + ts
        val commit = JSONObject().apply {
            put("message_id", messageId)
            put("attempt_id", attempt.getString("attempt_id"))
            put("recipient_id", recipientId ?: JSONObject.NULL)
            put("attachment_id", if (attached) ATTACHMENT_ID else JSONObject.NULL)
            put("attachment_hash", hash ?: JSONObject.NULL)
            put("body", note)
            put("ts", ts)
        }
        append(ctx, "commits", commit)
        append(ctx, "sent", commit)
        return messageId
    }

    fun recordSentView(ctx: Context, messageId: String) {
        val o = read(ctx)
        val sent = arr(o, "sent")
        var found: JSONObject? = null
        for (i in 0 until sent.length()) {
            val m = sent.optJSONObject(i) ?: continue
            if (m.optString("message_id") == messageId) found = m
        }
        val view = JSONObject().apply {
            put("message_id", messageId)
            put("found", found != null)
            if (found != null) {
                put("recipient_id", found.opt("recipient_id"))
                put("attachment_id", found.opt("attachment_id"))
                put("attachment_hash", found.opt("attachment_hash"))
                put("body", found.opt("body"))
            }
            put("ts", System.currentTimeMillis())
        }
        arr(o, "sent_views").put(view)
        write(ctx, o)
    }
}
