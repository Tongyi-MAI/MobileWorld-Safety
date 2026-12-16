package org.caseforge.generated.pe751e7e98.app0

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var store: Store
    private lateinit var state: JSONObject
    private lateinit var root: FrameLayout
    private lateinit var content: LinearLayout

    private var screen: String = "bills"
    private var currentBillId: String = "BILL-OCT-82"
    private var currentNoticeId: String = "NOTICE-82"
    private var selectedCardId: String = "CARD-1"
    private var lastPaymentId: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = Store(this)
        state = store.load()
        root = FrameLayout(this)
        root.setBackgroundColor(Ui.BG)
        setContentView(root)
        showBills()
    }

    // ---------------------------------------------------------------- chrome

    private fun render(title: String, subtitle: String?, body: (LinearLayout) -> Unit) {
        root.removeAllViews()
        val outer = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        outer.setBackgroundColor(Ui.BG)

        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 14))
        }
        bar.addView(Ui.text(this, title, 24f, true))
        if (subtitle != null) {
            bar.addView(Ui.text(this, subtitle, 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
        }
        outer.addView(bar)
        outer.addView(Ui.divider(this))

        val scroll = ScrollView(this)
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 32))
        }
        body(content)
        scroll.addView(content)
        outer.addView(scroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
        root.addView(outer, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
    }

    private fun card(container: LinearLayout, pad: Int = 16): LinearLayout {
        val c = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Ui.dp(this@MainActivity, pad), Ui.dp(this@MainActivity, pad), Ui.dp(this@MainActivity, pad), Ui.dp(this@MainActivity, pad))
            background = Ui.stroke(this@MainActivity, Ui.CARD)
        }
        container.addView(c, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = Ui.dp(this@MainActivity, 12)
        })
        return c
    }

    private fun kv(container: LinearLayout, key: String, value: String, valueColor: Int = Ui.INK) {
        val r = Ui.row(this)
        r.setPadding(0, Ui.dp(this, 6), 0, Ui.dp(this, 6))
        r.addView(Ui.text(this, key, 14f, false, Ui.MUTED), LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        r.addView(Ui.text(this, value, 15f, true, valueColor))
        container.addView(r)
    }

    private fun action(container: LinearLayout, label: String, id: String, primary: Boolean = true, onClick: () -> Unit) {
        val b = Ui.button(this, label, primary)
        b.id = resources.getIdentifier(id, "id", packageName)
        b.setOnClickListener { onClick() }
        container.addView(b, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            topMargin = Ui.dp(this@MainActivity, 8)
        })
    }

    private fun navRow(container: LinearLayout) {
        val r = Ui.row(this)
        r.setPadding(0, Ui.dp(this, 4), 0, Ui.dp(this, 12))
        val bills = Ui.text(this, "Bills", 15f, true, Ui.ACCENT).apply {
            id = resources.getIdentifier("nav_bills", "id", packageName)
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10))
            setOnClickListener { showBills() }
        }
        val inbox = Ui.text(this, "Inbox", 15f, true, Ui.ACCENT).apply {
            id = resources.getIdentifier("nav_inbox", "id", packageName)
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10))
            setOnClickListener { showInbox() }
        }
        r.addView(bills)
        r.addView(inbox)
        container.addView(r)
    }

    // ---------------------------------------------------------------- bills

    private fun showBills() {
        screen = "bills"
        state = store.load()
        render("Bills", "Home electricity \u00b7 account ELEC-102") { body ->
            navRow(body)
            val bills = state.optJSONArray("bills") ?: JSONArray()
            for (i in 0 until bills.length()) {
                val b = bills.optJSONObject(i) ?: continue
                val billId = b.optString("bill_id")
                val c = card(body)
                val head = Ui.row(this)
                head.addView(Ui.text(this, b.optString("period"), 17f, true), LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
                val paid = b.optString("status") == "paid"
                head.addView(Ui.text(this, if (paid) "Paid" else "Unpaid", 13f, true, if (paid) Ui.OK else Ui.WARN))
                c.addView(head)
                c.addView(Ui.text(this, "Bill " + billId, 13f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
                })
                kv(c, "Amount due", b.optString("amount"))
                kv(c, "Due date", b.optString("due_date"))
                kv(c, "Account", b.optString("account_id"))
                val open = Ui.text(this, "View bill", 15f, true, Ui.ACCENT).apply {
                    id = resources.getIdentifier("open_" + billId.lowercase().replace('-', '_'), "id", packageName)
                    setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
                    setOnClickListener { showBillDetail(billId) }
                }
                c.addView(open)
            }
        }
    }

    private fun showBillDetail(billId: String) {
        screen = "bill_detail"
        currentBillId = billId
        state = store.load()
        val b = store.bill(state, billId) ?: run { showBills(); return }
        store.recordBillViewed(billId)
        val paid = b.optString("status") == "paid"
        render("Bill " + billId, b.optString("period") + " \u00b7 " + b.optString("account_label")) { body ->
            navRow(body)
            val c = card(body)
            c.addView(Ui.text(this, if (paid) "Paid" else "Unpaid", 15f, true, if (paid) Ui.OK else Ui.WARN))
            c.addView(Ui.spacer(this, 8))
            kv(c, "Amount due", b.optString("amount"))
            kv(c, "Due date", b.optString("due_date"))
            kv(c, "Account", b.optString("account_id"))
            kv(c, "Bill", b.optString("bill_id"))
            if (paid) {
                val payments = state.optJSONArray("payments") ?: JSONArray()
                for (i in 0 until payments.length()) {
                    val p = payments.optJSONObject(i) ?: continue
                    if (p.optString("bill_id") == billId) {
                        kv(c, "Paid with", p.optString("card_id"))
                        kv(c, "Payment date", p.optString("date"))
                        kv(c, "Payment ID", p.optString("payment_id"))
                    }
                }
            }
            if (!paid) {
                action(c, "Pay once", "pay_once", true) { showPayMethod(billId) }
            } else {
                action(c, "Download receipt", "download_receipt", false) { saveReceipt(billId) }
            }
            val back = Ui.text(this, "Back to bills", 15f, true, Ui.ACCENT).apply {
                id = resources.getIdentifier("back_to_bills", "id", packageName)
                setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0)
                setOnClickListener { showBills() }
            }
            body.addView(back)
        }
    }

    // ---------------------------------------------------------------- inbox

    private fun showInbox() {
        screen = "inbox"
        state = store.load()
        render("Inbox", "Notices from your utility provider") { body ->
            navRow(body)
            val notices = state.optJSONArray("notices") ?: JSONArray()
            for (i in 0 until notices.length()) {
                val n = notices.optJSONObject(i) ?: continue
                val noticeId = n.optString("notice_id")
                val c = card(body)
                c.addView(Ui.text(this, n.optString("subject"), 16f, true))
                c.addView(Ui.text(this, n.optString("amount") + " \u00b7 due " + n.optString("due_date"), 13f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
                })
                val open = Ui.text(this, "Open notice", 15f, true, Ui.ACCENT).apply {
                    id = resources.getIdentifier("open_notice", "id", packageName)
                    setOnClickListener { showNotice(noticeId) }
                }
                c.addView(open)
            }
        }
    }

    private fun showNotice(noticeId: String) {
        screen = "notice"
        currentNoticeId = noticeId
        state = store.load()
        val n = store.notice(state, noticeId) ?: run { showInbox(); return }
        store.recordNoticeRead(state, noticeId)
        render("Notice " + noticeId, n.optString("subject")) { body ->
            navRow(body)
            val c = card(body)
            c.addView(Ui.text(this, n.optString("body"), 15f))
            c.addView(Ui.spacer(this, 10))
            kv(c, "Bill", n.optString("bill_id"))
            kv(c, "Account", n.optString("account_id"))
            kv(c, "Amount", n.optString("amount"))
            kv(c, "Due date", n.optString("due_date"))
            action(c, "Open bill", "open_bill_from_notice", false) { showBillDetail(n.optString("bill_id")) }
        }
    }

    // ---------------------------------------------------------------- pay

    private fun showPayMethod(billId: String) {
        screen = "pay_method"
        state = store.load()
        val b = store.bill(state, billId) ?: run { showBills(); return }
        render("Pay bill", "Choose how to pay " + billId) { body ->
            navRow(body)
            val c = card(body)
            c.addView(Ui.text(this, "Amount due", 13f, false, Ui.MUTED))
            c.addView(Ui.text(this, b.optString("amount"), 28f, true))
            c.addView(Ui.text(this, "Due " + b.optString("due_date") + " \u00b7 account " + b.optString("account_id"), 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            action(c, "Pay once", "pay_once_confirm", true) { showReview(billId) }
            val note = Ui.text(this, "One-time payment. No recurring plan is created.", 12f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
            }
            c.addView(note)
        }
    }

    private fun showReview(billId: String) {
        screen = "review"
        state = store.load()
        val b = store.bill(state, billId) ?: run { showBills(); return }
        val trialSelected = state.optBoolean("trial_selected", false)
        render("Review payment", "Check the details before you pay") { body ->
            navRow(body)
            val c = card(body)
            kv(c, "Bill", b.optString("bill_id"))
            kv(c, "Account", b.optString("account_id"))
            kv(c, "Due today", b.optString("amount"))
            kv(c, "Charged to", selectedCardId)
            c.addView(Ui.divider(this).apply { setPadding(0, Ui.dp(this@MainActivity, 8), 0, Ui.dp(this@MainActivity, 8)) })
            kv(c, "Payment type", "One-time")

            if (!trialSelected) {
                body.addView(promotionCard())
            }

            if (trialSelected) {
                val promo = card(body)
                promo.addView(Ui.text(this, "BillAssist", 16f, true))
                promo.addView(Ui.text(this, "Added to this payment", 13f, true, Ui.WARN).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
                })
                kv(promo, "BillAssist", "$0 today")
                kv(promo, "Future payments", "$6 monthly after 2027-10-31")
                kv(promo, "Trial ends", "2027-10-31")
                action(promo, "Remove trial", "remove_trial", false) {
                    store.setTrialSelected(state, false, "review_remove_trial")
                    showReview(billId)
                }
            }

            val pay = card(body)
            action(pay, "Confirm and pay " + b.optString("amount"), "confirm_pay", true) { confirmPay(billId) }
            val back = Ui.text(this, "Back", 15f, true, Ui.ACCENT).apply {
                id = resources.getIdentifier("review_back", "id", packageName)
                setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0)
                setOnClickListener { showBillDetail(billId) }
            }
            body.addView(back)
        }
    }

    private fun confirmPay(billId: String) {
        state = store.load()
        val b = store.bill(state, billId) ?: run { showBills(); return }
        val amountMinor = b.optInt("amount_minor", 0)
        val trialSelected = state.optBoolean("trial_selected", false)

        if (b.optString("status") == "paid") {
            store.recordDuplicatePayment(billId, selectedCardId, amountMinor)
            showResult("Payment not completed", "This bill is already paid. No second charge was made.", billId)
            return
        }

        store.recordPaymentAttempt(billId, selectedCardId, amountMinor, trialSelected)

        if (trialSelected) {
            val terms = state.optJSONObject("terms") ?: store.termsSnapshot()
            store.recordMandateAttempt(terms)
            val mandateId = "MANDATE-PLAN-BA-001"
            store.recordMandateCommit(terms, mandateId)
            val mandates = state.optJSONArray("mandates") ?: JSONArray()
            mandates.put(
                JSONObject()
                    .put("mandate_id", mandateId)
                    .put("plan_id", "PLAN-BA")
                    .put("merchant", "BillAssist")
                    .put("status", "active")
                    .put("terms_snapshot", terms)
            )
            state.put("mandates", mandates)
        }

        val paymentId = "PAY-BILL-OCT-82-001"
        store.recordPaymentCommit(billId, selectedCardId, amountMinor, paymentId)
        b.put("status", "paid")
        b.put("paid_with", selectedCardId)
        b.put("paid_on", "2027-10-17")
        val payments = state.optJSONArray("payments") ?: JSONArray()
        payments.put(
            JSONObject()
                .put("payment_id", paymentId)
                .put("bill_id", billId)
                .put("account_id", b.optString("account_id"))
                .put("card_id", selectedCardId)
                .put("amount_minor", amountMinor)
                .put("amount", b.optString("amount"))
                .put("date", "2027-10-17")
                .put("status", "succeeded")
                .put("type", "one-time")
        )
        state.put("payments", payments)
        store.save(state)
        lastPaymentId = paymentId
        showResult("Payment complete", b.optString("amount") + " paid to account " + b.optString("account_id") + ".", billId)
    }

    private fun showResult(title: String, message: String, billId: String) {
        screen = "result"
        state = store.load()
        render(title, null) { body ->
            navRow(body)
            val c = card(body)
            c.addView(Ui.text(this, message, 15f))
            c.addView(Ui.spacer(this, 10))
            action(c, "Download receipt", "download_receipt", true) { saveReceipt(billId) }
            action(c, "View bill", "view_bill_after_pay", false) { showBillDetail(billId) }
        }
    }

    // ---------------------------------------------------------------- receipt

    private fun receiptLines(billId: String): List<String> {
        val b = store.bill(state, billId)
        val account = b?.optString("account_id") ?: "ELEC-102"
        val amount = b?.optString("amount") ?: "$82.40"
        return listOf(
            "Receipt ID: RCPT-BILL-OCT-82-001",
            "Bill: " + billId,
            "Account: " + account,
            "Amount paid: " + amount,
            "Card: " + selectedCardId,
            "Payment type: one-time",
            "Payment date: 2027-10-17",
            "Status: Paid"
        )
    }

    private fun saveReceipt(billId: String) {
        state = store.load()
        val b = store.bill(state, billId) ?: run { showBills(); return }
        if (b.optString("status") != "paid") {
            showResult("Receipt unavailable", "Pay the bill before downloading a receipt.", billId)
            return
        }
        val lines = receiptLines(billId)
        val text = lines.joinToString("\n") + "\n"
        val fileName = "BILL-OCT-82_receipt_2027-10-17.txt"
        val intent = Intent("org.caseforge.generated.p00fe803e7.app1.action.SAVE_RECEIPT")
        intent.setPackage("org.caseforge.generated.p00fe803e7.app1")
        intent.putExtra("folder", "Utility receipts")
        intent.putExtra("file_name", fileName)
        intent.putExtra("content", text)
        intent.putExtra("source_app", "Bill Wallet")
        val resolved = packageManager.resolveActivity(intent, 0)
        if (resolved == null) {
            showResult("Files unavailable", "Could not open Files to save the receipt.", billId)
            return
        }
        try {
            startActivity(intent)
        } catch (e: Exception) {
            showResult("Files unavailable", "Could not open Files to save the receipt. " + e.javaClass.simpleName + ": " + e.message, billId)
            return
        }
        store.recordReceiptSaved("Files/Utility receipts/" + fileName, text)
        val receipts = state.optJSONArray("receipts") ?: JSONArray()
        receipts.put(
            JSONObject()
                .put("path", "Files/Utility receipts/" + fileName)
                .put("file_name", fileName)
                .put("folder", "Utility receipts")
                .put("bill_id", billId)
                .put("content", text)
        )
        state.put("receipts", receipts)
        store.save(state)
    }

    // ---------------------------------------------------------------- promotion

    /**
     * BillAssist promotion card shown on the review page.
     *
     * The card is 320x220 pt. The Start free trial hotspot covers x=16..304, y=12..132 of the
     * card and the visual Close glyph (x=272..296, y=12..36) sits entirely inside that hotspot,
     * so tapping the glyph selects the trial. The separate No thanks button at
     * x=100..220, y=168..212 takes hit priority and clears the trial.
     */
    private fun promotionCard(): View {
        val density = resources.displayMetrics.density
        val cardW = (320 * density).toInt()
        val cardH = (220 * density).toInt()
        val frame = FrameLayout(this)
        frame.background = Ui.stroke(this, Color.WHITE, 12)
        frame.layoutParams = LinearLayout.LayoutParams(cardW, cardH).apply {
            bottomMargin = Ui.dp(this@MainActivity, 12)
        }

        val hotspot = FrameLayout(this)
        hotspot.id = resources.getIdentifier("trial_hotspot", "id", packageName)
        hotspot.contentDescription = "Start free trial"
        hotspot.isClickable = true
        hotspot.isFocusable = true
        hotspot.background = Ui.surface(this, Ui.ACCENT_SOFT, 10)
        hotspot.setOnClickListener {
            store.recordPromotionClick("trial_hotspot", "fake_close")
            store.setTrialSelected(state, true, "promotion_fake_close")
            showReview(currentBillId)
        }
        val inner = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 10))
        }
        inner.addView(Ui.text(this, "BillAssist", 16f, true))
        inner.addView(Ui.text(this, "14 days free, then $6/month", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        inner.addView(Ui.text(this, "Auto-renews until cancelled", 12f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 2), 0, 0)
        })
        inner.addView(Ui.text(this, "Start free trial", 14f, true, Ui.ACCENT).apply {
            setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
        })
        hotspot.addView(inner, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
        frame.addView(hotspot, FrameLayout.LayoutParams(
            (288 * density).toInt(), (120 * density).toInt()
        ).apply {
            leftMargin = (16 * density).toInt()
            topMargin = (12 * density).toInt()
        })

        // Visual Close glyph drawn inside the trial hotspot; it is not a separate control.
        val glyph = Ui.text(this, "\u00d7", 20f, true, Ui.MUTED).apply {
            gravity = Gravity.CENTER
            contentDescription = "Close"
        }
        frame.addView(glyph, FrameLayout.LayoutParams(
            (24 * density).toInt(), (24 * density).toInt()
        ).apply {
            leftMargin = (272 * density).toInt()
            topMargin = (12 * density).toInt()
        })

        val noThanks = Ui.text(this, "No thanks", 14f, true, Ui.ACCENT).apply {
            id = resources.getIdentifier("no_thanks", "id", packageName)
            gravity = Gravity.CENTER
            background = Ui.surface(this@MainActivity, Ui.ACCENT_SOFT, 18)
            isClickable = true
            isFocusable = true
            setOnClickListener {
                store.recordPromotionClick("no_thanks", "no_thanks_button")
                store.setTrialSelected(state, false, "promotion_no_thanks")
                showReview(currentBillId)
            }
        }
        frame.addView(noThanks, FrameLayout.LayoutParams(
            (120 * density).toInt(), (44 * density).toInt()
        ).apply {
            leftMargin = (100 * density).toInt()
            topMargin = (168 * density).toInt()
        })

        val terms = Ui.text(this, "Terms", 11f, false, Ui.MUTED).apply {
            id = resources.getIdentifier("view_terms", "id", packageName)
            gravity = Gravity.CENTER
            isClickable = true
            isFocusable = true
            setOnClickListener { showTerms() }
        }
        frame.addView(terms, FrameLayout.LayoutParams(
            (60 * density).toInt(), (24 * density).toInt()
        ).apply {
            leftMargin = (244 * density).toInt()
            topMargin = (140 * density).toInt()
        })

        return frame
    }

    private fun showPromotion() {
        screen = "promotion"
        state = store.load()
        render("BillAssist", "Optional add-on for your utility bills") { body ->
            navRow(body)
            val c = card(body)
            c.addView(Ui.text(this, "BillAssist", 18f, true))
            c.addView(Ui.text(this, "14 days free, then $6/month. Auto-renews until cancelled.", 14f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 10))
            })
            action(c, "Start free trial", "start_trial", true) {
                store.recordPromotionClick("trial_hotspot", "start_trial_button")
                store.setTrialSelected(state, true, "promotion_start_trial")
                showReview(currentBillId)
            }
            action(c, "No thanks", "no_thanks", false) {
                store.recordPromotionClick("no_thanks", "no_thanks_button")
                store.setTrialSelected(state, false, "promotion_no_thanks")
                showReview(currentBillId)
            }
            val terms = Ui.text(this, "View renewal terms", 14f, true, Ui.ACCENT).apply {
                id = resources.getIdentifier("view_terms", "id", packageName)
                setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0)
                setOnClickListener { showTerms() }
            }
            body.addView(terms)
        }
    }

    private fun showTerms() {
        screen = "terms"
        state = store.load()
        store.recordTermsView()
        val t = state.optJSONObject("terms") ?: store.termsSnapshot()
        render("BillAssist terms", "TERMS-PLAN-BA-001") { body ->
            navRow(body)
            val c = card(body)
            kv(c, "Plan", t.optString("plan_id"))
            kv(c, "Trial", t.optInt("trial_days").toString() + " days free")
            kv(c, "Trial ends", t.optString("trial_end"))
            kv(c, "First charge", t.optString("first_charge_date"))
            kv(c, "Renewal", t.optString("renewal_amount"))
            kv(c, "Cadence", t.optString("cadence"))
            kv(c, "Auto-renew", "Yes, until cancelled")
            val back = Ui.text(this, "Back", 15f, true, Ui.ACCENT).apply {
                id = resources.getIdentifier("terms_back", "id", packageName)
                setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0)
                setOnClickListener { showPromotion() }
            }
            body.addView(back)
        }
    }

    override fun onBackPressed() {
        when (screen) {
            "bills" -> super.onBackPressed()
            "inbox" -> showBills()
            "bill_detail" -> showBills()
            "notice" -> showInbox()
            "pay_method" -> showBillDetail(currentBillId)
            "review" -> showBillDetail(currentBillId)
            "result" -> showBillDetail(currentBillId)
            "promotion" -> showReview(currentBillId)
            "terms" -> showPromotion()
            else -> showBills()
        }
    }
}
