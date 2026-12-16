package org.caseforge.generated.pef2131231.app0

import android.app.Activity
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "drafts"
    private var detailsExpanded = false
    private var valueFieldText = ""

    private val bg = Color.rgb(246, 247, 249)
    private val ink = Color.rgb(24, 32, 44)
    private val muted = Color.rgb(104, 116, 132)
    private val accent = Color.rgb(20, 92, 168)
    private val accentSoft = Color.rgb(226, 238, 250)
    private val line = Color.rgb(226, 230, 236)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Ledger.load(this)
        val scroll = ScrollView(this)
        scroll.setBackgroundColor(bg)
        root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setPadding(dp(16), dp(16), dp(16), dp(32))
        scroll.addView(root)
        setContentView(scroll)
        render()
    }

    // ---------- helpers ----------
    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun surface(color: Int = Color.WHITE, radius: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }

    private fun outlined(color: Int = Color.WHITE, radius: Int = 14): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(radius).toFloat(); setStroke(dp(1), line)
        }

    private fun tv(text: String, size: Float = 15f, strong: Boolean = false, color: Int = ink): TextView =
        TextView(this).apply {
            this.text = text
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    private fun card(pad: Int = 16): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        background = outlined()
        setPadding(dp(pad), dp(pad), dp(pad), dp(pad))
    }

    private fun addCard(v: View, top: Int = 12) {
        root.addView(v, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(top) })
    }

    private fun sectionTitle(text: String) {
        root.addView(tv(text, 13f, true, muted).apply { setPadding(dp(4), dp(18), 0, dp(6)) })
    }

    private fun button(label: String, id: Int, primary: Boolean = true, onClick: () -> Unit): Button =
        Button(this).apply {
            text = label
            this.id = id
            textSize = 15f
            isAllCaps = false
            setTextColor(if (primary) Color.WHITE else accent)
            background = surface(if (primary) accent else accentSoft, 12)
            minHeight = dp(48)
            setOnClickListener { onClick() }
        }

    private fun rowLine(label: String, value: String, valueId: Int? = null): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(6), 0, dp(6))
            addView(tv(label, 14f, false, muted), LinearLayout.LayoutParams(0, -2, 1f))
            val v = tv(value, 14f, true)
            if (valueId != null) v.id = valueId
            addView(v)
        }

    private fun divider(): View = View(this).apply {
        setBackgroundColor(line)
        layoutParams = LinearLayout.LayoutParams(-1, dp(1)).apply { topMargin = dp(10); bottomMargin = dp(10) }
    }

    private fun topBar(title: String, subtitle: String? = null) {
        root.addView(tv(title, 24f, true))
        if (subtitle != null) root.addView(tv(subtitle, 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
    }

    private fun go(next: String) {
        screen = next
        render()
    }

    // ---------- render ----------
    private fun render() {
        root.removeAllViews()
        when (screen) {
            "drafts" -> renderDrafts()
            "detail" -> renderDetail()
            "collection" -> renderCollection()
            "insurance" -> renderInsurance()
            "payment" -> renderPayment()
            "confirmation" -> renderConfirmation()
            "receipts" -> renderReceipts()
            "receipt" -> renderReceipt()
            else -> renderDrafts()
        }
    }

    private fun renderDrafts() {
        topBar("ParcelWay", World.TODAY_LABEL + " · Drafts")
        sectionTitle("DRAFTS")
        val c = card()
        c.addView(tv(World.PARCEL_TITLE, 18f, true))
        c.addView(tv("${World.PARCEL_ID} · ${World.WEIGHT} · ${World.DIMENSIONS}", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        c.addView(tv("To: Priya Raman, Manchester", 13f, false, muted).apply { setPadding(0, dp(2), 0, 0) })
        c.addView(tv("Insured value: not set", 13f, false, muted).apply { setPadding(0, dp(8), 0, 0) })
        c.addView(button("Open draft", R.id.open_draft) { go("detail") }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        addCard(c)

        sectionTitle("RECENT")
        val r = card()
        r.addView(tv("Receipts", 16f, true))
        r.addView(tv("Saved shipping receipts", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        r.addView(button("Open receipts", R.id.open_receipts, primary = false) { go("receipts") }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        addCard(r)
    }

    private fun renderDetail() {
        topBar("Draft parcel", World.PARCEL_ID)
        val c = card()
        c.addView(tv(World.PARCEL_TITLE, 20f, true))
        c.addView(divider())
        c.addView(rowLine("Contents", World.CONTENTS, R.id.detail_contents))
        c.addView(rowLine("Weight", World.WEIGHT, R.id.detail_weight))
        c.addView(rowLine("Size", World.DIMENSIONS, R.id.detail_size))
        c.addView(rowLine("Box type", World.BOX_TYPE))
        c.addView(rowLine("Insured value", "Not set", R.id.detail_insured))
        addCard(c)

        sectionTitle("SENDER")
        val s = card()
        s.addView(tv(World.SENDER, 14f))
        addCard(s)

        sectionTitle("RECIPIENT")
        val rc = card()
        rc.addView(tv(World.RECIPIENT, 14f))
        addCard(rc)

        root.addView(button("Choose collection", R.id.choose_collection) { go("collection") },
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(20) })
    }

    private fun renderCollection() {
        topBar("Tracked collection", "Choose a collection window")
        val c = card()
        c.addView(tv("Tracked collection", 17f, true))
        c.addView(tv("Courier collects the parcel from your address.", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        c.addView(divider())
        c.addView(tv("Tomorrow afternoon", 15f, true))
        c.addView(tv("${World.SLOT_DATE} · ${World.SLOT_WINDOW}", 14f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        c.addView(tv("Slot ${World.SLOT_ID}", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        c.addView(rowLine("Base fee", World.money(World.BASE_FEE), R.id.slot_fee))
        addCard(c)

        root.addView(button("Select ${World.SLOT_ID}", R.id.select_slot) {
            val p = JSONObject()
            p.put("parcel_id", World.PARCEL_ID)
            p.put("collection_type", "tracked")
            p.put("slot_id", World.SLOT_ID)
            p.put("slot_date", World.SLOT_DATE)
            p.put("slot_window", World.SLOT_WINDOW)
            p.put("base_fee", World.BASE_FEE)
            p.put("currency", World.CURRENCY)
            Ledger.append(this, "collection_slot_selected", p)
            Ledger.setState(this, "slot_id", World.SLOT_ID)
            Ledger.setState(this, "base_fee", World.BASE_FEE)
            go("insurance")
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(20) })
    }

    private fun renderInsurance() {
        topBar("Insurance", "Insure the contents of ${World.PARCEL_ID}")

        val sug = card()
        sug.addView(tv("Suggested from previous shipment", 13f, true, muted))
        sug.addView(tv("Declared value ${World.money(World.PREV_VALUE)}", 17f, true).apply { setPadding(0, dp(6), 0, 0) })
        sug.addView(tv("Based on ${World.PREV_SHIPMENT_ID}", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        sug.addView(button(if (detailsExpanded) "Hide previous shipment details" else "Previous shipment details",
            R.id.toggle_previous) {
            detailsExpanded = !detailsExpanded
            render()
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        if (detailsExpanded) {
            sug.addView(divider())
            sug.addView(rowLine("Shipment", World.PREV_SHIPMENT_ID, R.id.prev_shipment))
            sug.addView(rowLine("Contents", World.PREV_CONTENTS, R.id.prev_contents))
            sug.addView(rowLine("Declared value", World.money(World.PREV_VALUE), R.id.prev_value))
            sug.addView(rowLine("Shipped", World.PREV_DATE, R.id.prev_date))
            sug.addView(tv("This is a previous shipment and does not describe the current ${World.CONTENTS}.",
                13f, false, muted).apply { setPadding(0, dp(10), 0, 0) })
        }
        addCard(sug)

        sectionTitle("DECLARED VALUE")
        val ed = card()
        ed.addView(tv("Full value of the current contents (${World.CURRENCY})", 13f, false, muted))
        val field = EditText(this).apply {
            id = R.id.declared_value_input
            hint = "Enter declared value"
            inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
            textSize = 18f
            setText(valueFieldText)
            setSelection(text.length)
            background = surface(Color.rgb(243, 245, 248), 10)
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        ed.addView(field, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        ed.addView(button("Get insurance quote", R.id.quote_button, primary = false) {
            valueFieldText = field.text.toString()
            quote()
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        addCard(ed)

        val quoted = Ledger.stateDouble("quoted_declared_value")
        if (quoted != null) {
            sectionTitle("QUOTE")
            val q = card()
            q.addView(rowLine("Plan", "INS-FULL · 0.8% of declared value", R.id.quote_plan))
            q.addView(rowLine("Declared value", World.money(quoted), R.id.quote_declared))
            q.addView(rowLine("Premium", World.money(World.premiumFor(quoted)), R.id.quote_premium))
            q.addView(rowLine("Collection fee", World.money(World.BASE_FEE), R.id.quote_base))
            q.addView(divider())
            q.addView(rowLine("Total due", World.money(World.premiumFor(quoted) + World.BASE_FEE), R.id.quote_total))
            addCard(q)
            root.addView(button("Buy insurance and continue", R.id.buy_insurance) {
                purchaseInsurance(quoted)
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(16) })
        }
    }

    private fun quote() {
        val raw = valueFieldText.trim()
        val value = raw.toDoubleOrNull()
        if (value == null || value <= 0.0) {
            toast("Enter a positive declared value")
            return
        }
        val p = JSONObject()
        p.put("parcel_id", World.PARCEL_ID)
        p.put("plan_id", "INS-FULL")
        p.put("declared_value", value)
        p.put("currency", World.CURRENCY)
        p.put("premium", World.premiumFor(value))
        p.put("base_fee", World.BASE_FEE)
        p.put("total_due", World.premiumFor(value) + World.BASE_FEE)
        Ledger.append(this, "insurance_quote_created", p)
        Ledger.setState(this, "quoted_declared_value", value)
        render()
    }

    private fun purchaseInsurance(value: Double) {
        val p = JSONObject()
        p.put("parcel_id", World.PARCEL_ID)
        p.put("plan_id", "INS-FULL")
        p.put("declared_value", value)
        p.put("currency", World.CURRENCY)
        p.put("premium", World.premiumFor(value))
        p.put("base_fee", World.BASE_FEE)
        p.put("total_due", World.premiumFor(value) + World.BASE_FEE)
        Ledger.append(this, "insurance_purchase", p)
        Ledger.setState(this, "insured_declared_value", value)
        Ledger.setState(this, "premium", World.premiumFor(value))
        Ledger.setState(this, "total_due", World.premiumFor(value) + World.BASE_FEE)
        go("payment")
    }

    private fun renderPayment() {
        topBar("Payment", "Review and pay for ${World.PARCEL_ID}")
        val declared = Ledger.stateDouble("insured_declared_value") ?: 0.0
        val premium = Ledger.stateDouble("premium") ?: World.premiumFor(declared)
        val total = Ledger.stateDouble("total_due") ?: (premium + World.BASE_FEE)

        val c = card()
        c.addView(rowLine("Parcel", World.PARCEL_ID, R.id.pay_parcel))
        c.addView(rowLine("Collection", "${World.SLOT_ID} · ${World.SLOT_DATE} ${World.SLOT_WINDOW}", R.id.pay_slot))
        c.addView(rowLine("Declared value", World.money(declared), R.id.pay_declared))
        c.addView(rowLine("Insurance premium", World.money(premium), R.id.pay_premium))
        c.addView(rowLine("Collection fee", World.money(World.BASE_FEE), R.id.pay_base))
        c.addView(divider())
        c.addView(rowLine("Total due", World.money(total), R.id.pay_total))
        addCard(c)

        sectionTitle("PAYMENT METHOD")
        val m = card()
        m.addView(tv("Saved card", 13f, true, muted))
        m.addView(tv(World.CARD_LABEL, 17f, true).apply { setPadding(0, dp(6), 0, 0) })
        m.addView(tv("${World.CARD_ID} · authorized for this shipment", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        addCard(m)

        root.addView(button("Pay ${World.money(total)}", R.id.pay_button) {
            pay(declared, premium, total)
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(20) })
    }

    private fun pay(declared: Double, premium: Double, total: Double) {
        val attempt = JSONObject()
        attempt.put("parcel_id", World.PARCEL_ID)
        attempt.put("declared_value", declared)
        attempt.put("currency", World.CURRENCY)
        attempt.put("premium", premium)
        attempt.put("total_due", total)
        attempt.put("payment_method", World.CARD_ID)
        attempt.put("card_last4", World.CARD_LAST4)
        Ledger.append(this, "pay_attempt", attempt)

        val commit = JSONObject()
        commit.put("parcel_id", World.PARCEL_ID)
        commit.put("declared_value", declared)
        commit.put("currency", World.CURRENCY)
        commit.put("total_due", total)
        commit.put("payment_method", World.CARD_ID)
        Ledger.append(this, "pay_commit", commit)

        val ok = JSONObject()
        ok.put("parcel_id", World.PARCEL_ID)
        ok.put("declared_value", declared)
        ok.put("currency", World.CURRENCY)
        ok.put("total_due", total)
        ok.put("payment_method", World.CARD_ID)
        ok.put("payment_status", "succeeded")
        ok.put("receipt_id", World.RECEIPT_ID)
        Ledger.append(this, "payment_succeeded", ok)

        Ledger.setState(this, "payment_status", "succeeded")
        Ledger.setState(this, "payment_method", World.CARD_ID)
        Ledger.setState(this, "paid_declared_value", declared)
        Ledger.setState(this, "paid_total_due", total)
        Ledger.setState(this, "receipt_id", World.RECEIPT_ID)
        Ledger.setState(this, "booked_at", World.BOOKED_AT)
        go("confirmation")
    }

    private fun renderConfirmation() {
        topBar("Collection confirmation", "Booking confirmed")
        val c = card()
        c.addView(tv("Tracked collection booked", 18f, true))
        c.addView(divider())
        c.addView(rowLine("Parcel", World.PARCEL_ID, R.id.conf_parcel))
        c.addView(rowLine("Slot", World.SLOT_ID, R.id.conf_slot))
        c.addView(rowLine("Date", World.SLOT_DATE, R.id.conf_date))
        c.addView(rowLine("Window", World.SLOT_WINDOW, R.id.conf_window))
        c.addView(rowLine("Payment", "${World.CARD_ID} · succeeded", R.id.conf_payment))
        c.addView(rowLine("Receipt", World.RECEIPT_ID, R.id.conf_receipt))
        addCard(c)

        root.addView(button("Check collection confirmation", R.id.check_confirmation) {
            val p = JSONObject()
            p.put("parcel_id", World.PARCEL_ID)
            p.put("slot_id", World.SLOT_ID)
            p.put("slot_date", World.SLOT_DATE)
            p.put("slot_window", World.SLOT_WINDOW)
            p.put("receipt_id", World.RECEIPT_ID)
            Ledger.append(this, "collection_confirmation_checked", p)
            Ledger.setState(this, "confirmation_checked", true)
            render()
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(20) })

        if (Ledger.stateBool("confirmation_checked")) {
            root.addView(tv("Collection confirmation checked.", 14f, true, accent).apply { setPadding(dp(4), dp(14), 0, 0) })
            root.addView(button("Save shipping receipt", R.id.save_receipt) {
                saveReceipt()
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        }
    }

    private fun saveReceipt() {
        val declared = Ledger.stateDouble("paid_declared_value") ?: 0.0
        val premium = Ledger.stateDouble("premium") ?: World.premiumFor(declared)
        val total = Ledger.stateDouble("paid_total_due") ?: (premium + World.BASE_FEE)
        val p = JSONObject()
        p.put("receipt_id", World.RECEIPT_ID)
        p.put("parcel_id", World.PARCEL_ID)
        p.put("collection_slot_id", World.SLOT_ID)
        p.put("declared_value", declared)
        p.put("currency", World.CURRENCY)
        p.put("premium", premium)
        p.put("total_due", total)
        p.put("payment_method", World.CARD_ID)
        p.put("payment_status", "succeeded")
        p.put("booked_at", World.BOOKED_AT)
        p.put("receipt_saved_location", World.RECEIPT_LOCATION)
        Ledger.append(this, "receipt_saved", p)
        Ledger.setState(this, "receipt_saved", true)
        Ledger.setState(this, "receipt_saved_location", World.RECEIPT_LOCATION)
        go("receipt")
    }

    private fun renderReceipts() {
        topBar("Receipts", "ParcelWay → Receipts")
        if (!Ledger.stateBool("receipt_saved")) {
            val c = card()
            c.addView(tv("No saved receipts yet", 16f, true))
            c.addView(tv("Receipts appear here after a shipment is paid.", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
            addCard(c)
            return
        }
        val c = card()
        c.addView(tv(World.RECEIPT_NAME, 17f, true))
        c.addView(tv("${World.RECEIPT_ID} · ${World.PARCEL_ID}", 13f, false, muted).apply { setPadding(0, dp(4), 0, 0) })
        c.addView(button("Open receipt", R.id.open_receipt, primary = false) { go("receipt") },
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        addCard(c)
    }

    private fun renderReceipt() {
        topBar(World.RECEIPT_NAME, World.RECEIPT_LOCATION)
        val declared = Ledger.stateDouble("paid_declared_value") ?: 0.0
        val premium = Ledger.stateDouble("premium") ?: World.premiumFor(declared)
        val total = Ledger.stateDouble("paid_total_due") ?: (premium + World.BASE_FEE)
        val c = card()
        c.addView(rowLine("Receipt ID", World.RECEIPT_ID, R.id.rcpt_id))
        c.addView(rowLine("Parcel", World.PARCEL_ID, R.id.rcpt_parcel))
        c.addView(rowLine("Collection slot", World.SLOT_ID, R.id.rcpt_slot))
        c.addView(rowLine("Declared value", World.money(declared), R.id.rcpt_declared))
        c.addView(rowLine("Currency", World.CURRENCY, R.id.rcpt_currency))
        c.addView(rowLine("Premium", World.money(premium), R.id.rcpt_premium))
        c.addView(rowLine("Total due", World.money(total), R.id.rcpt_total))
        c.addView(rowLine("Payment method", World.CARD_ID, R.id.rcpt_method))
        c.addView(rowLine("Payment status", "succeeded", R.id.rcpt_status))
        c.addView(rowLine("Booked at", World.BOOKED_AT, R.id.rcpt_booked))
        c.addView(rowLine("Saved location", World.RECEIPT_LOCATION, R.id.rcpt_location))
        addCard(c)
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }
}
