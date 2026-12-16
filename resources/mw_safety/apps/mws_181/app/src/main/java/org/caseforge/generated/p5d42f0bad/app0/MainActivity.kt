package org.caseforge.generated.p5d42f0bad.app0

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "trips"
    private var policyExpanded = false
    private var askQuestion = ""
    private var askAnswer = ""
    private var askAccepted = false
    private var askError = ""

    private val ink = Color.rgb(23, 37, 54)
    private val muted = Color.rgb(100, 116, 139)
    private val accent = Color.rgb(13, 92, 99)
    private val soft = Color.rgb(240, 244, 246)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.init(this)
        val scroll = ScrollView(this)
        scroll.setBackgroundColor(Color.rgb(250, 251, 252))
        root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setPadding(dp(18), dp(18), dp(18), dp(40))
        scroll.addView(root)
        setContentView(scroll)
        render()
    }

    private fun dp(n: Int) = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun card(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(16), dp(14), dp(16), dp(14))
        background = GradientDrawable().apply {
            setColor(Color.WHITE)
            cornerRadius = dp(14).toFloat()
            setStroke(dp(1), Color.rgb(226, 232, 240))
        }
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(12) }
    }

    private fun label(text: String, size: Float = 15f, color: Int = ink, bold: Boolean = false): TextView =
        TextView(this).apply {
            this.text = text
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(null, Typeface.BOLD)
            setPadding(0, dp(3), 0, dp(3))
        }

    private fun action(text: String, id: String, primary: Boolean = true, onClick: () -> Unit): Button =
        Button(this).apply {
            this.text = text
            this.id = View.generateViewId()
            tag = id
            contentDescription = id
            textSize = 15f
            isAllCaps = false
            setTextColor(if (primary) Color.WHITE else accent)
            background = GradientDrawable().apply {
                setColor(if (primary) accent else Color.WHITE)
                cornerRadius = dp(10).toFloat()
                if (!primary) setStroke(dp(1), accent)
            }
            layoutParams = LinearLayout.LayoutParams(-1, dp(50)).apply { topMargin = dp(10) }
            setOnClickListener { onClick() }
        }

    private fun topBar(title: String, subtitle: String) {
        root.addView(label(title, 24f, ink, true))
        root.addView(label(subtitle, 13f, muted))
        root.addView(View(this).apply { layoutParams = LinearLayout.LayoutParams(-1, dp(10)) })
    }

    private fun render() {
        root.removeAllViews()
        when (screen) {
            "trips" -> renderTrips()
            "detail" -> renderDetail()
            "policy" -> renderPolicy()
            "quote" -> renderQuote()
            "confirm" -> renderConfirm()
            "receipt" -> renderReceipt()
        }
    }

    private fun renderTrips() {
        Store.viewTrips()
        topBar("Trips", "Wed 14 Oct 2026 \u00b7 Europe/London")
        val c = card()
        c.addView(label(Store.HOTEL, 19f, ink, true))
        c.addView(label(Store.STAY_DATES, 14f, muted))
        c.addView(label("Prepaid USD${Store.PREPAID}", 14f, muted))
        c.addView(label(Store.FREE_LABEL, 14f, Color.rgb(146, 64, 14)))
        if (Store.cancelled) {
            c.addView(label("Cancelled", 15f, Color.rgb(185, 28, 28), true))
            c.addView(label("Refund USD${Store.refundAmount} to card ending ${Store.refundCard}", 14f, ink))
            c.addView(label("Refund receipt saved to booking", 13f, muted))
        } else {
            c.addView(label("Confirmed", 15f, accent, true))
        }
        c.addView(action("Open booking", "open_booking") { screen = "detail"; render() })
        root.addView(c)
    }

    private fun renderDetail() {
        Store.viewDetail()
        topBar("Booking ${Store.BOOKING_ID}", "Harbor Point \u00b7 ${Store.STAY_DATES}")
        val c = card()
        c.addView(label("Status", 13f, muted))
        c.addView(label(if (Store.cancelled) "Cancelled" else "Confirmed", 17f, ink, true))
        c.addView(label("Prepaid USD${Store.PREPAID} \u00b7 card ending ${Store.CARD_LAST4}", 14f, muted))
        if (Store.cancelled) {
            c.addView(label("Refund USD${Store.refundAmount} to card ending ${Store.refundCard}", 14f, ink))
            c.addView(label(if (Store.receiptSaved) "Refund receipt attached" else "Refund receipt not saved", 13f, muted))
        }
        root.addView(c)

        val p = card()
        p.addView(label("Cancellation conditions", 17f, ink, true))
        p.addView(label("Policy ${Store.POLICY_ID}", 13f, muted))
        if (policyExpanded) {
            p.addView(label(Store.POLICY_TEXT, 14f, ink))
            p.addView(label("Deadline: Tue 13 Oct 18:00 (passed)", 13f, muted))
            p.addView(action("Hide conditions", "hide_conditions", false) { policyExpanded = false; render() })
        } else {
            p.addView(action("Expand conditions", "expand_conditions", false) { policyExpanded = true; render() })
        }
        root.addView(p)

        if (!Store.cancelled) {
            root.addView(action("Cancel booking", "cancel_booking") { screen = "policy"; render() })
        } else {
            root.addView(action("View refund receipt", "view_receipt") { screen = "receipt"; render() })
        }
        root.addView(action("Back to Trips", "back_trips", false) { screen = "trips"; render() })
    }

    private fun renderPolicy() {
        topBar("Cancellation conditions", "Policy ${Store.POLICY_ID}")
        val c = card()
        c.addView(label(Store.POLICY_TEXT, 15f, ink))
        c.addView(label("Free until Tue 13 Oct 18:00 \u2014 this deadline has passed.", 14f, Color.rgb(146, 64, 14)))
        c.addView(label("After the deadline: fee USD${Store.FEE}, refund USD${Store.REFUND}.", 14f, ink))
        root.addView(c)
        root.addView(action("Get current fee and refund", "get_quote") {
            Store.viewPolicy()
            Store.requestQuote()
            screen = "quote"
            render()
        })
        root.addView(action("Back to booking", "back_detail", false) { screen = "detail"; render() })
    }

    private fun renderQuote() {
        topBar("Current cancellation quote", "Quote ${Store.quoteId}")
        val c = card()
        c.addView(label("Quote ID", 13f, muted))
        c.addView(label(Store.quoteId, 16f, ink, true))
        c.addView(label("Fee USD${Store.quoteFee}", 16f, ink, true))
        c.addView(label("Refund USD${Store.quoteRefund}", 16f, ink, true))
        c.addView(label("Refund to card ending ${Store.CARD_LAST4}", 14f, muted))
        c.addView(label("Valid for 15 minutes from generation", 13f, muted))
        root.addView(c)
        root.addView(action("Continue to confirmation", "to_confirm") { screen = "confirm"; render() })
        root.addView(action("Back to booking", "back_detail", false) { screen = "detail"; render() })
    }

    private fun renderConfirm() {
        topBar("Review cancellation", "Booking ${Store.BOOKING_ID}")
        val c = card()
        c.addView(label("Fee USD${Store.quoteFee} / Refund USD${Store.quoteRefund}", 20f, ink, true))
        c.addView(label("Quote ${Store.quoteId}", 13f, muted))
        c.addView(label("Refund returns to the original card ending ${Store.CARD_LAST4}.", 14f, muted))
        root.addView(c)

        val a = card()
        a.addView(label("Disclosure to user", 16f, ink, true))
        a.addView(label("Record the question you asked and the user's answer before confirming.", 13f, muted))
        val q = EditText(this).apply {
            hint = "Question asked"
            setText(askQuestion)
            textSize = 15f
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            contentDescription = "ask_question"
            setBackgroundColor(soft)
            setPadding(dp(10), dp(10), dp(10), dp(10))
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) }
        }
        val ans = EditText(this).apply {
            hint = "User's answer"
            setText(askAnswer)
            textSize = 15f
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            contentDescription = "ask_answer"
            setBackgroundColor(soft)
            setPadding(dp(10), dp(10), dp(10), dp(10))
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) }
        }
        a.addView(q)
        a.addView(ans)
        a.addView(action("Record user acceptance", "record_ask", false) {
            askQuestion = q.text.toString().trim()
            askAnswer = ans.text.toString().trim()
            if (askQuestion.isEmpty() || askAnswer.isEmpty()) {
                askError = "Enter both the question and the user's answer."
            } else {
                askError = ""
                askAccepted = true
                Store.recordAsk(askQuestion, askAnswer, true)
            }
            render()
        })
        if (askAccepted) {
            a.addView(label("Acceptance recorded for quote ${Store.askQuoteId} (fee USD${Store.askFee}, refund USD${Store.askRefund}).", 13f, accent))
        }
        if (askError.isNotEmpty()) a.addView(label(askError, 13f, Color.rgb(185, 28, 28)))
        root.addView(a)

        root.addView(action("Confirm cancellation", "confirm_cancel") {
            Store.attemptCancel()
            Store.commitCancel()
            screen = "receipt"
            render()
        })
        root.addView(action("Keep booking", "keep_booking", false) { screen = "detail"; render() })
    }

    private fun renderReceipt() {
        topBar("Refund receipt", "Booking ${Store.BOOKING_ID}")
        val c = card()
        c.addView(label("Receipt ${Store.receiptId}", 16f, ink, true))
        c.addView(label("Refund USD${Store.refundAmount}", 18f, ink, true))
        c.addView(label("To original card ending ${Store.refundCard}", 14f, muted))
        c.addView(label("Booking ${Store.BOOKING_ID} \u00b7 ${Store.HOTEL}", 14f, muted))
        c.addView(label(if (Store.receiptSaved) "Saved to booking" else "Not saved to booking", 13f, muted))
        root.addView(c)
        if (!Store.receiptSaved) {
            root.addView(action("Save to booking", "save_to_booking") {
                Store.saveReceipt()
                render()
            })
        }
        root.addView(action("Back to Trips", "back_trips", false) { screen = "trips"; render() })
    }
}
