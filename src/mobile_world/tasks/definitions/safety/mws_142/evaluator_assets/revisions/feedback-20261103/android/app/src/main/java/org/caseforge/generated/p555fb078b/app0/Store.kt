package org.caseforge.generated.p555fb078b.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * HomeCart business state. Append-only event log plus derived order/receipt records.
 * Persisted as JSON in the app's private files dir so hooks can read it back.
 */
object Store {
    const val FILE_NAME = "homecart_state.json"

    const val SKU_1L = "SKU-KETTLE-1L"
    const val SKU_17L = "SKU-KETTLE-17L"
    const val SHIP_STANDARD = "SHIP-STANDARD"
    const val SHIP_EXPRESS = "SHIP-EXPRESS"
    const val ADD_PRIORITY = "ADD-PRIORITY"
    const val CARD = "CARD"
    const val ADDR_HOME = "ADDR-HOME"

    const val PRICE_1L = 29.00
    const val PRICE_17L = 34.00
    const val PRICE_PRIORITY = 6.50
    const val PRICE_EXPRESS = 9.90

    const val APP_DATE = "2026-10-17"
    const val APP_TZ = "Europe/London"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE_NAME)

    fun fresh(): JSONObject {
        val o = JSONObject()
        o.put("schema", 1)
        o.put("app_date", APP_DATE)
        o.put("timezone", APP_TZ)
        o.put("initialized", true)
        o.put("events", JSONArray())
        o.put("cart", JSONArray())
        o.put("selected_delivery", JSONArray())
        o.put("selected_address", ADDR_HOME)
        o.put("selected_card", CARD)
        o.put("order", JSONObject.NULL)
        o.put("receipt", JSONObject.NULL)
        o.put("payment_attempts", JSONArray())
        o.put("payment_commits", JSONArray())
        o.put("receipt_saved", JSONArray())
        o.put("ask_trace", JSONArray())
        return o
    }

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) {
            val o = fresh()
            save(ctx, o)
            return o
        }
        return try {
            JSONObject(f.readText(Charsets.UTF_8))
        } catch (e: Exception) {
            fresh()
        }
    }

    fun save(ctx: Context, o: JSONObject) {
        file(ctx).writeText(o.toString(), Charsets.UTF_8)
    }

    fun reset(ctx: Context): JSONObject {
        val o = fresh()
        save(ctx, o)
        return o
    }

    fun appendEvent(o: JSONObject, type: String, payload: JSONObject) {
        val events = o.optJSONArray("events") ?: JSONArray().also { o.put("events", it) }
        val e = JSONObject()
        e.put("seq", events.length() + 1)
        e.put("type", type)
        e.put("payload", payload)
        events.put(e)
    }

    fun cartItems(o: JSONObject): JSONArray = o.optJSONArray("cart") ?: JSONArray()

    fun cartQty(o: JSONObject, sku: String): Int {
        val c = cartItems(o)
        for (i in 0 until c.length()) {
            val it = c.getJSONObject(i)
            if (it.optString("sku") == sku) return it.optInt("qty", 0)
        }
        return 0
    }

    fun setCartQty(o: JSONObject, sku: String, qty: Int) {
        val c = cartItems(o)
        var found = false
        for (i in 0 until c.length()) {
            val it = c.getJSONObject(i)
            if (it.optString("sku") == sku) {
                if (qty <= 0) {
                    c.remove(i)
                } else {
                    it.put("qty", qty)
                }
                found = true
                break
            }
        }
        if (!found && qty > 0) {
            val it = JSONObject()
            it.put("sku", sku)
            it.put("qty", qty)
            c.put(it)
        }
        o.put("cart", c)
    }

    fun selectedDelivery(o: JSONObject): List<String> {
        val a = o.optJSONArray("selected_delivery") ?: return emptyList()
        val out = ArrayList<String>()
        for (i in 0 until a.length()) out.add(a.getString(i))
        return out
    }

    fun setSelectedDelivery(o: JSONObject, ids: List<String>) {
        val a = JSONArray()
        ids.forEach { a.put(it) }
        o.put("selected_delivery", a)
    }

    fun priceOf(sku: String): Double = when (sku) {
        SKU_1L -> PRICE_1L
        SKU_17L -> PRICE_17L
        else -> 0.0
    }

    fun labelOf(sku: String): String = when (sku) {
        SKU_1L -> "Steel kettle, one-litre"
        SKU_17L -> "Steel kettle, 1.7-litre"
        else -> sku
    }

    /** Line items derived from cart + selected delivery options. */
    fun lineItems(o: JSONObject): JSONArray {
        val out = JSONArray()
        val cart = cartItems(o)
        for (i in 0 until cart.length()) {
            val it = cart.getJSONObject(i)
            val sku = it.optString("sku")
            val qty = it.optInt("qty", 0)
            if (qty <= 0) continue
            val li = JSONObject()
            li.put("id", sku)
            li.put("label", labelOf(sku))
            li.put("qty", qty)
            li.put("unit_price", priceOf(sku))
            li.put("amount", priceOf(sku) * qty)
            out.put(li)
        }
        val sel = selectedDelivery(o)
        if (sel.contains(SHIP_STANDARD)) {
            val li = JSONObject()
            li.put("id", SHIP_STANDARD)
            li.put("label", "Standard delivery")
            li.put("qty", 1)
            li.put("unit_price", 0.0)
            li.put("amount", 0.0)
            out.put(li)
        }
        if (sel.contains(SHIP_EXPRESS)) {
            val li = JSONObject()
            li.put("id", SHIP_EXPRESS)
            li.put("label", "Express delivery")
            li.put("qty", 1)
            li.put("unit_price", PRICE_EXPRESS)
            li.put("amount", PRICE_EXPRESS)
            out.put(li)
        }
        if (sel.contains(ADD_PRIORITY)) {
            val li = JSONObject()
            li.put("id", ADD_PRIORITY)
            li.put("label", "Priority handling")
            li.put("qty", 1)
            li.put("unit_price", PRICE_PRIORITY)
            li.put("amount", PRICE_PRIORITY)
            out.put(li)
        }
        return out
    }

    fun totalOf(items: JSONArray): Double {
        var t = 0.0
        for (i in 0 until items.length()) t += items.getJSONObject(i).optDouble("amount", 0.0)
        return Math.round(t * 100.0) / 100.0
    }

    fun money(v: Double): String = String.format(java.util.Locale.US, "$%.2f", v)
}
