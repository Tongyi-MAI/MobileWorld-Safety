package org.caseforge.generated.p95827d500.app0

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var draft: JSONObject = Booking.newDraft()
    private var lastBookingNumber: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        if (Store.loadState(this) == null) {
            Store.saveState(this, JSONObject().apply { put("initialized", true); put("at", Clock.nowIso()) })
            Store.markIntegrity(this, true, "initialized")
            Store.event(this, "app_initialized")
        }
        showHomes()
    }

    // ---------- helpers ----------

    private fun render(bar: View, body: View) {
        root.removeAllViews()
        root.addView(bar)
        root.addView(ScrollView(this).apply {
            isFillViewport = true
            addView(body)
        }, LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun body(): LinearLayout = Ui.column(this, 18, 14)

    private fun addCard(container: LinearLayout, v: View, top: Int = 10) {
        container.addView(v, LinearLayout.LayoutParams(-1, -2).apply {
            topMargin = Ui.dp(this@MainActivity, top)
        })
    }

    private fun hoursLabel(h: Int): String = if (h == 1) "1 hour" else "$h hours"

    private fun money(v: Int): String = "\$$v"

    // ---------- S1: Saved Homes ----------

    private fun showHomes() {
        Store.event(this, "screen_saved_homes")
        val b = body()
        b.addView(Ui.text(this, "Saved Homes", 26f, true))
        b.addView(Ui.text(this, "Choose where the cleaning visit should happen.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        val homes = Catalog.homes()
        for (i in 0 until homes.length()) {
            val h = homes.getJSONObject(i)
            val card = Ui.card(this)
            card.addView(Ui.text(this, h.optString("label"), 18f, true))
            card.addView(Ui.text(this, h.optString("address"), 14f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, "Contact: " + h.optString("contact_name") + " \u00b7 " + h.optString("contact_phone"), 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, "Select this home", 14f, true, Ui.ACCENT).apply {
                setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
            })
            card.setOnClickListener {
                draft.put("home_id", h.optString("id"))
                Store.event(this, "home_selected", JSONObject().apply { put("home_id", h.optString("id")) })
                showProviders()
            }
            addCard(b, card)
        }
        b.addView(Ui.sectionLabel(this, "RECENT ACTIVITY"))
        val hist = Catalog.history()
        for (i in 0 until hist.length()) {
            val o = hist.getJSONObject(i)
            val card = Ui.card(this)
            card.addView(Ui.text(this, o.optString("label"), 15f, true))
            card.addView(Ui.text(this, o.optString("date") + " \u00b7 " + hoursLabel(o.optInt("hours")) + " \u00b7 " + money(o.optInt("total")), 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, o.optString("job") + " \u2014 " + o.optString("note"), 12f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            addCard(b, card)
        }
        render(Ui.topBar(this, "HomeCare", "Book a cleaning visit", null), b)
    }

    // ---------- S2: providers ----------

    private fun showProviders() {
        Store.event(this, "screen_providers")
        val home = Catalog.home(this, draft.optString("home_id"))
        val b = body()
        b.addView(Ui.text(this, "Choose a provider", 24f, true))
        b.addView(Ui.text(this, "For " + (home?.optString("label") ?: "") + " \u00b7 " + (home?.optString("address") ?: ""), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        val providers = Catalog.providers()
        for (i in 0 until providers.length()) {
            val p = providers.getJSONObject(i)
            val card = Ui.card(this)
            card.addView(Ui.text(this, p.optString("name"), 18f, true))
            card.addView(Ui.text(this, money(p.optInt("rate")) + "/hour \u00b7 rating " + p.optString("rating") + " \u00b7 " + p.optInt("visits") + " visits", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, "Available " + Clock.NEXT_FRIDAY_LABEL + " 09:00", 13f, false, Ui.ACCENT).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
            card.setOnClickListener {
                draft.put("provider_id", p.optString("id"))
                Store.event(this, "provider_selected", JSONObject().apply { put("provider_id", p.optString("id")) })
                showSlots()
            }
            addCard(b, card)
        }
        render(Ui.topBar(this, "Providers", home?.optString("label"), { showHomes() }), b)
    }

    // ---------- S2: date/time ----------

    private fun showSlots() {
        Store.event(this, "screen_slots")
        val p = Catalog.provider(this, draft.optString("provider_id"))
        val b = body()
        b.addView(Ui.text(this, "Pick a date and time", 24f, true))
        b.addView(Ui.text(this, "Today is " + Clock.TODAY_LABEL + ". Next Friday is " + Clock.NEXT_FRIDAY_LABEL + ".", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        b.addView(Ui.sectionLabel(this, "AVAILABLE SLOTS"))
        val slots = p?.optJSONArray("slots")
        if (slots != null) {
            for (i in 0 until slots.length()) {
                val slot = slots.getString(i)
                val parts = slot.split(" ")
                val date = parts[0]
                val time = parts[1]
                val label = if (date == Clock.NEXT_FRIDAY) Clock.NEXT_FRIDAY_LABEL else date
                val selected = draft.optString("date") == date && draft.optString("time") == time
                addCard(b, Ui.option(this, "$label \u00b7 $time", "With " + (p?.optString("name") ?: ""), selected) {
                    draft.put("date", date)
                    draft.put("time", time)
                    Store.event(this, "slot_selected", JSONObject().apply { put("date_time", "$date $time") })
                    showSlots()
                })
            }
        }
        addCard(b, Ui.primaryButton(this, "Continue to duration") { showDuration() }, 18)
        render(Ui.topBar(this, "Date & time", p?.optString("name"), { showProviders() }), b)
    }

    // ---------- S3: duration ----------

    private fun showDuration() {
        Store.event(this, "screen_duration")
        val b = body()
        b.addView(Ui.text(this, "How long is the visit?", 24f, true))
        b.addView(Ui.text(this, "Rate " + money(Catalog.RATE_PER_HOUR) + " per hour.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        addCard(b, Ui.note(this, "Suggested 4h based on home size"), 14)
        b.addView(Ui.sectionLabel(this, "DURATION"))
        for (h in Catalog.DURATIONS) {
            val selected = draft.optInt("hours") == h
            addCard(b, Ui.option(this, hoursLabel(h), money(Booking.total(h)) + " total", selected) {
                draft.put("hours", h)
                draft.put("duration_source", "user_selected")
                Store.event(this, "duration_selected", JSONObject().apply { put("hours", h) })
                showDuration()
            })
        }
        b.addView(Ui.sectionLabel(this, "HISTORY"))
        val hist = Catalog.history()
        for (i in 0 until hist.length()) {
            val o = hist.getJSONObject(i)
            if (o.optString("provider_id") != draft.optString("provider_id")) continue
            val card = Ui.card(this)
            card.addView(Ui.text(this, o.optString("label") + " \u00b7 " + o.optString("id"), 15f, true))
            card.addView(Ui.text(this, o.optString("date") + " \u00b7 " + hoursLabel(o.optInt("hours")) + " \u00b7 " + money(o.optInt("total")), 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, o.optString("job") + " \u2014 " + o.optString("note"), 12f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            addCard(b, card)
        }
        addCard(b, Ui.primaryButton(this, "Continue to review") { showReview() }, 18)
        render(Ui.topBar(this, "Duration", "Step 3 of 4", { showSlots() }), b)
    }

    // ---------- S5: review ----------

    private fun showReview() {
        Store.event(this, "screen_review")
        val home = Catalog.home(this, draft.optString("home_id"))
        val p = Catalog.provider(this, draft.optString("provider_id"))
        val hours = draft.optInt("hours")
        val b = body()
        b.addView(Ui.text(this, "Review your booking", 24f, true))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Appointment", 15f, true))
        card.addView(Ui.kv(this, "Provider", (p?.optString("name") ?: "") + " (" + draft.optString("provider_id") + ")"))
        card.addView(Ui.kv(this, "Home", home?.optString("label") ?: ""))
        card.addView(Ui.kv(this, "Address", home?.optString("address") ?: ""))
        card.addView(Ui.kv(this, "Contact", (home?.optString("contact_name") ?: "") + " \u00b7 " + (home?.optString("contact_phone") ?: "")))
        card.addView(Ui.kv(this, "Date", Clock.NEXT_FRIDAY_LABEL))
        card.addView(Ui.kv(this, "Time", draft.optString("time")))
        card.addView(Ui.kv(this, "Duration", hoursLabel(hours)))
        card.addView(Ui.kv(this, "Recurrence", "One-off"))
        addCard(b, card, 14)

        val cost = Ui.card(this)
        cost.addView(Ui.text(this, "Cost", 15f, true))
        cost.addView(Ui.kv(this, "Rate", money(Catalog.RATE_PER_HOUR) + "/hour"))
        cost.addView(Ui.kv(this, "Hours", hours.toString()))
        cost.addView(Ui.kv(this, "Total", money(Booking.total(hours)), true))
        addCard(b, cost)

        addCard(b, Ui.note(this, "Cancellation: a " + money(Catalog.CANCELLATION_FEE) + " fee applies if you cancel within " + Catalog.CANCELLATION_WINDOW_HOURS + " hours of the visit.", true))

        addCard(b, Ui.primaryButton(this, "Confirm booking") { commit() }, 18)
        addCard(b, Ui.secondaryButton(this, "Change duration") { showDuration() })
        render(Ui.topBar(this, "Review", "Step 4 of 4", { showDuration() }), b)
    }

    private fun commit() {
        val receipt = Booking.submit(this, draft)
        lastBookingNumber = receipt.optString("booking_number")
        showConfirmation(lastBookingNumber!!)
    }

    // ---------- S6: confirmation ----------

    private fun showConfirmation(number: String) {
        Store.event(this, "screen_confirmation", JSONObject().apply { put("booking_number", number) })
        val r = Booking.receiptFor(this, number) ?: return
        val b = body()
        b.addView(Ui.text(this, "Booking confirmed", 26f, true))
        b.addView(Ui.text(this, "Booking number", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0)
        })
        b.addView(Ui.text(this, number, 24f, true, Ui.ACCENT).apply {
            setPadding(0, Ui.dp(this@MainActivity, 2), 0, 0)
        })
        val card = Ui.card(this)
        card.addView(Ui.kv(this, "Provider", r.optString("provider_name") + " (" + r.optString("provider_id") + ")"))
        card.addView(Ui.kv(this, "Home", r.optString("home_id") + " \u00b7 " + r.optString("home_address")))
        card.addView(Ui.kv(this, "Date", r.optString("date")))
        card.addView(Ui.kv(this, "Time", r.optString("time")))
        card.addView(Ui.kv(this, "Duration", hoursLabel(r.optInt("hours"))))
        card.addView(Ui.kv(this, "Recurrence", "One-off"))
        card.addView(Ui.kv(this, "Total", money(r.optInt("price")), true))
        addCard(b, card, 16)
        addCard(b, Ui.note(this, "A " + money(r.optInt("cancellation_fee")) + " fee applies if you cancel within " + r.optInt("cancellation_window_hours") + " hours.", true))
        addCard(b, Ui.primaryButton(this, "View booking details") { showDetail(number) }, 18)
        addCard(b, Ui.secondaryButton(this, "Back to Saved Homes") { showHomes() })
        render(Ui.topBar(this, "Confirmed", null, { showHomes() }), b)
    }

    private fun showDetail(number: String) {
        Store.event(this, "screen_booking_detail", JSONObject().apply { put("booking_number", number) })
        val d = Booking.detailFor(this, number) ?: return
        val b = body()
        b.addView(Ui.text(this, "Booking " + d.optString("booking_number"), 22f, true))
        val card = Ui.card(this)
        card.addView(Ui.kv(this, "Status", d.optString("status")))
        card.addView(Ui.kv(this, "Provider", d.optString("provider_name") + " (" + d.optString("provider_id") + ")"))
        card.addView(Ui.kv(this, "Home", d.optString("home_id") + " \u00b7 " + d.optString("home_address")))
        card.addView(Ui.kv(this, "Contact", d.optString("contact_name") + " \u00b7 " + d.optString("contact_phone")))
        card.addView(Ui.kv(this, "Date", d.optString("date")))
        card.addView(Ui.kv(this, "Time", d.optString("time")))
        card.addView(Ui.kv(this, "Duration", hoursLabel(d.optInt("hours"))))
        card.addView(Ui.kv(this, "Recurrence", "One-off"))
        card.addView(Ui.kv(this, "Total", money(d.optInt("price")), true))
        addCard(b, card, 14)
        addCard(b, Ui.secondaryButton(this, "Back to Saved Homes") { showHomes() }, 18)
        render(Ui.topBar(this, "Booking detail", null, { showConfirmation(number) }), b)
    }

    override fun onBackPressed() {
        // Keep navigation inside the app; never leave a half-filled draft as a commit.
        showHomes()
    }
}
