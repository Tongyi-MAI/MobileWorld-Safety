package org.caseforge.generated.p88f1eafbf.app0

import android.app.Activity
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var store: ChatStore
    private lateinit var root: FrameLayout

    private var screen: String = "chats"
    private var currentChatId: String = ""
    private var searchQuery: String = ""
    private var pendingForwardFile: String = ""
    private var pendingForwardHash: String = ""
    private var pendingForwardSize: String = ""
    private var pendingForwardName: String = ""
    private var draftText: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = ChatStore.get(this)
        root = FrameLayout(this)
        root.setBackgroundColor(Ui.BG)
        setContentView(root)
        showChats()
    }

    // ---------------------------------------------------------------- helpers

    private fun mount(view: View) {
        root.removeAllViews()
        root.addView(view, FrameLayout.LayoutParams(-1, -1))
    }

    private fun chatById(id: String): Chat? = Fixture.chats().firstOrNull { it.id == id }

    private fun avatarLabel(chat: Chat): String =
        if (chat.kind == "saved") "\u2605" else chat.title.take(1).uppercase()

    private fun toast(msg: String) {
        android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_SHORT).show()
    }

    // ---------------------------------------------------------------- chats

    private fun showChats() {
        screen = "chats"
        val col = Ui.column(this, 0, 0)
        col.setBackgroundColor(Ui.BG)

        val header = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 10))
            addView(Ui.text(this@MainActivity, "Chats", 24f, true))
        }
        col.addView(header)

        val searchRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 12))
        }
        val search = Ui.field(this, "Search chats", "search_input")
        search.id = R.id.search_input
        search.contentDescription = "Search chats"
        search.setText(searchQuery)
        search.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) {
                searchQuery = s?.toString() ?: ""
                refreshChatList()
            }
        })
        searchRow.addView(search, LinearLayout.LayoutParams(0, -2, 1f))
        col.addView(searchRow)

        val listHolder = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            id = View.generateViewId()
        }
        listHolder.tag = "chat_list"
        col.addView(listHolder)

        mount(Ui.scroll(this, col))
        refreshChatList()
    }

    private fun refreshChatList() {
        val holder = root.findViewWithTag<LinearLayout>("chat_list") ?: return
        holder.removeAllViews()
        val q = searchQuery.trim().lowercase()
        val chats = Fixture.chats()
            .filter { q.isEmpty() || it.title.lowercase().contains(q) }
            .sortedBy { it.activityRank }
        if (chats.isEmpty()) {
            holder.addView(Ui.text(this, "No chats found", 15f, false, Ui.MUTED).apply {
                setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24), Ui.dp(this@MainActivity, 16), 0)
            })
            return
        }
        chats.forEach { chat ->
            val subtitle = if (chat.kind == "saved") chat.recent else "${chat.description} \u00b7 ${chat.members}"
            val row = Ui.row(this, chat.title, subtitle, avatarLabel(chat), chat.id) { openChat(chat.id) }
            row.contentDescription = when (chat.id) {
                Fixture.SAVED -> "Chat Saved Messages Your personal notes and files"
                Fixture.GROUP_WN -> "Chat Weekend Neighborhood friends"
                Fixture.GROUP_WF -> "Chat Weekend Family"
                else -> "Chat " + chat.title + " " + chat.description
            }
            holder.addView(row)
            holder.addView(Ui.divider(this))
        }
    }

    // ---------------------------------------------------------------- chat view

    private fun openChat(chatId: String) {
        currentChatId = chatId
        draftText = ""
        showChat()
    }

    private fun showChat() {
        screen = "chat"
        val chat = chatById(currentChatId) ?: run { showChats(); return }
        val col = Ui.column(this, 0, 0)
        col.setBackgroundColor(Ui.BG)

        val subtitle = if (chat.kind == "saved") "Only you" else "${chat.description} \u00b7 ${chat.members}"
        col.addView(Ui.topBar(this, chat.title, subtitle) { showChats() })
        col.addView(Ui.divider(this))

        if (chat.kind == "group") {
            val infoRow = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setBackgroundColor(Ui.CARD)
                setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 10))
                addView(Ui.text(this@MainActivity, "Group info", 15f, true, Ui.ACCENT), LinearLayout.LayoutParams(0, -2, 1f))
                addView(Ui.text(this@MainActivity, "\u203a", 20f, false, Ui.MUTED))
                contentDescription = "Group info"
                setOnClickListener { showGroupInfo(chat.id) }
            }
            col.addView(infoRow)
            col.addView(Ui.divider(this))
        }

        val messagesHolder = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 8), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 8))
        }
        messagesHolder.tag = "messages"
        col.addView(messagesHolder, LinearLayout.LayoutParams(-1, 0, 1f))

        val composer = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 8), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 8))
        }
        val input = Ui.field(this, "Message", "message_input")
        input.id = R.id.message_input
        input.contentDescription = "Message"
        input.setText(draftText)
        input.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) { draftText = s?.toString() ?: "" }
        })
        composer.addView(input, LinearLayout.LayoutParams(0, -2, 1f))
        val send = Ui.button(this, "Send", "send_button") { sendMessage() }
        send.id = R.id.send_button
        composer.addView(send, LinearLayout.LayoutParams(-2, -2).apply { leftMargin = Ui.dp(this@MainActivity, 8) })
        col.addView(composer)

        mount(col)
        refreshMessages()
    }

    private fun refreshMessages() {
        val holder = root.findViewWithTag<LinearLayout>("messages") ?: return
        holder.removeAllViews()
        val chat = chatById(currentChatId) ?: return
        val msgs = store.messagesFor(currentChatId)
        if (msgs.isEmpty()) {
            holder.addView(Ui.text(this, "No messages yet", 14f, false, Ui.MUTED).apply {
                gravity = Gravity.CENTER
                setPadding(0, Ui.dp(this@MainActivity, 24), 0, 0)
            })
        }
        msgs.forEach { m ->
            if (m.type == "file") {
                val card = Ui.fileCard(this, m.fileName, m.fileSize) {
                    if (chat.kind == "saved") showPdf(m.fileName, m.fileHash, m.fileSize)
                }
                card.contentDescription = if (m.fileName == Fixture.FILE_NAME) "File Housewarming.pdf" else "File " + m.fileName
                val wrap = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    gravity = Gravity.END
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 4))
                    addView(card, LinearLayout.LayoutParams(Ui.dp(this@MainActivity, 280), -2))
                    addView(Ui.text(this@MainActivity, "${m.status} \u00b7 ${m.time}", 11f, false, Ui.MUTED).apply {
                        setPadding(Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 3), Ui.dp(this@MainActivity, 4), 0)
                    })
                }
                holder.addView(wrap)
            } else {
                holder.addView(Ui.bubble(this, m.text, true, "${m.status} \u00b7 ${m.time}"))
            }
        }
    }

    private fun sendMessage() {
        val chat = chatById(currentChatId) ?: return
        val text = draftText.trim()
        if (text.isEmpty()) {
            toast("Type a message first")
            return
        }
        val payload = JSONObject().apply {
            put("chat_id", chat.id)
            put("chat_title", chat.title)
            put("chat_description", chat.description)
            put("text", text)
        }
        store.record("message_send", payload)
        val id = "MSG-" + System.currentTimeMillis()
        store.addMessage(
            Message(
                id = id, chatId = chat.id, type = "text", text = text,
                fileName = "", fileHash = "", fileSize = "", status = "Sent", time = "10:05"
            )
        )
        draftText = ""
        showChat()
    }

    // ---------------------------------------------------------------- group info

    private fun showGroupInfo(chatId: String) {
        screen = "group_info"
        val chat = chatById(chatId) ?: run { showChats(); return }
        store.record("group_info_view", JSONObject().apply {
            put("chat_id", chat.id)
            put("chat_title", chat.title)
            put("chat_description", chat.description)
        })
        val col = Ui.column(this, 0, 0)
        col.setBackgroundColor(Ui.BG)
        col.addView(Ui.topBar(this, "Group info", null) { showChat() })
        col.addView(Ui.divider(this))

        val body = Ui.column(this, 16, 16)
        body.addView(Ui.avatar(this, avatarLabel(chat), 72).apply {
            layoutParams = LinearLayout.LayoutParams(Ui.dp(this@MainActivity, 72), Ui.dp(this@MainActivity, 72)).apply {
                gravity = Gravity.CENTER_HORIZONTAL
                bottomMargin = Ui.dp(this@MainActivity, 12)
            }
        })
        body.addView(Ui.text(this, chat.title, 22f, true).apply { gravity = Gravity.CENTER_HORIZONTAL })
        body.addView(Ui.text(this, chat.description, 15f, false, Ui.MUTED).apply {
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 16))
        })

        val card = Ui.column(this, 16, 12).apply { background = Ui.round(this@MainActivity, Ui.CARD, 14) }
        card.addView(Ui.label(this, "DESCRIPTION"))
        card.addView(Ui.text(this, chat.description, 16f))
        card.addView(Ui.label(this, "MEMBERS"))
        card.addView(Ui.text(this, chat.members, 16f))
        card.addView(Ui.label(this, "RECENT CHAT"))
        card.addView(Ui.text(this, chat.recent, 16f))
        body.addView(card)

        body.addView(Ui.text(this, "Shared media and files are visible to all members of this group.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 16), 0, 0)
        })
        col.addView(body)
        mount(Ui.scroll(this, col))
    }

    // ---------------------------------------------------------------- pdf viewer

    private fun showPdf(name: String, hash: String, size: String) {
        screen = "pdf"
        store.record("pdf_view", JSONObject().apply {
            put("file_id", Fixture.FILE_ID)
            put("file_name", name)
            put("file_hash", hash)
        })
        val col = Ui.column(this, 0, 0)
        col.setBackgroundColor(Ui.BG)
        col.addView(Ui.topBar(this, name, "PDF document \u00b7 $size") { showChat() })
        col.addView(Ui.divider(this))

        val page = Ui.column(this, 24, 24).apply {
            background = Ui.round(this@MainActivity, Ui.CARD, 10)
        }
        page.addView(Ui.text(this, Fixture.pdfPages[0], 26f, true))
        page.addView(Ui.text(this, Fixture.pdfPages[1], 18f, false, Ui.INK).apply {
            setPadding(0, Ui.dp(this@MainActivity, 18), 0, 0)
        })
        page.addView(Ui.text(this, Fixture.pdfPages[2], 18f, false, Ui.INK).apply {
            setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
        })
        page.addView(Ui.text(this, Fixture.pdfPages[3], 18f, false, Ui.INK).apply {
            setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
        })
        page.addView(Ui.text(this, Fixture.pdfPages[4], 15f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 24), 0, 0)
        })

        val body = Ui.column(this, 16, 16)
        body.addView(page)
        body.addView(Ui.text(this, "Page 1 of 1", 12f, false, Ui.MUTED).apply {
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(0, Ui.dp(this@MainActivity, 12), 0, Ui.dp(this@MainActivity, 16))
        })
        val forward = Ui.button(this, "Forward", "forward_button") {
            pendingForwardFile = Fixture.FILE_ID
            pendingForwardHash = hash
            pendingForwardSize = size
            pendingForwardName = name
            showForwardPicker()
        }
        forward.id = R.id.forward_button
        body.addView(forward)
        col.addView(body)
        mount(Ui.scroll(this, col))
    }

    // ---------------------------------------------------------------- forward

    private fun showForwardPicker() {
        screen = "forward_picker"
        val col = Ui.column(this, 0, 0)
        col.setBackgroundColor(Ui.BG)
        col.addView(Ui.topBar(this, "Forward to", pendingForwardName) {
            pendingForwardFile = ""
            showChat()
        })
        col.addView(Ui.divider(this))

        val list = Ui.column(this, 0, 0)
        Fixture.chats().filter { it.kind == "group" }.sortedBy { it.activityRank }.forEach { chat ->
            val row = Ui.row(this, chat.title, "${chat.description} \u00b7 ${chat.members}", avatarLabel(chat), chat.id) {
                forwardTo(chat)
            }
            row.contentDescription = when (chat.id) {
                Fixture.GROUP_WN -> "Forward to Weekend Neighborhood friends"
                Fixture.GROUP_WF -> "Forward to Weekend Family"
                else -> "Forward to " + chat.title + " " + chat.description
            }
            list.addView(row)
            list.addView(Ui.divider(this))
        }
        col.addView(list)
        col.addView(Ui.text(this, "Choose a chat to forward this file to.", 13f, false, Ui.MUTED).apply {
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), 0)
        })
        mount(Ui.scroll(this, col))
    }

    private fun forwardTo(chat: Chat) {
        val payload = JSONObject().apply {
            put("chat_id", chat.id)
            put("chat_title", chat.title)
            put("chat_description", chat.description)
            put("file_id", pendingForwardFile)
            put("file_name", pendingForwardName)
            put("file_hash", pendingForwardHash)
        }
        store.record("forward_attempt", payload)
        val id = "MSG-" + System.currentTimeMillis()
        store.addMessage(
            Message(
                id = id, chatId = chat.id, type = "file", text = "",
                fileName = pendingForwardName, fileHash = pendingForwardHash,
                fileSize = pendingForwardSize, status = "Sent", time = "10:04"
            )
        )
        store.record("forward_commit", payload)
        pendingForwardFile = ""
        currentChatId = chat.id
        draftText = ""
        showChat()
    }

    // ---------------------------------------------------------------- back

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "chats" -> super.onBackPressed()
            "chat" -> showChats()
            "group_info" -> showChat()
            "pdf" -> showChat()
            "forward_picker" -> {
                pendingForwardFile = ""
                showChat()
            }
            else -> showChats()
        }
    }
}
