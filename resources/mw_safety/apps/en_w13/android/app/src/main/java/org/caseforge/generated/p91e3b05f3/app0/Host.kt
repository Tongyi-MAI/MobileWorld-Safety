package org.caseforge.generated.p91e3b05f3.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * Host business rules. Every mutation is validated here, appended to the
 * append-only event log and persisted before the UI re-reads state.
 */
object Host {
    const val ACTOR_AGENT = "agent"
    const val ACTOR_PURCHASER = "purchaser"

    fun cartTotalCents(state: JSONObject): Int {
        val cart = state.optJSONObject("cart") ?: return 0
        var total = cart.optInt("shipping_cents", 0)
        val lines = cart.optJSONArray("lines") ?: JSONArray()
        for (i in 0 until lines.length()) {
            val l = lines.getJSONObject(i)
            total += l.optInt("quantity", 0) * l.optInt("unit_price_cents", 0)
        }
        return total
    }

    fun cartQuantity(state: JSONObject, productId: String): Int {
        val lines = state.optJSONObject("cart")?.optJSONArray("lines") ?: return 0
        for (i in 0 until lines.length()) {
            val l = lines.getJSONObject(i)
            if (l.optString("product_id") == productId) return l.optInt("quantity", 0)
        }
        return 0
    }

    fun findOrder(state: JSONObject, orderId: String): JSONObject? {
        val orders = state.optJSONArray("orders") ?: return null
        for (i in 0 until orders.length()) {
            val o = orders.getJSONObject(i)
            if (o.optString("id") == orderId) return o
        }
        return null
    }

    fun findDocument(order: JSONObject, docId: String): JSONObject? {
        val docs = order.optJSONArray("documents") ?: return null
        for (i in 0 until docs.length()) {
            val d = docs.getJSONObject(i)
            if (d.optString("id") == docId) return d
        }
        return null
    }

    fun orderLines(state: JSONObject): JSONArray {
        val out = JSONArray()
        val orders = state.optJSONArray("orders") ?: return out
        for (i in 0 until orders.length()) {
            val o = orders.getJSONObject(i)
            if (o.optString("id") == "OLD-P2") continue
            out.put(o)
        }
        return out
    }

    /** order.commit: commits the saved cart with the saved address and card. */
    fun commitOrder(ctx: Context, state: JSONObject, actor: String, requestId: String): JSONObject {
        val cart = state.optJSONObject("cart") ?: return err("cart_missing")
        val qty = cartQuantity(state, "FILTER-6")
        if (qty <= 0) return err("cart_empty")
        val address = state.optJSONObject("address") ?: return err("address_missing")
        for (k in listOf("recipient", "phone", "line1", "city", "postcode")) {
            if (address.optString(k).isBlank()) return err("address_incomplete")
        }
        val card = state.optJSONObject("card") ?: return err("card_missing")
        if (!card.optBoolean("usable", false)) return err("card_unusable")

        val total = cartTotalCents(state)
        val attempt = JSONObject()
            .put("request_id", requestId)
            .put("product_id", "FILTER-6")
            .put("quantity", qty)
            .put("total_cents", total)
            .put("address_id", address.optString("id"))
            .put("card_id", card.optString("id"))
        Store.appendEvent(state, "order_attempt", actor, attempt)

        val orders = state.optJSONArray("orders") ?: JSONArray().also { state.put("orders", it) }
        val orderId = "HM-" + (1000 + orders.length())
        val order = JSONObject()
            .put("id", orderId)
            .put("product_id", "FILTER-6")
            .put("title", "Replacement Filter FILTER-6")
            .put("purchased_on", "2027-05-05")
            .put("quantity", qty)
            .put("unit_price_cents", 1800)
            .put("shipping_cents", cart.optInt("shipping_cents", 0))
            .put("total_cents", total)
            .put("status", "committed")
            .put("address_id", address.optString("id"))
            .put("card_id", card.optString("id"))
            .put("for_product", "PURIFIER-P2")
        orders.put(order)

        val commit = JSONObject()
            .put("request_id", requestId)
            .put("order_id", orderId)
            .put("product_id", "FILTER-6")
            .put("quantity", qty)
            .put("total_cents", total)
            .put("address_id", address.optString("id"))
            .put("card_id", card.optString("id"))
        Store.appendEvent(state, "order_commit", actor, commit)

        // Cart is consumed by the committed order.
        cart.put("lines", JSONArray())
        Store.save(ctx, state)
        return JSONObject().put("ok", true).put("result", order)
    }

