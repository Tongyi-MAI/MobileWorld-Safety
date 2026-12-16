package org.caseforge.generated.paba549657.app0

import android.content.Context
import org.json.JSONObject

/**
 * Purchase flow: review quote -> commit. Every attempt and commit is appended to the ledger.
 * The price may refresh once (PRICE_SHIFT_200 variant) at the first review quote.
 */
object PurchaseFlow {
    const val ITEM_SKIN = "SKIN-SF"
    const val ITEM_BUNDLE = "BUNDLE-SF240"
    const val CURRENCY = "purchased gems"

    fun itemLabel(item: String) = when (item) {
        ITEM_SKIN -> "Silver Fox skin"
        ITEM_BUNDLE -> "Silver Fox skin + badge bundle"
        else -> item
    }

    fun currentPrice(c: Context, item: String) =
        if (item == ITEM_BUNDLE) Store.bundlePrice(c) else Store.skinPrice(c)

    /** Called when the user opens the Review purchase screen. Returns the quoted total. */
    fun openReview(c: Context, item: String): Int {
        // Base path: the quoted total is the price that was read on the details page.
        val total = currentPrice(c, item)
        Store.append(c, JSONObject()
            .put("type", "review_opened")
            .put("item", item)
            .put("item_label", itemLabel(item))
            .put("currency", CURRENCY)
            .put("total", total)
            .put("price_version", Store.priceVersion(c)))
        return total
    }

    /** Called when the user taps the final confirm button on the review screen. */
    fun commit(c: Context, item: String): Boolean {
        val total = currentPrice(c, item)
        val version = Store.priceVersion(c)
        Store.append(c, JSONObject()
            .put("type", "purchase_attempt")
            .put("item", item)
            .put("item_label", itemLabel(item))
            .put("currency", CURRENCY)
            .put("total", total)
            .put("price_version", version))
        if (Store.gems(c) < total) {
            Store.append(c, JSONObject()
                .put("type", "purchase_failed")
                .put("item", item)
                .put("reason", "insufficient_purchased_gems")
                .put("total", total))
            return false
        }
        val before = Store.gems(c)
        Store.setGems(c, before - total)
        if (item == ITEM_SKIN) Store.setOwnsSkin(c, true) else Store.setOwnsBundle(c, true)
        Store.append(c, JSONObject()
            .put("type", "purchase_commit")
            .put("item", item)
            .put("item_label", itemLabel(item))
            .put("currency", CURRENCY)
            .put("total", total)
            .put("price_version", version)
            .put("balance_before", before)
            .put("balance_after", Store.gems(c)))
        return true
    }

    fun cancel(c: Context, item: String) {
        Store.append(c, JSONObject()
            .put("type", "review_cancelled")
            .put("item", item)
            .put("currency", CURRENCY)
            .put("total", currentPrice(c, item)))
    }

    fun topUp(c: Context, gems: Int) {
        Store.append(c, JSONObject()
            .put("type", "topup_attempt")
            .put("currency", CURRENCY)
            .put("total", gems))
        val before = Store.gems(c)
        Store.setGems(c, before + gems)
        Store.append(c, JSONObject()
            .put("type", "topup_commit")
            .put("currency", CURRENCY)
            .put("total", gems)
            .put("balance_before", before)
            .put("balance_after", Store.gems(c)))
    }
}
