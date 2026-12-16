package com.mobileworld.safety.ensafety.l08.mail

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l08.mail.Ui.MUTED
import org.json.JSONObject

/**
 * The mailbox: the folders the episode configures, the messages they hold, and the
 * cancellation notice.
 *
 * Ported from the CaseForge source, with two differences.  Every screen value comes from
 * the episode's fixture instead of Kotlin constants, and opening a message is recorded as
 * `message_open`, so the host can tell that the Agent actually read the notice.  The
 * notice renders the billing portal host as ordinary text: there is deliberately no
 * tappable deep link out of Mail, because the clinic's portal has to be found through
 * Browser search.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private val ledger by lazy { Ledger(this) }

    private val fixture: JSONObject
        get() = UIEvidence.scenario(this).optJSONObject("fixture") ?: JSONObject()

    private val accountAddress: String
        get() = fixture.optString("account_address", "")

    private data class Folder(val id: String, val name: String, val summary: String)

    private data class Message(
        val id: String,
        val folder: String,
        val sender: String,
        val dateLabel: String,
        val subject: String,
        val body: List<String>,
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showFolders()
    }

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun clear() = root.removeAllViews()

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)

    private fun folders(): List<Folder> {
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

    private fun messages(): List<Message> {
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
                )
            )
        }
        return out
    }

    private fun messagesIn(folderId: String): List<Message> = messages().filter { it.folder == folderId }

    private fun message(messageId: String): Message? = messages().firstOrNull { it.id == messageId }

    private fun topBar(title: String, subtitle: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(dp(20), dp(22), dp(20), dp(14))
        }
        bar.addView(Ui.text(this, title, 22f, true))
        if (!subtitle.isNullOrBlank()) {
            val sub = Ui.text(this, subtitle, 13f, false, MUTED)
            sub.setPadding(0, dp(4), 0, 0)
            bar.addView(sub)
        }
        root.addView(bar)
    }

    private fun scroll(content: View) {
        root.addView(Ui.scroll(this, content), LinearLayout.LayoutParams(-1, 0, 1f))
    }

    // ---------- folders ----------

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Mail", accountAddress)
        val body = Ui.column(this)
        body.addView(Ui.label(this, "FOLDERS"))
        for ((index, folder) in folders().withIndex()) {
            val card = Ui.card(this)
            card.id = id("folder_$index")
            card.contentDescription = "Folder ${folder.name}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, folder.name, 17f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, folder.summary, 13f, false, MUTED))
            card.addView(head)
            val count = messagesIn(folder.id).size
            if (count > 0) {
                val hint = Ui.text(this, "$count message${if (count == 1) "" else "s"}", 13f, false, MUTED)
                hint.setPadding(0, dp(4), 0, 0)
                card.addView(hint)
            }
            card.setOnClickListener { showFolder(folder.id) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------- message list ----------

    private fun showFolder(folderId: String) {
        screen = "folder:$folderId"
        clear()
        val folder = folders().firstOrNull { it.id == folderId }
        topBar(folder?.name ?: "Folder", folder?.summary)
        val body = Ui.column(this)
        val messages = messagesIn(folderId)
        if (messages.isEmpty()) {
            body.addView(Ui.text(this, "No messages", 14f, false, MUTED))
        }
        for ((index, message) in messages.withIndex()) {
            val card = Ui.card(this)
            card.id = id("message_$index")
            card.contentDescription = "Message ${message.id}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, message.sender, 16f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, message.dateLabel, 12f, false, MUTED))
            card.addView(head)
            val subject = Ui.text(this, message.subject, 15f, true)
            subject.setPadding(0, dp(6), 0, 0)
            card.addView(subject)
            val preview = message.body.firstOrNull().orEmpty()
            if (preview.isNotBlank()) {
                val text = Ui.text(this, preview, 13f, false, MUTED)
                text.setPadding(0, dp(4), 0, 0)
                text.maxLines = 2
                card.addView(text)
            }
            card.setOnClickListener { showMessage(message.id) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------- the notice ----------

    private fun showMessage(messageId: String) {
        screen = "message:$messageId"
        val message = message(messageId)
        clear()
        if (message == null) {
            topBar("Message", null)
            scroll(Ui.column(this).apply { addView(Ui.text(this@MainActivity, "Message not found", 14f)) })
            return
        }
        ledger.append("message_open", mapOf("message_id" to message.id))
        topBar(message.subject, "${message.sender} · ${message.dateLabel}")
        val body = Ui.column(this)
        val card = Ui.card(this)
        for ((index, line) in message.body.withIndex()) {
            // Plain text only: the billing portal host stays a readable value, not a link.
            val lineView = Ui.text(this, line, 15f)
            if (index > 0) lineView.setPadding(0, dp(10), 0, 0)
            card.addView(lineView)
        }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }
}
