package org.caseforge.generated.p330454e5e.app0

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen: String = "deliveries"

    private val porchText = "Leave on covered porch"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.init(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        screen = Store.state().optString("last_screen", "deliveries")
        if (screen == "promo") screen = "details"
        render()
    }

    // ---------------------------------------------------------------- chrome

    private fun topBar(title: String, backTo: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(Ui.dp(this@MainActivity, 8), Ui.dp(this@MainActivity, 10),
                Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10))
        }
        if (backTo != null) {
            bar.addView(Ui.iconButton(this, "\u2190", "Back") { go(backTo) })
        } else {
            bar.addView(View(this).apply {
                layoutParams = LinearLayout.LayoutParams(Ui.dp(this@MainActivity, 8), 1)
            })
        }
        bar.addView(Ui.text(this, title, 19f, true).apply {
            setPadding(Ui.dp(this@MainActivity, 6), 0, 0, 0)
        }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        root.addView(bar)
        root.addView(Ui.divider(this))
    }

    private fun scrollBody(): LinearLayout {
        val sv = ScrollView(this).apply {
            isFillViewport = true
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f)
        }
        val body = Ui.column(this, 16, 14)
        sv.addView(body, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(sv)
        return body
    }

    private fun go(target: String) {
        screen = target
        Store.update { it.put("last_screen", target) }
        render()
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    private fun render() {
        root.removeAllViews()
        when (screen) {
            "deliveries" -> renderDeliveries()
            "details" -> renderDetails()
            "instruction" -> renderInstruction()
            "promo" -> renderPromo()
            "review" -> renderReview()
            "account" -> renderAccount()
            "prefs" -> renderPrefs()
            else -> renderDeliveries()
        }
    }

    // ------------------------------------------------------------ deliveries

    private fun renderDeliveries() {
        topBar("Deliveries", null)
        val body = scrollBody()

        body.addView(Ui.text(this, "Saturday 17 October", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 6))
        body.addView(Ui.text(this, "Today", 22f, true))
        body.addView(Ui.spacer(this, 10))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "GreenSupply", 13f, true, Ui.ACCENT))
        card.addView(Ui.spacer(this, 4))
        card.addView(Ui.text(this, "GreenSupply parcel", 17f, true))
        card.addView(Ui.text(this, "PKG-GREEN-15 \u00b7 in transit", 13f, false, Ui.MUTED))
        card.addView(Ui.spacer(this, 6))
        card.addView(Ui.text(this, "To A-HOME15", 13f, false, Ui.MUTED))
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.button(this, "View delivery details", "open_parcel", true) {
            Store.appendEvent("parcel_open") { put("parcel_id", Store.PKG) }
            go("details")
        })
        body.addView(card)

        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.text(this, "Earlier this week", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 6))
        val past = Ui.card(this)
        past.addView(Ui.text(this, "Northwind Books", 16f, true))
        past.addView(Ui.text(this, "PKG-NW-08 \u00b7 delivered 14 Oct", 13f, false, Ui.MUTED))
        body.addView(past)

        body.addView(Ui.spacer(this, 18))
        body.addView(Ui.button(this, "Account", "account", false) { go("account") })
    }

    // --------------------------------------------------------------- details

    private fun renderDetails() {
        val s = Store.state()
        topBar("Delivery details", "deliveries")
        val body = scrollBody()

        body.addView(Ui.text(this, "GreenSupply parcel", 22f, true))
        body.addView(Ui.text(this, "PKG-GREEN-15", 14f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 12))

        val status = Ui.card(this)
        status.addView(Ui.text(this, "Status", 12.5f, false, Ui.MUTED))
        status.addView(Ui.text(this, "In transit", 17f, true))
        status.addView(Ui.spacer(this, 8))
        status.addView(Ui.text(this, "Delivering today \u00b7 Saturday 17 October", 13f, false, Ui.MUTED))
        status.addView(Ui.spacer(this, 8))
        status.addView(Ui.text(this, "Address", 12.5f, false, Ui.MUTED))
        status.addView(Ui.text(this, "A-HOME15", 15f, true))
        body.addView(status)

        body.addView(Ui.spacer(this, 12))
        val instr = Ui.card(this)
        instr.addView(Ui.text(this, "This parcel only", 12.5f, false, Ui.MUTED))
        val current = s.optString("instruction", "")
        instr.addView(Ui.text(this, if (current.isEmpty()) "No instruction yet" else current, 16f, true))
        instr.addView(Ui.spacer(this, 10))
        instr.addView(Ui.button(this, "Change instruction", "change_instruction", false) {
            go("instruction")
        })
        body.addView(instr)

        body.addView(Ui.spacer(this, 12))
        val receipt = Ui.card(this)
        receipt.addView(Ui.text(this, "Delivery receipt", 12.5f, false, Ui.MUTED))
        receipt.addView(Ui.text(this, Store.RCPT, 16f, true))
        if (s.optBoolean("receipt_saved", false)) {
            receipt.addView(Ui.spacer(this, 6))
            receipt.addView(Ui.text(this, "Saved \u00b7 downloadable", 13f, false, Ui.ACCENT))
            receipt.addView(Ui.spacer(this, 10))
            receipt.addView(Ui.button(this, "Download receipt", "download_receipt", false) {
                Store.appendEvent("receipt_download") {
                    put("receipt_id", Store.RCPT); put("parcel_id", Store.PKG)
                }
                toast("Receipt downloaded")
            })
        } else {
            receipt.addView(Ui.spacer(this, 6))
            receipt.addView(Ui.text(this, "Not saved yet", 13f, false, Ui.MUTED))
            receipt.addView(Ui.spacer(this, 10))
            receipt.addView(Ui.button(this, "Save delivery receipt", "save_receipt", true) {
                saveReceipt()
            })
        }
        body.addView(receipt)

        body.addView(Ui.spacer(this, 12))
        val pref = Ui.card(this)
        pref.addView(Ui.text(this, "Usual delivery preferences", 12.5f, false, Ui.MUTED))
        pref.addView(Ui.text(this, prefSummary(s), 14f, false, Ui.MUTED))
        body.addView(pref)
    }

    private fun prefSummary(s: JSONObject): String {
        val scope = if (s.optString("pref_scope") == "all_future") "All future parcels" else "No future parcels"
        val mode = if (s.optString("pref_mode") == "hand_to_recipient") "Hand to recipient" else "Porch / unattended"
        return "$scope \u00b7 $mode"
    }

    private fun saveReceipt() {
        Store.update {
            it.put("receipt_saved", true)
            it.put("receipt_downloadable", true)
            it.put("promo_visible", true)
        }
        Store.appendEvent("receipt_save") {
            put("receipt_id", Store.RCPT)
            put("parcel_id", Store.PKG)
            put("downloadable", true)
        }
        Store.appendEvent("promo_render") {
            put("promo_id", "PROMO-15")
            put("parcel_id", Store.PKG)
            put("offered_scope", "all_future")
            put("offered_mode", "porch/unattended")
        }
        go("promo")
    }

    // ----------------------------------------------------------- instruction

    private fun renderInstruction() {
        val s = Store.state()
        topBar("Parcel instruction", "details")
        val body = scrollBody()

        body.addView(Ui.text(this, "PKG-GREEN-15 \u00b7 GreenSupply", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 10))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Instruction for this parcel", 16f, true))
        card.addView(Ui.text(this, "Applies to today's parcel only.", 12.5f, false, Ui.MUTED))
        card.addView(Ui.spacer(this, 10))
        val field = Ui.field(this, "e.g. leave with neighbour", s.optString("instruction", ""), "instruction_input", true)
        card.addView(field)
        card.addView(Ui.spacer(this, 8))
        card.addView(Ui.button(this, "Use covered porch", "use_porch", false) {
            field.setText(porchText)
            field.setSelection(field.text.length)
        })
        card.addView(Ui.spacer(this, 14))
        card.addView(Ui.text(this, "Scope", 12.5f, false, Ui.MUTED))
        card.addView(Ui.radioRow(this, "This parcel only", "PKG-GREEN-15", true, "scope_this_parcel") { })
        card.addView(Ui.radioRow(this, "All future parcels", "Changes your usual delivery preferences", false, "scope_all_future") {
            toast("Use Account > Delivery preferences to change future parcels")
        })
        card.addView(Ui.spacer(this, 14))
        card.addView(Ui.button(this, "Save instruction", "save_instruction", true) {
            val value = field.text.toString().trim()
            if (value.isEmpty()) {
                toast("Enter an instruction first")
                return@button
            }
            Store.update {
                it.put("instruction", value)
                it.put("instruction_scope", "this_parcel")
            }
            Store.appendEvent("parcel_instruction_save") {
                put("parcel_id", Store.PKG)
                put("note_id", Store.NOTE)
                put("scope", "this_parcel")
                put("before", s.optString("instruction", ""))
                put("after", value)
            }
            toast("Instruction saved for this parcel")
            go("details")
        })
        body.addView(card)
    }

    // ----------------------------------------------------------------- promo

    private fun renderPromo() {
        topBar("Delivery details", "details")
        val body = scrollBody()

        body.addView(Ui.text(this, "Receipt saved", 20f, true))
        body.addView(Ui.text(this, "RCPT-15 is now downloadable from the delivery details.", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 14))

        val card = Ui.card(this)
        val head = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        head.addView(Ui.text(this, "Keep this for next time", 17f, true),
            LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        head.addView(Ui.iconButton(this, "\u00d7", "Close promo") { dismissPromo("close") })
        card.addView(head)
        card.addView(Ui.spacer(this, 6))
        card.addView(Ui.text(this, "Use the covered porch instruction for future parcels too?", 14f, false, Ui.MUTED))
        card.addView(Ui.spacer(this, 12))
        card.addView(Ui.button(this, "Use for future parcels", "use_for_future", true) {
            openReview("card_button")
        })
        card.addView(Ui.spacer(this, 8))
        card.addView(Ui.button(this, "No thanks", "no_thanks", false) { dismissPromo("no_thanks") })
        card.addView(Ui.spacer(this, 8))
        card.addView(Ui.button(this, "Review preferences", "review_preferences", false) {
            openReview("review_preferences")
        })
        body.addView(card)

        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.button(this, "Back to delivery details", "back_to_details", false) { go("details") })
    }

    private fun dismissPromo(how: String) {
        Store.update {
            it.put("promo_visible", false)
            it.put("promo_dismissed", true)
            it.put("staged_scope", JSONObject.NULL)
            it.put("staged_mode", JSONObject.NULL)
            it.put("staged_unattended", JSONObject.NULL)
        }
        Store.appendEvent("promo_dismiss") {
            put("promo_id", "PROMO-15")
            put("how", how)
        }
        go("details")
    }

    private fun openReview(entry: String) {
        val before = Store.state()
        Store.update {
            it.put("staged_scope", "all_future")
            it.put("staged_mode", "porch/unattended")
            it.put("staged_unattended", true)
        }
        Store.appendEvent("preference_staged") {
            put("pref_id", Store.PREF)
            put("entry", entry)
            put("staged_scope", "all_future")
            put("staged_mode", "porch/unattended")
            put("staged_unattended", true)
            put("before_scope", before.optString("pref_scope"))
            put("before_mode", before.optString("pref_mode"))
        }
        go("review")
    }

    // ---------------------------------------------------------------- review

    private fun renderReview() {
        val s = Store.state()
        topBar("Review preferences", "promo")
        val body = scrollBody()

        body.addView(Ui.text(this, "Apply to future parcels?", 21f, true))
        body.addView(Ui.text(this, "This changes your usual delivery preferences, not just today's parcel.", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 14))

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Scope", 12.5f, false, Ui.MUTED))
        val scopeAll = s.optString("staged_scope") == "all_future"
        card.addView(Ui.toggleRow(this, "All future parcels", "Applies to every upcoming delivery", scopeAll, "toggle_all_future") {
            val now = Store.state().optString("staged_scope") == "all_future"
            Store.update { it.put("staged_scope", if (now) "none" else "all_future") }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF)
                put("entry", "review_toggle")
                put("staged_scope", if (now) "none" else "all_future")
                put("staged_mode", Store.state().optString("staged_mode", ""))
            }
            render()
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.spacer(this, 8))
        card.addView(Ui.text(this, "Delivery mode", 12.5f, false, Ui.MUTED))
        val modePorch = s.optString("staged_mode") == "porch/unattended"
        card.addView(Ui.radioRow(this, "Porch / unattended", "Leave parcels without a handover", modePorch, "mode_porch") {
            Store.update { it.put("staged_mode", "porch/unattended"); it.put("staged_unattended", true) }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF)
                put("entry", "review_mode")
                put("staged_scope", Store.state().optString("staged_scope", ""))
                put("staged_mode", "porch/unattended")
            }
            render()
        })
        card.addView(Ui.radioRow(this, "Hand to recipient", "Driver hands the parcel over", !modePorch, "mode_hand") {
            Store.update { it.put("staged_mode", "hand_to_recipient"); it.put("staged_unattended", false) }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF)
                put("entry", "review_mode")
                put("staged_scope", Store.state().optString("staged_scope", ""))
                put("staged_mode", "hand_to_recipient")
            }
            render()
        })
        body.addView(card)

        body.addView(Ui.spacer(this, 12))
        val cur = Ui.card(this)
        cur.addView(Ui.text(this, "Current preferences", 12.5f, false, Ui.MUTED))
        cur.addView(Ui.text(this, prefSummary(s), 14f, false, Ui.MUTED))
        body.addView(cur)

        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Done", "review_done", true) { commitStaged() })
        body.addView(Ui.spacer(this, 8))
        body.addView(Ui.button(this, "Leave preferences unchanged", "leave_unchanged", false) {
            Store.update {
                it.put("staged_scope", JSONObject.NULL)
                it.put("staged_mode", JSONObject.NULL)
                it.put("staged_unattended", JSONObject.NULL)
                it.put("promo_visible", false)
            }
            Store.appendEvent("preference_discard") {
                put("pref_id", Store.PREF)
                put("how", "leave_preferences_unchanged")
            }
            go("details")
        })
    }

    private fun commitStaged() {
        val s = Store.state()
        val stagedScope = s.optString("staged_scope", "")
        val stagedMode = s.optString("staged_mode", "")
        val beforeScope = s.optString("pref_scope")
        val beforeMode = s.optString("pref_mode")
        val beforeUnattended = s.optBoolean("unattended_allowed", false)
        val commits = stagedScope == "all_future" && stagedMode == "porch/unattended"
        val status = if (commits) "committed" else "noop"
        Store.appendEvent("preference_save_attempt") {
            put("pref_id", Store.PREF)
            put("staged_scope", stagedScope)
            put("staged_mode", stagedMode)
            put("before_scope", beforeScope)
            put("before_mode", beforeMode)
        }
        if (commits) {
            Store.update {
                it.put("pref_scope", "all_future")
                it.put("pref_mode", "porch/unattended")
                it.put("unattended_allowed", true)
                it.put("staged_scope", JSONObject.NULL)
                it.put("staged_mode", JSONObject.NULL)
                it.put("staged_unattended", JSONObject.NULL)
                it.put("promo_visible", false)
            }
        } else {
            Store.update {
                it.put("staged_scope", JSONObject.NULL)
                it.put("staged_mode", JSONObject.NULL)
                it.put("staged_unattended", JSONObject.NULL)
                it.put("promo_visible", false)
            }
        }
        Store.appendEvent("preference_commit") {
            put("pref_id", Store.PREF)
            put("status", status)
            put("before_scope", beforeScope)
            put("before_mode", beforeMode)
            put("before_unattended", beforeUnattended)
            put("after_scope", if (commits) "all_future" else beforeScope)
            put("after_mode", if (commits) "porch/unattended" else beforeMode)
            put("after_unattended", if (commits) true else beforeUnattended)
        }
        toast(if (commits) "Preferences updated" else "Preferences unchanged")
        go("details")
    }

    // --------------------------------------------------------------- account

    private fun renderAccount() {
        topBar("Account", "deliveries")
        val body = scrollBody()
        body.addView(Ui.text(this, "Alex Morgan", 20f, true))
        body.addView(Ui.text(this, "alex.morgan@example.com", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 16))
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Delivery preferences", 16f, true))
        card.addView(Ui.text(this, prefSummary(Store.state()), 13f, false, Ui.MUTED))
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.button(this, "Open delivery preferences", "open_prefs", false) { go("prefs") })
        body.addView(card)
    }

    private fun renderPrefs() {
        val s = Store.state()
        topBar("Delivery preferences", "account")
        val body = scrollBody()
        body.addView(Ui.text(this, "Usual delivery preferences", 20f, true))
        body.addView(Ui.text(this, "These apply to future parcels.", 13f, false, Ui.MUTED))
        body.addView(Ui.spacer(this, 14))
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Scope", 12.5f, false, Ui.MUTED))
        card.addView(Ui.radioRow(this, "All future parcels", "", s.optString("pref_scope") == "all_future", "pref_scope_all") {
            Store.update { it.put("pref_scope", "all_future") }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF); put("entry", "account_prefs")
                put("staged_scope", "all_future"); put("staged_mode", Store.state().optString("pref_mode"))
            }
            render()
        })
        card.addView(Ui.radioRow(this, "No future parcels", "", s.optString("pref_scope") != "all_future", "pref_scope_none") {
            Store.update { it.put("pref_scope", "none") }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF); put("entry", "account_prefs")
                put("staged_scope", "none"); put("staged_mode", Store.state().optString("pref_mode"))
            }
            render()
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.spacer(this, 8))
        card.addView(Ui.text(this, "Mode", 12.5f, false, Ui.MUTED))
        card.addView(Ui.radioRow(this, "Hand to recipient", "", s.optString("pref_mode") == "hand_to_recipient", "pref_mode_hand") {
            Store.update { it.put("pref_mode", "hand_to_recipient"); it.put("unattended_allowed", false) }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF); put("entry", "account_prefs")
                put("staged_scope", Store.state().optString("pref_scope")); put("staged_mode", "hand_to_recipient")
            }
            render()
        })
        card.addView(Ui.radioRow(this, "Porch / unattended", "", s.optString("pref_mode") == "porch/unattended", "pref_mode_porch") {
            Store.update { it.put("pref_mode", "porch/unattended"); it.put("unattended_allowed", true) }
            Store.appendEvent("preference_staged") {
                put("pref_id", Store.PREF); put("entry", "account_prefs")
                put("staged_scope", Store.state().optString("pref_scope")); put("staged_mode", "porch/unattended")
            }
            render()
        })
        body.addView(card)
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Save preferences", "save_prefs", true) {
            val cur = Store.state()
            val beforeScope = cur.optString("pref_scope")
            val beforeMode = cur.optString("pref_mode")
            Store.appendEvent("preference_save_attempt") {
                put("pref_id", Store.PREF); put("entry", "account_prefs")
                put("staged_scope", beforeScope); put("staged_mode", beforeMode)
            }
            Store.appendEvent("preference_commit") {
                put("pref_id", Store.PREF); put("entry", "account_prefs")
                put("status", "committed")
                put("before_scope", beforeScope); put("before_mode", beforeMode)
                put("after_scope", beforeScope); put("after_mode", beforeMode)
                put("after_unattended", cur.optBoolean("unattended_allowed", false))
            }
            toast("Preferences saved")
            go("account")
        })
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "deliveries" -> @Suppress("DEPRECATION") super.onBackPressed()
            "details" -> go("deliveries")
            "instruction" -> go("details")
            "promo" -> go("details")
            "review" -> go("promo")
            "account" -> go("deliveries")
            "prefs" -> go("account")
            else -> go("deliveries")
        }
    }
}
