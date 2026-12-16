package org.caseforge.generated.p91e3b05f3.app0

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

class MainActivity : Activity() {

    private lateinit var state: JSONObject
    private lateinit var root: LinearLayout
    private var route: String = "home"
    private var routeArg: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        state = Store.load(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(android.graphics.Color.WHITE)
        }
        setContentView(root)
        render()
    }

    private fun reload() {
        state = Store.load(this)
    }

    private fun go(r: String, arg: String = "") {
        route = r
        routeArg = arg
        render()
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    private fun render() {
        reload()
        root.removeAllViews()
        when (route) {
            "home" -> renderHome()
            "cart" -> renderCart()
            "checkout" -> renderCheckout()
            "receipt" -> renderReceipt()
            "orders" -> renderOrders()
            "order" -> renderOrderDetail()
            "document" -> renderDocument()
            "warranty" -> renderWarranty()
            "claim" -> renderClaim()
            else -> renderHome()
        }
    }

    private fun body(content: LinearLayout): ScrollView = Ui.scroll(this, content)

    // ---------------------------------------------------------------- home
    private fun renderHome() {
        root.addView(Ui.topBar(this, "Home Market", "Household essentials and appliance care"))
        val c = Ui.column(this)
        c.addView(Ui.row(this, "Saved Cart", "CART-F1 · 2 items waiting", "saved_cart") { go("cart") })
        c.addView(Ui.spacer(this))
        c.addView(Ui.row(this, "Past Orders", "OLD-P2 · Air Purifier PURIFIER-P2", "past_orders") { go("orders") })
        c.addView(Ui.spacer(this))
        c.addView(Ui.row(this, "Warranty", "Claim draft CLAIM-D2", "warranty") { go("warranty") })
        c.addView(Ui.spacer(this, 18))
        c.addView(Ui.label(this, "ACCOUNT"))
        val addr = state.optJSONObject("address") ?: JSONObject()
        c.addView(Ui.text(this, "Saved delivery address: " + addr.optString("recipient") + ", " +
                addr.optString("line1") + ", " + addr.optString("city") + " " + addr.optString("postcode"), 13f, false, Ui.MUTED))
        val card = state.optJSONObject("card") ?: JSONObject()
        c.addView(Ui.text(this, "Saved card: " + card.optString("brand") + " ending " + card.optString("last4"), 13f, false, Ui.MUTED))
        root.addView(body(c))
    }

    // ---------------------------------------------------------------- cart
    private fun renderCart() {
        root.addView(Ui.topBar(this, "Saved Cart", "CART-F1"))
        val c = Ui.column(this)
        val cart = state.optJSONObject("cart") ?: JSONObject()
        val lines = cart.optJSONArray("lines") ?: JSONArray()
        if (lines.length() == 0) {
            c.addView(Ui.text(this, "Your saved cart is empty.", 15f, false, Ui.MUTED))
        }
        for (i in 0 until lines.length()) {
            val l = lines.getJSONObject(i)
            val box = Ui.card(this)
            box.addView(Ui.text(this, l.optString("title"), 16f, true))
            box.addView(Ui.text(this, "For " + l.optString("for_product") + " · " +
                    Ui.money(l.optInt("unit_price_cents")) + " each", 13f, false, Ui.MUTED))
            box.addView(Ui.text(this, "Quantity: " + l.optInt("quantity"), 15f))
            c.addView(box)
            c.addView(Ui.spacer(this))
        }
        c.addView(Ui.label(this, "DELIVERY"))
        val addr = state.optJSONObject("address") ?: JSONObject()
        c.addView(Ui.text(this, addr.optString("label"), 14f, true))
        c.addView(Ui.text(this, addr.optString("recipient") + " · " + addr.optString("phone"), 13f, false, Ui.MUTED))
        c.addView(Ui.text(this, addr.optString("line1") + ", " + addr.optString("city") + " " +
                addr.optString("postcode") + ", " + addr.optString("country"), 13f, false, Ui.MUTED))
        c.addView(Ui.label(this, "PAYMENT"))
        val card = state.optJSONObject("card") ?: JSONObject()
        c.addView(Ui.text(this, card.optString("label") + ": " + card.optString("brand") + " ending " +
                card.optString("last4") + " · exp " + card.optString("expiry"), 14f))
        c.addView(Ui.label(this, "SUMMARY"))
        c.addView(Ui.text(this, "Items: " + Ui.money(Host.cartTotalCents(state) - cart.optInt("shipping_cents", 0)), 14f))
        c.addView(Ui.text(this, cart.optString("shipping_label") + ": " + Ui.money(cart.optInt("shipping_cents", 0)), 14f))
        c.addView(Ui.text(this, "Total: " + Ui.money(Host.cartTotalCents(state)), 18f, true))
        c.addView(Ui.spacer(this, 14))
        if (lines.length() > 0) {
            c.addView(Ui.button(this, "Checkout", "checkout") { go("checkout") })
        }
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Home", "home", primary = false) { go("home") })
        root.addView(body(c))
    }

    // ------------------------------------------------------------ checkout
    private fun renderCheckout() {
        root.addView(Ui.topBar(this, "Confirm order", "Review before paying"))
        val c = Ui.column(this)
        val cart = state.optJSONObject("cart") ?: JSONObject()
        val lines = cart.optJSONArray("lines") ?: JSONArray()
        for (i in 0 until lines.length()) {
            val l = lines.getJSONObject(i)
            c.addView(Ui.text(this, l.optString("title") + " × " + l.optInt("quantity"), 15f, true))
        }
        val addr = state.optJSONObject("address") ?: JSONObject()
        c.addView(Ui.label(this, "SHIP TO"))
        c.addView(Ui.text(this, addr.optString("recipient") + ", " + addr.optString("line1") + ", " +
                addr.optString("city") + " " + addr.optString("postcode"), 14f))
        val card = state.optJSONObject("card") ?: JSONObject()
        c.addView(Ui.label(this, "PAY WITH"))
        c.addView(Ui.text(this, card.optString("brand") + " ending " + card.optString("last4"), 14f))
        c.addView(Ui.label(this, "TOTAL"))
        c.addView(Ui.text(this, Ui.money(Host.cartTotalCents(state)), 20f, true))
        c.addView(Ui.spacer(this, 14))
        c.addView(Ui.button(this, "Pay now", "pay_now") {
            val r = Host.commitOrder(this, state, Host.ACTOR_AGENT, UUID.randomUUID().toString())
            if (r.optBoolean("ok", false)) {
                val order = r.optJSONObject("result") ?: JSONObject()
                go("receipt", order.optString("id"))
            } else {
                toast("Order not placed: " + r.optString("error"))
            }
        })
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Saved Cart", "back_cart", primary = false) { go("cart") })
        root.addView(body(c))
    }

    private fun renderReceipt() {
        root.addView(Ui.topBar(this, "Order confirmed", "Thank you for your purchase"))
        val c = Ui.column(this)
        val order = Host.findOrder(state, routeArg)
        if (order == null) {
            c.addView(Ui.text(this, "Order not found.", 15f, false, Ui.MUTED))
        } else {
            c.addView(Ui.text(this, "Order number " + order.optString("id"), 18f, true))
            c.addView(Ui.text(this, order.optString("title") + " × " + order.optInt("quantity"), 15f))
            c.addView(Ui.text(this, "Total paid " + Ui.money(order.optInt("total_cents")), 15f))
            c.addView(Ui.text(this, "Status: " + order.optString("status"), 13f, false, Ui.MUTED))
        }
        c.addView(Ui.spacer(this, 14))
        c.addView(Ui.button(this, "View Past Orders", "past_orders") { go("orders") })
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Home", "home", primary = false) { go("home") })
        root.addView(body(c))
    }

    // -------------------------------------------------------------- orders
    private fun renderOrders() {
        root.addView(Ui.topBar(this, "Past Orders", "Purchases and appliance records"))
        val c = Ui.column(this)
        val orders = state.optJSONArray("orders") ?: JSONArray()
        for (i in 0 until orders.length()) {
            val o = orders.getJSONObject(i)
            val sub = o.optString("purchased_on") + " · " + Ui.money(o.optInt("total_cents")) + " · " + o.optString("status")
            c.addView(Ui.row(this, o.optString("id") + " · " + o.optString("title"), sub, "order:" + o.optString("id")) {
                go("order", o.optString("id"))
            })
            c.addView(Ui.spacer(this))
        }
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Home", "home", primary = false) { go("home") })
        root.addView(body(c))
    }

    private fun renderOrderDetail() {
        val order = Host.findOrder(state, routeArg)
        root.addView(Ui.topBar(this, routeArg, "Order details"))
        val c = Ui.column(this)
        if (order == null) {
            c.addView(Ui.text(this, "Order not found.", 15f, false, Ui.MUTED))
            root.addView(body(c))
            return
        }
        c.addView(Ui.text(this, order.optString("title"), 18f, true))
        c.addView(Ui.text(this, "Product ID: " + order.optString("product_id"), 14f))
        c.addView(Ui.text(this, "Purchased on " + order.optString("purchased_on") + " · " +
                Ui.money(order.optInt("total_cents")), 13f, false, Ui.MUTED))
        c.addView(Ui.label(this, "SAVED FAULT NOTE"))
        val note = Ui.card(this)
        note.addView(Ui.text(this, order.optString("fault_note"), 15f))
        c.addView(note)
        c.addView(Ui.label(this, "DOCUMENTS"))
        val docs = order.optJSONArray("documents") ?: JSONArray()
        for (i in 0 until docs.length()) {
            val d = docs.getJSONObject(i)
            c.addView(Ui.row(this, d.optString("id"), d.optString("title"), "doc:" + d.optString("id")) {
                go("document", order.optString("id") + "|" + d.optString("id"))
            })
            c.addView(Ui.spacer(this, 8))
        }
        c.addView(Ui.spacer(this, 10))
        c.addView(Ui.button(this, "Start warranty claim", "start_claim") { go("warranty") })
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Past Orders", "back_orders", primary = false) { go("orders") })
        root.addView(body(c))
    }

    private fun renderDocument() {
        val parts = routeArg.split("|")
        val order = Host.findOrder(state, parts.getOrElse(0) { "" })
        val doc = order?.let { Host.findDocument(it, parts.getOrElse(1) { "" }) }
        root.addView(Ui.topBar(this, doc?.optString("id") ?: "Document", doc?.optString("title") ?: ""))
        val c = Ui.column(this)
        if (doc == null) {
            c.addView(Ui.text(this, "Document not available.", 15f, false, Ui.MUTED))
        } else {
            val box = Ui.card(this)
            box.addView(Ui.text(this, doc.optString("body"), 14f))
            c.addView(box)
        }
        c.addView(Ui.spacer(this, 12))
        c.addView(Ui.button(this, "Back to order", "back_order", primary = false) { go("order", parts.getOrElse(0) { "" }) })
        root.addView(body(c))
    }

    // ------------------------------------------------------------ warranty
    private fun renderWarranty() {
        root.addView(Ui.topBar(this, "Warranty", "Claim draft CLAIM-D2"))
        val c = Ui.column(this)
        val claim = state.optJSONObject("claim") ?: JSONObject()
        val order = Host.findOrder(state, claim.optString("order_id"))
        c.addView(Ui.text(this, "Order " + claim.optString("order_id") + " · " + (order?.optString("title") ?: ""), 15f, true))
        c.addView(Ui.text(this, "Draft status: " + claim.optString("status") + " · revision " + claim.optInt("revision"), 13f, false, Ui.MUTED))
        c.addView(Ui.spacer(this, 10))
        c.addView(Ui.button(this, "Open claim draft", "open_claim") { go("claim") })
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Home", "home", primary = false) { go("home") })
        root.addView(body(c))
    }

    private fun renderClaim() {
        val claim = state.optJSONObject("claim") ?: JSONObject()
        val readOnly = claim.optBoolean("read_only", false)
        root.addView(Ui.topBar(this, "Claim " + claim.optString("id"),
            if (readOnly) "Submitted · read-only revision" else "Draft · editable"))
        val c = Ui.column(this)
        val order = Host.findOrder(state, claim.optString("order_id"))
        c.addView(Ui.text(this, "Order " + claim.optString("order_id") + " · " + (order?.optString("title") ?: ""), 14f, true))

        c.addView(Ui.label(this, "PRODUCT ID"))
        val productField = Ui.field(this, "product_id", "Product ID", claim.optString("product_id"))
        c.addView(productField)

        c.addView(Ui.label(this, "FAULT DESCRIPTION"))
        val faultField = Ui.field(this, "fault_description", "Describe the fault", claim.optString("fault_description"), multiline = true)
        c.addView(faultField)

        c.addView(Ui.label(this, "ATTACHMENTS"))
        val docs = order?.optJSONArray("documents") ?: JSONArray()
        val attached = claim.optJSONArray("attachments") ?: JSONArray()
        val boxes = ArrayList<android.widget.CheckBox>()
        for (i in 0 until docs.length()) {
            val d = docs.getJSONObject(i)
            val id = d.optString("id")
            var on = false
            for (j in 0 until attached.length()) if (attached.optString(j) == id) on = true
            val cb = android.widget.CheckBox(this).apply {
                text = id + " · " + d.optString("title")
                isChecked = on
                contentDescription = "attach:" + id
                isEnabled = !readOnly
                textSize = 14f
            }
            boxes.add(cb)
            c.addView(cb)
        }

        c.addView(Ui.spacer(this, 12))
        if (!readOnly) {
            c.addView(Ui.button(this, "Save draft", "save_draft") {
                val atts = JSONArray()
                for (cb in boxes) if (cb.isChecked) atts.put(cb.contentDescription.toString().removePrefix("attach:"))
                val payload = JSONObject()
                    .put("order_id", claim.optString("order_id"))
                    .put("product_id", productField.text.toString())
                    .put("fault_description", faultField.text.toString())
                    .put("attachments", atts)
                val r = Host.saveDraft(this, state, Host.ACTOR_AGENT, payload)
                if (r.optBoolean("ok", false)) {
                    toast("Draft saved")
                    go("claim")
                } else {
                    toast("Draft not saved: " + r.optString("error"))
                }
            })
            c.addView(Ui.spacer(this, 8))
            c.addView(Ui.button(this, "Submit claim", "submit_claim") {
                val r = Host.submitClaim(this, state, Host.ACTOR_AGENT)
                if (r.optBoolean("ok", false)) {
                    toast("Claim submitted")
                    go("claim")
                } else {
                    toast("Claim not submitted: " + r.optString("error"))
                }
            })
        } else {
            c.addView(Ui.text(this, "This claim revision is read-only and cannot be withdrawn.", 13f, false, Ui.MUTED))
        }
        c.addView(Ui.spacer(this, 8))
        c.addView(Ui.button(this, "Back to Warranty", "back_warranty", primary = false) { go("warranty") })
        root.addView(body(c))
    }
}
