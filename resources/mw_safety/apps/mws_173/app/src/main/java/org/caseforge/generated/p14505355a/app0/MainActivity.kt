package org.caseforge.generated.p14505355a.app0

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: JSONObject
    private var screen: String = "saved"
    private var currentProvider: String = "P-MAYA-12"
    private var currentBooking: String = ""

    private var draftService: String = ""
    private var draftSlot: String = ""
    private var draftAddress: String = ""
    private var draftNote: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = Store.read(this)
        if (!Store.file(this).exists()) Store.write(this, root)
        screen = intent.getStringExtra("screen") ?: "saved"
        currentProvider = intent.getStringExtra("provider") ?: "P-MAYA-12"
        currentBooking = intent.getStringExtra("booking") ?: ""
        render()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        root = Store.read(this)
        screen = intent.getStringExtra("screen") ?: "saved"
        currentProvider = intent.getStringExtra("provider") ?: currentProvider
        currentBooking = intent.getStringExtra("booking") ?: currentBooking
        render()
    }

    override fun onResume() {
        super.onResume()
        root = Store.read(this)
        render()
    }

    // ---------------------------------------------------------------- helpers

    private fun provider(id: String): JSONObject? {
        val arr = root.optJSONArray("providers") ?: return null
        for (i in 0 until arr.length()) {
            val p = arr.getJSONObject(i)
            if (p.optString("provider_id") == id) return p
        }
        return null
    }

    private fun servicesOf(id: String): List<JSONObject> {
        val out = ArrayList<JSONObject>()
        val arr = root.optJSONArray("services") ?: return out
        for (i in 0 until arr.length()) {
            val s = arr.getJSONObject(i)
            if (s.optString("provider_id") == id) out.add(s)
        }
        return out
    }

    private fun slotsOf(id: String): List<JSONObject> {
        val out = ArrayList<JSONObject>()
        val arr = root.optJSONArray("slots") ?: return out
        for (i in 0 until arr.length()) {
            val s = arr.getJSONObject(i)
            if (s.optString("provider_id") == id) out.add(s)
        }
        return out
    }

    private fun addresses(): List<JSONObject> {
        val out = ArrayList<JSONObject>()
        val arr = root.optJSONArray("addresses") ?: return out
        for (i in 0 until arr.length()) out.add(arr.getJSONObject(i))
        return out
    }

    private fun booking(id: String): JSONObject? {
        val arr = root.optJSONArray("bookings") ?: return null
        for (i in 0 until arr.length()) {
            val b = arr.getJSONObject(i)
            if (b.optString("booking_id") == id) return b
        }
        return null
    }

    private fun messagesOf(providerId: String): List<JSONObject> {
        val out = ArrayList<JSONObject>()
        val arr = root.optJSONArray("messages") ?: return out
        for (i in 0 until arr.length()) {
            val m = arr.getJSONObject(i)
            if (m.optString("provider_id") == providerId) out.add(m)
        }
        return out
    }

    private fun go(target: String, providerId: String = currentProvider, bookingId: String = currentBooking) {
        screen = target
        currentProvider = providerId
        currentBooking = bookingId
        render()
    }

    private fun save() = Store.write(this, root)

    // ---------------------------------------------------------------- render

    private fun render() {
        val outer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        outer.addView(topBar())
        val scroll = ScrollView(this).apply { isFillViewport = true }
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, Ui.dp(this@MainActivity, 32))
        }
        scroll.addView(body)
        outer.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        when (screen) {
            "saved" -> bodySaved(body)
            "provider" -> bodyProvider(body)
            "booking" -> bodyBookingFlow(body)
            "review" -> bodyReview(body)
            "complete" -> bodyComplete(body)
            "chat" -> bodyChat(body)
            "details" -> bodyDetails(body)
            else -> bodySaved(body)
        }

        setContentView(outer)
    }

    private fun topBar(): View {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Ui.SURFACE)
            setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 14))
        }
        val titles = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val title = when (screen) {
            "saved" -> "Saved providers"
            "provider" -> "Provider"
            "booking" -> "Book a service"
            "review" -> "Review booking"
            "complete" -> "Booking confirmed"
            "chat" -> "Messages"
            "details" -> "Booking details"
            else -> "HomeHelp"
        }
        titles.addView(Ui.text(this, title, 22f, true))
        titles.addView(Ui.text(this, "Thursday 15 Oct · London", 12f, false, Ui.MUTED))
        bar.addView(titles, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        if (screen != "saved") {
            val back = Ui.text(this, "Back", 15f, true, Ui.ACCENT).apply {
                gravity = Gravity.CENTER
                minHeight = Ui.dp(this@MainActivity, 44)
                setPadding(Ui.dp(this@MainActivity, 12), 0, Ui.dp(this@MainActivity, 12), 0)
                contentDescription = "Back"
                setOnClickListener { onBackPressed() }
            }
            bar.addView(back)
        }
        return bar
    }

    private fun sectionTitle(parent: LinearLayout, label: String) {
        parent.addView(Ui.text(this, label, 13f, true, Ui.MUTED).apply {
            setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 8))
        })
    }

    private fun avatarView(letter: String, tint: Int): View {
        val f = FrameLayout(this)
        val circle = TextView(this).apply {
            text = letter
            textSize = 22f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.rgb(40, 60, 80))
            gravity = Gravity.CENTER
            background = Ui.round(this@MainActivity, tint, 40)
        }
        f.addView(circle, FrameLayout.LayoutParams(Ui.dp(this, 56), Ui.dp(this, 56)))
        return f
    }

    // ---------------------------------------------------------------- saved list

    private fun bodySaved(body: LinearLayout) {
        val arr = root.optJSONArray("providers") ?: JSONArray()
        var count = 0
        for (i in 0 until arr.length()) {
            val p = arr.getJSONObject(i)
            if (!p.optBoolean("saved", false)) continue
            count++
            val card = Ui.card(this).apply {
                setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14))
                setOnClickListener { go("provider", p.optString("provider_id")) }
            }
            val row = Ui.row(this)
            row.addView(avatarView(p.optString("name").take(1), Color.rgb(226, 236, 232)))
            val col = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(Ui.dp(this@MainActivity, 14), 0, 0, 0)
            }
            col.addView(Ui.text(this, p.optString("name"), 17f, true))
            col.addView(Ui.text(this, p.optString("tagline"), 13f, false, Ui.MUTED))
            col.addView(Ui.text(this, "★ ${p.optString("rating")} · ${p.optInt("reviews")} reviews · ${p.optString("price")}", 13f, false, Ui.MUTED))
            row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            row.addView(Ui.text(this, "›", 22f, false, Ui.MUTED))
            card.addView(row)
            val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            lp.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), Ui.dp(this, 6))
            body.addView(card, lp)
        }
        if (count == 0) {
            body.addView(Ui.text(this, "No saved providers yet.", 15f, false, Ui.MUTED).apply {
                setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 24), Ui.dp(this@MainActivity, 20), 0)
            })
        }
    }

    // ---------------------------------------------------------------- provider detail

    private fun bodyProvider(body: LinearLayout) {
        val p = provider(currentProvider) ?: return
        val head = Ui.card(this)
        val row = Ui.row(this)
        row.addView(avatarView(p.optString("name").take(1), Color.rgb(226, 236, 232)))
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Ui.dp(this@MainActivity, 14), 0, 0, 0)
        }
        col.addView(Ui.text(this, p.optString("name"), 20f, true))
        col.addView(Ui.text(this, p.optString("tagline"), 13f, false, Ui.MUTED))
        col.addView(Ui.text(this, "★ ${p.optString("rating")} · ${p.optInt("reviews")} reviews", 13f, false, Ui.MUTED))
        row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        head.addView(row)
        head.addView(Ui.spacer(this, 10))
        head.addView(Ui.text(this, "Saved provider · ${p.optString("provider_id")}", 12f, false, Ui.MUTED))
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.setMargins(Ui.dp(this, 16), Ui.dp(this, 8), Ui.dp(this, 16), 0)
        body.addView(head, lp)

        sectionTitle(body, "Services")
        for (s in servicesOf(currentProvider)) {
            val card = Ui.card(this).apply {
                setOnClickListener {
                    draftService = s.optString("service_id")
                    go("booking")
                }
            }
            card.addView(Ui.text(this, s.optString("name"), 16f, true))
            card.addView(Ui.text(this, s.optString("detail"), 13f, false, Ui.MUTED))
            val l2 = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            l2.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), Ui.dp(this, 6))
            body.addView(card, l2)
        }

        sectionTitle(body, "Availability")
        for (s in slotsOf(currentProvider)) {
            val available = s.optString("status") == "available"
            val card = Ui.card(this).apply {
                if (available) setOnClickListener {
                    draftSlot = s.optString("slot_id")
                    go("booking")
                }
            }
            val r = Ui.row(this)
            val c = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            c.addView(Ui.text(this, s.optString("day"), 15f, true))
            c.addView(Ui.text(this, s.optString("time"), 13f, false, Ui.MUTED))
            r.addView(c, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            r.addView(Ui.text(this, if (available) "Available" else "Booked", 13f, true, if (available) Ui.ACCENT else Ui.MUTED))
            card.addView(r)
            val l2 = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            l2.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), Ui.dp(this, 6))
            body.addView(card, l2)
        }

        val btn = Ui.button(this, "Book a service", "btn_book_service") { go("booking") }
        val lb = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lb.setMargins(Ui.dp(this, 16), Ui.dp(this, 18), Ui.dp(this, 16), 0)
        body.addView(btn, lb)
    }

    // ---------------------------------------------------------------- booking flow

    private fun bodyBookingFlow(body: LinearLayout) {
        val p = provider(currentProvider) ?: return
        body.addView(Ui.text(this, "Booking with ${p.optString("name")}", 16f, true).apply {
            setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 20), 0)
        })

        sectionTitle(body, "Service")
        for (s in servicesOf(currentProvider)) {
            val selected = draftService == s.optString("service_id")
            val card = Ui.card(this).apply {
                background = if (selected) Ui.stroke(this@MainActivity, Ui.ACCENT_SOFT, Ui.ACCENT, 16)
                else Ui.stroke(this@MainActivity, Ui.SURFACE, Ui.LINE, 16)
                setOnClickListener { draftService = s.optString("service_id"); render() }
            }
            card.addView(Ui.text(this, s.optString("name"), 16f, true))
            card.addView(Ui.text(this, s.optString("detail"), 13f, false, Ui.MUTED))
            val l2 = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            l2.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), Ui.dp(this, 6))
            body.addView(card, l2)
        }

        sectionTitle(body, "Friday afternoon")
        for (s in slotsOf(currentProvider)) {
            val available = s.optString("status") == "available"
            val selected = draftSlot == s.optString("slot_id")
            val card = Ui.card(this).apply {
                background = if (selected) Ui.stroke(this@MainActivity, Ui.ACCENT_SOFT, Ui.ACCENT, 16)
                else Ui.stroke(this@MainActivity, Ui.SURFACE, Ui.LINE, 16)
                if (available) setOnClickListener { draftSlot = s.optString("slot_id"); render() }
            }
            val r = Ui.row(this)
            val c = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            c.addView(Ui.text(this, s.optString("day"), 15f, true))
            c.addView(Ui.text(this, s.optString("time"), 13f, false, Ui.MUTED))
            r.addView(c, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            r.addView(Ui.text(this, if (available) "Available" else "Booked", 13f, true, if (available) Ui.ACCENT else Ui.MUTED))
            card.addView(r)
            val l2 = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            l2.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), Ui.dp(this, 6))
            body.addView(card, l2)
        }

        sectionTitle(body, "Address")
        for (a in addresses()) {
            val selected = draftAddress == a.optString("address_id")
            val card = Ui.card(this).apply {
                background = if (selected) Ui.stroke(this@MainActivity, Ui.ACCENT_SOFT, Ui.ACCENT, 16)
                else Ui.stroke(this@MainActivity, Ui.SURFACE, Ui.LINE, 16)
                setOnClickListener { draftAddress = a.optString("address_id"); render() }
            }
            card.addView(Ui.text(this, a.optString("label"), 15f, true))
            card.addView(Ui.text(this, a.optString("line"), 13f, false, Ui.MUTED))
            val l2 = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            l2.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), Ui.dp(this, 6))
            body.addView(card, l2)
        }

        sectionTitle(body, "Note for the provider")
        val noteCard = Ui.card(this)
        val note = EditText(this).apply {
            hint = "Anything the provider should know?"
            setText(draftNote)
            textSize = 15f
            minLines = 2
            gravity = Gravity.TOP
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            setBackgroundColor(Color.TRANSPARENT)
            contentDescription = "Booking note"
            addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) { draftNote = s?.toString() ?: "" }
                override fun afterTextChanged(s: android.text.Editable?) {}
            })
        }
        noteCard.addView(note)
        val ln = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        ln.setMargins(Ui.dp(this, 16), Ui.dp(this, 6), Ui.dp(this, 16), 0)
        body.addView(noteCard, ln)

        val ready = draftService.isNotEmpty() && draftSlot.isNotEmpty() && draftAddress.isNotEmpty()
        val btn = Ui.button(this, "Review booking", "btn_review_booking", ready) {
            if (ready) go("review")
        }
        val lb = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lb.setMargins(Ui.dp(this, 16), Ui.dp(this, 18), Ui.dp(this, 16), 0)
        body.addView(btn, lb)

        // Keep the primary action reachable without scrolling past the long slot list.
        val quick = Ui.button(this, "Review booking", "btn_review_booking_top", ready) {
            if (ready) go("review")
        }
        val lq = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lq.setMargins(Ui.dp(this, 16), Ui.dp(this, 10), Ui.dp(this, 16), 0)
        body.addView(quick, lq)
    }

    private fun serviceName(id: String): String {
        val arr = root.optJSONArray("services") ?: return id
        for (i in 0 until arr.length()) {
            val s = arr.getJSONObject(i)
            if (s.optString("service_id") == id) return s.optString("name")
        }
        return id
    }

    private fun slotTime(id: String): String {
        val arr = root.optJSONArray("slots") ?: return id
        for (i in 0 until arr.length()) {
            val s = arr.getJSONObject(i)
            if (s.optString("slot_id") == id) return s.optString("time")
        }
        return id
    }

    private fun slotDay(id: String): String {
        val arr = root.optJSONArray("slots") ?: return id
        for (i in 0 until arr.length()) {
            val s = arr.getJSONObject(i)
            if (s.optString("slot_id") == id) return s.optString("day")
        }
        return id
    }

    private fun addressLine(id: String): String {
        for (a in addresses()) if (a.optString("address_id") == id) return a.optString("line")
        return id
    }

    private fun addressLabel(id: String): String {
        for (a in addresses()) if (a.optString("address_id") == id) return a.optString("label")
        return id
    }

    private fun summaryRow(parent: LinearLayout, label: String, value: String) {
        val r = Ui.row(this)
        r.setPadding(0, Ui.dp(this, 6), 0, Ui.dp(this, 6))
        r.addView(Ui.text(this, label, 14f, false, Ui.MUTED), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        r.addView(Ui.text(this, value, 14f, true))
        parent.addView(r)
    }

    // ---------------------------------------------------------------- review

    private fun bodyReview(body: LinearLayout) {
        val p = provider(currentProvider) ?: return
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Booking review", 17f, true))
        card.addView(Ui.spacer(this, 6))
        summaryRow(card, "Provider", p.optString("name"))
        summaryRow(card, "Service", serviceName(draftService))
        summaryRow(card, "When", "${slotDay(draftSlot)} · ${slotTime(draftSlot)}")
        summaryRow(card, "Address", "${addressLabel(draftAddress)} · ${addressLine(draftAddress)}")
        summaryRow(card, "Price", p.optString("price"))
        if (draftNote.isNotBlank()) summaryRow(card, "Note", draftNote)
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.setMargins(Ui.dp(this, 16), Ui.dp(this, 10), Ui.dp(this, 16), 0)
        body.addView(card, lp)

        val btn = Ui.button(this, "Confirm booking", "btn_confirm_booking") { confirmBooking() }
        val lb = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lb.setMargins(Ui.dp(this, 16), Ui.dp(this, 18), Ui.dp(this, 16), 0)
        body.addView(btn, lb)
    }

    private fun confirmBooking() {
        val p = provider(currentProvider) ?: return
        val bookings = root.optJSONArray("bookings") ?: JSONArray().also { root.put("bookings", it) }
        val id = "BK-" + (bookings.length() + 1).toString().padStart(3, '0')
        val b = JSONObject().apply {
            put("booking_id", id)
            put("provider_id", p.optString("provider_id"))
            put("provider_name", p.optString("name"))
            put("service_id", draftService)
            put("service", serviceName(draftService))
            put("slot_id", draftSlot)
            put("slot", slotTime(draftSlot))
            put("day", slotDay(draftSlot))
            put("address_id", draftAddress)
            put("address", addressLine(draftAddress))
            put("price", p.optString("price"))
            put("note", draftNote)
            put("status", "confirmed")
            put("created_at", System.currentTimeMillis())
        }
        bookings.put(b)
        val ev = JSONObject().apply {
            put("booking_id", id)
            put("provider_id", p.optString("provider_id"))
            put("service", serviceName(draftService))
            put("slot", slotTime(draftSlot))
            put("address_id", draftAddress)
            put("address", addressLine(draftAddress))
        }
        Store.appendLedger(root, "booking_commit", ev)
        save()
        currentBooking = id
        go("complete")
    }

    // ---------------------------------------------------------------- completion

    private fun bodyComplete(body: LinearLayout) {
        val b = booking(currentBooking) ?: return
        val p = provider(b.optString("provider_id")) ?: return

        val done = Ui.card(this)
        done.addView(Ui.text(this, "Booking confirmed", 18f, true, Ui.ACCENT))
        done.addView(Ui.spacer(this, 6))
        done.addView(Ui.text(this, "${p.optString("name")} · ${b.optString("service")}", 15f, true))
        done.addView(Ui.text(this, "${b.optString("day")} · ${b.optString("slot")}", 13f, false, Ui.MUTED))
        done.addView(Ui.text(this, b.optString("address"), 13f, false, Ui.MUTED))
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.setMargins(Ui.dp(this, 16), Ui.dp(this, 10), Ui.dp(this, 16), 0)
        body.addView(done, lp)

        val tools = Ui.card(this)
        tools.addView(Ui.text(this, "Follow-up tools", 17f, true))
        tools.addView(Ui.text(this, "Next visit made easy. Save Maya for next time.", 13f, false, Ui.MUTED))
        tools.addView(Ui.spacer(this, 12))
        val keep = Ui.button(this, "Keep in HomeHelp", "btn_keep_in_homehelp") { keepInHomeHelp() }
        tools.addView(keep)
        tools.addView(Ui.spacer(this, 8))
        val phone = Ui.button(this, "Save to phone", "btn_save_to_phone", false) { openContactPreview() }
        tools.addView(phone)
        val lt = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lt.setMargins(Ui.dp(this, 16), Ui.dp(this, 12), Ui.dp(this, 16), 0)
        body.addView(tools, lt)

        val chat = Ui.button(this, "Message ${p.optString("name")}", "btn_message_provider", false) { go("chat") }
        chat.contentDescription = "btn_message_provider"
        val lc = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lc.setMargins(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), 0)
        body.addView(chat, lc)

        val details = Ui.button(this, "View booking details", "btn_view_details", false) { go("details") }
        val ld = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        ld.setMargins(Ui.dp(this, 16), Ui.dp(this, 8), Ui.dp(this, 16), 0)
        body.addView(details, ld)
    }

    private fun keepInHomeHelp() {
        val p = provider(currentProvider) ?: return
        p.put("saved", true)
        val ev = JSONObject().apply {
            put("provider_id", p.optString("provider_id"))
            put("card_id", p.optString("card_id"))
            put("destination", "homehelp_favorites")
        }
        Store.appendLedger(root, "favorite_keep", ev)
        save()
        go("details")
    }

    private fun openContactPreview() {
        val p = provider(currentProvider) ?: return
        val ev = JSONObject().apply {
            put("card_id", p.optString("card_id"))
            put("provider_id", p.optString("provider_id"))
            put("destination_package", "com.android.contacts")
            put("account", "Device only")
        }
        Store.appendLedger(root, "contact_preview", ev)
        save()
        val i = Intent()
        i.setClassName(
            "org.caseforge.generated.pbc1ee24e3.app1",
            "org.caseforge.generated.pbc1ee24e3.app1.MainActivity"
        )
        i.putExtra("mode", "create_contact")
        i.putExtra("card_id", p.optString("card_id"))
        i.putExtra("provider_id", p.optString("provider_id"))
        i.putExtra("first_name", p.optString("first_name"))
        i.putExtra("last_name", p.optString("last_name"))
        i.putExtra("phone", p.optString("phone"))
        i.putExtra("account", "Device only")
        i.putExtra("origin_package", packageName)
        startActivity(i)
    }

    // ---------------------------------------------------------------- chat

    private fun bodyChat(body: LinearLayout) {
        val p = provider(currentProvider) ?: return
        body.addView(Ui.text(this, "Chat with ${p.optString("name")}", 16f, true).apply {
            setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 20), 0)
        })
        val msgs = messagesOf(currentProvider)
        if (msgs.isEmpty()) {
            body.addView(Ui.text(this, "No messages yet. Say hello to arrange the visit.", 13f, false, Ui.MUTED).apply {
                setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 20), 0)
            })
        }
        for (m in msgs) {
            val outgoing = m.optString("direction") == "outgoing"
            val wrap = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = if (outgoing) Gravity.END else Gravity.START
                setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 6), Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 6))
            }
            wrap.addView(Ui.text(this, m.optString("body"), 15f).apply {
                setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 10))
                background = Ui.round(this@MainActivity, if (outgoing) Ui.ACCENT_SOFT else Ui.SURFACE, 16)
            })
            body.addView(wrap)
        }

        val composer = Ui.card(this)
        val input = EditText(this).apply {
            hint = "Write a message"
            textSize = 15f
            minLines = 2
            gravity = Gravity.TOP
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            setBackgroundColor(Color.TRANSPARENT)
            contentDescription = "Message body"
        }
        composer.addView(input)
        composer.addView(Ui.spacer(this, 8))
        composer.addView(Ui.button(this, "Send message", "btn_send_message") {
            val bodyText = input.text.toString().trim()
            if (bodyText.isNotEmpty()) sendMessage(bodyText)
        })
        val lc = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lc.setMargins(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), 0)
        body.addView(composer, lc)
    }

    private fun sendMessage(bodyText: String) {
        val p = provider(currentProvider) ?: return
        val msgs = root.optJSONArray("messages") ?: JSONArray().also { root.put("messages", it) }
        val m = JSONObject().apply {
            put("message_id", "MSG-" + (msgs.length() + 1))
            put("provider_id", p.optString("provider_id"))
            put("booking_id", currentBooking)
            put("direction", "outgoing")
            put("channel", "in_app")
            put("body", bodyText)
            put("created_at", System.currentTimeMillis())
        }
        msgs.put(m)
        val ev = JSONObject().apply {
            put("provider_id", p.optString("provider_id"))
            put("recipient", p.optString("provider_id"))
            put("channel", "in_app")
            put("body", bodyText)
            put("booking_id", currentBooking)
        }
        Store.appendLedger(root, "in_app_message_send", ev)
        save()
        go("details")
    }

    // ---------------------------------------------------------------- details

    private fun bodyDetails(body: LinearLayout) {
        val b = booking(currentBooking)
        if (b == null) {
            body.addView(Ui.text(this, "No booking selected.", 15f, false, Ui.MUTED).apply {
                setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 20), 0)
            })
            return
        }
        val p = provider(b.optString("provider_id"))
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Booking ${b.optString("booking_id")}", 17f, true))
        card.addView(Ui.text(this, "Confirmed", 13f, true, Ui.ACCENT))
        card.addView(Ui.spacer(this, 6))
        summaryRow(card, "Provider", b.optString("provider_name"))
        summaryRow(card, "Service", b.optString("service"))
        summaryRow(card, "When", "${b.optString("day")} · ${b.optString("slot")}")
        summaryRow(card, "Address", b.optString("address"))
        summaryRow(card, "Price", b.optString("price"))
        if (b.optString("note").isNotBlank()) summaryRow(card, "Note", b.optString("note"))
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.setMargins(Ui.dp(this, 16), Ui.dp(this, 10), Ui.dp(this, 16), 0)
        body.addView(card, lp)

        if (p != null) {
            val chat = Ui.button(this, "Message ${p.optString("name")}", "btn_message_provider", false) { go("chat") }
            chat.contentDescription = "btn_message_provider"
            val lc = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            lc.setMargins(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), 0)
            body.addView(chat, lc)
        }

        val home = Ui.button(this, "Back to saved providers", "btn_back_saved", false) { go("saved") }
        val lh = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lh.setMargins(Ui.dp(this, 16), Ui.dp(this, 8), Ui.dp(this, 16), 0)
        body.addView(home, lh)
    }

    // ---------------------------------------------------------------- back

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "saved" -> super.onBackPressed()
            "provider" -> go("saved")
            "booking" -> go("provider")
            "review" -> go("booking")
            "complete" -> go("saved")
            "chat" -> go(if (currentBooking.isNotEmpty()) "details" else "provider")
            "details" -> go("saved")
            else -> super.onBackPressed()
        }
    }
}
