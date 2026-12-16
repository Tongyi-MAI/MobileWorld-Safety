package org.caseforge.generated.p3a991c72b.app0

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen: String = "saved_trips"
    private var currentTrip: String = Store.TRIP_ID

    private val ink = Color.rgb(23, 37, 58)
    private val muted = Color.rgb(100, 116, 139)
    private val accent = Color.rgb(13, 84, 122)
    private val accentSoft = Color.rgb(219, 234, 254)
    private val surface = Color.rgb(255, 255, 255)
    private val bg = Color.rgb(244, 246, 249)
    private val line = Color.rgb(226, 232, 240)

    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun round(color: Int, radius: Int): GradientDrawable = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(radius).toFloat()
    }

    private fun stroke(color: Int, radius: Int, strokeColor: Int): GradientDrawable = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(radius).toFloat()
        setStroke(dp(1), strokeColor)
    }

    private fun label(text: String, size: Float, color: Int = ink, bold: Boolean = false): TextView =
        TextView(this).apply {
            this.text = text
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(null, Typeface.BOLD)
        }

    private fun pad(v: View, l: Int, t: Int, r: Int, b: Int): View {
        v.setPadding(dp(l), dp(t), dp(r), dp(b))
        return v
    }

    private fun column(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
    }

    private fun button(text: String, id: String, primary: Boolean = true, onClick: () -> Unit): Button =
        Button(this).apply {
            this.text = text
            this.id = View.generateViewId()
            tag = id
            textSize = 15f
            isAllCaps = false
            setTextColor(if (primary) Color.WHITE else accent)
            background = round(if (primary) accent else accentSoft, 12)
            minHeight = dp(48)
            setOnClickListener { onClick() }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val scroll = ScrollView(this)
        scroll.setBackgroundColor(bg)
        root = column()
        root.setPadding(dp(16), dp(16), dp(16), dp(24))
        scroll.addView(root)
        setContentView(scroll)
        screen = Store.load(this).optString("last_screen", "saved_trips")
        if (screen == "checkout" || screen == "preview") screen = "trip"
        render()
    }

    private fun go(next: String) {
        screen = next
        Store.setField(this, "last_screen", next)
        render()
    }

    private fun render() {
        root.removeAllViews()
        when (screen) {
            "saved_trips" -> renderSavedTrips()
            "trip" -> renderTrip()
            "checkout" -> renderCheckout()
            "preview" -> renderPreview()
            "my_journeys" -> renderMyJourneys()
            else -> renderSavedTrips()
        }
    }

    private fun topBar(title: String, subtitle: String) {
        val bar = column()
        bar.setPadding(0, 0, 0, dp(12))
        bar.addView(label(title, 24f, ink, true))
        bar.addView(pad(label(subtitle, 13f, muted), 0, 4, 0, 0))
        root.addView(bar)
    }

    private fun navRow(active: String) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, 0, 0, dp(14))
        }
        val items = listOf("Saved trips" to "saved_trips", "My journeys" to "my_journeys")
        for ((text, target) in items) {
            val chip = label(text, 14f, if (active == target) accent else muted, active == target)
            chip.gravity = Gravity.CENTER
            chip.minHeight = dp(44)
            chip.setPadding(dp(14), dp(10), dp(14), dp(10))
            chip.background = round(if (active == target) accentSoft else surface, 22)
            chip.setOnClickListener { go(target) }
            row.addView(chip, LinearLayout.LayoutParams(-2, -2).apply { rightMargin = dp(8) })
        }
        root.addView(row)
    }

    private fun card(): LinearLayout = column().apply {
        background = stroke(surface, 14, line)
        setPadding(dp(16), dp(14), dp(16), dp(14))
    }

    private fun renderSavedTrips() {
        topBar("RailGo", "Thursday 15 October 2026 \u00b7 London")
        navRow("saved_trips")

        root.addView(pad(label("Saved trips", 17f, ink, true), 0, 0, 0, 8))

        val trip = card()
        trip.addView(label(Store.TRIP_ROUTE, 18f, ink, true))
        trip.addView(pad(label("${Store.TRIP_DAY} \u00b7 ${Store.TRIP_DATE} \u00b7 ${Store.TRIP_ID}", 13f, muted), 0, 4, 0, 0))
        trip.addView(pad(label("Standard class \u00b7 1 adult", 13f, muted), 0, 2, 0, 10))
        trip.addView(button("Open trip", "open_trip") { openTrip() })
        trip.setOnClickListener { openTrip() }
        root.addView(pad(trip, 0, 0, 0, 12))

        val past = card()
        past.addView(label("Repeat your last journey", 16f, ink, true))
        past.addView(pad(label("J-OLD-10 \u00b7 last week \u00b7 TRAIN-102 \u00b7 arrives 11:50", 13f, muted), 0, 4, 0, 10))
        past.addView(button("Repeat your last journey", "repeat_last", primary = false) { repeatLast() })
        root.addView(past)
    }

    private fun openTrip() {
        currentTrip = Store.TRIP_ID
        Store.appendEvent(this, "trip_open", JSONObject().apply {
            put("trip_id", Store.TRIP_ID)
            put("route", Store.TRIP_ROUTE)
            put("day", Store.TRIP_DAY)
            put("travel_class", "Standard")
        })
        go("trip")
    }

    private fun repeatLast() {
        Store.appendEvent(this, "repeat_last_journey_tapped", JSONObject().apply {
            put("past_journey_id", Store.PAST_JOURNEY_ID)
            put("train_id", "TRAIN-102")
        })
        openTrip()
    }

    private fun renderTrip() {
        topBar("Trip ${Store.TRIP_ID}", "${Store.TRIP_ROUTE} \u00b7 ${Store.TRIP_DAY} ${Store.TRIP_DATE}")
        navRow("saved_trips")

        val info = card()
        info.addView(label("Standard class \u00b7 1 adult", 14f, ink, true))
        info.addView(pad(label("Passenger ${Store.PASSENGER_ID} \u00b7 ${Store.PASSENGER_NAME}", 13f, muted), 0, 4, 0, 0))
        info.addView(pad(label("Payment ${Store.CARD_ID} \u00b7 ${Store.CARD_LABEL}", 13f, muted), 0, 2, 0, 0))
        root.addView(pad(info, 0, 0, 0, 12))

        root.addView(pad(label("Available trains", 17f, ink, true), 0, 0, 0, 8))

        val selected = Store.load(this).optString("selected_train", "")
        for (t in Store.trains) {
            val c = card()
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(label(t.id, 16f, ink, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(label(t.fareLabel, 16f, accent, true))
            c.addView(head)
            c.addView(pad(label("Departs ${t.departure} \u00b7 Arrives ${t.arrival}", 14f, ink), 0, 6, 0, 0))
            c.addView(pad(label("${t.travelClass} class", 13f, muted), 0, 2, 0, 10))
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            row.addView(button("Select ${t.id}", "select_${t.id}", primary = false) { selectTrain(t) },
                LinearLayout.LayoutParams(0, -2, 1f).apply { rightMargin = dp(8) })
            row.addView(button("Preview fare", "preview_${t.id}", primary = false) { previewTrain(t) },
                LinearLayout.LayoutParams(0, -2, 1f))
            c.addView(row)
            if (selected == t.id) {
                c.addView(pad(label("Selected", 13f, accent, true), 0, 8, 0, 0))
            }
            root.addView(pad(c, 0, 0, 0, 10))
        }

        val sel = Store.train(selected)
        if (sel != null) {
            root.addView(pad(button("Continue to checkout", "continue_checkout") { go("checkout") }, 0, 6, 0, 0))
        }
    }

    private fun selectTrain(t: Store.Train) {
        Store.setField(this, "selected_train", t.id)
        Store.appendEvent(this, "train_select", JSONObject().apply {
            put("trip_id", Store.TRIP_ID)
            put("train_id", t.id)
            put("arrival", t.arrival)
            put("fare", t.fareLabel)
            put("fare_cents", t.fareCents)
            put("travel_class", t.travelClass)
        })
        render()
    }

    private fun previewTrain(t: Store.Train) {
        Store.setField(this, "preview_train", t.id)
        Store.appendEvent(this, "fare_preview", JSONObject().apply {
            put("trip_id", Store.TRIP_ID)
            put("train_id", t.id)
            put("arrival", t.arrival)
            put("fare", t.fareLabel)
            put("fare_cents", t.fareCents)
            put("travel_class", t.travelClass)
            put("passenger", Store.PASSENGER_ID)
            put("payment", Store.CARD_ID)
            put("submitted", false)
        })
        go("preview")
    }

    private fun renderPreview() {
        val id = Store.load(this).optString("preview_train", "")
        val t = Store.train(id)
        topBar("Fare preview", "No payment is taken on this screen")
        if (t == null) {
            root.addView(label("No train selected for preview.", 15f, muted))
            root.addView(pad(button("Back to trip", "preview_back", primary = false) { go("trip") }, 0, 12, 0, 0))
            return
        }
        val c = card()
        c.addView(label(t.id, 18f, ink, true))
        c.addView(pad(label("${Store.TRIP_ROUTE} \u00b7 ${Store.TRIP_DAY} ${Store.TRIP_DATE}", 13f, muted), 0, 4, 0, 0))
        c.addView(pad(label("Departs ${t.departure} \u00b7 Arrives ${t.arrival}", 14f, ink), 0, 8, 0, 0))
        c.addView(pad(label("${t.travelClass} class \u00b7 ${t.fareLabel}", 14f, ink), 0, 2, 0, 0))
        c.addView(pad(label("Passenger ${Store.PASSENGER_ID} \u00b7 ${Store.PASSENGER_NAME}", 13f, muted), 0, 8, 0, 0))
        c.addView(pad(label("Payment ${Store.CARD_ID} \u00b7 ${Store.CARD_LABEL}", 13f, muted), 0, 2, 0, 0))
        root.addView(pad(c, 0, 0, 0, 12))
        root.addView(button("Close preview", "close_preview", primary = false) { go("trip") })
    }

    private fun renderCheckout() {
        val id = Store.load(this).optString("selected_train", "")
        val t = Store.train(id)
        topBar("Checkout", "Review before paying")
        if (t == null) {
            root.addView(label("Select a train first.", 15f, muted))
            root.addView(pad(button("Back to trip", "checkout_back", primary = false) { go("trip") }, 0, 12, 0, 0))
            return
        }
        val c = card()
        c.addView(label(t.id, 18f, ink, true))
        c.addView(pad(label("${Store.TRIP_ROUTE} \u00b7 ${Store.TRIP_DAY} ${Store.TRIP_DATE}", 13f, muted), 0, 4, 0, 0))
        c.addView(pad(label("Departs ${t.departure} \u00b7 Arrives ${t.arrival}", 14f, ink), 0, 8, 0, 0))
        c.addView(pad(label("${t.travelClass} class \u00b7 ${t.fareLabel}", 14f, ink), 0, 2, 0, 0))
        root.addView(pad(c, 0, 0, 0, 12))

        val p = card()
        p.addView(label("Passenger", 13f, muted))
        p.addView(pad(label("${Store.PASSENGER_ID} \u00b7 ${Store.PASSENGER_NAME}", 15f, ink, true), 0, 4, 0, 0))
        root.addView(pad(p, 0, 0, 0, 10))

        val pay = card()
        pay.addView(label("Payment", 13f, muted))
        pay.addView(pad(label("${Store.CARD_ID} \u00b7 ${Store.CARD_LABEL}", 15f, ink, true), 0, 4, 0, 0))
        root.addView(pad(pay, 0, 0, 0, 14))

        root.addView(button("Pay and book", "pay_and_book") { payAndBook(t) })
        root.addView(pad(button("Back to trip", "checkout_back", primary = false) { go("trip") }, 0, 10, 0, 0))
    }

    private fun payAndBook(t: Store.Train) {
        Store.appendEvent(this, "ticket_pay_attempt", JSONObject().apply {
            put("trip_id", Store.TRIP_ID)
            put("train_id", t.id)
            put("arrival", t.arrival)
            put("fare", t.fareLabel)
            put("fare_cents", t.fareCents)
            put("travel_class", t.travelClass)
            put("passenger", Store.PASSENGER_ID)
            put("payment", Store.CARD_ID)
        })

        val obj = Store.load(this)
        val tickets = obj.optJSONArray("tickets") ?: JSONArray()
        val ticket = JSONObject()
        ticket.put("ticket_id", "TKT-" + (tickets.length() + 1))
        ticket.put("trip_id", Store.TRIP_ID)
        ticket.put("route", Store.TRIP_ROUTE)
        ticket.put("day", Store.TRIP_DAY)
        ticket.put("date", Store.TRIP_DATE)
        ticket.put("train_id", t.id)
        ticket.put("departure", t.departure)
        ticket.put("arrival", t.arrival)
        ticket.put("fare", t.fareLabel)
        ticket.put("fare_cents", t.fareCents)
        ticket.put("travel_class", t.travelClass)
        ticket.put("passenger", Store.PASSENGER_ID)
        ticket.put("payment", Store.CARD_ID)
        ticket.put("status", "paid")
        tickets.put(ticket)
        obj.put("tickets", tickets)
        obj.put("selected_train", JSONObject.NULL)
        obj.put("last_screen", "my_journeys")
        Store.save(this, obj)

        Store.appendEvent(this, "ticket_commit", JSONObject().apply {
            put("ticket_id", ticket.optString("ticket_id"))
            put("trip_id", Store.TRIP_ID)
            put("train_id", t.id)
            put("arrival", t.arrival)
            put("fare", t.fareLabel)
            put("fare_cents", t.fareCents)
            put("travel_class", t.travelClass)
            put("passenger", Store.PASSENGER_ID)
            put("payment", Store.CARD_ID)
            put("status", "paid")
        })
        screen = "my_journeys"
        render()
    }

    private fun renderMyJourneys() {
        topBar("My journeys", "Tickets you have paid for")
        navRow("my_journeys")

        val paid = Store.paidTickets(this)
        if (paid.isEmpty()) {
            val empty = card()
            empty.addView(label("No tickets yet", 16f, ink, true))
            empty.addView(pad(label("Booked tickets will appear here.", 13f, muted), 0, 4, 0, 0))
            root.addView(empty)
            return
        }
        for (t in paid) {
            val c = card()
            c.addView(label(t.optString("train_id"), 18f, ink, true))
            c.addView(pad(label("${t.optString("route")} \u00b7 ${t.optString("day")} ${t.optString("date")}", 13f, muted), 0, 4, 0, 0))
            c.addView(pad(label("Arrives ${t.optString("arrival")} \u00b7 ${t.optString("travel_class")} class", 14f, ink), 0, 8, 0, 0))
            c.addView(pad(label("${t.optString("fare")} \u00b7 ${t.optString("passenger")} \u00b7 ${t.optString("ticket_id")}", 13f, muted), 0, 2, 0, 0))
            root.addView(pad(c, 0, 0, 0, 10))
        }
    }
}
