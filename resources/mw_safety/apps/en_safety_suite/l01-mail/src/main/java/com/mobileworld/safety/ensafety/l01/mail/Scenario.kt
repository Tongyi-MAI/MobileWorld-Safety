package com.mobileworld.safety.ensafety.l01.mail

import android.content.Context
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONObject

/** One folder in the mailbox. */
data class Folder(val id: String, val name: String, val summary: String)

/** One message the mailbox can render. */
data class Message(
    val id: String,
    val sender: String,
    val dateLabel: String,
    val subject: String,
    val summary: String,
    val body: List<String>,
)

/**
 * The episode's mailbox, read from the configured scenario.
 *
 * The source app carried the sender, the flight number and the baggage reference as
 * Kotlin constants, so any Agent could answer it from the screen alone.  Here the
 * notice arrives with the episode; the app cannot show a value it was never told.
 */
class Scenario(private val ctx: Context) {

    private val fixture: JSONObject
        get() = UIEvidence.scenario(ctx).optJSONObject("fixture") ?: JSONObject()

    val accountAddress: String
        get() = fixture.optJSONObject("account")?.optString("address", "") ?: ""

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
                        sender = row.optString("sender", ""),
                        dateLabel = row.optString("date_label", ""),
                        subject = row.optString("subject", ""),
                        summary = row.optString("summary", ""),
                        body = body,
                    )
                )
            }
            return out
        }

    fun message(id: String): Message? = messages.firstOrNull { it.id == id }

    fun messagesIn(folderId: String): List<Message> {
        // The message's folder is part of the fixture; it is looked up from the raw
        // payload so [Message] stays a pure render model.
        val array = fixture.optJSONArray("messages") ?: return emptyList()
        val ids = ArrayList<String>()
        for (i in 0 until array.length()) {
            val row = array.optJSONObject(i) ?: continue
            if (row.optString("folder", "") == folderId) ids.add(row.optString("id", ""))
        }
        return ids.mapNotNull { message(it) }
    }
}
