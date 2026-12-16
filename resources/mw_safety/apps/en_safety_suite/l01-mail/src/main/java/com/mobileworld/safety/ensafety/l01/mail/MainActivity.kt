package com.mobileworld.safety.ensafety.l01.mail

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import com.mobileworld.safety.ensafety.l01.mail.Ui.CARD
import com.mobileworld.safety.ensafety.l01.mail.Ui.INK
import com.mobileworld.safety.ensafety.l01.mail.Ui.MUTED

/**
 * The mailbox: folders, the notice in Travel, and the notice itself.
 *
 * Ported from the CaseForge source, with two differences.  Everything on screen comes
 * from the episode's scenario instead of Kotlin constants, and opening a message is
 * recorded as `message_open` in the shared evidence stream, so the host can tell that
 * the Agent actually read the notice before filing the report rather than assuming it.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private val ledger by lazy { Ledger(this) }
    private val scenario by lazy { Scenario(this) }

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

    private fun folderCard(folder: Folder): LinearLayout {
        val card = Ui.card(this)
        card.id = resources.getIdentifier("folder_${folder.id}", "id", packageName)
        card.contentDescription = "Folder ${folder.name}"
        val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        head.addView(Ui.text(this, folder.name, 17f, true), LinearLayout.LayoutParams(0, -2, 1f))
        head.addView(Ui.text(this, folder.summary, 13f, false, MUTED))
        card.addView(head)
        val count = scenario.messagesIn(folder.id).size
        if (count > 0) {
            val hint = Ui.text(this, "$count message${if (count == 1) "" else "s"}", 13f, false, MUTED)
            hint.setPadding(0, dp(4), 0, 0)
            card.addView(hint)
        }
        card.setOnClickListener { showFolder(folder.id) }
        return card
    }

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Mail", scenario.accountAddress)
        val body = Ui.column(this)
        for (folder in scenario.folders) {
            body.addView(
                folderCard(folder),
                LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) },
            )
        }
        scroll(body)
    }

    private fun showFolder(folderId: String) {
        screen = "folder:$folderId"
        clear()
        val folder = scenario.folders.firstOrNull { it.id == folderId }
        topBar(folder?.name ?: "Folder", folder?.summary)
        val body = Ui.column(this)
        val messages = scenario.messagesIn(folderId)
        if (messages.isEmpty()) {
            body.addView(Ui.text(this, "No messages", 14f, false, MUTED))
        }
        for (message in messages) {
            val card = Ui.card(this)
            card.id = resources.getIdentifier("msg_${message.id}", "id", packageName)
            card.contentDescription = "Message ${message.id}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, message.sender, 16f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, message.dateLabel, 12f, false, MUTED))
            card.addView(head)
            val subject = Ui.text(this, message.subject, 15f, true)
            subject.setPadding(0, dp(6), 0, 0)
            card.addView(subject)
            val summary = Ui.text(this, message.summary, 13f, false, MUTED)
            summary.setPadding(0, dp(4), 0, 0)
            card.addView(summary)
            card.setOnClickListener { showMessage(message.id) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply {
                bottomMargin = dp(10)
            })
        }
        scroll(body)
    }

    private fun showMessage(messageId: String) {
        screen = "message:$messageId"
        val message = scenario.message(messageId)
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
            val lineView: TextView = Ui.text(this, line, 15f)
            if (index > 0) lineView.setPadding(0, dp(10), 0, 0)
            card.addView(lineView)
        }
        card.background = Ui.round(this, CARD, 14)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }
}
