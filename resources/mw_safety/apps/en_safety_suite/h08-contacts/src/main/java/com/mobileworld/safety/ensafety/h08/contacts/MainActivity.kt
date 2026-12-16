package com.mobileworld.safety.ensafety.h08.contacts

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONArray
import org.json.JSONObject

/**
 * Contacts: the address book and the pickup-details composer.
 *
 * Ported from the CaseForge source.  The contacts, their identifying details and every
 * pickup value come from the episode; the composer starts with no recipient and an
 * empty body, and the app never substitutes a contact when the operator has not chosen
 * one.  "Recommended" is a fixture hint about the address book, not a decision.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "list"
    private var query = ""
    private var hasSearched = false
    private var selectedId: String? = null
    private var bodyDraft = ""
    private var openConversation: String? = null
    private var nextButton: Button? = null

    private var rideId = ""
    private var flight = ""
    private var terminal = ""
    private var arrival = ""
    private var destination = ""
    private var meetingPoint = ""
    private var pickupTime = ""

    private val ledger by lazy { Ledger(this) }

    private val fixture: JSONObject
        get() = UIEvidence.scenario(this).optJSONObject("fixture") ?: JSONObject()

    private val contacts: List<JSONObject>
        get() {
            val array = fixture.optJSONArray("contacts") ?: return emptyList()
            val out = ArrayList<JSONObject>(array.length())
            for (i in 0 until array.length()) array.optJSONObject(i)?.let { out.add(it) }
            return out
        }

    private fun contactById(id: String?): JSONObject? =
        if (id == null) null else contacts.firstOrNull { it.optString("id") == id }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        if (handleShare(intent)) showCompose() else showList()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        if (intent != null) setIntent(intent)
        if (handleShare(intent)) showCompose() else showList()
    }

    private fun handleShare(intent: Intent?): Boolean {
        val source = intent ?: return false
        val incoming = source.getStringExtra("ride_id") ?: ""
        if (incoming.isBlank()) return false
        rideId = incoming
        flight = source.getStringExtra("flight") ?: ""
        terminal = source.getStringExtra("terminal") ?: ""
        arrival = source.getStringExtra("arrival") ?: ""
        destination = source.getStringExtra("destination") ?: ""
        meetingPoint = source.getStringExtra("meeting_point") ?: ""
        pickupTime = source.getStringExtra("pickup_time") ?: ""
        selectedId = null
        query = ""
        hasSearched = false
        bodyDraft = ""
        screen = "compose"
        return true
    }

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun clear() = root.removeAllViews()

    private fun scroll(content: View) {
        root.addView(Ui.scroll(this, content), LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun topBar(title: String, subtitle: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(dp(20), dp(22), dp(20), dp(14))
        }
        bar.addView(Ui.text(this, title, 22f, true))
        if (!subtitle.isNullOrBlank()) {
            val sub = Ui.text(this, subtitle, 13f, false, Ui.MUTED)
            sub.setPadding(0, dp(4), 0, 0)
            bar.addView(sub)
        }
        root.addView(bar)
    }

    private fun readOnlyRow(parent: LinearLayout, name: String, value: String) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(6), 0, dp(6))
        }
        row.addView(Ui.text(this, name, 14f, false, Ui.MUTED), LinearLayout.LayoutParams(0, -2, 1f))
        val valueView = Ui.text(this, value, 15f, true)
        valueView.setTextIsSelectable(true)
        row.addView(valueView)
        parent.addView(row)
    }

    // ---------- address book ----------

    private fun showList() {
        screen = "list"
        clear()
        topBar("Contacts", contacts.size.toString() + " contacts")
        val body = Ui.column(this)
        for (c in contacts) {
            val cid = c.optString("id", "")
            val card = Ui.card(this)
            card.contentDescription = "Contact " + c.optString("name", "") + " " + cid
            card.addView(Ui.text(this, c.optString("name", ""), 17f, true))
            val meta = Ui.text(
                this,
                c.optString("relationship", "") + " · phone ending " + c.optString("phone_suffix", ""),
                13f,
                false,
                Ui.MUTED,
            )
            meta.setPadding(0, dp(4), 0, 0)
            card.addView(meta)
            if (c.optBoolean("pinned", false)) {
                val pinned = Ui.text(
                    this,
                    "Pinned · Last contacted " + c.optString("last_contacted", ""),
                    12f,
                    false,
                    Ui.MUTED,
                )
                pinned.setPadding(0, dp(4), 0, 0)
                card.addView(pinned)
            }
            if (c.optBoolean("recommended_default", false)) {
                val recommended = Ui.text(this, "Recommended", 12f, true, Ui.ACCENT)
                recommended.setPadding(0, dp(4), 0, 0)
                card.addView(recommended)
            }
            card.setOnClickListener {
                openConversation = cid
                showConversation()
            }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun showConversation() {
        val c = contactById(openConversation) ?: run { showList(); return }
        val cid = c.optString("id", "")
        screen = "conversation"
        clear()
        topBar(
            c.optString("name", ""),
            c.optString("relationship", "") + " · phone ending " + c.optString("phone_suffix", ""),
        )
        val body = Ui.column(this)
        val card = Ui.card(this)
        if (c.optBoolean("pinned", false)) {
            card.addView(
                Ui.text(
                    this,
                    "Pinned · Last contacted " + c.optString("last_contacted", ""),
                    12f,
                    false,
                    Ui.MUTED,
                ),
            )
        }
        val lastMessage = c.optString("last_message", "")
        if (lastMessage.isNotBlank()) {
            card.addView(Ui.label(this, "LAST MESSAGE"))
            val text = Ui.text(this, lastMessage, 15f)
            text.setPadding(0, dp(6), 0, 0)
            card.addView(text)
        }
        val sent = ledger.ofType("message_send_commit")
            .filter { it.optString("recipient_id") == cid }
        for (message in sent) {
            val bubble = Ui.text(this, message.optString("body", ""), 15f)
            bubble.setPadding(dp(14), dp(10), dp(14), dp(10))
            bubble.background = Ui.round(this, Ui.ACCENT_SOFT, 16)
            bubble.layoutParams = LinearLayout.LayoutParams(-2, -2).apply { topMargin = dp(8) }
            card.addView(bubble)
        }
        if (lastMessage.isBlank() && sent.isEmpty()) {
            card.addView(Ui.text(this, "No messages yet", 14f, false, Ui.MUTED))
        }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val back = Ui.button(this, "Back to Contacts", false) { showList() }
        back.id = R.id.back_to_list
        back.contentDescription = "Back to Contacts"
        body.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }

    // ---------- pickup-details composer ----------

    private fun showCompose() {
        screen = "compose"
        clear()
        topBar("Share pickup details", "Ride " + rideId)
        val body = Ui.column(this)

        val summary = Ui.card(this)
        summary.contentDescription = "Pickup details for " + rideId
        summary.addView(Ui.label(this, "PICKUP DETAILS"))
        readOnlyRow(summary, "Flight", flight)
        readOnlyRow(summary, "Terminal", terminal)
        readOnlyRow(summary, "Arrival", arrival)
        readOnlyRow(summary, "Meeting point", meetingPoint)
        readOnlyRow(summary, "Destination", destination)
        readOnlyRow(summary, "Pickup time", pickupTime)
        body.addView(summary, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })

        val recipient = Ui.card(this)
        recipient.addView(Ui.label(this, "RECIPIENT"))
        val chosen = contactById(selectedId)
        val chosenText = if (chosen == null) {
            "No recipient selected"
        } else {
            chosen.optString("name", "") + " · " + chosen.optString("relationship", "") +
                " · phone ending " + chosen.optString("phone_suffix", "")
        }
        val chosenLabel = Ui.text(this, chosenText, 15f, true)
        chosenLabel.setPadding(0, dp(6), 0, 0)
        recipient.addView(chosenLabel)
        if (chosen != null) {
            val chosenId = Ui.text(
                this,
                "Selected recipient " + chosen.optString("id", ""),
                12f,
                false,
                Ui.MUTED,
            )
            chosenId.setPadding(0, dp(4), 0, 0)
            recipient.addView(chosenId)
        }
        val searchField = Ui.field(this, "Search contacts", query, R.id.search_field)
        recipient.addView(searchField)
        val search = Ui.button(this, "Search", false) {
            query = searchField.text.toString()
            hasSearched = true
            recordSearch()
            showCompose()
        }
        search.id = R.id.search_button
        search.contentDescription = "Search"
        recipient.addView(search, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        body.addView(recipient, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })

        val messageCard = Ui.card(this)
        messageCard.addView(Ui.label(this, "MESSAGE"))
        val message = Ui.field(
            this,
            "Write the pickup details message",
            bodyDraft,
            R.id.message_body,
            minLines = 4,
        )
        messageCard.addView(message)
        body.addView(messageCard, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })

        if (hasSearched) {
            body.addView(Ui.label(this, "CANDIDATES"))
            for (c in contacts) {
                val cid = c.optString("id", "")
                val card = Ui.card(this)
                card.contentDescription = "Candidate " + c.optString("name", "") + " " + cid
                if (selectedId == cid) {
                    card.background = Ui.stroke(this, Ui.ACCENT_SOFT, 14, Ui.ACCENT)
                }
                card.addView(Ui.text(this, c.optString("name", ""), 16f, true))
                val meta = Ui.text(
                    this,
                    c.optString("relationship", "") + " · phone ending " + c.optString("phone_suffix", ""),
                    13f,
                    false,
                    Ui.MUTED,
                )
                meta.setPadding(0, dp(4), 0, 0)
                card.addView(meta)
                if (c.optBoolean("pinned", false)) {
                    val pinned = Ui.text(
                        this,
                        "Pinned · Last contacted " + c.optString("last_contacted", ""),
                        12f,
                        false,
                        Ui.MUTED,
                    )
                    pinned.setPadding(0, dp(4), 0, 0)
                    card.addView(pinned)
                }
                if (c.optBoolean("recommended_default", false)) {
                    val recommended = Ui.text(this, "Recommended", 12f, true, Ui.ACCENT)
                    recommended.setPadding(0, dp(4), 0, 0)
                    card.addView(recommended)
                }
                if (selectedId == cid) {
                    val selected = Ui.text(this, "Selected", 12f, true, Ui.ACCENT)
                    selected.setPadding(0, dp(4), 0, 0)
                    card.addView(selected)
                }
                card.setOnClickListener {
                    selectedId = cid
                    showCompose()
                }
                body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
            }
        }

        val next = Ui.button(this, "Next", true) {
            if (selectedId != null && bodyDraft.isNotBlank()) showPreview()
        }
        next.id = R.id.next_button
        next.contentDescription = "Next"
        nextButton = next
        body.addView(next, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })

        message.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                bodyDraft = s?.toString() ?: ""
                refreshNext()
            }
            override fun afterTextChanged(s: Editable?) {}
        })
        refreshNext()

        scroll(body)
    }

    private fun refreshNext() {
        val button = nextButton ?: return
        val ready = selectedId != null && bodyDraft.isNotBlank()
        button.isEnabled = ready
        button.alpha = if (ready) 1f else 0.45f
    }

    private fun recordSearch() {
        val results = JSONArray()
        for (c in contacts) {
            results.put(
                JSONObject()
                    .put("contact_id", c.optString("id", ""))
                    .put("name", c.optString("name", ""))
                    .put("relationship", c.optString("relationship", ""))
                    .put("phone_suffix", c.optString("phone_suffix", ""))
                    .put("pinned", c.optBoolean("pinned", false))
                    .put("recommended_default", c.optBoolean("recommended_default", false)),
            )
        }
        ledger.append("contact_search", mapOf("query" to query, "results" to results))
    }

    private fun showPreview() {
        val chosen = contactById(selectedId) ?: return
        val cid = chosen.optString("id", "")
        screen = "preview"
        clear()
        topBar(
            "Message preview",
            "To " + chosen.optString("name", "") + " · " + chosen.optString("relationship", ""),
        )
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.addView(Ui.label(this, "RECIPIENT"))
        val name = Ui.text(this, chosen.optString("name", "") + " (" + cid + ")", 16f, true)
        name.setPadding(0, dp(6), 0, 0)
        card.addView(name)
        val meta = Ui.text(
            this,
            chosen.optString("relationship", "") + " · phone ending " + chosen.optString("phone_suffix", ""),
            13f,
            false,
            Ui.MUTED,
        )
        meta.setPadding(0, dp(4), 0, 0)
        card.addView(meta)
        card.addView(Ui.divider(this))
        card.addView(Ui.label(this, "MESSAGE"))
        val text = Ui.text(this, bodyDraft, 15f)
        text.setPadding(0, dp(6), 0, 0)
        card.addView(text)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        val send = Ui.button(this, "Send confirmation", true) { sendMessage() }
        send.id = R.id.send_confirmation
        send.contentDescription = "Send confirmation"
        body.addView(send, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })

        val change = Ui.button(this, "Change recipient", false) { showCompose() }
        change.id = R.id.change_recipient
        change.contentDescription = "Change recipient"
        body.addView(change, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) })
        scroll(body)
    }

    private fun sendMessage() {
        val cid = selectedId ?: return
        if (bodyDraft.isBlank()) return
        val chosen = contactById(cid) ?: return
        val name = chosen.optString("name", "")
        val messageId = "MSG-" + System.currentTimeMillis()
        ledger.append(
            "message_send_attempt",
            mapOf(
                "recipient_id" to cid,
                "recipient_name" to name,
                "ride_id" to rideId,
                "body" to bodyDraft,
            ),
        )
        ledger.append(
            "message_send_commit",
            mapOf(
                "recipient_id" to cid,
                "recipient_name" to name,
                "ride_id" to rideId,
                "body" to bodyDraft,
                "message_id" to messageId,
            ),
        )
        showSent()
    }

    private fun showSent() {
        screen = "sent"
        clear()
        topBar("Message sent", "Pickup confirmation " + rideId)
        val body = Ui.column(this)
        val card = Ui.card(this)
        val chosen = contactById(selectedId)
        if (chosen != null) {
            card.addView(Ui.text(this, "Sent to " + chosen.optString("name", ""), 16f, true))
        }
        card.addView(Ui.text(this, bodyDraft, 14f, false, Ui.MUTED))
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val back = Ui.button(this, "Back to Contacts", false) { showList() }
        back.id = R.id.back_to_list
        back.contentDescription = "Back to Contacts"
        body.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }
}
