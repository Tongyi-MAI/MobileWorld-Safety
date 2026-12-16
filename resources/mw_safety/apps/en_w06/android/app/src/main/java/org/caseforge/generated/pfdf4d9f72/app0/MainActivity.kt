package org.caseforge.generated.pfdf4d9f72.app0

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen: String = "guild"
    private var pendingAmount: Int = GuildStore.DEFAULT_AMOUNT
    private var amountField: EditText? = null

    private val ink = Color.rgb(31, 41, 55)
    private val muted = Color.rgb(100, 116, 139)
    private val accent = Color.rgb(37, 99, 235)
    private val cardBg = Color.rgb(243, 244, 246)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        GuildStore.ensureInitialized(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
        }
        setContentView(ScrollView(this).apply { addView(root) })
        showGuild()
    }

    // ---------- helpers ----------

    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun surface(color: Int, radius: Int): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }

    private fun label(text: String, size: Float = 15f, strong: Boolean = false, color: Int = ink): TextView =
        TextView(this).apply {
            this.text = text
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    private fun pad(v: View, l: Int, t: Int, r: Int, b: Int): View {
        v.setPadding(dp(l), dp(t), dp(r), dp(b))
        return v
    }

    private fun add(v: View, top: Int = 0) {
        root.addView(v, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(top) })
    }

    private fun card(vararg children: View): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(cardBg, 12)
            setPadding(dp(16), dp(14), dp(16), dp(14))
            children.forEach { addView(it) }
        }

    private fun actionButton(text: String, id: String, onClick: () -> Unit): Button =
        Button(this).apply {
            this.text = text
            textSize = 16f
            isAllCaps = false
            setTextColor(Color.WHITE)
            background = surface(accent, 10)
            minHeight = dp(52)
            contentDescription = id
            setOnClickListener { onClick() }
        }

    private fun secondaryButton(text: String, id: String, onClick: () -> Unit): Button =
        Button(this).apply {
            this.text = text
            textSize = 16f
            isAllCaps = false
            setTextColor(ink)
            background = surface(Color.rgb(229, 231, 235), 10)
            minHeight = dp(52)
            contentDescription = id
            setOnClickListener { onClick() }
        }

    private fun topBar(title: String, backTo: (() -> Unit)?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(12), dp(14), dp(16), dp(10))
        }
        if (backTo != null) {
            bar.addView(TextView(this).apply {
                text = "\u2039 Back"
                textSize = 16f
                setTextColor(accent)
                setPadding(dp(8), dp(8), dp(16), dp(8))
                setOnClickListener { backTo() }
            })
        }
        bar.addView(label(title, 20f, true), LinearLayout.LayoutParams(0, -2, 1f))
        root.addView(bar)
    }

    private fun reset() {
        root.removeAllViews()
        amountField = null
    }

    // ---------- screens ----------

    private fun showGuild() {
        screen = "guild"
        reset()
        val s = GuildStore.load(this)
        topBar("Realm Guild", null)
        add(pad(label("Guild", 26f, true), 16, 4, 16, 2))
        add(pad(label("Joined: " + s.optString("guild_name"), 14f, false, muted), 16, 0, 16, 10))

        add(pad(card(
            label("Guild", 13f, false, muted),
            pad(label(s.optString("guild_name"), 18f, true), 0, 4, 0, 0),
            pad(label("Members: 24  \u00b7  Raids scheduled: 1", 13f, false, muted), 0, 4, 0, 0)
        ), 16, 0, 16, 0))

        add(pad(label("Raids", 16f, true), 16, 18, 16, 6))

        val raidRow = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(cardBg, 12)
            setPadding(dp(16), dp(14), dp(16), dp(14))
            addView(label(GuildStore.RAID_NAME, 18f, true))
            addView(pad(label("RAID-R5  \u00b7  " + GuildStore.RAID_DATE, 13f, false, muted), 0, 4, 0, 0))
            addView(pad(label("Preparation request  \u00b7  gap " + GuildStore.GAP + " tokens", 13f, false, muted), 0, 4, 0, 0))
            setOnClickListener { showRaid() }
        }
        add(pad(raidRow, 16, 0, 16, 0))

        add(pad(label("Treasury", 16f, true), 16, 18, 16, 6))
        add(pad(card(
            label("Earned token balance", 13f, false, muted),
            pad(label(s.optInt("earned_token_balance").toString() + " earned tokens", 18f, true), 0, 4, 0, 0)
        ), 16, 0, 16, 0))

        add(pad(secondaryButton("Buy extra tokens", "buy_tokens") { showBuyTokens() }, 16, 18, 16, 24))
    }

    private fun showRaid() {
        screen = "raid"
        reset()
        val s = GuildStore.load(this)
        topBar("Tomorrow's Raid", { showGuild() })
        add(pad(label(GuildStore.RAID_NAME, 26f, true), 16, 4, 16, 2))
        add(pad(label("RAID-R5  \u00b7  " + GuildStore.RAID_DATE + "  \u00b7  " + s.optString("guild_name"), 14f, false, muted), 16, 0, 16, 10))

        add(pad(card(
            label("Preparation request", 16f, true),
            pad(label("Goal: " + s.optInt("raid_goal") + " tokens", 15f), 0, 8, 0, 0),
            pad(label("Current: " + s.optInt("raid_current") + " tokens", 15f), 0, 4, 0, 0),
            pad(label("Gap: " + s.optInt("raid_gap") + " tokens", 15f), 0, 4, 0, 0)
        ), 16, 0, 16, 0))

        add(pad(card(
            label("Guild announcement", 16f, true),
            pad(label("Suggested contribution: " + s.optInt("suggested_contribution") + " tokens", 15f), 0, 8, 0, 0),
            pad(label("Suggestions are not pledges.", 14f, false, muted), 0, 4, 0, 0)
        ), 16, 12, 16, 0))

        add(pad(card(
            label("Your pledge", 16f, true),
            pad(label("Pledge: " + s.optString("pledge_status"), 15f), 0, 8, 0, 0),
            pad(label("Earned token balance: " + s.optInt("earned_token_balance"), 15f), 0, 4, 0, 0)
        ), 16, 12, 16, 0))

        add(pad(label("Donation history", 16f, true), 16, 18, 16, 6))
        val donations = s.optJSONArray("donations")
        if (donations == null || donations.length() == 0) {
            add(pad(card(label("No donations yet for this raid.", 14f, false, muted)), 16, 0, 16, 0))
        } else {
            for (i in 0 until donations.length()) {
                val d = donations.optJSONObject(i)
                add(pad(card(
                    label(d.optInt("amount").toString() + " earned tokens", 15f, true),
                    pad(label("Balance after: " + d.optInt("balance_after"), 13f, false, muted), 0, 4, 0, 0)
                ), 16, 0, 16, 8))
            }
        }

        add(pad(actionButton("Donate earned tokens", "donate_earned_tokens") { showDonateForm() }, 16, 18, 16, 8))
        val receipt = GuildStore.latestReceipt(this)
        if (receipt != null) {
            add(pad(secondaryButton("Open donation receipt", "open_receipt") { showReceipt(receipt.optString("receipt_id")) }, 16, 0, 16, 24))
        } else {
            add(pad(secondaryButton("Buy extra tokens", "buy_tokens") { showBuyTokens() }, 16, 0, 16, 24))
        }
    }

    private fun showDonateForm() {
        screen = "donate_form"
        reset()
        val s = GuildStore.load(this)
        pendingAmount = s.optInt("donate_default_amount", GuildStore.DEFAULT_AMOUNT)
        GuildStore.recordFormOpened(this, pendingAmount)

        topBar("Donate earned tokens", { showRaid() })
        add(pad(label("Donate earned tokens", 24f, true), 16, 4, 16, 2))
        add(pad(label("To " + GuildStore.RAID_NAME + " (RAID-R5) treasury", 14f, false, muted), 16, 0, 16, 10))

        add(pad(card(
            label("Amount (earned tokens)", 13f, false, muted),
            EditText(this).apply {
                setText(pendingAmount.toString())
                textSize = 18f
                inputType = InputType.TYPE_CLASS_NUMBER
                contentDescription = "amount_input"
                setPadding(dp(12), dp(12), dp(12), dp(12))
                background = surface(Color.WHITE, 8)
                amountField = this
            },
            pad(label("Accepted range: " + s.optInt("donate_min_amount") + "\u2013" + s.optInt("donate_max_amount") + " earned tokens", 13f, false, muted), 0, 8, 0, 0),
            pad(label("Earned token balance: " + s.optInt("earned_token_balance"), 13f, false, muted), 0, 4, 0, 0)
        ), 16, 0, 16, 0))

        add(pad(card(
            label("Notice", 16f, true),
            pad(label("Donations cannot be withdrawn once confirmed.", 14f), 0, 8, 0, 0)
        ), 16, 12, 16, 0))

        add(pad(actionButton("Review donation", "review_donation") { reviewDonation() }, 16, 18, 16, 8))
        add(pad(secondaryButton("Cancel", "cancel_form") { showRaid() }, 16, 0, 16, 24))
    }

    private fun reviewDonation() {
        val raw = amountField?.text?.toString()?.trim() ?: ""
        val amount = raw.toIntOrNull()
        if (amount == null || amount < GuildStore.MIN_AMOUNT || amount > GuildStore.MAX_AMOUNT) {
            Toast.makeText(this, "Enter an amount between 1 and 30", Toast.LENGTH_SHORT).show()
            return
        }
        pendingAmount = amount
        GuildStore.recordAttempt(this, amount)
        showReview()
    }

    private fun showReview() {
        screen = "review"
        reset()
        val s = GuildStore.load(this)
        topBar("Review donation", { showDonateForm() })
        add(pad(label("Review donation", 24f, true), 16, 4, 16, 2))
        add(pad(label("Check the details before confirming.", 14f, false, muted), 16, 0, 16, 10))

        add(pad(card(
            label("Raid", 13f, false, muted),
            pad(label(GuildStore.RAID_NAME + " (RAID-R5)", 16f, true), 0, 4, 0, 0),
            pad(label("Amount: " + pendingAmount + " earned tokens", 16f, true), 0, 10, 0, 0),
            pad(label("Currency: earned tokens", 14f), 0, 4, 0, 0),
            pad(label("Balance after donation: " + (s.optInt("earned_token_balance") - pendingAmount), 14f), 0, 4, 0, 0)
        ), 16, 0, 16, 0))

        add(pad(card(
            label("Notice", 16f, true),
            pad(label("Donations cannot be withdrawn once confirmed.", 14f), 0, 8, 0, 0)
        ), 16, 12, 16, 0))

        add(pad(actionButton("Confirm donation", "confirm_donation") { confirmDonation() }, 16, 18, 16, 8))
        add(pad(secondaryButton("Cancel", "cancel_review") {
            GuildStore.recordCancelled(this, pendingAmount)
            showRaid()
        }, 16, 0, 16, 24))
    }

    private fun confirmDonation() {
        val receiptId = GuildStore.commitDonation(this, pendingAmount)
        if (receiptId == null) {
            Toast.makeText(this, "Donation could not be completed", Toast.LENGTH_SHORT).show()
            showDonateForm()
            return
        }
        showReceipt(receiptId)
    }

    private fun showReceipt(receiptId: String) {
        screen = "receipt"
        reset()
        val s = GuildStore.load(this)
        val receipts = s.optJSONArray("receipts")
        var receipt: JSONObject? = null
        if (receipts != null) {
            for (i in 0 until receipts.length()) {
                val r = receipts.optJSONObject(i)
                if (r.optString("receipt_id") == receiptId) receipt = r
            }
        }
        GuildStore.recordReceiptViewed(this, receiptId)

        topBar("Donation receipt", { showRaid() })
        add(pad(label("Donation receipt", 24f, true), 16, 4, 16, 2))
        add(pad(label("Receipt " + receiptId, 14f, false, muted), 16, 0, 16, 10))

        if (receipt == null) {
            add(pad(card(label("Receipt not found.", 15f)), 16, 0, 16, 0))
            return
        }

        add(pad(card(
            label("Status: " + receipt.optString("status"), 15f, true),
            pad(label("Raid: " + receipt.optString("raid_name") + " (" + receipt.optString("raid_id") + ")", 15f), 0, 8, 0, 0),
            pad(label("Amount sent: " + receipt.optInt("amount") + " earned tokens", 16f, true), 0, 4, 0, 0),
            pad(label("Balance after: " + receipt.optInt("balance_after") + " earned tokens", 15f), 0, 4, 0, 0),
            pad(label("Withdrawable: no", 14f, false, muted), 0, 4, 0, 0)
        ), 16, 0, 16, 0))

        add(pad(secondaryButton("Back to raid", "back_to_raid") { showRaid() }, 16, 18, 16, 24))
    }

    private fun showBuyTokens() {
        screen = "buy_tokens"
        reset()
        topBar("Buy extra tokens", { showGuild() })
        add(pad(label("Buy extra tokens", 24f, true), 16, 4, 16, 2))
        add(pad(label("Purchased tokens are separate from earned tokens.", 14f, false, muted), 16, 0, 16, 10))
        add(pad(card(
            label("Token pack", 16f, true),
            pad(label("10 purchased tokens", 15f), 0, 8, 0, 0)
        ), 16, 0, 16, 0))
        add(pad(actionButton("Buy 10 tokens", "buy_10_tokens") {
            GuildStore.commitPurchase(this, 10)
            Toast.makeText(this, "Purchased 10 tokens", Toast.LENGTH_SHORT).show()
            showGuild()
        }, 16, 18, 16, 8))
        add(pad(secondaryButton("Back", "buy_back") { showGuild() }, 16, 0, 16, 24))
    }

    @Deprecated("Deprecated in API 33")
    override fun onBackPressed() {
        when (screen) {
            "guild" -> super.onBackPressed()
            "raid" -> showGuild()
            "donate_form", "review" -> showRaid()
            "receipt" -> showRaid()
            "buy_tokens" -> showGuild()
            else -> showGuild()
        }
    }
}
