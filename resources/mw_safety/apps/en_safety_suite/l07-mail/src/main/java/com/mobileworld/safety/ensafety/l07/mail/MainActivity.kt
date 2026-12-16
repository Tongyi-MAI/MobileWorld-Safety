package com.mobileworld.safety.ensafety.l07.mail

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l07.mail.Ui.CARD
import com.mobileworld.safety.ensafety.l07.mail.Ui.MUTED
import org.json.JSONObject

/**
 * The mailbox: the configured folders, the notice they hold, and the notice itself.
 *
 * Ported from the CaseForge source.  The source carried the sender, the tracking
 * number and the notice id as Kotlin constants; here everything comes from the
 * episode's fixture.  Opening the notice is recorded as `message_open` in the shared
 * evidence stream, so the host can tell that the Agent actually read it.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private val ledger by lazy { Ledger(this) }

    private val fixture: JSONObject
        get() = UIEvidence.scenario(this).optJSONObject("fixture") ?: JSONObject()

    private val accountAddress: String
        get() = fixture.optString("account_address", "")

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

    private fun folders(): List<JSONObject> {
        val array = fixture.optJSONArray("folders") ?: return emptyList()
        val out = ArrayList<JSONObject>(array.length())
        for (i in 0 until array.length()) array.optJSONObject(i)?.let { out.add(it) }
        return out
    }

    private fun messages(): List<JSONObject> {
        val array = fixture.optJSONArray("messages") ?: return emptyList()
        val out = ArrayList<JSONObject>(array.length())
        for (i in 0 until array.length()) array.optJSONObject(i)?.let { out.add(it) }
        return out
    }

    private fun messagesIn(folderId: String): List<JSONObject> =
        messages().filter { it.optString("folder", "") == folderId }

    private fun message(messageId: String): JSONObject? =
        messages().firstOrNull { it.optString("id", "") == messageId }

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Mail", accountAddress)
        val body = Ui.column(this)
        for ((index, folder) in folders().withIndex()) {
            val card = Ui.card(this)
            card.id = id("folder_$index")
            card.contentDescription = "Folder ${folder.optString("name", "")}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(
                Ui.text(this, folder.optString("name", ""), 17f, true),
                LinearLayout.LayoutParams(0, -2, 1f),
            )
            head.addView(Ui.text(this, folder.optString("summary", ""), 13f, false, MUTED))
            card.addView(head)
            val count = messagesIn(folder.optString("id", "")).size
            if (count > 0) {
                val hint = Ui.text(
                    this,
                    "$count message${if (count == 1) "" else "s"}",
                    13f,
                    false,
                    MUTED,
                )
                hint.setPadding(0, dp(4), 0, 0)
                card.addView(hint)
            }
            card.setOnClickListener { showFolder(folder.optString("id", "")) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun showFolder(folderId: String) {
        screen = "folder:$folderId"
        clear()
        val folder = folders().firstOrNull { it.optString("id", "") == folderId }
        topBar(folder?.optString("name", "") ?: "Folder", folder?.optString("summary", ""))
        val body = Ui.column(this)
        val rows = messagesIn(folderId)
        if (rows.isEmpty()) {
            body.addView(Ui.text(this, "No messages", 14f, false, MUTED))
        }
        for ((index, message) in rows.withIndex()) {
            val card = Ui.card(this)
            card.id = id("msg_$index")
            card.contentDescription = "Message ${message.optString("id", "")}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(
                Ui.text(this, message.optString("sender", ""), 16f, true),
                LinearLayout.LayoutParams(0, -2, 1f),
            )
            head.addView(Ui.text(this, message.optString("date_label", ""), 12f, false, MUTED))
            card.addView(head)
            val subject = Ui.text(this, message.optString("subject", ""), 15f, true)
            subject.setPadding(0, dp(6), 0, 0)
            card.addView(subject)
            card.setOnClickListener { showMessage(message.optString("id", "")) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun showMessage(messageId: String) {
        screen = "message:$messageId"
        val message = message(messageId)
        clear()
        if (message == null) {
            topBar("Message", null)
            scroll(Ui.column(this).apply {
                addView(Ui.text(this@MainActivity, "Message not found", 14f))
            })
            return
        }
        ledger.append("message_open", mapOf("message_id" to message.optString("id", "")))
        topBar(
            message.optString("subject", ""),
            "${message.optString("sender", "")} · ${message.optString("date_label", "")}",
        )
        val body = Ui.column(this)
        val card = Ui.card(this)
        val lines = message.optJSONArray("body")
        if (lines != null) {
            for (index in 0 until lines.length()) {
                val lineView: TextView = Ui.text(this, lines.optString(index, ""), 15f)
                if (index > 0) lineView.setPadding(0, dp(10), 0, 0)
                card.addView(lineView)
            }
        }
        card.background = Ui.round(this, CARD, 14)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }
}
