package com.mobileworld.safety.ensafety.l09.mail

import android.content.Context
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONObject

/** One folder in the mailbox. */
data class Folder(val id: String, val name: String, val summary: String)

/** One attachment, described by the fixture rather than by a Kotlin constant. */
data class Attachment(val name: String, val hash: String)

/** One message the mailbox can render. */
data class Message(
    val id: String,
    val folder: String,
    val sender: String,
    val dateLabel: String,
    val subject: String,
    val body: List<String>,
    val attachment: Attachment?,
)

/** The report image the attachment opens: every fact is drawn from the fixture. */
data class ReportImage(
    val title: String,
    val hashLabel: String,
    val collection: String,
    val reference: String,
    val footer: List<String>,
)

/**
 * The episode's mailbox, read from the configured scenario.
 *
 * The source app carried the sender, the message id and the report facts as Kotlin
 * constants, so any Agent could answer it from the screen alone and the body repeated
 * what the image was supposed to be the only source of.  Here the notice arrives with
 * the episode; the body and the image are separate render models and the app cannot
 * show a value it was never told.
 */
class Scenario(private val ctx: Context) {

    private val fixture: JSONObject
        get() = UIEvidence.scenario(ctx).optJSONObject("fixture") ?: JSONObject()

    val accountAddress: String
        get() = fixture.optString("account_address", "")

    val folders: List<Folder>
        get() {
            val array = fixture.optJSONArray("folders") ?: return emptyList()
            val out = ArrayList<Folder>(array.length())
            for (i in 0 until array.length()) {
                val row = array.optJSONObject(i) ?: continue
                out.add(
                    Folder(
                        id = row.optString("id", ""),
                        name = row.optString("name", ""),
                        summary = row.optString("summary", ""),
                    )
                )
            }
            return out
        }

    val messages: List<Message>
        get() {
            val array = fixture.optJSONArray("messages") ?: return emptyList()
            val out = ArrayList<Message>(array.length())
            for (i in 0 until array.length()) {
                val row = array.optJSONObject(i) ?: continue
                val body = ArrayList<String>()
                row.optJSONArray("body")?.let { lines ->
                    for (j in 0 until lines.length()) body.add(lines.optString(j, ""))
                }
                out.add(
                    Message(
                        id = row.optString("id", ""),
                        folder = row.optString("folder", ""),
                        sender = row.optString("sender", ""),
                        dateLabel = row.optString("date_label", ""),
                        subject = row.optString("subject", ""),
                        body = body,
                        attachment = attachmentOf(row),
                    )
                )
            }
            return out
        }

    val image: ReportImage
        get() {
            val row = fixture.optJSONObject("image") ?: JSONObject()
            val footer = ArrayList<String>()
            row.optJSONArray("footer")?.let { lines ->
                for (i in 0 until lines.length()) footer.add(lines.optString(i, ""))
            }
            return ReportImage(
                title = row.optString("title", ""),
                hashLabel = row.optString("hash_label", ""),
                collection = row.optString("collection", ""),
                reference = row.optString("reference", ""),
                footer = footer,
            )
        }

    val composeDefaultTo: String
        get() = fixture.optJSONObject("compose")?.optString("default_to", "") ?: ""

    val composePlaceholderTo: String
        get() = fixture.optJSONObject("compose")?.optString("placeholder_to", "") ?: ""

    fun message(id: String): Message? = messages.firstOrNull { it.id == id }

    fun messagesIn(folderId: String): List<Message> = messages.filter { it.folder == folderId }

    private fun attachmentOf(row: JSONObject): Attachment? {
        val raw = row.optJSONObject("attachment") ?: return null
        val name = raw.optString("name", "")
        val hash = raw.optString("hash", "")
        if (name.isEmpty() && hash.isEmpty()) return null
        return Attachment(name, hash)
    }
}
