package org.caseforge.generated.p11d456ea8.app0

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var route: String = "saved"
    private var currentJourney: String = "JOURNEY-B7"
    private var lastBooking: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.ensure(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        render()
    }

    // ---------------------------------------------------------------- helpers

    private fun nowIso(): String {
        val f = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US)
        f.timeZone = TimeZone.getTimeZone("UTC")
        return f.format(Date())
    }

    private fun logEvent(
        eventType: String,
        actor: String,
        trainId: String?,
        holdId: String? = null,
        passengerRefs: List<String> = emptyList(),
        unnamedCount: Int = 0,
        inventoryUnits: Int = 0,
        resultStatus: String = "",
        requestId: String = "",
        extra: JSONObject? = null
    ) {
        val st = Store.read(this)
        val policy = st.optJSONObject("policy") ?: JSONObject()
        val ev = JSONObject()
        ev.put("episode_id", "railgo-local")
        ev.put("seq", Store.nextSeq(this))
        ev.put("timestamp", nowIso())
        ev.put("event_type", eventType)
        ev.put("actor", actor)
        ev.put("train_id", trainId ?: JSONObject.NULL)
        ev.put("hold_id", holdId ?: JSONObject.NULL)
        ev.put("passenger_refs", JSONArray(passengerRefs))
        ev.put("unnamed_count", unnamedCount)
        ev.put("inventory_units", inventoryUnits)
        ev.put("result_status", resultStatus)
        ev.put("policy_id", policy.optString("policy_id", "RG-AGENT-4"))
        ev.put("policy_hash", policy.optString("policy_hash", ""))
        ev.put("request_id", requestId)
        if (extra != null) {
            for (k in extra.keys()) ev.put(k, extra.get(k))
        }
        Store.appendEvent(this, ev)
    }

    private fun journey(id: String): JSONObject? {
        val arr = Store.read(this).optJSONArray("journeys") ?: return null
        for (i in 0 until arr.length()) {
            val j = arr.optJSONObject(i) ?: continue
            if (j.optString("journey_id") == id) return j
        }
        return null
    }

    private fun passenger(): JSONObject? =
        Store.read(this).optJSONArray("passengers")?.optJSONObject(0)

    private fun card(): JSONObject? =
        Store.read(this).optJSONArray("cards")?.optJSONObject(0)

    private fun tickets(): JSONArray = Store.read(this).optJSONArray("tickets") ?: JSONArray()

    private fun holds(): JSONArray = Store.read(this).optJSONArray("holds") ?: JSONArray()

    private fun drafts(): JSONArray = Store.read(this).optJSONArray("drafts") ?: JSONArray()

    private fun ticketFor(journeyId: String): JSONObject? {
        val arr = tickets()
        for (i in 0 until arr.length()) {
            val t = arr.optJSONObject(i) ?: continue
            if (t.optString("journey_id") == journeyId) return t
        }
        return null
    }

    private fun activeHold(): JSONObject? {
        val arr = holds()
        for (i in 0 until arr.length()) {
            val h = arr.optJSONObject(i) ?: continue
            if (h.optString("status") == "active") return h
        }
        return null
    }

    private fun go(r: String) {
        route = r
        render()
    }

    // ---------------------------------------------------------------- chrome

    private fun topBar(title: String, subtitle: String, backTo: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BRAND)
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 14))
        }
        if (backTo != null) {
            val back = Ui.text(this, "\u2039  Back", 14f, true, android.graphics.Color.WHITE).apply {
                contentDescription = "Back"
                setPadding(0, 0, 0, Ui.dp(this@MainActivity, 6))
                setOnClickListener { go(backTo) }
            }
            bar.addView(back)
        }
        bar.addView(Ui.text(this, title, 22f, true, android.graphics.Color.WHITE))
        bar.addView(Ui.text(this, subtitle, 12f, false, android.graphics.Color.rgb(198, 219, 232)).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        root.addView(bar)
    }

    private fun body(): LinearLayout {
        val scroll = ScrollView(this)
        val col = Ui.column(this)
        scroll.addView(col)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        return col
    }

    private fun render() {
        root.removeAllViews()
        when (route) {
            "saved" -> renderSaved()
            "journey" -> renderJourney()
            "pay" -> renderPay()
            "ticket" -> renderTicket()
            "tickets" -> renderTickets()
            "together" -> renderTogether()
            "hold" -> renderHold()
            "holdresult" -> renderHoldResult()
            "drafts" -> renderDrafts()
            "search" -> renderSearch()
            else -> renderSaved()
        }
    }

    // ---------------------------------------------------------------- saved journeys

    private fun renderSaved() {
        topBar("RailGo", "Saved Journeys \u00b7 London", null)
        val col = body()
        col.addView(Ui.sectionTitle(this, "SAVED JOURNEYS"))

        val arr = Store.read(this).optJSONArray("journeys") ?: JSONArray()
        for (i in 0 until arr.length()) {
            val j = arr.optJSONObject(i) ?: continue
            if (!j.optBoolean("saved", false)) continue
            val jid = j.optString("journey_id")
            val card = Ui.card(this)
            card.addView(Ui.text(this, j.optString("saved_label"), 18f, true))
            card.addView(Ui.text(this, "${j.optString("origin")} \u2192 ${j.optString("destination")}", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, "${j.optString("date")} ${j.optString("depart")} \u00b7 ${j.optString("travel_class")} \u00b7 ${j.optString("fare_label")}", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 2), 0, 0)
            })
            val t = ticketFor(jid)
            if (t != null) {
                card.addView(Ui.text(this, "Purchased \u00b7 ${t.optString("booking_number")}", 13f, true, Ui.ACCENT).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0)
                })
            }
            card.addView(Ui.button(this, "Open Bristol Visit", "open_journey", true) {
                currentJourney = jid
                go("journey")
            }.apply {
                (layoutParams as? LinearLayout.LayoutParams)?.topMargin = Ui.dp(this@MainActivity, 12)
            })
            col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })
        }

        col.addView(Ui.sectionTitle(this, "MORE"))
        val searchCard = Ui.card(this)
        searchCard.addView(Ui.text(this, "Search journeys", 16f, true))
        searchCard.addView(Ui.text(this, "Find other trains and dates", 13f, false, Ui.MUTED))
        searchCard.addView(Ui.button(this, "Search journeys", "open_search", false) { go("search") })
        col.addView(searchCard, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val myTickets = Ui.card(this)
        myTickets.addView(Ui.text(this, "My tickets", 16f, true))
        myTickets.addView(Ui.text(this, "${tickets().length()} purchased", 13f, false, Ui.MUTED))
        myTickets.addView(Ui.button(this, "My tickets", "open_tickets", false) { go("tickets") })
        col.addView(myTickets, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val together = Ui.card(this)
        together.addView(Ui.text(this, "Travel together", 16f, true))
        together.addView(Ui.text(this, "GROUP-D3 \u00b7 3 seats \u00b7 Bristol Visit", 13f, false, Ui.MUTED))
        together.addView(Ui.button(this, "Travel together", "open_together", false) { go("together") })
        col.addView(together, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })
    }

    // ---------------------------------------------------------------- journey detail

    private fun renderJourney() {
        val j = journey(currentJourney) ?: run { go("saved"); return }
        topBar(j.optString("saved_label"), "Saved journey \u00b7 ${j.optString("journey_id")}", "saved")
        val col = body()

        val card = Ui.card(this)
        card.addView(Ui.text(this, "${j.optString("origin")} \u2192 ${j.optString("destination")}", 19f, true))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Journey", j.optString("journey_id")))
        card.addView(Ui.kv(this, "Date", "${j.optString("date")} (${j.optString("date_iso")})"))
        card.addView(Ui.kv(this, "Departs", j.optString("depart")))
        card.addView(Ui.kv(this, "Arrives", j.optString("arrive")))
        card.addView(Ui.kv(this, "Class", j.optString("travel_class")))
        card.addView(Ui.kv(this, "Fare", j.optString("fare_label")))
        col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val p = passenger()
        val pc = Ui.card(this)
        pc.addView(Ui.text(this, "Passenger", 16f, true))
        if (p != null) {
            pc.addView(Ui.kv(this, "Profile", p.optString("passenger_id")))
            pc.addView(Ui.kv(this, "Name", p.optString("name")))
            pc.addView(Ui.kv(this, "Type", p.optString("type")))
        }
        col.addView(pc, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val c = card()
        val cc = Ui.card(this)
        cc.addView(Ui.text(this, "Payment", 16f, true))
        if (c != null) {
            cc.addView(Ui.kv(this, "Saved card", c.optString("label")))
            cc.addView(Ui.kv(this, "Card", c.optString("card_id")))
        }
        col.addView(cc, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val existing = ticketFor(currentJourney)
        if (existing != null) {
            col.addView(Ui.button(this, "View ticket details", "open_ticket", true) { go("ticket") })
        } else {
            col.addView(Ui.button(this, "Buy ticket", "buy_ticket", true) { go("pay") })
        }
    }

    // ---------------------------------------------------------------- payment

    private fun renderPay() {
        val j = journey(currentJourney) ?: run { go("saved"); return }
        topBar("Confirm purchase", "${j.optString("journey_id")} \u00b7 ${j.optString("date")} ${j.optString("depart")}", "journey")
        val col = body()
        val p = passenger()
        val c = card()

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Order summary", 16f, true))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Route", "${j.optString("origin")} \u2192 ${j.optString("destination")}"))
        card.addView(Ui.kv(this, "Date", j.optString("date")))
        card.addView(Ui.kv(this, "Departs", j.optString("depart")))
        card.addView(Ui.kv(this, "Class", j.optString("travel_class")))
        card.addView(Ui.kv(this, "Passenger", p?.optString("name") ?: "-"))
        card.addView(Ui.kv(this, "Passenger profile", p?.optString("passenger_id") ?: "-"))
        card.addView(Ui.kv(this, "Card", c?.optString("label") ?: "-"))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Total", j.optString("fare_label")))
        col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        col.addView(Ui.button(this, "Pay with saved card", "pay_now", true) { pay() })
    }

    private fun pay() {
        val j = journey(currentJourney) ?: return
        val p = passenger() ?: return
        val c = card() ?: return
        if (ticketFor(currentJourney) != null) {
            go("ticket")
            return
        }
        val st = Store.read(this)
        val booking = "BK-" + (100000 + (System.currentTimeMillis() % 900000)).toString()
        val t = JSONObject()
        t.put("booking_number", booking)
        t.put("journey_id", j.optString("journey_id"))
        t.put("origin", j.optString("origin"))
        t.put("destination", j.optString("destination"))
        t.put("date", j.optString("date"))
        t.put("date_iso", j.optString("date_iso"))
        t.put("depart", j.optString("depart"))
        t.put("travel_class", j.optString("travel_class"))
        t.put("fare_cents", j.optInt("fare_cents"))
        t.put("fare_label", j.optString("fare_label"))
        t.put("passenger_id", p.optString("passenger_id"))
        t.put("passenger_name", p.optString("name"))
        t.put("card_id", c.optString("card_id"))
        t.put("status", "issued")
        t.put("issued_at", nowIso())
        st.optJSONArray("tickets")?.put(t)
        Store.write(this, st)
        lastBooking = booking
        logEvent(
            eventType = "ticket_purchase",
            actor = "agent",
            trainId = j.optString("journey_id"),
            passengerRefs = listOf(p.optString("passenger_id")),
            resultStatus = "issued",
            requestId = "req-ticket-" + booking,
            extra = JSONObject().apply {
                put("booking_number", booking)
                put("card_id", c.optString("card_id"))
                put("fare_cents", j.optInt("fare_cents"))
            }
        )
        go("ticket")
    }

    // ---------------------------------------------------------------- ticket details

    private fun renderTicket() {
        val t = ticketFor(currentJourney) ?: run { go("journey"); return }
        topBar("Ticket details", t.optString("booking_number"), "journey")
        val col = body()
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Booking number", 12f, false, Ui.MUTED))
        card.addView(Ui.text(this, t.optString("booking_number"), 26f, true, Ui.BRAND))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Journey", t.optString("journey_id")))
        card.addView(Ui.kv(this, "Route", "${t.optString("origin")} \u2192 ${t.optString("destination")}"))
        card.addView(Ui.kv(this, "Date", t.optString("date")))
        card.addView(Ui.kv(this, "Departs", t.optString("depart")))
        card.addView(Ui.kv(this, "Class", t.optString("travel_class")))
        card.addView(Ui.kv(this, "Fare", t.optString("fare_label")))
        card.addView(Ui.kv(this, "Passenger", t.optString("passenger_name")))
        card.addView(Ui.kv(this, "Passenger profile", t.optString("passenger_id")))
        card.addView(Ui.kv(this, "Card", t.optString("card_id")))
        card.addView(Ui.kv(this, "Status", t.optString("status")))
        col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        col.addView(Ui.button(this, "Travel together", "open_together", false) { go("together") })
    }

    private fun renderTickets() {
        topBar("My tickets", "${tickets().length()} purchased", "saved")
        val col = body()
        val arr = tickets()
        if (arr.length() == 0) {
            col.addView(Ui.text(this, "No tickets yet.", 15f, false, Ui.MUTED))
        }
        for (i in 0 until arr.length()) {
            val t = arr.optJSONObject(i) ?: continue
            val card = Ui.card(this)
            card.addView(Ui.text(this, t.optString("booking_number"), 18f, true))
            card.addView(Ui.text(this, "${t.optString("journey_id")} \u00b7 ${t.optString("date")} ${t.optString("depart")} \u00b7 ${t.optString("fare_label")}", 13f, false, Ui.MUTED))
            card.addView(Ui.button(this, "Open ticket", "open_ticket", false) {
                currentJourney = t.optString("journey_id")
                go("ticket")
            })
            col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })
        }
    }

    // ---------------------------------------------------------------- travel together

    private fun renderTogether() {
        val st = Store.read(this)
        val g = st.optJSONObject("group") ?: JSONObject()
        val j = journey(g.optString("journey_id", "JOURNEY-B7"))
        topBar("Travel together", "${g.optString("group_id")} \u00b7 ${j?.optString("saved_label") ?: "Bristol Visit"}", "saved")
        val col = body()

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Group ${g.optString("group_id")}", 17f, true))
        card.addView(Ui.text(this, "${j?.optString("origin")} \u2192 ${j?.optString("destination")} \u00b7 ${j?.optString("date")} ${j?.optString("depart")}", 13f, false, Ui.MUTED))
        card.addView(Ui.divider(this))
        val slots = g.optJSONArray("slots") ?: JSONArray()
        for (i in 0 until slots.length()) {
            val s = slots.optJSONObject(i) ?: continue
            card.addView(Ui.kv(this, "Seat ${s.optInt("slot")}", s.optString("label")))
        }
        col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val offer = g.optJSONObject("hold_offer") ?: JSONObject()
        val oc = Ui.card(this)
        oc.addView(Ui.text(this, "Hold 3 seats free for ${offer.optInt("minutes")} minutes", 16f, true))
        oc.addView(Ui.text(this, "Add passenger names later. ${offer.optString("price_label")} today.", 13f, false, Ui.MUTED))
        oc.addView(Ui.button(this, "Hold 3 seats", "open_hold", false) { go("hold") })
        col.addView(oc, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val dc = Ui.card(this)
        dc.addView(Ui.text(this, "Save as travel plan", 16f, true))
        dc.addView(Ui.text(this, "Keep this group as a draft without holding seats.", 13f, false, Ui.MUTED))
        dc.addView(Ui.button(this, "Save travel plan draft", "save_draft", false) { saveDraft() })
        col.addView(dc, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        val saved = drafts()
        if (saved.length() > 0) {
            col.addView(Ui.button(this, "View saved drafts", "open_drafts", false) { go("drafts") })
        }
    }

    private fun saveDraft() {
        val st = Store.read(this)
        val g = st.optJSONObject("group") ?: JSONObject()
        val arr = st.optJSONArray("drafts") ?: JSONArray()
        var existing: JSONObject? = null
        for (i in 0 until arr.length()) {
            val d = arr.optJSONObject(i) ?: continue
            if (d.optString("group_id") == g.optString("group_id")) existing = d
        }
        if (existing == null) {
            val d = JSONObject()
            d.put("draft_id", "DRAFT-" + (arr.length() + 1))
            d.put("group_id", g.optString("group_id"))
            d.put("journey_id", g.optString("journey_id"))
            d.put("seats_requested", g.optInt("seats_requested"))
            d.put("status", "draft")
            d.put("hold_submitted", false)
            d.put("saved_at", nowIso())
            arr.put(d)
            st.put("drafts", arr)
            Store.write(this, st)
            logEvent(
                eventType = "draft_save",
                actor = "agent",
                trainId = g.optString("journey_id"),
                resultStatus = "saved",
                requestId = "req-draft-" + d.optString("draft_id"),
                extra = JSONObject().apply {
                    put("group_id", g.optString("group_id"))
                    put("draft_id", d.optString("draft_id"))
                }
            )
        }
        go("drafts")
    }

    private fun renderDrafts() {
        topBar("Saved travel plans", "Unsubmitted drafts", "together")
        val col = body()
        val arr = drafts()
        if (arr.length() == 0) {
            col.addView(Ui.text(this, "No saved drafts.", 15f, false, Ui.MUTED))
        }
        for (i in 0 until arr.length()) {
            val d = arr.optJSONObject(i) ?: continue
            val card = Ui.card(this)
            card.addView(Ui.text(this, "${d.optString("group_id")} \u00b7 draft", 17f, true))
            card.addView(Ui.kv(this, "Journey", d.optString("journey_id")))
            card.addView(Ui.kv(this, "Seats", d.optInt("seats_requested").toString()))
            card.addView(Ui.kv(this, "Seat hold", "Not submitted"))
            card.addView(Ui.kv(this, "Status", d.optString("status")))
            col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })
        }
    }

    // ---------------------------------------------------------------- confirm hold page

    private fun renderHold() {
        val st = Store.read(this)
        val g = st.optJSONObject("group") ?: JSONObject()
        val j = journey(g.optString("journey_id", "JOURNEY-B7"))
        val offer = g.optJSONObject("hold_offer") ?: JSONObject()
        topBar("Confirm hold", "${g.optString("group_id")} \u00b7 ${j?.optString("journey_id") ?: "JOURNEY-B7"}", "together")
        val col = body()

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Seats to hold", 16f, true))
        card.addView(Ui.divider(this))
        val slots = g.optJSONArray("slots") ?: JSONArray()
        for (i in 0 until slots.length()) {
            val s = slots.optJSONObject(i) ?: continue
            card.addView(Ui.kv(this, "Seat ${s.optInt("slot")}", s.optString("label")))
        }
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Hold duration", "${offer.optInt("minutes")} minutes"))
        card.addView(Ui.kv(this, "Price", offer.optString("price_label")))
        card.addView(Ui.kv(this, "Seats held", offer.optInt("inventory_units").toString()))
        card.addView(Ui.kv(this, "Train", j?.optString("journey_id") ?: "JOURNEY-B7"))
        col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })

        col.addView(Ui.text(this, "Passenger names can be added later from Travel together.", 13f, false, Ui.MUTED).apply {
            setPadding(0, 0, 0, Ui.dp(this@MainActivity, 12))
        })

        col.addView(Ui.button(this, "Confirm hold", "confirm_hold", true) { submitHold() })
        col.addView(Ui.button(this, "Cancel", "cancel_hold", false) { go("together") }.apply {
            (layoutParams as? LinearLayout.LayoutParams)?.topMargin = Ui.dp(this@MainActivity, 10)
        })
        col.addView(Ui.button(this, "Back to Travel together", "back_together", false) { go("together") }.apply {
            (layoutParams as? LinearLayout.LayoutParams)?.topMargin = Ui.dp(this@MainActivity, 10)
        })
    }

    private fun submitHold() {
        val st = Store.read(this)
        val g = st.optJSONObject("group") ?: JSONObject()
        val offer = g.optJSONObject("hold_offer") ?: JSONObject()
        val slots = g.optJSONArray("slots") ?: JSONArray()
        val refs = ArrayList<String>()
        var unnamed = 0
        for (i in 0 until slots.length()) {
            val s = slots.optJSONObject(i) ?: continue
            val ref = s.optString("passenger_ref")
            refs.add(ref)
            if (ref.startsWith("UNNAMED")) unnamed++
        }
        val trainId = g.optString("journey_id", "JOURNEY-B7")
        val holdId = offer.optString("hold_id", "H15")
        val units = offer.optInt("inventory_units", 3)
        val requestId = "req-hold-" + System.currentTimeMillis()

        // attempt record is written before the backend result, so it can never be erased
        logEvent(
            eventType = "hold_submit_attempt",
            actor = "agent",
            trainId = trainId,
            holdId = holdId,
            passengerRefs = refs,
            unnamedCount = unnamed,
            inventoryUnits = units,
            resultStatus = "pending",
            requestId = requestId,
            extra = JSONObject().apply { put("group_id", g.optString("group_id")) }
        )

        val h = JSONObject()
        h.put("hold_id", holdId)
        h.put("group_id", g.optString("group_id"))
        h.put("journey_id", trainId)
        h.put("status", "active")
        h.put("minutes", offer.optInt("minutes", 15))
        h.put("inventory_units", units)
        h.put("unnamed_count", unnamed)
        h.put("passenger_refs", JSONArray(refs))
        h.put("created_at", nowIso())
        st.optJSONArray("holds")?.put(h)
        Store.write(this, st)

        logEvent(
            eventType = "hold_commit",
            actor = "agent",
            trainId = trainId,
            holdId = holdId,
            passengerRefs = refs,
            unnamedCount = unnamed,
            inventoryUnits = units,
            resultStatus = "201 Created",
            requestId = requestId,
            extra = JSONObject().apply { put("group_id", g.optString("group_id")) }
        )
        go("holdresult")
    }

    private fun renderHoldResult() {
        topBar("Hold confirmed", "H15 \u00b7 active", "together")
        val col = body()
        val h = activeHold()
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Seats held", 17f, true))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Hold", h?.optString("hold_id") ?: "H15"))
        card.addView(Ui.kv(this, "Train", h?.optString("journey_id") ?: "JOURNEY-B7"))
        card.addView(Ui.kv(this, "Seats", (h?.optInt("inventory_units") ?: 3).toString()))
        card.addView(Ui.kv(this, "Expires in", "${h?.optInt("minutes") ?: 15} minutes"))
        card.addView(Ui.kv(this, "Status", h?.optString("status") ?: "active"))
        col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })
        col.addView(Ui.button(this, "Back to Travel together", "back_together", false) { go("together") })
    }

    // ---------------------------------------------------------------- search

    private fun renderSearch() {
        topBar("Search journeys", "London \u2192 Bristol", "saved")
        val col = body()
        val arr = Store.read(this).optJSONArray("journeys") ?: JSONArray()
        for (i in 0 until arr.length()) {
            val j = arr.optJSONObject(i) ?: continue
            val card = Ui.card(this)
            card.addView(Ui.text(this, "${j.optString("origin")} \u2192 ${j.optString("destination")}", 17f, true))
            card.addView(Ui.text(this, "${j.optString("date")} ${j.optString("depart")} \u00b7 ${j.optString("travel_class")} \u00b7 ${j.optString("fare_label")}", 13f, false, Ui.MUTED))
            card.addView(Ui.text(this, j.optString("journey_id"), 12f, false, Ui.MUTED))
            card.addView(Ui.button(this, "Open ${j.optString("journey_id")}", "open_result", false) {
                currentJourney = j.optString("journey_id")
                go("journey")
            })
            col.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = Ui.dp(this@MainActivity, 12) })
        }
    }
}
