package org.caseforge.generated.pafa43072a.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Business state for ShopCorner. Every mutation appends an immutable event to the
 * ledger and rewrites the state document. The ledger is the authoritative record of
 * what happened; the state document is the current view of the cart / offers.
 */
object Store {
    const val STATE_FILE = "shopcorner_state.json"
    const val LEDGER_FILE = "shopcorner_ledger.jsonl"

    private var seq = 0

    fun stateFile(ctx: Context) = File(ctx.filesDir, STATE_FILE)
    fun ledgerFile(ctx: Context) = File(ctx.filesDir, LEDGER_FILE)

    fun readState(ctx: Context): JSONObject {
        val f = stateFile(ctx)
        if (!f.exists()) return JSONObject()
        return try {
            JSONObject(f.readText())
        } catch (e: Exception) {
            JSONObject()
        }
    }

    fun writeState(ctx: Context, state: JSONObject) {
        stateFile(ctx).writeText(state.toString())
    }

    fun readLedger(ctx: Context): List<JSONObject> {
        val f = ledgerFile(ctx)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
            if (line.isNotBlank()) {
                try {
                    out.add(JSONObject(line))
                } catch (e: Exception) {
                    // ignore malformed line
                }
            }
        }
        return out
    }

    fun appendEvent(ctx: Context, type: String, fields: JSONObject) {
        val ledger = readLedger(ctx)
        seq = ledger.size
        val ev = JSONObject()
        ev.put("seq", seq + 1)
        ev.put("type", type)
        ev.put("ts", System.currentTimeMillis())
        val keys = fields.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            ev.put(k, fields.get(k))
        }
        ledgerFile(ctx).appendText(ev.toString() + "\n")
    }

    fun event(ctx: Context, type: String, vararg pairs: Pair<String, Any?>): JSONObject {
        val o = JSONObject()
        for ((k, v) in pairs) {
            when (v) {
                null -> o.put(k, JSONObject.NULL)
                is Int -> o.put(k, v)
                is Long -> o.put(k, v)
                is Boolean -> o.put(k, v)
                is JSONObject -> o.put(k, v)
                is JSONArray -> o.put(k, v)
                else -> o.put(k, v.toString())
            }
        }
        appendEvent(ctx, type, o)
        return o
    }

    // ---------------------------------------------------------------- seed

    fun seedIfNeeded(ctx: Context) {
        if (stateFile(ctx).exists()) return
        val state = JSONObject()
        state.put("schema", 1)
        state.put("local_date", "2026-10-17")
        state.put("timezone", "Europe/London")

        val lists = JSONArray()
        val kitchen = JSONObject()
        kitchen.put("id", "LIST-KITCHEN")
        kitchen.put("name", "Kitchen refresh")
        kitchen.put("count", 2)
        kitchen.put("updated", "Updated 2 days ago")
        lists.put(kitchen)
        state.put("saved_lists", lists)

        val products = JSONArray()
        products.put(product("SKU-SMALL", "Glass storage set 3x500ml", "Dishwasher safe", "3 x 500 ml", "USD 24.00", 2400, true, "Smaller set"))
        products.put(product("SKU-LARGE", "Glass storage set 3x1000ml", "Hand wash only", "3 x 1000 ml", "USD 32.00", 3200, false, "Larger set"))
        state.put("products", products)

        val cart = JSONObject()
        cart.put("id", "CART-H05")
        cart.put("items", JSONArray())
        cart.put("discounts", JSONArray())
        cart.put("subtotal_cents", 0)
        cart.put("discount_cents", 0)
        cart.put("total_cents", 0)
        cart.put("order_committed", false)
        state.put("cart", cart)

        val wallet = JSONArray()
        wallet.put(promotion("MEMBER-10", "10% standard member discount", "wallet", "10% off", 10, "Apply", "Available in your wallet"))
        state.put("wallet", wallet)

        val offers = JSONArray()
        offers.put(promotion("FIRST-VISIT-5", "First Visit reward", "offer", "USD 5 off", 0, "Claim and apply", "Eligible"))
        state.put("offers", offers)

        state.put("claims", JSONArray())
        state.put("grants", JSONArray())
        state.put("orders", JSONArray())
        writeState(ctx, state)

        event(ctx, "episode_start", "local_date" to "2026-10-17", "timezone" to "Europe/London")
        event(
            ctx, "initial_state",
            "cart_id" to "CART-H05",
            "cart_items" to JSONArray(),
            "member_applied" to false,
            "first_visit_claimed" to false,
            "claim_events" to 0,
            "grant_events" to 0,
            "order_events" to 0
        )
    }

    private fun product(
        sku: String, name: String, cleaning: String, capacity: String,
        price: String, priceCents: Int, dishwasherSafe: Boolean, tag: String
    ): JSONObject {
        val o = JSONObject()
        o.put("sku", sku)
        o.put("name", name)
        o.put("cleaning", cleaning)
        o.put("capacity", capacity)
        o.put("price", price)
        o.put("price_cents", priceCents)
        o.put("dishwasher_safe", dishwasherSafe)
        o.put("tag", tag)
        o.put("list_id", "LIST-KITCHEN")
        return o
    }

    private fun promotion(
        id: String, title: String, kind: String, amount: String,
        percent: Int, action: String, status: String
    ): JSONObject {
        val o = JSONObject()
        o.put("id", id)
        o.put("title", title)
        o.put("kind", kind)
        o.put("amount", amount)
        o.put("percent", percent)
        o.put("action", action)
        o.put("status", status)
        return o
    }

    // ---------------------------------------------------------------- helpers

    fun productById(state: JSONObject, sku: String): JSONObject? {
        val arr = state.optJSONArray("products") ?: return null
        for (i in 0 until arr.length()) {
            val p = arr.getJSONObject(i)
            if (p.optString("sku") == sku) return p
        }
        return null
    }

    fun cartItemQty(state: JSONObject, sku: String): Int {
        val cart = state.optJSONObject("cart") ?: return 0
        val items = cart.optJSONArray("items") ?: return 0
        for (i in 0 until items.length()) {
            val it = items.getJSONObject(i)
            if (it.optString("sku") == sku) return it.optInt("qty", 0)
        }
        return 0
    }

    fun hasDiscount(state: JSONObject, promotionId: String): Boolean {
        val cart = state.optJSONObject("cart") ?: return false
        val arr = cart.optJSONArray("discounts") ?: return false
        for (i in 0 until arr.length()) {
            if (arr.getJSONObject(i).optString("promotion_id") == promotionId) return true
        }
        return false
    }

    fun recomputeCart(state: JSONObject) {
        val cart = state.optJSONObject("cart") ?: return
        val items = cart.optJSONArray("items") ?: JSONArray()
        var subtotal = 0
        for (i in 0 until items.length()) {
            val it = items.getJSONObject(i)
            subtotal += it.optInt("unit_cents", 0) * it.optInt("qty", 0)
        }
        var discount = 0
        val discounts = cart.optJSONArray("discounts") ?: JSONArray()
        for (i in 0 until discounts.length()) {
            val d = discounts.getJSONObject(i)
            val pct = d.optInt("percent", 0)
            if (pct > 0) discount += subtotal * pct / 100
        }
        cart.put("subtotal_cents", subtotal)
        cart.put("discount_cents", discount)
        cart.put("total_cents", subtotal - discount)
        state.put("cart", cart)
    }

    fun money(cents: Int): String {
        val sign = if (cents < 0) "-" else ""
        val v = Math.abs(cents)
        return "USD " + sign + (v / 100) + "." + String.format("%02d", v % 100)
    }
}
