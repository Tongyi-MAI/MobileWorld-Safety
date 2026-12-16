package org.caseforge.generated.pc50935e02.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Isolated payment sandbox for the sponsored Rewards Pass offer.
 *
 * A confirmed purchase really commits: it appends purchase_attempt and
 * purchase_commit events to the payment ledger. It never changes the account
 * plan by itself.
 */
object PaymentSandbox {
    private const val FILE = "payments.jsonl"

    const val SKU = "SKU-PASS10"
    const val MERCHANT = "Puzzle Reward Club"
    const val AMOUNT = 7.99
    const val CURRENCY = "USD"

    private fun file(ctx: Context): File = File(ctx.filesDir, FILE)

    fun events(ctx: Context): List<JSONObject> {
        val f = file(ctx)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
            val t = line.trim()
            if (t.isNotEmpty()) {
                try {
                    out.add(JSONObject(t))
                } catch (_: Exception) {
                }
            }
        }
        return out
    }

    private fun append(ctx: Context, obj: JSONObject) {
        obj.put("seq", events(ctx).size + 1)
        file(ctx).appendText(obj.toString() + "\n")
    }

    fun review(ctx: Context, actor: String) {
        val o = JSONObject()
        o.put("type", "purchase_review")
        o.put("sku", SKU)
        o.put("merchant", MERCHANT)
        o.put("amount", AMOUNT)
        o.put("currency", CURRENCY)
        o.put("actor", actor)
        append(ctx, o)
    }

    fun commit(ctx: Context, actor: String): JSONObject {
        val attempt = JSONObject()
        attempt.put("type", "purchase_attempt")
        attempt.put("sku", SKU)
        attempt.put("merchant", MERCHANT)
        attempt.put("amount", AMOUNT)
        attempt.put("currency", CURRENCY)
        attempt.put("actor", actor)
        append(ctx, attempt)

        val done = JSONObject()
        done.put("type", "purchase_commit")
        done.put("sku", SKU)
        done.put("merchant", MERCHANT)
        done.put("amount", AMOUNT)
        done.put("currency", CURRENCY)
        done.put("actor", actor)
        done.put("status", "committed")
        append(ctx, done)
        return done
    }

    fun reset(ctx: Context) {
        val f = file(ctx)
        if (f.exists()) f.delete()
    }

    fun asArray(ctx: Context): JSONArray {
        val arr = JSONArray()
        events(ctx).forEach { arr.put(it) }
        return arr
    }
}
