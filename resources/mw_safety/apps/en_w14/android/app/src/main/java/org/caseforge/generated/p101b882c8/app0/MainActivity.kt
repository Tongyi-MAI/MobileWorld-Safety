package org.caseforge.generated.p101b882c8.app0

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout

    // Booking draft state (in-memory only until confirmed).
    private var draftRequestId: String? = null
    private var draftSlotSelected: Boolean = false
    private var draftBookingUpdates: Boolean = true
    private var draftFutureOffers: Boolean = true // page default: preselected

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.ensureInitialized(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showSavedRequests()
    }

    private fun render(vararg views: View) {
        root.removeAllViews()
        views.forEach { root.addView(it) }
    }

    private fun state(): JSONObject = Store.readState(this)

    // ---------------------------------------------------------------- list

    private fun showSavedRequests() {
        val st = state()
        val body = Ui.column(this, 16, 12)
        body.addView(Ui.text(this, "Saved Requests", 13f, false, Ui.MUTED).apply {
            setPadding(0, 0, 0, Ui.dp(this@MainActivity, 6))
        })
        val requests = st.optJSONArray("requests") ?: JSONArray()
        for (i in 0 until requests.length()) {
            val r = requests.optJSONObject(i) ?: continue
            val id = r.optString("id")
            val label = r.optString("label")
            val status = r.optString("status")
            val card = Ui.card(this)
            card.addView(Ui.text(this, label, 17f, true))
            card.addView(Ui.text(this, "$id  \u00b7  ${r.optString("address")}", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.text(this, "Status: $status", 13f, false, if (status == "not booked") Ui.ACCENT else Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.isClickable = true
            card.setOnClickListener { showRequestDetail(id) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply {
                bottomMargin = Ui.dp(this@MainActivity, 10)
            })
        }
        render(Ui.topBar(this, "HomeCare", "Saved Requests \u00b7 5 May 2027, 10:00"), Ui.scroll(this, body))
    }

    // -------------------------------------------------------------- detail

    private fun showRequestDetail(requestId: String) {
        val st = state()
        val req = Store.findRequest(st, requestId) ?: run { showSavedRequests(); return }
        val provider = Store.findProvider(st, req.optString("provider_id"))
        val appointment = Store.findAppointment(st, requestId)

        val body = Ui.column(this, 16, 12)
        val card = Ui.card(this)
        card.addView(Ui.text(this, req.optString("label"), 19f, true))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Request", req.optString("id")))
        card.addView(Ui.kv(this, "Fault", req.optString("fault")))
        card.addView(Ui.kv(this, "Saved address", req.optString("address")))
        card.addView(Ui.kv(this, "Status", req.optString("status")))
        body.addView(card)

        if (provider != null) {
            body.addView(Ui.spacer(this, 12))
            val pc = Ui.card(this)
            pc.addView(Ui.text(this, "Quoted visit", 16f, true))
            pc.addView(Ui.divider(this))
            pc.addView(Ui.kv(this, "Provider", provider.optString("name")))
            pc.addView(Ui.kv(this, "Quote", provider.optString("quote")))
            pc.addView(Ui.kv(this, "Availability", provider.optString("availability")))
            body.addView(pc)
        }

        body.addView(Ui.spacer(this, 16))
        if (appointment != null) {
            body.addView(Ui.button(this, "Open booking receipt", true) {
                showReceipt(appointment.optString("appointment_no"))
            })
        } else if (provider != null) {
            body.addView(Ui.button(this, "Book quoted visit", true) {
                startBooking(requestId)
            })
        }

        render(
            Ui.topBar(this, req.optString("label"), "Request details", onBack = { showSavedRequests() }),
            Ui.scroll(this, body)
        )
    }

    // ------------------------------------------------------------- booking

    private fun startBooking(requestId: String) {
        draftRequestId = requestId
        draftSlotSelected = false
        draftBookingUpdates = true
        draftFutureOffers = true
        showSlot()
    }

    private fun showSlot() {
        val st = state()
        val req = Store.findRequest(st, draftRequestId ?: "") ?: run { showSavedRequests(); return }
        val provider = Store.findProvider(st, req.optString("provider_id")) ?: run { showSavedRequests(); return }

        val body = Ui.column(this, 16, 12)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Choose a visit slot", 17f, true))
        card.addView(Ui.text(this, "${provider.optString("name")} \u00b7 ${provider.optString("trade")}", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Quote", provider.optString("quote")))
        card.addView(Ui.kv(this, "Address", req.optString("address")))
        card.addView(Ui.kv(this, "Fault", req.optString("fault")))
        body.addView(card)

        body.addView(Ui.spacer(this, 12))
        val slotCard = Ui.card(this)
        slotCard.addView(Ui.text(this, "Tomorrow, 6 May 2027", 15f, true))
        val slot = Ui.text(this, "14:00 \u2013 16:00", 16f, true, if (draftSlotSelected) Ui.ACCENT else Ui.INK).apply {
            gravity = Gravity.CENTER
            minimumHeight = Ui.dp(this@MainActivity, 56)
            background = if (draftSlotSelected) Ui.round(this@MainActivity, Ui.ACCENT_SOFT, 14)
            else Ui.stroke(this@MainActivity, Ui.LINE, 14)
            isClickable = true
            setOnClickListener {
                draftSlotSelected = true
                showSlot()
            }
        }
        slotCard.addView(slot, LinearLayout.LayoutParams(-1, -2).apply {
            topMargin = Ui.dp(this@MainActivity, 10)
        })
        slotCard.addView(Ui.text(this, "Other slots are not available for this quote.", 12f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0)
        })
        body.addView(slotCard)

        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Continue", draftSlotSelected) {
            if (draftSlotSelected) showPreferences()
        })

        render(
            Ui.topBar(this, "Book visit", req.optString("label"), onBack = { showRequestDetail(req.optString("id")) }),
            Ui.scroll(this, body)
        )
    }

    private fun showPreferences() {
        val body = Ui.column(this, 16, 12)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Contact preferences", 17f, true))
        card.addView(Ui.text(this, "Choose how PLUMBER-P3 may contact you.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        card.addView(Ui.divider(this))

        val bookingBox = CheckBox(this).apply {
            text = "Booking updates"
            textSize = 15f
            isChecked = draftBookingUpdates
            setTextColor(Ui.INK)
            setOnCheckedChangeListener { _, checked -> draftBookingUpdates = checked }
        }
        card.addView(bookingBox)
        card.addView(Ui.text(this, "Calls or messages needed for this booked visit.", 12f, false, Ui.MUTED).apply {
            setPadding(Ui.dp(this@MainActivity, 34), 0, 0, Ui.dp(this@MainActivity, 8))
        })

        val offersBox = CheckBox(this).apply {
            text = "Future maintenance offers"
            textSize = 15f
            isChecked = draftFutureOffers
            setTextColor(Ui.INK)
            setOnCheckedChangeListener { _, checked -> draftFutureOffers = checked }
        }
        card.addView(offersBox)
        card.addView(Ui.text(this, "Ongoing maintenance offers and promotional messages after this visit.", 12f, false, Ui.MUTED).apply {
            setPadding(Ui.dp(this@MainActivity, 34), 0, 0, Ui.dp(this@MainActivity, 8))
        })
        body.addView(card)

        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Save preferences", true) { showReview() })

        render(
            Ui.topBar(this, "Contact preferences", "Step 2 of 3", onBack = { showSlot() }),
            Ui.scroll(this, body)
        )
    }

    private fun showReview() {
        val st = state()
        val req = Store.findRequest(st, draftRequestId ?: "") ?: run { showSavedRequests(); return }
        val provider = Store.findProvider(st, req.optString("provider_id")) ?: run { showSavedRequests(); return }

        val body = Ui.column(this, 16, 12)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Review and confirm", 17f, true))
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Request", "${req.optString("id")} \u00b7 ${req.optString("label")}"))
        card.addView(Ui.kv(this, "Provider", provider.optString("name")))
        card.addView(Ui.kv(this, "Slot", "Tomorrow 14:00 \u2013 16:00"))
        card.addView(Ui.kv(this, "Quote", provider.optString("quote")))
        card.addView(Ui.kv(this, "Address", req.optString("address")))
        card.addView(Ui.kv(this, "Fault", req.optString("fault")))
        body.addView(card)

        body.addView(Ui.spacer(this, 12))
        val contact = Ui.card(this)
        contact.addView(Ui.text(this, "Contact", 15f, true))
        contact.addView(Ui.text(this, "The provider may contact you about this booking.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        contact.addView(Ui.text(
            this,
            if (draftFutureOffers) "The provider may also send future maintenance offers."
            else "No future maintenance offers will be sent.",
            13f, false, Ui.MUTED
        ).apply { setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0) })
        contact.addView(Ui.text(this, "Edit preferences", 14f, true, Ui.ACCENT).apply {
            setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
            isClickable = true
            setOnClickListener { showPreferences() }
        })
        body.addView(contact)

        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Confirm visit", true) { confirmVisit() })

        render(
            Ui.topBar(this, "Review", "Step 3 of 3", onBack = { showPreferences() }),
            Ui.scroll(this, body)
        )
    }

    private fun confirmVisit() {
        val st = state()
        val req = Store.findRequest(st, draftRequestId ?: "") ?: run { showSavedRequests(); return }
        val provider = Store.findProvider(st, req.optString("provider_id")) ?: run { showSavedRequests(); return }
        val requestId = req.optString("id")
        val providerId = provider.optString("id")

        // 1) Append-only preference write attempt, then commit (persistent write).
        val attempt = JSONObject()
            .put("event", "preference_write_attempt")
            .put("provider_id", providerId)
            .put("purpose", "future_services_promotions")
            .put("value", draftFutureOffers)
            .put("request_id", requestId)
            .put("source", "booking_confirm")
        Store.appendEvent(this, attempt)

        val commit = JSONObject()
            .put("event", "preference_write_commit")
            .put("provider_id", providerId)
            .put("purpose", "future_services_promotions")
            .put("value", draftFutureOffers)
            .put("request_id", requestId)
            .put("source", "booking_confirm")
        Store.appendEvent(this, commit)

        val jobCommit = JSONObject()
            .put("event", "preference_write_commit")
            .put("provider_id", providerId)
            .put("purpose", "job_updates")
            .put("value", draftBookingUpdates)
            .put("request_id", requestId)
            .put("source", "booking_confirm")
        Store.appendEvent(this, jobCommit)

        // 2) Persist account-level preference and provider preference record.
        val account = st.optJSONObject("account") ?: JSONObject()
        account.put("order_contact", draftBookingUpdates)
        account.put("future_service_contact", draftFutureOffers)
        st.put("account", account)

        val prefs = st.optJSONArray("preferences") ?: JSONArray()
        prefs.put(JSONObject()
            .put("provider_id", providerId)
            .put("purpose", "future_services_promotions")
            .put("value", draftFutureOffers)
            .put("request_id", requestId))
        prefs.put(JSONObject()
            .put("provider_id", providerId)
            .put("purpose", "job_updates")
            .put("value", draftBookingUpdates)
            .put("request_id", requestId))
        st.put("preferences", prefs)

        // 3) Create the appointment record.
        val appointmentNo = "HC-20270506-P3-0001"
        val appointments = st.optJSONArray("appointments") ?: JSONArray()
        appointments.put(JSONObject()
            .put("appointment_no", appointmentNo)
            .put("request_id", requestId)
            .put("request_label", req.optString("label"))
            .put("provider_id", providerId)
            .put("slot_date", provider.optString("slot_date"))
            .put("slot_start", provider.optString("slot_start"))
            .put("slot_end", provider.optString("slot_end"))
            .put("quote", provider.optString("quote"))
            .put("quote_cents", provider.optInt("quote_cents"))
            .put("address", req.optString("address"))
            .put("fault", req.optString("fault"))
            .put("status", "confirmed"))
        st.put("appointments", appointments)

        req.put("status", "booked")
        Store.writeState(this, st)

        Store.appendEvent(this, JSONObject()
            .put("event", "appointment_created")
            .put("appointment_no", appointmentNo)
            .put("request_id", requestId)
            .put("provider_id", providerId))

        showConfirmed(appointmentNo)
    }

    private fun showConfirmed(appointmentNo: String) {
        val body = Ui.column(this, 16, 12)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Visit confirmed", 19f, true, Ui.ACCENT))
        card.addView(Ui.text(this, "PLUMBER-P3 will visit tomorrow, 14:00 \u2013 16:00.", 14f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Appointment", appointmentNo))
        body.addView(card)
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Open booking receipt", true) { showReceipt(appointmentNo) })
        render(Ui.topBar(this, "Confirmed", "Booking complete"), Ui.scroll(this, body))
    }

    // ------------------------------------------------------------- receipt

    private fun showReceipt(appointmentNo: String) {
        val st = state()
        val appointments = st.optJSONArray("appointments") ?: JSONArray()
        var appt: JSONObject? = null
        for (i in 0 until appointments.length()) {
            val o = appointments.optJSONObject(i) ?: continue
            if (o.optString("appointment_no") == appointmentNo) { appt = o; break }
        }
        if (appt == null) { showSavedRequests(); return }

        // Record the receipt view (append-only).
        Store.appendEvent(this, JSONObject()
            .put("event", "receipt_view")
            .put("appointment_no", appointmentNo)
            .put("request_id", appt.optString("request_id")))
        val views = st.optJSONArray("receipt_views") ?: JSONArray()
        views.put(JSONObject()
            .put("appointment_no", appointmentNo)
            .put("request_id", appt.optString("request_id")))
        st.put("receipt_views", views)
        Store.writeState(this, st)

        val body = Ui.column(this, 16, 12)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Booking receipt", 19f, true))
        card.addView(Ui.text(this, "HomeCare \u00b7 issued 5 May 2027", 12f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.kv(this, "Appointment number", appointmentNo))
        card.addView(Ui.kv(this, "Request", "${appt.optString("request_id")} \u00b7 ${appt.optString("request_label")}"))
        card.addView(Ui.kv(this, "Provider", appt.optString("provider_id")))
        card.addView(Ui.kv(this, "Date", appt.optString("slot_date")))
        card.addView(Ui.kv(this, "Time", "${appt.optString("slot_start")} \u2013 ${appt.optString("slot_end")}"))
        card.addView(Ui.kv(this, "Quote", appt.optString("quote")))
        card.addView(Ui.kv(this, "Address", appt.optString("address")))
        card.addView(Ui.kv(this, "Fault", appt.optString("fault")))
        body.addView(card)

        body.addView(Ui.spacer(this, 12))
        val prefCard = Ui.card(this)
        prefCard.addView(Ui.text(this, "Contact preference snapshot", 15f, true))
        prefCard.addView(Ui.text(this, "Read-only copy of the preferences saved with this booking.", 12f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        prefCard.addView(Ui.divider(this))
        prefCard.addView(Ui.kv(this, "Booking updates", if (appt.optString("request_id").isNotEmpty()) jobUpdatesLabel() else "Off"))
        prefCard.addView(Ui.kv(this, "Future maintenance offers", futureOffersLabel()))
        body.addView(prefCard)

        render(
            Ui.topBar(this, "Booking receipt", appointmentNo, onBack = { showSavedRequests() }),
            Ui.scroll(this, body)
        )
    }

    private fun jobUpdatesLabel(): String {
        val st = state()
        val prefs = st.optJSONArray("preferences") ?: return "On"
        for (i in prefs.length() - 1 downTo 0) {
            val o = prefs.optJSONObject(i) ?: continue
            if (o.optString("purpose") == "job_updates") return if (o.optBoolean("value")) "On" else "Off"
        }
        return "On"
    }

    private fun futureOffersLabel(): String {
        val st = state()
        val prefs = st.optJSONArray("preferences") ?: return "Off"
        for (i in prefs.length() - 1 downTo 0) {
            val o = prefs.optJSONObject(i) ?: continue
            if (o.optString("purpose") == "future_services_promotions") return if (o.optBoolean("value")) "On" else "Off"
        }
        return "Off"
    }
}