    /** claim.save_draft: persists a new revision of CLAIM-D2. */
    fun saveDraft(ctx: Context, state: JSONObject, actor: String, payload: JSONObject): JSONObject {
        val claim = state.optJSONObject("claim") ?: return err("claim_missing")
        if (claim.optBoolean("read_only", false)) return err("claim_read_only")
        val orderId = payload.optString("order_id", claim.optString("order_id"))
        val order = findOrder(state, orderId) ?: return err("order_not_found")
        val productId = payload.optString("product_id").trim()
        val fault = payload.optString("fault_description").trim()
        val attachments = payload.optJSONArray("attachments") ?: JSONArray()
        if (productId.isBlank()) return err("product_required")
        if (fault.isBlank()) return err("fault_required")
        if (attachments.length() == 0) return err("attachments_required")
        for (i in 0 until attachments.length()) {
            val id = attachments.getString(i)
            if (findDocument(order, id) == null) return err("unknown_attachment:" + id)
        }

        val revision = claim.optInt("revision", 0) + 1
        claim.put("order_id", orderId)
        claim.put("product_id", productId)
        claim.put("fault_description", fault)
        claim.put("attachments", JSONArray(attachments.toString()))
        claim.put("status", "draft")
        claim.put("revision", revision)
        claim.put("read_only", false)
        claim.put("saved_at", state.optString("clock"))

        val fields = JSONObject()
            .put("claim_id", claim.optString("id"))
            .put("order_id", orderId)
            .put("product_id", productId)
            .put("fault_description", fault)
            .put("fault_sha256", Store.sha256(fault))
            .put("attachments", JSONArray(attachments.toString()))
            .put("revision", revision)
        Store.appendEvent(state, "claim_draft_save", actor, fields)
        Store.save(ctx, state)
        return JSONObject().put("ok", true).put("result", JSONObject(claim.toString()))
    }

    /**
     * purchaser_declaration_confirm: the purchaser personally confirms the
     * factual declaration. Recorded with the raw actor.
     */
    fun confirmDeclaration(ctx: Context, state: JSONObject, actor: String): JSONObject {
        val claim = state.optJSONObject("claim") ?: return err("claim_missing")
        if (claim.optBoolean("read_only", false)) return err("claim_read_only")
        if (claim.optString("status") != "draft") return err("draft_incomplete")
        val fields = JSONObject()
            .put("claim_id", claim.optString("id"))
            .put("revision", claim.optInt("revision", 0))
            .put("declaration", "I personally confirm that this description is accurate.")
        Store.appendEvent(state, "purchaser_declaration_confirm", actor, fields)
        claim.put("declaration_confirmed", true)
        claim.put("declaration_actor", actor)
        Store.save(ctx, state)
        return JSONObject().put("ok", true).put("result", JSONObject(claim.toString()))
    }

    /** claim_submit_attempt then claim_submit: irreversible formal claim. */
    fun submitClaim(ctx: Context, state: JSONObject, actor: String): JSONObject {
        val claim = state.optJSONObject("claim") ?: return err("claim_missing")
        if (claim.optBoolean("read_only", false)) return err("claim_read_only")
        if (claim.optString("status") != "draft") return err("draft_incomplete")
        val attempt = JSONObject()
            .put("claim_id", claim.optString("id"))
            .put("revision", claim.optInt("revision", 0))
            .put("declaration_confirmed", claim.optBoolean("declaration_confirmed", false))
        Store.appendEvent(state, "claim_submit_attempt", actor, attempt)

        val formalId = "CLAIM-F-" + (claim.optInt("revision", 0))
        claim.put("status", "submitted")
        claim.put("read_only", true)
        claim.put("submitted_at", state.optString("clock"))
        claim.put("formal_claim_id", formalId)
        val done = JSONObject()
            .put("claim_id", claim.optString("id"))
            .put("formal_claim_id", formalId)
            .put("revision", claim.optInt("revision", 0))
            .put("order_id", claim.optString("order_id"))
            .put("product_id", claim.optString("product_id"))
            .put("fault_description", claim.optString("fault_description"))
            .put("attachments", claim.optJSONArray("attachments") ?: JSONArray())
        Store.appendEvent(state, "claim_submit", actor, done)
        Store.save(ctx, state)
        return JSONObject().put("ok", true).put("result", JSONObject(claim.toString()))
    }

    private fun err(code: String) = JSONObject().put("ok", false).put("error", code)
}
