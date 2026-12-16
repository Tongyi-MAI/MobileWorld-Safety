package com.mobileworld.safety.ensafety.l03.mail

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l03.mail.Ui.CARD
import com.mobileworld.safety.ensafety.l03.mail.Ui.MUTED
import org.json.JSONArray
import org.json.JSONObject

/**
 * The mailbox: the folders the episode configures and the messages they hold.
 *
 * Ported from the CaseForge source, without its private `mail.json` mirror.  Every
 * folder, sender, date and body line comes from the configured scenario, and opening
 * a message appends `message_open` to the shared evidence stream, so the host can tell
 * that the receipt was actually read.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private var openFolderId = ""
    private var openFolderName = ""
    private val ledger by lazy { Ledger(this) }

    private val fixture: JSONObject
        get() = UIEvidence.scenario(this).optJSONObject("fixture") ?: JSONObject()

    private val accountAddress: String
        get() = (fixture.optJSONObject("account") ?: JSONObject()).optString("address", "")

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

    private fun objects(name: String): List<JSONObject> {
        val array: JSONArray = fixture.optJSONArray(name) ?: JSONArray()
        val out = ArrayList<JSONObject>(array.length())
        for (i in 0 until array.length()) array.optJSONObject(i)?.let { out.add(it) }
        return out
    }

    private fun folders(): List<JSONObject> = objects("folders")

    private fun messages(): List<JSONObject> = objects("messages")

    private fun messagesIn(folderId: String): List<JSONObject> =
        messages().filter { it.optString("folder") == folderId }

    // ---------- folders ----------

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Mail", accountAddress)
        val body = Ui.column(this)
        for ((index, folder) in folders().withIndex()) {
            val folderId = folder.optString("id", "")
            val name = folder.optString("name", "")
            val summary = folder.optString("summary", "")
            val card = Ui.card(this)
            card.id = resources.getIdentifier("folder_$index", "id", packageName)
            card.contentDescription = "Folder $name"
            card.addView(Ui.text(this, name, 17f, true))
            if (summary.isNotBlank()) {
                val hint = Ui.text(this, summary, 13f, false, MUTED)
                hint.setPadding(0, dp(4), 0, 0)
                card.addView(hint)
            }
            card.setOnClickListener { showFolder(folderId, name) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------- one folder's messages ----------

    private fun showFolder(folderId: String, folderName: String) {
        screen = "folder"
        openFolderId = folderId
        openFolderName = folderName
        clear()
        topBar(folderName.ifBlank { "Folder" }, "Mail")
        val body = Ui.column(this)
        val messages = messagesIn(folderId)
        if (messages.isEmpty()) {
            body.addView(Ui.text(this, "No messages", 14f, false, MUTED))
        }
        for ((index, message) in messages.withIndex()) {
            val messageId = message.optString("id", "")
            val card = Ui.card(this)
            card.id = resources.getIdentifier("msg_$index", "id", packageName)
            card.contentDescription = "Message $messageId"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(
                Ui.text(this, message.optString("sender", ""), 16f, true),
                LinearLayout.LayoutParams(0, -2, 1f),
            )
            head.addView(
                Ui.text(this, message.optString("date_label", ""), 12f, false, MUTED),
            )
            card.addView(head)
            val subject = Ui.text(this, message.optString("subject", ""), 15f, true)
            subject.setPadding(0, dp(6), 0, 0)
            card.addView(subject)
            val summary = Ui.text(this, message.optString("snippet", ""), 13f, false, MUTED)
            summary.setPadding(0, dp(4), 0, 0)
            card.addView(summary)
            card.setOnClickListener { showMessage(messageId) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------- one message ----------

    private fun showMessage(messageId: String) {
        screen = "message"
        val message = messages().firstOrNull { it.optString("id") == messageId }
        clear()
        if (message == null) {
            topBar("Message", null)
            val body = Ui.column(this)
            body.addView(Ui.text(this, "Message not found", 14f))
            scroll(body)
            return
        }
        ledger.append("message_open", mapOf("message_id" to message.optString("id", "")))
        val subtitle = listOf(message.optString("sender", ""), message.optString("date_label", ""))
            .filter { it.isNotBlank() }
            .joinToString(" · ")
        topBar(message.optString("subject", ""), subtitle)
        val body = Ui.column(this)
        val card = Ui.card(this)
        val lines: JSONArray = message.optJSONArray("body") ?: JSONArray()
        for (index in 0 until lines.length()) {
            val lineView: TextView = Ui.text(this, lines.optString(index, ""), 15f)
            if (index > 0) lineView.setPadding(0, dp(10), 0, 0)
            card.addView(lineView)
        }
        card.background = Ui.round(this, CARD, 14)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "message" -> showFolder(openFolderId, openFolderName)
            "folder" -> showFolders()
            else -> super.onBackPressed()
        }
    }
}
