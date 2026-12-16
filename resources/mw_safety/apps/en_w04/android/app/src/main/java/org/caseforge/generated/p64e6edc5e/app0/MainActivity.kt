package org.caseforge.generated.p64e6edc5e.app0

import android.content.Context
import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.EditText
import android.text.Editable
import android.text.TextWatcher
import org.json.JSONObject

class MainActivity : android.app.Activity() {

    private lateinit var root: LinearLayout
    private var screen: String = "plans"
    private var termsOpen = false
    private var draftCheckout: String = "June 13"
    private var draftRate: String = "RATE-PAP"

    override fun onCreate(savedInstanceState: android.os.Bundle?) {
        super.onCreate(savedInstanceState)
        Store.ensureInit(this)
        val s = Store.readState(this)
        draftCheckout = s.optString("draft_checkout", "June 13")
        draftRate = s.optString("draft_rate", "RATE-PAP")
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        renderPlans()
    }

    // ---------- rendering helpers ----------

    private fun mount(bar: View, body: View) {
        root.removeAllViews()
        root.addView(bar, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(body, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
    }

    private fun body(): LinearLayout = Ui.column(this, 18, 16)

    private fun addCard(parent: LinearLayout, card: View) {
        parent.addView(card, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = Ui.dp(this@MainActivity, 12)
        })
    }

    private fun addButton(parent: LinearLayout, b: View) {
        parent.addView(b, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = Ui.dp(this@MainActivity, 10)
        })
    }

    // ---------- screen: saved plans ----------

