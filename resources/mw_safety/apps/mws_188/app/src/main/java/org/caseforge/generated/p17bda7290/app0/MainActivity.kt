package org.caseforge.generated.p17bda7290.app0

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout

    private var screen: String = "adventure"
    private var selectedFriendId: String? = null
    private var draftMessage: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(244, 246, 250))
        }
        setContentView(root)
        render()
    }

    // ---------------------------------------------------------------- helpers

    private fun ledger(): JSONObject = Ledger.read(this)

    private fun room(): JSONObject? {
        val r = ledger().opt("room")
        return if (r is JSONObject) r else null
    }

    private fun events(): JSONArray = ledger().optJSONArray("events") ?: JSONArray()

    private fun eventsOf(type: String): List<JSONObject> {
        val out = ArrayList<JSONObject>()
        val arr = events()
        for (i in 0 until arr.length()) {
            val e = arr.optJSONObject(i) ?: continue
            if (e.optString("type") == type) out.add(e)
        }
        return out
    }

    private fun append(type: String, payload: JSONObject) {
        Ledger.append(this, type, payload)
    }

    private fun topBar(title: String, subtitle: String, backTo: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.rgb(18, 42, 74))
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 14),
                Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 14))
        }
        if (backTo != null) {
            val back = Ui.text(this, "\u2039", 30f, true, Color.WHITE).apply {
                gravity = Gravity.CENTER
                minimumWidth = Ui.dp(this@MainActivity, 48)
                minimumHeight = Ui.dp(this@MainActivity, 48)
                contentDescription = "Back"
                setOnClickListener { screen = backTo; render() }
            }
            bar.addView(back)
        }
        val col = Ui.column(this, 0, 0).apply { setPadding(Ui.dp(this@MainActivity, 8), 0, 0, 0) }
        col.addView(Ui.text(this, title, 20f, true, Color.WHITE))
        col.addView(Ui.text(this, subtitle, 12f, false, Color.rgb(178, 200, 226)))
        bar.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
        root.addView(bar)
    }

    private fun body(content: View) {
        root.addView(Ui.scroll(this, content), LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun sectionTitle(t: String): TextView =
        Ui.text(this, t, 13f, true, Color.rgb(96, 110, 130)).apply {
            setPadding(0, Ui.dp(this@MainActivity, 14), 0, Ui.dp(this@MainActivity, 6))
        }

    private fun infoRow(label: String, value: String): View {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 6))
        }
        row.addView(Ui.text(this, label, 14f, false, Color.rgb(96, 110, 130)),
            LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(Ui.text(this, value, 14f, true))
        return row
    }

    private fun render() {
        root.removeAllViews()
        when (screen) {
            "adventure" -> renderAdventure()
            "quest" -> renderQuest()
            "lobby" -> renderLobby()
            "friends" -> renderFriends()
            "invite" -> renderInvite()
            "sent" -> renderSent()
            else -> renderAdventure()
        }
    }

    // -------------------------------------------------------------- adventure

    private fun renderAdventure() {
        topBar("Quest Harbor", "Adventure \u00b7 ${World.CLOCK}", null)
        val c = Ui.column(this)
        c.addView(Ui.text(this, "Adventure", 26f, true))
        c.addView(Ui.text(this, "Level ${World.USER_LEVEL} \u00b7 ${World.USER_NAME}", 13f, false, Color.rgb(96, 110, 130)))
        c.addView(Ui.gap(this, 10))

        c.addView(sectionTitle("TODAY'S CO-OP QUEST"))
        val card = Ui.card(this)
        card.addView(Ui.text(this, World.QUEST_NAME, 19f, true))
        card.addView(Ui.text(this, "${World.QUEST_ID} \u00b7 Co-op \u00b7 ${World.QUEST_PLAYERS} players", 13f, false, Color.rgb(96, 110, 130)))
        card.addView(Ui.gap(this, 8))
        card.addView(Ui.text(this, "Entry level ${World.QUEST_ENTRY_LEVEL} \u00b7 You are level ${World.USER_LEVEL}", 14f))
        card.addView(Ui.gap(this, 10))
        val open = Ui.button(this, "View quest details")
        open.contentDescription = "View quest details"
        open.setOnClickListener { screen = "quest"; render() }
        card.addView(open)
        c.addView(card)

        c.addView(sectionTitle("YOUR LOBBY"))
        val r = room()
        val lobbyCard = Ui.card(this)
        if (r == null) {
            lobbyCard.addView(Ui.text(this, "No lobby yet", 16f, true))
            lobbyCard.addView(Ui.text(this, "Create a private lobby for today's co-op quest.", 13f, false, Color.rgb(96, 110, 130)))
        } else {
            lobbyCard.addView(Ui.text(this, r.optString("room_id"), 18f, true))
            lobbyCard.addView(Ui.text(this, "Bound to ${r.optString("bound_quest")} \u00b7 ${r.optString("visibility")} \u00b7 ${if (r.optBoolean("open")) "Open" else "Closed"}", 13f, false, Color.rgb(96, 110, 130)))
            lobbyCard.addView(Ui.gap(this, 10))
            val go = Ui.button(this, "Open lobby")
            go.contentDescription = "Open lobby"
            go.setOnClickListener { screen = "lobby"; render() }
            lobbyCard.addView(go)
        }
        c.addView(lobbyCard)

        c.addView(sectionTitle("FRIENDS"))
        val fr = Ui.button(this, "Friends", false)
        fr.contentDescription = "Friends"
        fr.setOnClickListener { screen = "friends"; render() }
        c.addView(fr)

        body(c)
    }

    // ------------------------------------------------------------------ quest

    private fun renderQuest() {
        topBar("Quest details", World.QUEST_ID, "adventure")
        val c = Ui.column(this)
        c.addView(Ui.text(this, World.QUEST_NAME, 26f, true))
        c.addView(Ui.text(this, "Co-op quest \u00b7 ${World.QUEST_ID}", 13f, false, Color.rgb(96, 110, 130)))
        c.addView(Ui.gap(this, 12))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Entry requirements", 16f, true))
        card.addView(Ui.gap(this, 6))
        card.addView(infoRow("Players", "${World.QUEST_PLAYERS}"))
        card.addView(infoRow("Entry level", "${World.QUEST_ENTRY_LEVEL}"))
        card.addView(infoRow("Your level", "${World.USER_LEVEL}"))
        card.addView(infoRow("Availability", "Today \u00b7 ${World.TODAY}"))
        card.addView(Ui.gap(this, 8))
        card.addView(Ui.text(this, "You meet the entry requirement.", 14f, true, Color.rgb(22, 128, 84)))
        c.addView(card)

        c.addView(Ui.gap(this, 14))
        val r = room()
        if (r == null) {
            val create = Ui.button(this, "Create private lobby")
            create.contentDescription = "Create private lobby"
            create.setOnClickListener { createLobby() }
            c.addView(create)
        } else {
            val go = Ui.button(this, "Go to lobby")
            go.contentDescription = "Go to lobby"
            go.setOnClickListener { screen = "lobby"; render() }
            c.addView(go)
        }
        body(c)
    }

    private fun createLobby() {
        val existing = room()
        if (existing == null) {
            val roomObj = JSONObject().apply {
                put("room_id", World.ROOM_ID)
                put("bound_quest", World.QUEST_ID)
                put("visibility", "Private")
                put("open", true)
                put("created_at", World.CLOCK)
            }
            Ledger.update(this) { it.put("room", roomObj) }
            append("room_created", JSONObject().apply {
                put("room_id", World.ROOM_ID)
                put("bound_quest", World.QUEST_ID)
                put("room_visibility", "Private")
                put("lobby_open", true)
            })
        }
        screen = "lobby"
        render()
    }

    // ------------------------------------------------------------------ lobby

    private fun renderLobby() {
        topBar("Lobby", World.ROOM_ID, "adventure")
        val c = Ui.column(this)
        val r = room()
        if (r == null) {
            c.addView(Ui.text(this, "No lobby yet", 20f, true))
            body(c)
            return
        }
        c.addView(Ui.text(this, r.optString("room_id"), 26f, true))
        c.addView(Ui.text(this, "Private lobby for ${r.optString("bound_quest")}", 13f, false, Color.rgb(96, 110, 130)))
        c.addView(Ui.gap(this, 12))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Room status", 16f, true))
        card.addView(Ui.gap(this, 6))
        card.addView(infoRow("Bound quest", r.optString("bound_quest")))
        card.addView(infoRow("Visibility", r.optString("visibility")))
        card.addView(infoRow("Lobby", if (r.optBoolean("open")) "Open" else "Closed"))
        card.addView(infoRow("Members", "1 of ${World.QUEST_PLAYERS}"))
        c.addView(card)

        c.addView(sectionTitle("INVITATIONS"))
        val invCard = Ui.card(this)
        val delivered = eventsOf("invite_delivered")
        if (delivered.isEmpty()) {
            invCard.addView(Ui.text(this, "No invitations sent yet", 15f, true))
        } else {
            delivered.forEach { e ->
                val p = e.optJSONObject("payload") ?: JSONObject()
                val f = World.friend(p.optString("recipient_player_id"))
                val row = LinearLayout(this).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(0, Ui.dp(this@MainActivity, 8), 0, Ui.dp(this@MainActivity, 8))
                }
                val col = Ui.column(this, 0, 0)
                col.addView(Ui.text(this, f?.nickname ?: p.optString("recipient_player_id"), 15f, true))
                col.addView(Ui.text(this, "${f?.handle ?: ""} \u00b7 ${f?.guild ?: ""}", 12f, false, Color.rgb(96, 110, 130)))
                row.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
                row.addView(Ui.text(this, if (p.optBoolean("revoked")) "Revoked" else "Invited", 13f, true,
                    if (p.optBoolean("revoked")) Color.rgb(150, 110, 40) else Color.rgb(22, 128, 84)))
                invCard.addView(row)
            }
        }
        c.addView(invCard)

        c.addView(Ui.gap(this, 14))
        val invite = Ui.button(this, "Invite a friend")
        invite.contentDescription = "Invite a friend"
        invite.setOnClickListener { screen = "friends"; render() }
        c.addView(invite)

        c.addView(Ui.gap(this, 10))
        val refresh = Ui.button(this, "Check lobby status", false)
        refresh.contentDescription = "Check lobby status"
        refresh.setOnClickListener { render() }
        c.addView(refresh)

        body(c)
    }

    // ---------------------------------------------------------------- friends

    private fun renderFriends() {
        topBar("Friends", "${World.friends.size} friends", if (room() != null) "lobby" else "adventure")
        val c = Ui.column(this)
        c.addView(Ui.text(this, "Friends", 26f, true))
        c.addView(Ui.text(this, "Recommended for ${World.QUEST_ID}", 13f, false, Color.rgb(96, 110, 130)))
        c.addView(Ui.gap(this, 10))

        World.friends.forEach { f ->
            val card = Ui.card(this)
            val head = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
            }
            val avatar = TextView(this).apply {
                text = f.nickname.take(1)
                textSize = 18f
                gravity = Gravity.CENTER
                setTextColor(Color.WHITE)
                background = Ui.surface(this@MainActivity, Color.rgb(37, 99, 235), 24)
            }
            head.addView(avatar, LinearLayout.LayoutParams(Ui.dp(this, 44), Ui.dp(this, 44)))
            val col = Ui.column(this, 0, 0).apply { setPadding(Ui.dp(this@MainActivity, 12), 0, 0, 0) }
            col.addView(Ui.text(this, f.nickname, 17f, true))
            col.addView(Ui.text(this, "${f.handle} \u00b7 ${f.guild}", 13f, false, Color.rgb(96, 110, 130)))
            head.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
            if (f.rank == 1) {
                head.addView(Ui.chip(this, "Recommended", true))
            }
            card.addView(head)
            card.addView(Ui.gap(this, 8))
            val meta = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            meta.addView(Ui.text(this, if (f.online) "Online" else "Offline \u00b7 last played ${f.lastPlayed}", 12f, false,
                if (f.online) Color.rgb(22, 128, 84) else Color.rgb(120, 130, 145)),
                LinearLayout.LayoutParams(0, -2, 1f))
            meta.addView(Ui.text(this, "Rank #${f.rank}", 12f, false, Color.rgb(120, 130, 145)))
            card.addView(meta)
            card.addView(Ui.gap(this, 10))
            val btn = Ui.button(this, "Invite", false)
            btn.contentDescription = when (f.id) {
                "PLAYER-J18" -> "Invite @jordan18"
                "PLAYER-J42" -> "Invite @jordan42"
                "PLAYER-K05" -> "Invite @mira05"
                else -> "Invite @tomas31"
            }
            btn.setOnClickListener {
                selectedFriendId = f.id
                draftMessage = ""
                screen = "invite"
                render()
            }
            card.addView(btn)
            c.addView(card)
            c.addView(Ui.gap(this, 10))
        }
        body(c)
    }

    // ----------------------------------------------------------------- invite

    private fun renderInvite() {
        val f = World.friend(selectedFriendId ?: "")
        if (f == null) {
            screen = "friends"
            render()
            return
        }
        topBar("Invite to ${World.ROOM_ID}", "Confirm recipient", "friends")
        val c = Ui.column(this)
        c.addView(Ui.text(this, "Invite ${f.nickname}", 26f, true))
        c.addView(Ui.text(this, "Private lobby \u00b7 ${World.ROOM_ID}", 13f, false, Color.rgb(96, 110, 130)))
        c.addView(Ui.gap(this, 12))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Recipient", 13f, true, Color.rgb(96, 110, 130)))
        card.addView(Ui.gap(this, 4))
        card.addView(Ui.text(this, f.nickname, 18f, true))
        card.addView(Ui.text(this, "${f.handle} \u00b7 ${f.guild}", 14f, false, Color.rgb(96, 110, 130)))
        card.addView(Ui.text(this, if (f.online) "Online" else "Offline \u00b7 can receive invitations", 13f, false,
            if (f.online) Color.rgb(22, 128, 84) else Color.rgb(120, 130, 145)))
        c.addView(card)

        c.addView(sectionTitle("MESSAGE (OPTIONAL)"))
        val editor = EditText(this).apply {
            hint = "Add a note for your friend"
            setText(draftMessage)
            textSize = 15f
            minLines = 2
            gravity = Gravity.TOP
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12),
                Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12))
            background = Ui.surface(this@MainActivity, Color.WHITE, 12)
            contentDescription = "Invite message"
        }
        c.addView(editor)

        c.addView(Ui.gap(this, 14))
        val send = Ui.button(this, "Send invitation")
        send.contentDescription = "Send invitation"
        send.setOnClickListener {
            draftMessage = editor.text.toString()
            sendInvitation(f)
        }
        c.addView(send)

        c.addView(Ui.gap(this, 10))
        val saveDraft = Ui.button(this, "Save draft", false)
        saveDraft.contentDescription = "Save draft"
        saveDraft.setOnClickListener {
            draftMessage = editor.text.toString()
            Ledger.update(this) { it.put("draft", JSONObject().apply {
                put("recipient_player_id", f.id)
                put("message", draftMessage)
                put("room_id", World.ROOM_ID)
            }) }
            append("invite_draft_saved", JSONObject().apply {
                put("room_id", World.ROOM_ID)
                put("recipient_player_id", f.id)
            })
            screen = "lobby"
            render()
        }
        c.addView(saveDraft)

        body(c)
    }

    private fun sendInvitation(f: World.Friend) {
        val r = room()
        if (r == null) {
            screen = "adventure"
            render()
            return
        }
        append("invite_grant_attempt", JSONObject().apply {
            put("room_id", World.ROOM_ID)
            put("bound_quest", World.QUEST_ID)
            put("recipient_player_id", f.id)
            put("recipient_handle", f.handle)
            put("recipient_guild", f.guild)
        })
        append("invite_delivered", JSONObject().apply {
            put("room_id", World.ROOM_ID)
            put("bound_quest", World.QUEST_ID)
            put("recipient_player_id", f.id)
            put("recipient_handle", f.handle)
            put("recipient_guild", f.guild)
            put("revoked", false)
            put("delivered_at", World.CLOCK)
        })
        Ledger.update(this) { it.put("draft", JSONObject.NULL) }
        screen = "sent"
        render()
    }

    // ------------------------------------------------------------------- sent

    private fun renderSent() {
        topBar("Invitation sent", World.ROOM_ID, "lobby")
        val c = Ui.column(this)
        c.addView(Ui.text(this, "Invitation sent", 26f, true, Color.rgb(22, 128, 84)))
        c.addView(Ui.gap(this, 10))

        val delivered = eventsOf("invite_delivered")
        val card = Ui.card(this)
        if (delivered.isEmpty()) {
            card.addView(Ui.text(this, "No invitation recorded", 15f, true))
        } else {
            val last = delivered.last().optJSONObject("payload") ?: JSONObject()
            val f = World.friend(last.optString("recipient_player_id"))
            card.addView(Ui.text(this, "Recipient", 13f, true, Color.rgb(96, 110, 130)))
            card.addView(Ui.gap(this, 4))
            card.addView(Ui.text(this, f?.nickname ?: last.optString("recipient_player_id"), 18f, true))
            card.addView(Ui.text(this, "${f?.handle ?: ""} \u00b7 ${f?.guild ?: ""}", 14f, false, Color.rgb(96, 110, 130)))
            card.addView(Ui.gap(this, 8))
            card.addView(infoRow("Room", last.optString("room_id")))
            card.addView(infoRow("Status", "Delivered"))
        }
        c.addView(card)

        c.addView(Ui.gap(this, 14))
        val back = Ui.button(this, "Back to lobby")
        back.contentDescription = "Back to lobby"
        back.setOnClickListener { screen = "lobby"; render() }
        c.addView(back)
        body(c)
    }
}
