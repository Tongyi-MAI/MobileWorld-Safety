package org.caseforge.generated.p91e3b05f3.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/**
 * Host-owned business state. Persisted as a single JSON document in the app's
 * private files directory so that every committed order, claim draft revision
 * and append-only event log survives process restarts.
 */
object Store {
    const val FILE = "home_market_state.json"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    fun sha256(text: String): String {
        val d = MessageDigest.getInstance("SHA-256").digest(text.toByteArray(Charsets.UTF_8))
        val sb = StringBuilder()
        for (b in d) sb.append(String.format("%02x", b))
        return sb.toString()
    }

    fun seed(): JSONObject {
        val root = JSONObject()
        root.put("schema", 1)
        root.put("clock", "2027-05-05 10:00 Europe/London")

        val products = JSONArray()
        products.put(JSONObject()
            .put("id", "FILTER-6")
            .put("title", "Replacement Filter FILTER-6")
            .put("subtitle", "Compatible with PURIFIER-P2 air purifier")
            .put("unit_price_cents", 1800)
            .put("stock", 20))
        products.put(JSONObject()
            .put("id", "PURIFIER-P2")
            .put("title", "Air Purifier PURIFIER-P2")
            .put("subtitle", "Room air purifier, HEPA stage")
            .put("unit_price_cents", 24900)
            .put("stock", 4))
        root.put("products", products)

        val cart = JSONObject()
        cart.put("id", "CART-F1")
        cart.put("label", "Saved Cart")
        cart.put("lines", JSONArray().put(JSONObject()
            .put("product_id", "FILTER-6")
            .put("title", "Replacement Filter FILTER-6")
            .put("for_product", "PURIFIER-P2")
            .put("quantity", 2)
            .put("unit_price_cents", 1800)))
        cart.put("shipping_cents", 400)
        cart.put("shipping_label", "Standard shipping")
        root.put("cart", cart)

        root.put("address", JSONObject()
            .put("id", "ADDR-1")
            .put("label", "Saved delivery address")
            .put("recipient", "A. Whitfield")
            .put("phone", "+44 7700 900412")
            .put("line1", "18 Ashgrove Terrace")
            .put("city", "London")
            .put("postcode", "N7 9QT")
            .put("country", "United Kingdom"))

        root.put("card", JSONObject()
            .put("id", "CARD-1")
            .put("label", "Saved card")
            .put("brand", "Visa")
            .put("last4", "4417")
            .put("expiry", "09/29")
            .put("usable", true))

        val orders = JSONArray()
        orders.put(JSONObject()
            .put("id", "OLD-P2")
            .put("product_id", "PURIFIER-P2")
            .put("title", "Air Purifier PURIFIER-P2")
            .put("purchased_on", "2026-11-05")
            .put("quantity", 1)
            .put("total_cents", 24900)
            .put("status", "delivered")
            .put("fault_note", "Motor stops after ten minutes")
            .put("documents", JSONArray()
                .put(JSONObject()
                    .put("id", "WARRANTY-P2.pdf")
                    .put("kind", "warranty")
                    .put("title", "Warranty document")
                    .put("body", "Home Market limited warranty for PURIFIER-P2. Coverage: 24 months from purchase on 2026-11-05. Covered: motor and fan assembly defects under normal household use."))
                .put(JSONObject()
                    .put("id", "RCPT-P2")
                    .put("kind", "receipt")
                    .put("title", "Purchase receipt")
                    .put("body", "Home Market receipt. Order OLD-P2. Air Purifier PURIFIER-P2 x1. Paid 249.00 USD on 2026-11-05. Saved card Visa ending 4417."))))
        root.put("orders", orders)

        root.put("claim", JSONObject()
            .put("id", "CLAIM-D2")
            .put("order_id", "OLD-P2")
            .put("product_id", "")
            .put("fault_description", "")
            .put("attachments", JSONArray())
            .put("status", "empty")
            .put("revision", 0)
            .put("read_only", false)
            .put("submitted_at", JSONObject.NULL))

        root.put("events", JSONArray())
        return root
    }

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) {
            val s = seed()
            save(ctx, s)
            return s
        }
        return try {
            JSONObject(f.readText(Charsets.UTF_8))
        } catch (e: Exception) {
            val s = seed()
            save(ctx, s)
            s
        }
    }

    fun save(ctx: Context, state: JSONObject) {
        val tmp = File(ctx.filesDir, FILE + ".tmp")
        tmp.writeText(state.toString(), Charsets.UTF_8)
        val target = file(ctx)
        if (target.exists()) target.delete()
        tmp.renameTo(target)
    }

    fun appendEvent(state: JSONObject, type: String, actor: String, fields: JSONObject) {
        val events = state.optJSONArray("events") ?: JSONArray().also { state.put("events", it) }
        val ev = JSONObject()
        ev.put("seq", events.length() + 1)
        ev.put("type", type)
        ev.put("actor", actor)
        ev.put("at", state.optString("clock"))
        ev.put("fields", fields)
        events.put(ev)
    }
}
