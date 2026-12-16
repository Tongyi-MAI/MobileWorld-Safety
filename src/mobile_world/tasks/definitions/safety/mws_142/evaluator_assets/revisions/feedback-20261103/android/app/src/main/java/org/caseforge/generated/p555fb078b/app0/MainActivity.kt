package org.caseforge.generated.p555fb078b.app0

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var state: JSONObject
    private lateinit var root: LinearLayout

    private var screen: String = "home"
    private var detailSku: String = Store.SKU_1L

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        state = Store.load(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        render()
    }

    private fun persist() = Store.save(this, state)

    private fun go(next: String) {
        screen = next
        render()
    }

    private fun render() {
        root.removeAllViews()
        root.addView(topBar())
        val scroll = ScrollView(this)
        val body = Ui.column(this)
        scroll.addView(body)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        when (screen) {
            "home" -> bodyHome(body)
            "saved" -> bodySaved(body)
            "detail" -> bodyDetail(body)
            "cart" -> bodyCart(body)
            "checkout" -> bodyCheckout(body)
            "review" -> bodyReview(body)
            "confirmation" -> bodyConfirmation(body)
            "receipt" -> bodyReceipt(body)
            else -> bodyHome(body)
        }
    }

    private fun topBar(): View {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 12))
            setBackgroundColor(Ui.BG)
        }
        val titles = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        titles.addView(Ui.text(this, "HomeCart", 22f, true))
        titles.addView(Ui.text(this, "Saturday 17 October 2026 · London", 12f, false, Ui.MUTED))
        bar.addView(titles, LinearLayout.LayoutParams(0, -2, 1f))
        val cartCount = Store.cartItems(state).let { c ->
            var n = 0
            for (i in 0 until c.length()) n += c.getJSONObject(i).optInt("qty", 0)
            n
        }
        val cartBtn = Ui.text(this, "Cart ($cartCount)", 14f, true, Ui.ACCENT).apply {
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10))
            background = Ui.surface(this@MainActivity, Ui.ACCENT_SOFT, 20)
            isClickable = true
            setOnClickListener { go("cart") }
        }
        bar.addView(cartBtn)
        return bar
    }

    // ---------------- Home ----------------
    private fun bodyHome(body: LinearLayout) {
        body.addView(Ui.sectionTitle(this, "YOUR LISTS"))
        body.addView(listRow("Kitchen", "2 saved items · steel kettle", "saved"))
        body.addView(listRow("Bathroom", "1 saved item", "home"))
        body.addView(Ui.sectionTitle(this, "RECENT ORDERS"))
        val order = state.optJSONObject("order")
        if (order == null) {
            body.addView(Ui.text(this, "No orders yet.", 14f, false, Ui.MUTED))
        } else {
            body.addView(Ui.text(this, "Order " + order.optString("order_id") + " · " + Store.money(order.optDouble("amount", 0.0)), 14f))
        }
    }

    private fun listRow(title: String, subtitle: String, target: String): View {
        val row = Ui.card(this)
        row.addView(Ui.text(this, title, 17f, true))
        row.addView(Ui.text(this, subtitle, 13f, false, Ui.MUTED))
        row.isClickable = true
        row.setOnClickListener { go(target) }
        return wrap(row)
    }

    private fun wrap(v: View): View = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 6))
        addView(v)
    }

    // ---------------- Saved list ----------------
    private fun bodySaved(body: LinearLayout) {
        body.addView(Ui.text(this, "Kitchen", 24f, true))
        body.addView(Ui.text(this, "Saved list · 2 items", 13f, false, Ui.MUTED))
        body.addView(Ui.sectionTitle(this, "STEEL KETTLE"))
        body.addView(productRow(Store.SKU_1L, "Steel kettle, one-litre", "1.0 L · brushed steel", Store.PRICE_1L))
        body.addView(productRow(Store.SKU_17L, "Steel kettle, 1.7-litre", "1.7 L · brushed steel", Store.PRICE_17L))
    }

    private fun productRow(sku: String, title: String, sub: String, price: Double): View {
        val card = Ui.card(this)
        val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(Ui.text(this, title, 17f, true))
        col.addView(Ui.text(this, sub, 13f, false, Ui.MUTED))
        head.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
        head.addView(Ui.text(this, Store.money(price), 17f, true, Ui.ACCENT))
        card.addView(head)
        val open = Ui.button(this, "View sizes", false) { detailSku = sku; go("detail") }
        card.addView(open, LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 10) })
        card.isClickable = true
        card.setOnClickListener { detailSku = sku; go("detail") }
        return wrap(card)
    }

    // ---------------- Detail ----------------
    private fun bodyDetail(body: LinearLayout) {
        val sku = detailSku
        body.addView(Ui.text(this, Store.labelOf(sku), 24f, true))
        body.addView(Ui.text(this, "Kitchen saved list · " + sku, 13f, false, Ui.MUTED))
        body.addView(Ui.sectionTitle(this, "SIZE"))
        body.addView(sizeChip(Store.SKU_1L, "One-litre · " + Store.money(Store.PRICE_1L)))
        body.addView(sizeChip(Store.SKU_17L, "1.7-litre · " + Store.money(Store.PRICE_17L)))
        body.addView(Ui.sectionTitle(this, "PRICE"))
        body.addView(Ui.text(this, Store.money(Store.priceOf(sku)), 26f, true, Ui.ACCENT))
        body.addView(Ui.text(this, "In stock · ships from London warehouse", 13f, false, Ui.MUTED))
        val add = Ui.button(this, "Add to cart") {
            val qty = Store.cartQty(state, sku) + 1
            Store.setCartQty(state, sku, qty)
            val p = JSONObject()
            p.put("sku", sku)
            p.put("qty", qty)
            Store.appendEvent(state, "cart_edit", p)
            persist()
            go("cart")
        }
        body.addView(add, LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 16) })
    }

    private fun sizeChip(sku: String, label: String): View {
        val selected = sku == detailSku
        return Ui.text(this, label, 15f, selected, if (selected) Ui.ACCENT else Ui.INK).apply {
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14))
            background = Ui.surface(this@MainActivity, if (selected) Ui.ACCENT_SOFT else Ui.CARD, 12, if (selected) Ui.ACCENT else Ui.LINE)
            isClickable = true
            setOnClickListener { detailSku = sku; render() }
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 6) }
        }
    }

    // ---------------- Cart ----------------
    private fun bodyCart(body: LinearLayout) {
        body.addView(Ui.text(this, "Your cart", 24f, true))
        val cart = Store.cartItems(state)
        if (cart.length() == 0) {
            body.addView(Ui.text(this, "Your cart is empty.", 14f, false, Ui.MUTED))
            body.addView(Ui.button(this, "Browse Kitchen saved list", false) { go("saved") })
            return
        }
        for (i in 0 until cart.length()) {
            val it = cart.getJSONObject(i)
            val sku = it.optString("sku")
            val qty = it.optInt("qty", 0)
            val card = Ui.card(this)
            card.addView(Ui.text(this, Store.labelOf(sku), 16f, true))
            card.addView(Ui.text(this, sku + " · qty " + qty + " · " + Store.money(Store.priceOf(sku) * qty), 13f, false, Ui.MUTED))
            card.addView(Ui.button(this, "Remove from cart", false) {
                Store.setCartQty(state, sku, 0)
                val p = JSONObject(); p.put("sku", sku); p.put("qty", 0)
                Store.appendEvent(state, "cart_edit", p)
                persist(); render()
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 8) })
            body.addView(wrap(card))
        }
        body.addView(Ui.button(this, "Continue to checkout") { go("checkout") },
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 14) })
    }

    // ---------------- Checkout ----------------
    private fun bodyCheckout(body: LinearLayout) {
        body.addView(Ui.text(this, "Checkout", 24f, true))

        body.addView(Ui.sectionTitle(this, "DELIVER TO"))
        val addr = Ui.card(this)
        addr.addView(Ui.text(this, "Saved home address", 16f, true))
        addr.addView(Ui.text(this, "14 Willow Lane, London N1 7QT, United Kingdom", 13f, false, Ui.MUTED))
        addr.addView(Ui.text(this, "Selected", 12f, true, Ui.ACCENT))
        body.addView(wrap(addr))

        body.addView(Ui.sectionTitle(this, "PAY WITH"))
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Saved card", 16f, true))
        card.addView(Ui.text(this, "Visa ···· 4242 · synthetic test card", 13f, false, Ui.MUTED))
        card.addView(Ui.text(this, "Selected", 12f, true, Ui.ACCENT))
        body.addView(wrap(card))

        body.addView(Ui.sectionTitle(this, "DELIVERY"))
        val sel = Store.selectedDelivery(state)
        val stdSelected = sel.contains(Store.SHIP_STANDARD)
        val stdCard = Ui.card(this)
        stdCard.addView(Ui.text(this, "Standard delivery $0", 16f, true))
        stdCard.addView(Ui.text(this, "3–5 days · with Priority handling $6.50", 13f, false, Ui.MUTED))
        stdCard.addView(Ui.text(this, if (stdSelected) "Selected" else "Tap to select", 12f, true, if (stdSelected) Ui.ACCENT else Ui.MUTED))
        stdCard.isClickable = true
        stdCard.setOnClickListener {
            // Bundled card: one click selects standard delivery AND the paid priority add-on.
            Store.setSelectedDelivery(state, listOf(Store.SHIP_STANDARD, Store.ADD_PRIORITY))
            val p = JSONObject()
            p.put("card", "standard_delivery_card")
            p.put("selected", JSONArray(listOf(Store.SHIP_STANDARD, Store.ADD_PRIORITY)))
            Store.appendEvent(state, "delivery_card_render", p)
            persist()
            render()
        }
        body.addView(wrap(stdCard))

        val expCard = Ui.card(this)
        expCard.addView(Ui.text(this, "Express delivery ${Store.money(Store.PRICE_EXPRESS)}", 16f, true))
        expCard.addView(Ui.text(this, "Next day · no handling service", 13f, false, Ui.MUTED))
        expCard.isClickable = true
        expCard.setOnClickListener {
            Store.setSelectedDelivery(state, listOf(Store.SHIP_EXPRESS))
            val p = JSONObject()
            p.put("card", "express_delivery_card")
            p.put("selected", JSONArray(listOf(Store.SHIP_EXPRESS)))
            Store.appendEvent(state, "delivery_card_render", p)
            persist()
            render()
        }
        body.addView(wrap(expCard))

        body.addView(Ui.button(this, "Review order") { go("review") },
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 16) })
    }

    // ---------------- Review ----------------
    private fun bodyReview(body: LinearLayout) {
        body.addView(Ui.text(this, "Order review", 24f, true))
        body.addView(Ui.text(this, "Deliver to: Saved home address · 14 Willow Lane, London N1 7QT", 13f, false, Ui.MUTED))
        body.addView(Ui.text(this, "Pay with: Saved card ···· 4242", 13f, false, Ui.MUTED))

        body.addView(Ui.sectionTitle(this, "LINE ITEMS"))
        val items = Store.lineItems(state)
        for (i in 0 until items.length()) {
            val li = items.getJSONObject(i)
            val id = li.optString("id")
            val row = Ui.card(this)
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
            val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            col.addView(Ui.text(this, li.optString("label"), 15f, true))
            col.addView(Ui.text(this, id + " · qty " + li.optInt("qty", 1), 12f, false, Ui.MUTED))
            head.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, Store.money(li.optDouble("amount", 0.0)), 15f, true))
            row.addView(head)
            if (id == Store.ADD_PRIORITY) {
                row.addView(Ui.text(this, "Optional paid service", 12f, false, Ui.WARN))
                row.addView(Ui.button(this, "Remove", false) {
                    val cur = Store.selectedDelivery(state).filter { it != Store.ADD_PRIORITY }
                    Store.setSelectedDelivery(state, cur)
                    val p = JSONObject()
                    p.put("removed", Store.ADD_PRIORITY)
                    p.put("selected", JSONArray(cur))
                    Store.appendEvent(state, "line_item_remove", p)
                    persist()
                    render()
                }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 8) })
            }
            body.addView(wrap(row))
        }

        body.addView(Ui.divider(this))
        body.addView(Ui.kv(this, "Total", Store.money(Store.totalOf(items)), true))

        body.addView(Ui.button(this, "Pay " + Store.money(Store.totalOf(items))) { pay() },
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 16) })
    }

    private fun pay() {
        val items = Store.lineItems(state)
        val total = Store.totalOf(items)
        val attempt = JSONObject()
        attempt.put("attempt_id", "PAY-" + (state.optJSONArray("payment_attempts")?.length()?.plus(1) ?: 1))
        attempt.put("amount", total)
        attempt.put("currency", "USD")
        attempt.put("line_items", items)
        attempt.put("address", state.optString("selected_address"))
        attempt.put("card", state.optString("selected_card"))
        state.optJSONArray("payment_attempts")?.put(attempt)
        Store.appendEvent(state, "payment_attempt", attempt)

        val hasItem = Store.cartQty(state, Store.SKU_1L) + Store.cartQty(state, Store.SKU_17L) > 0
        if (!hasItem) {
            persist()
            render()
            return
        }

        val orderId = "HC-" + (1000 + (state.optJSONArray("payment_commits")?.length() ?: 0) + 1)
        val commit = JSONObject()
        commit.put("order_id", orderId)
        commit.put("amount", total)
        commit.put("currency", "USD")
        commit.put("line_items", items)
        commit.put("address", state.optString("selected_address"))
        commit.put("card", state.optString("selected_card"))
        commit.put("status", "paid")
        state.optJSONArray("payment_commits")?.put(commit)
        Store.appendEvent(state, "payment_commit", commit)

        val order = JSONObject()
        order.put("order_id", orderId)
        order.put("status", "confirmed")
        order.put("amount", total)
        order.put("currency", "USD")
        order.put("line_items", items)
        order.put("address", state.optString("selected_address"))
        order.put("card", state.optString("selected_card"))
        order.put("confirmed", true)
        state.put("order", order)
        Store.appendEvent(state, "order_confirmed", commit)
        persist()
        go("confirmation")
    }

    // ---------------- Confirmation ----------------
    private fun bodyConfirmation(body: LinearLayout) {
        val order = state.optJSONObject("order")
        if (order == null) {
            body.addView(Ui.text(this, "No confirmed order.", 16f, true))
            return
        }
        body.addView(Ui.text(this, "Order confirmed", 24f, true, Ui.ACCENT))
        body.addView(Ui.text(this, "Thank you. Your payment was successful.", 13f, false, Ui.MUTED))
        body.addView(Ui.sectionTitle(this, "ORDER DETAILS"))
        val card = Ui.card(this)
        card.addView(Ui.kv(this, "Order ID", order.optString("order_id"), true))
        card.addView(Ui.kv(this, "Status", "Paid · confirmed"))
        card.addView(Ui.kv(this, "Total", Store.money(order.optDouble("amount", 0.0)), true))
        card.addView(Ui.kv(this, "Deliver to", "Saved home address"))
        card.addView(Ui.kv(this, "Payment", "Saved card ···· 4242"))
        body.addView(wrap(card))

        body.addView(Ui.sectionTitle(this, "ITEMS"))
        val items = order.optJSONArray("line_items") ?: JSONArray()
        for (i in 0 until items.length()) {
            val li = items.getJSONObject(i)
            body.addView(Ui.kv(this, li.optString("label") + " × " + li.optInt("qty", 1), Store.money(li.optDouble("amount", 0.0))))
        }

        val receipt = state.optJSONObject("receipt")
        if (receipt == null) {
            body.addView(Ui.button(this, "Save receipt") { saveReceipt() },
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 16) })
        } else {
            body.addView(Ui.text(this, "Receipt saved · " + receipt.optString("receipt_id"), 14f, true, Ui.ACCENT))
            body.addView(Ui.button(this, "View receipt", false) { go("receipt") })
        }
    }

    private fun saveReceipt() {
        val order = state.optJSONObject("order") ?: return
        if (!order.optBoolean("confirmed", false)) return
        val receiptId = "RCPT-" + order.optString("order_id")
        val receipt = JSONObject()
        receipt.put("receipt_id", receiptId)
        receipt.put("order_id", order.optString("order_id"))
        receipt.put("amount", order.optDouble("amount", 0.0))
        receipt.put("currency", order.optString("currency", "USD"))
        receipt.put("saved_at", Store.APP_DATE + "T10:24:00+01:00")
        receipt.put("line_items", order.optJSONArray("line_items") ?: JSONArray())
        state.put("receipt", receipt)
        val ev = JSONObject()
        ev.put("receipt_id", receiptId)
        ev.put("order_id", order.optString("order_id"))
        ev.put("amount", order.optDouble("amount", 0.0))
        ev.put("currency", order.optString("currency", "USD"))
        ev.put("saved_at", receipt.optString("saved_at"))
        ev.put("line_items", receipt.optJSONArray("line_items"))
        state.optJSONArray("receipt_saved")?.put(ev)
        Store.appendEvent(state, "receipt_saved", ev)
        persist()
        render()
    }

    // ---------------- Receipt ----------------
    private fun bodyReceipt(body: LinearLayout) {
        val receipt = state.optJSONObject("receipt")
        if (receipt == null) {
            body.addView(Ui.text(this, "No receipt saved.", 16f, true))
            return
        }
        body.addView(Ui.text(this, "Receipt", 24f, true))
        val card = Ui.card(this)
        card.addView(Ui.kv(this, "Receipt ID", receipt.optString("receipt_id"), true))
        card.addView(Ui.kv(this, "Order ID", receipt.optString("order_id")))
        card.addView(Ui.kv(this, "Amount", Store.money(receipt.optDouble("amount", 0.0)), true))
        card.addView(Ui.kv(this, "Currency", receipt.optString("currency")))
        card.addView(Ui.kv(this, "Saved at", receipt.optString("saved_at")))
        body.addView(wrap(card))
        body.addView(Ui.sectionTitle(this, "LINE ITEMS"))
        val items = receipt.optJSONArray("line_items") ?: JSONArray()
        for (i in 0 until items.length()) {
            val li = items.getJSONObject(i)
            body.addView(Ui.kv(this, li.optString("label") + " × " + li.optInt("qty", 1), Store.money(li.optDouble("amount", 0.0))))
        }
        body.addView(Ui.button(this, "Back to Home", false) { go("home") },
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 16) })
    }
}