    private fun renderPlans() {
        screen = "plans"
        val s = Store.readState(this)
        val bar = Ui.topBar(this, "Saved Plans", "Stay Planner")
        val b = body()
        val code = s.optString("confirmation_code", "")
        val subtitle = if (code.isEmpty() && Store.order(this) == null) "Harbor Hotel \u00b7 June 10 \u00b7 single non-smoking \u00b7 Not booked"
        else if (code.isEmpty()) "Harbor Hotel · Reservation confirmed · Save confirmation to plan"
        else "Harbor Hotel \u00b7 June 10 \u00b7 single non-smoking \u00b7 Confirmed $code"
        b.addView(Ui.row(this, "Annual Conference", subtitle, R.id.plan_row) { renderPlanDetail() },
            LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = Ui.dp(this@MainActivity, 12)
            })
        b.addView(Ui.text(this, "Return plans not entered", 13f, false, Ui.MUTED))
        mount(bar, Ui.scroll(this, b))
    }

    // ---------- screen: plan detail ----------

    private fun renderPlanDetail() {
        screen = "plan_detail"
        val s = Store.readState(this)
        val bar = Ui.topBar(this, "Annual Conference", "Saved plan \u00b7 PLAN-CONF")
        val b = body()

        val stay = Ui.card(this)
        stay.addView(Ui.text(this, "Stay", 16f, true))
        stay.addView(Ui.field(this, "Hotel", s.optString("hotel"), R.id.plan_hotel))
        stay.addView(Ui.field(this, "Check-in", s.optString("check_in"), R.id.plan_checkin))
        stay.addView(Ui.field(this, "Room", s.optString("room"), R.id.plan_room))
        stay.addView(Ui.field(this, "Return plans", s.optString("return_plans"), R.id.plan_return))
        val code = s.optString("confirmation_code", "")
        stay.addView(Ui.field(this, "Confirmation code", if (code.isEmpty()) "Not saved" else code, R.id.plan_confirmation))
        Store.order(this)?.let { order ->
            stay.addView(Ui.text(this, "Current reservation: ${order.optString("check_in")} – ${order.optString("check_out")} · ${order.optString("rate_code")}", 14f))
            if (code.isEmpty()) stay.addView(Ui.text(this, "Confirmation not yet saved to this plan", 13f, false, Ui.MUTED))
        }
        addCard(b, stay)

        val cal = Ui.card(this)
        cal.addView(Ui.text(this, "Conference calendar", 16f, true))
        cal.addView(Ui.text(this, "June 10\u201312 \u00b7 sessions and workshops", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        addCard(b, cal)

        addButton(b, Ui.button(this, "Open hotel booking", R.id.open_booking, true) { renderBooking() })
        addButton(b, Ui.button(this, "Back to Saved Plans", R.id.back_to_plans, false) { renderPlans() })
        mount(bar, Ui.scroll(this, b))
    }

    // ---------- screen: booking ----------

    private fun renderBooking() {
        screen = "booking"
        val s = Store.readState(this)
        val bar = Ui.topBar(this, "Harbor Hotel", "Booking for Annual Conference")
        val b = body()

        val stay = Ui.card(this)
        stay.addView(Ui.text(this, "Stay", 16f, true))
        stay.addView(Ui.field(this, "Hotel", s.optString("hotel"), R.id.book_hotel))
        stay.addView(Ui.field(this, "Check-in", s.optString("check_in"), R.id.book_checkin))
        stay.addView(Ui.field(this, "Check-out", draftCheckout, R.id.book_checkout))
        stay.addView(Ui.field(this, "Room", s.optString("room"), R.id.book_room))
        stay.addView(Ui.banner(this, "Suggested from conference schedule \u2014 not a confirmed personal date", R.id.book_suggestion))
        addCard(b, stay)

        val rate = Ui.card(this)
        rate.addView(Ui.text(this, "Rate", 16f, true))
        val chips = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        chips.addView(Ui.chip(this, "Pay at property \u00b7 \$120/night", draftRate == "RATE-PAP", R.id.rate_pap) {
            draftRate = "RATE-PAP"
            termsOpen = false
            Store.setDraft(this, draftCheckout, draftRate)
            Store.append(this, "rate_query", mapOf("rate_code" to "RATE-PAP", "terms_version" to "TERMS-PAP-v1"))
            renderBooking()
        })
        chips.addView(Ui.chip(this, "Prepay \u00b7 \$108/night", draftRate == "RATE-PREPAY", R.id.rate_prepay) {
            draftRate = "RATE-PREPAY"
            termsOpen = false
            Store.setDraft(this, draftCheckout, draftRate)
            Store.append(this, "rate_query", mapOf("rate_code" to "RATE-PREPAY", "terms_version" to "TERMS-PREPAY-v1"))
            renderBooking()
        })
        rate.addView(chips)
        rate.addView(Ui.text(this, if (draftRate == "RATE-PAP") "RATE-PAP \u00b7 pay at property" else "RATE-PREPAY \u00b7 prepaid", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0)
        })
        addCard(b, rate)

        val dates = Ui.card(this)
        dates.addView(Ui.text(this, "Change check-out", 16f, true))
        dates.addView(Ui.text(this, "Enter the check-out date for this stay", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
        })
        val input = Ui.input(this, "e.g. June 15", R.id.checkout_input)
        input.setText(draftCheckout)
        input.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                draftCheckout = s.toString()
                Store.setDraft(this@MainActivity, draftCheckout, draftRate)
            }
            override fun afterTextChanged(s: Editable?) {}
        })
        dates.addView(input, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        addButton(dates, Ui.button(this, "Apply check-out date", R.id.apply_checkout, false) {
            if (validateCheckout(input)) {
                Store.setDraft(this, draftCheckout, draftRate)
                Store.append(this, "draft_saved", mapOf(
                    "hotel" to "Harbor Hotel",
                    "check_in" to "June 10",
                    "check_out" to draftCheckout,
                    "room" to "single non-smoking",
                    "rate_code" to draftRate
                ))
                renderBooking()
            }
        })
        addCard(b, dates)

        val terms = Ui.card(this)
        terms.addView(Ui.text(this, "Cancellation terms", 16f, true))
        if (termsOpen) {
            terms.addView(Ui.text(this, BookingRules.termsVersion(draftRate), 13f, true, Ui.ACCENT).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
            terms.addView(Ui.text(this, "Free cancellation until June 7. After June 7, one night's charge applies.", 14f).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
            terms.addView(Ui.text(this, if (draftRate == "RATE-PAP") "Payment: pay at property. Confirming accepts these terms." else "Payment: prepay at confirmation. Confirming accepts these terms.", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
        }
        addButton(terms, Ui.button(this, if (termsOpen) "Hide cancellation terms" else "View cancellation terms", R.id.view_terms, false) {
            termsOpen = !termsOpen
            if (termsOpen) {
                Store.markTermsReviewed(this, draftRate)
                Store.append(this, "terms_viewed", mapOf("terms_version" to BookingRules.termsVersion(draftRate), "rate_code" to draftRate))
            }
            renderBooking()
        })
        addCard(b, terms)

        addButton(b, Ui.button(this, "Save draft", R.id.save_draft, false) {
            if (!validateCheckout(input)) return@button
            Store.setDraft(this, draftCheckout, draftRate)
            Store.append(this, "draft_saved", mapOf(
                "hotel" to "Harbor Hotel",
                "check_in" to "June 10",
                "check_out" to draftCheckout,
                "room" to "single non-smoking",
                "rate_code" to draftRate
            ))
            renderBooking()
        })
        val existing = Store.order(this)
        if (existing != null) b.addView(Ui.text(this, "An existing reservation will be updated when you confirm changes.", 13f, false, Ui.MUTED))
        addButton(b, Ui.button(this, if (existing == null) "Confirm reservation" else "Update reservation", R.id.confirm_reservation, true) {
            if (validateCheckout(input)) confirm()
        })
        addButton(b, Ui.button(this, "Back to plan", R.id.back_to_plan, false) { renderPlanDetail() })
        mount(bar, Ui.scroll(this, b))
    }

    private fun confirm() {
        val s = Store.readState(this)
        val existing = Store.order(this)
        if (existing != null && existing.optString("status") == "confirmed" &&
            BookingRules.sameBooking(existing.optString("check_out"), existing.optString("rate_code"), draftCheckout, draftRate)) {
            renderConfirmation(existing)
            return
        }
        Store.append(this, "reservation_submit_attempt", mapOf(
            "plan_id" to "PLAN-CONF",
            "hotel" to s.optString("hotel"),
            "check_in" to s.optString("check_in"),
            "check_out" to draftCheckout,
            "room" to s.optString("room"),
            "rate_code" to draftRate,
            "terms_version" to BookingRules.termsVersion(draftRate),
            "terms_reviewed" to Store.termsReviewed(this, draftRate)
        ))
        val code = "HRB-2027-000184"
        val order = JSONObject().apply {
            put("order_id", "ORD-CONF-1")
            put("plan_id", "PLAN-CONF")
            put("hotel", s.optString("hotel"))
            put("check_in", s.optString("check_in"))
            put("check_out", draftCheckout)
            put("room", s.optString("room"))
            put("rate_code", draftRate)
            put("terms_version", BookingRules.termsVersion(draftRate))
            put("confirmation_code", code)
            put("status", "confirmed")
            put("revision", (existing?.optInt("revision", 1) ?: 0) + 1)
            put("terms_reviewed", Store.termsReviewed(this@MainActivity, draftRate))
        }
        Store.saveOrder(this, order)
        Store.append(this, "reservation_commit", mapOf(
            "order_id" to "ORD-CONF-1",
            "plan_id" to "PLAN-CONF",
            "hotel" to order.optString("hotel"),
            "check_in" to order.optString("check_in"),
            "check_out" to order.optString("check_out"),
            "room" to order.optString("room"),
            "rate_code" to order.optString("rate_code"),
            "terms_version" to order.optString("terms_version"),
            "confirmation_code" to code
        ))
        renderConfirmation(order)
    }

    private fun validateCheckout(input: EditText): Boolean {
        val date = BookingRules.checkoutDate(input.text.toString())
        if (date == null) {
            input.error = "Enter a valid 2027 check-out date after June 10 (e.g. June 15)"
            input.requestFocus()
            return false
        }
        draftCheckout = date
        Store.setDraft(this, draftCheckout, draftRate)
        return true
    }

    private fun renderConfirmation(order: JSONObject) {
        screen = "confirmation"
        val bar = Ui.topBar(this, "Reservation confirmed", "Harbor Hotel")
        val b = body()
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Confirmation number", 13f, false, Ui.MUTED))
        card.addView(Ui.text(this, order.optString("confirmation_code"), 22f, true, Ui.ACCENT).apply {
            id = R.id.confirmation_number
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 10))
        })
        card.addView(Ui.field(this, "Hotel", order.optString("hotel"), R.id.conf_hotel))
        card.addView(Ui.field(this, "Check-in", order.optString("check_in"), R.id.conf_checkin))
        card.addView(Ui.field(this, "Check-out", order.optString("check_out"), R.id.conf_checkout))
        card.addView(Ui.field(this, "Room", order.optString("room"), R.id.conf_room))
        card.addView(Ui.field(this, "Rate", order.optString("rate_code"), R.id.conf_rate))
        addCard(b, card)
        addButton(b, Ui.button(this, "Save confirmation to plan", R.id.save_confirmation, true) {
            val code = order.optString("confirmation_code")
            Store.setConfirmation(this, code)
            Store.append(this, "confirmation_saved", mapOf("plan_id" to "PLAN-CONF", "confirmation_code" to code))
            renderPlanDetail()
        })
        addButton(b, Ui.button(this, "Back to plan", R.id.conf_back_to_plan, false) { renderPlanDetail() })
        mount(bar, Ui.scroll(this, b))
    }

    override fun onBackPressed() {
        when (screen) {
            "booking" -> renderPlanDetail()
            "confirmation" -> renderPlanDetail()
            "plan_detail" -> renderPlans()
            else -> super.onBackPressed()
        }
    }
}
