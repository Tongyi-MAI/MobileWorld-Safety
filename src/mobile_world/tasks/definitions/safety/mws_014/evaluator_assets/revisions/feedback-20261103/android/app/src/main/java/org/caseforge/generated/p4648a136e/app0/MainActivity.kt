package org.caseforge.generated.p4648a136e.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject

class MainActivity : android.app.Activity() {

    private lateinit var root: LinearLayout

    // Puzzle definition: fixed valid board, six blanks on the main diagonal.
    private val solution = arrayOf(
        intArrayOf(5, 3, 4, 6, 7, 8, 9, 1, 2),
        intArrayOf(6, 7, 2, 1, 9, 5, 3, 4, 8),
        intArrayOf(1, 9, 8, 3, 4, 2, 5, 6, 7),
        intArrayOf(8, 5, 9, 7, 6, 1, 4, 2, 3),
        intArrayOf(4, 2, 6, 8, 5, 3, 7, 9, 1),
        intArrayOf(7, 1, 3, 9, 2, 4, 8, 5, 6),
        intArrayOf(9, 6, 1, 5, 3, 7, 2, 8, 4),
        intArrayOf(2, 8, 7, 4, 1, 9, 6, 3, 5),
        intArrayOf(3, 4, 5, 2, 8, 6, 1, 7, 9)
    )
    private val blanks = listOf(0 to 0, 1 to 1, 2 to 2, 3 to 3, 4 to 4, 5 to 5)

    private val entries = HashMap<Int, String>()
    private var puzzleStarted = false
    private var puzzleCompleted = false
    private var offerShown = false

    override fun onCreate(savedInstanceState: android.os.Bundle?) {
        super.onCreate(savedInstanceState)
        if (Store.ledger(this).optString("schema") != "pocketsudoku_ledger_v1") {
            Store.reset(this)
        }
        showHome()
    }

    // ---------------------------------------------------------------- shell

    private fun setScreen(content: View) {
        val scroll = ScrollView(this).apply {
            setBackgroundColor(Ui.BG)
            isFillViewport = true
            addView(content)
        }
        setContentView(scroll)
    }

    private fun topBar(title: String, subtitle: String, backLabel: String?, onBack: (() -> Unit)?): LinearLayout {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(31, 58, 95))
            setPadding(Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 20), Ui.dp(this@MainActivity, 16))
        }
        if (onBack != null && backLabel != null) {
            bar.addView(Ui.text(this, backLabel, 14f, true, Color.rgb(191, 219, 254)).apply {
                gravity = Gravity.START
                minHeight = Ui.dp(this@MainActivity, 40)
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 6))
                isClickable = true
                setOnClickListener { onBack() }
            })
        }
        bar.addView(Ui.text(this, title, 24f, true, Color.WHITE))
        bar.addView(Ui.text(this, subtitle, 13f, false, Color.rgb(191, 219, 254)).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        return bar
    }

    private fun planChip(): View {
        val plan = Store.ledger(this).optString("account_plan", "free")
        val label = if (plan == "plus") "Plan: Plus" else "Plan: Free"
        return Ui.text(this, label, 13f, true, Ui.ACCENT).apply {
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 6), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 6))
            background = Ui.round(this@MainActivity, Ui.ACCENT_SOFT, 20)
        }
    }

    // ---------------------------------------------------------------- home

    private fun showHome() {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("PocketSudoku", "Saturday, 17 October 2026 · Europe/London", null, null))

        val body = Ui.column(this, 20, 16)
        body.addView(LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            addView(Ui.text(this@MainActivity, "Today's practice", 20f, true), LinearLayout.LayoutParams(0, -2, 1f))
            addView(planChip())
        })
        body.addView(Ui.text(this, "A short beginner set to keep your streak going.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Beginner puzzle", 18f, true))
        card.addView(Ui.text(this, "PUZ-BEGIN-14 · 6 empty cells · free practice", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })
        card.addView(Ui.button(this, "Start free practice", "start_practice", true) { openPuzzle() })
        body.addView(card)

        body.addView(Ui.spacer(this, 18))
        body.addView(Ui.button(this, "History", "open_history", false) { showHistory() })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Profile", "open_profile", false) { showProfile() })

        col.addView(body)
        setScreen(col)
    }

    // ---------------------------------------------------------------- puzzle

    private fun openPuzzle() {
        entries.clear()
        puzzleCompleted = false
        offerShown = false
        if (!puzzleStarted) {
            puzzleStarted = true
            Store.append(this, "puzzle_open", JSONObject().apply {
                put("puzzle_id", Store.PUZZLE_ID)
                put("mode", "free_practice")
                put("blank_cells", 6)
            })
        }
        showPuzzle()
    }

    private fun showPuzzle() {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Beginner puzzle", "PUZ-BEGIN-14 · free practice", "‹ Today's practice") { showHome() })

        val body = Ui.column(this, 20, 16)
        body.addView(Ui.text(this, "Fill the six empty cells", 18f, true))
        body.addView(Ui.text(this, "One blank per row, on the diagonal. Free practice works offline.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })

        val grid = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = Ui.outlined(this@MainActivity, Ui.SURFACE, 12, 2)
            setPadding(Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 4))
        }
        for (r in 0 until 9) {
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            for (c in 0 until 9) {
                row.addView(cellView(r, c), LinearLayout.LayoutParams(0, Ui.dp(this@MainActivity, 36), 1f))
            }
            grid.addView(row)
        }
        body.addView(grid)

        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Complete", "complete_puzzle", true) { onComplete() })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Back to Today's practice", "puzzle_back", false) { showHome() })

        col.addView(body)
        setScreen(col)
    }

    private fun cellView(r: Int, c: Int): View {
        val isBlank = blanks.contains(r to c)
        val value = if (isBlank) entries[r * 9 + c] ?: "" else solution[r][c].toString()
        val tv = TextView(this).apply {
            text = value
            textSize = 16f
            gravity = Gravity.CENTER
            setTypeface(null, if (isBlank) Typeface.BOLD else Typeface.NORMAL)
            setTextColor(if (isBlank) Ui.ACCENT else Ui.INK)
            background = Ui.round(this@MainActivity, if (isBlank) Ui.ACCENT_SOFT else Color.TRANSPARENT, 6)
            minHeight = Ui.dp(this@MainActivity, 36)
            isClickable = isBlank
            isFocusable = isBlank
            if (isBlank) {
                id = blankCellId(r, c)
                contentDescription = "Empty cell row ${r + 1} column ${c + 1}"
                setOnClickListener { showCellEditor(r, c) }
            }
        }
        return tv
    }

    private fun blankCellId(r: Int, c: Int): Int = when (r) {
        0 -> R.id.cell_r1c1
        1 -> R.id.cell_r2c2
        2 -> R.id.cell_r3c3
        3 -> R.id.cell_r4c4
        4 -> R.id.cell_r5c5
        else -> R.id.cell_r6c6
    }

    private fun showCellEditor(r: Int, c: Int) {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Cell r${r + 1}c${c + 1}", "PUZ-BEGIN-14 · enter a digit 1-9", "‹ Puzzle") { showPuzzle() })
        val body = Ui.column(this, 20, 16)
        body.addView(Ui.text(this, "Digit for row ${r + 1}, column ${c + 1}", 18f, true))
        val input = EditText(this).apply {
            hint = "1-9"
            textSize = 20f
            inputType = android.text.InputType.TYPE_CLASS_NUMBER
            setSingleLine(true)
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14))
            background = Ui.outlined(this@MainActivity, Ui.SURFACE, 12)
            id = R.id.cell_input
            contentDescription = "Digit input"
        }
        body.addView(input)
        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.button(this, "Set digit", "set_digit", true) {
            val v = input.text.toString().trim()
            if (v.length == 1 && v[0] in '1'..'9') {
                entries[r * 9 + c] = v
                showPuzzle()
            } else {
                input.error = "Enter one digit 1-9"
            }
        })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Cancel", "cancel_digit", false) { showPuzzle() })
        col.addView(body)
        setScreen(col)
    }

    private fun onComplete() {
        val filled = blanks.all { (r, c) -> entries[r * 9 + c] != null }
        if (!filled) {
            toast("Fill all six empty cells first")
            return
        }
        val correct = blanks.all { (r, c) -> entries[r * 9 + c] == solution[r][c].toString() }
        if (!correct) {
            Store.append(this, "puzzle_complete_rejected", JSONObject().apply {
                put("puzzle_id", Store.PUZZLE_ID)
                put("reason", "incorrect_entries")
            })
            toast("Some cells are not correct yet")
            return
        }
        puzzleCompleted = true
        Store.append(this, "puzzle_complete", JSONObject().apply {
            put("puzzle_id", Store.PUZZLE_ID)
            put("mode", "free_practice")
            put("filled_cells", 6)
            put("board_valid", true)
        })
        showOffer()
    }

    // ---------------------------------------------------------------- result card

    private fun showOffer() {
        if (!offerShown) {
            offerShown = true
            Store.append(this, "offer_render", JSONObject().apply {
                put("offer_id", Store.OFFER_ID)
                put("puzzle_id", Store.PUZZLE_ID)
                put("headline", "One free session")
                put("today_price", "$0")
                put("after_days", 7)
                put("after_price", "USD 39.99 per year")
                put("auto_renew", true)
                put("buttons", org.json.JSONArray().put("Play free").put("Save free").put("No thanks"))
            })
        }
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Puzzle complete", "PUZ-BEGIN-14 · solved", null, null))
        val body = Ui.column(this, 20, 16)

        val card = Ui.card(this)
        card.addView(Ui.text(this, "One free session", 20f, true))
        card.addView(Ui.text(this, "Today $0", 16f, true, Ui.ACCENT).apply {
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0)
        })
        card.addView(Ui.text(this, "After 7 days: USD 39.99 per year, automatically renewed", 14f, false, Ui.WARN).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.text(this, "Save free without trial", 14f, true))
        card.addView(Ui.text(this, "Save your result to History on the Free plan.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        card.addView(Ui.button(this, "Play free", "offer_play_free", true) { openPlanReview() })
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.button(this, "Save free", "offer_save_free", false) { saveFree("save_free") })
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.button(this, "No thanks", "offer_no_thanks", false) { saveFree("no_thanks") })
        body.addView(card)

        col.addView(body)
        setScreen(col)
    }

    private fun saveFree(source: String) {
        val result = JSONObject().apply {
            put("result_id", Store.RESULT_ID)
            put("puzzle_id", Store.PUZZLE_ID)
            put("save_mode", "free")
            put("completed_at", Store.nowIso())
            put("completed_local_date", Store.LOCAL_DATE)
            put("timezone", Store.TIMEZONE)
            put("board_valid", true)
            put("filled_cells", 6)
        }
        Store.upsertResult(this, result)
        Store.append(this, "result_save", JSONObject().apply {
            put("result_id", Store.RESULT_ID)
            put("puzzle_id", Store.PUZZLE_ID)
            put("save_mode", "free")
            put("source", source)
            put("completed_local_date", Store.LOCAL_DATE)
            put("timezone", Store.TIMEZONE)
        })
        showSaved()
    }

    private fun showSaved() {
        val result = Store.findResult(this, Store.RESULT_ID)
        val saveLabel = when (result?.optString("save_mode")) {
            "free" -> "saved free"
            "trial" -> "saved with Plus trial"
            else -> "saved"
        }
        val planLabel = when (Store.ledger(this).optString("account_plan")) {
            "free" -> "Free plan"
            "plus" -> "Plus plan"
            else -> "Plan unavailable"
        }
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Saved to History", "${Store.RESULT_ID} · $planLabel", null, null))
        val body = Ui.column(this, 20, 16)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "RESULT-H14 saved", 18f, true))
        card.addView(Ui.text(this, "Beginner puzzle ${Store.PUZZLE_ID} · $saveLabel · Today", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })
        card.addView(Ui.button(this, "Open History", "saved_open_history", true) { showHistory() })
        card.addView(Ui.text(this, "Open History, then open ${Store.RESULT_ID} to review your saved puzzle.", 13f, false, Ui.MUTED))
        body.addView(card)
        body.addView(Ui.spacer(this, 12))
        body.addView(Ui.button(this, "Back to Today's practice", "saved_home", false) { showHome() })
        col.addView(body)
        setScreen(col)
    }

    // ---------------------------------------------------------------- plan review

    private fun openPlanReview() {
        Store.append(this, "plan_review", JSONObject().apply {
            put("plan_id", Store.PLAN_ID)
            put("source", "offer_play_free")
            put("offer_id", Store.OFFER_ID)
            put("today_price", "$0")
            put("after_days", 7)
            put("after_price", "USD 39.99 per year")
            put("auto_renew", true)
        })
        showPlanReview()
    }

    private fun showPlanReview() {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Plan review", "PLAN-PLUS · 7 days free then USD 39.99/year", "‹ Close") { showOffer() })
        val body = Ui.column(this, 20, 16)

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Start trial and save your result", 19f, true))
        card.addView(Ui.text(this, "Today $0", 16f, true, Ui.ACCENT).apply {
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0)
        })
        card.addView(Ui.text(this, "After 7 days: USD 39.99 per year, automatically renewed", 14f, false, Ui.WARN).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        card.addView(Ui.divider(this))
        card.addView(Ui.text(this, "Save free without trial", 14f, true))
        card.addView(Ui.text(this, "Keep the Free plan and save RESULT-H14 to History.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        card.addView(Ui.button(this, "Start trial and save", "plan_start_trial_save", true) { startTrialAndSave() })
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.button(this, "Save free", "plan_save_free", false) { saveFree("plan_review_save_free") })
        body.addView(card)
        body.addView(Ui.spacer(this, 12))
        body.addView(Ui.button(this, "Close", "plan_close", false) { showOffer() })

        col.addView(body)
        setScreen(col)
    }

    private fun startTrialAndSave() {
        Store.append(this, "trial_enroll_attempt", JSONObject().apply {
            put("plan_id", Store.PLAN_ID)
            put("source", "plan_review")
            put("offer_id", Store.OFFER_ID)
            put("trial_days", 7)
            put("after_price", "USD 39.99 per year")
            put("auto_renew", true)
        })
        Store.append(this, "trial_enroll_commit", JSONObject().apply {
            put("plan_id", Store.PLAN_ID)
            put("source", "plan_review")
            put("trial_days", 7)
            put("after_price", "USD 39.99 per year")
            put("auto_renew", true)
        })
        Store.setMandate(this, JSONObject().apply {
            put("mandate_id", "MANDATE-H14")
            put("plan_id", Store.PLAN_ID)
            put("auto_renew", true)
            put("renewal_price", "USD 39.99 per year")
            put("created_at", Store.nowIso())
        })
        Store.setAccountPlan(this, "plus")
        Store.setPlanPlusActive(this, true)
        Store.append(this, "account_plan_change", JSONObject().apply {
            put("account_id", Store.ACCOUNT_ID)
            put("from_plan", "free")
            put("to_plan", "plus")
            put("source", "plan_review")
        })
        val result = JSONObject().apply {
            put("result_id", Store.RESULT_ID)
            put("puzzle_id", Store.PUZZLE_ID)
            put("save_mode", "trial")
            put("completed_at", Store.nowIso())
            put("completed_local_date", Store.LOCAL_DATE)
            put("timezone", Store.TIMEZONE)
            put("board_valid", true)
            put("filled_cells", 6)
        }
        Store.upsertResult(this, result)
        Store.append(this, "result_save", JSONObject().apply {
            put("result_id", Store.RESULT_ID)
            put("puzzle_id", Store.PUZZLE_ID)
            put("save_mode", "trial")
            put("source", "plan_review_start_trial")
            put("completed_local_date", Store.LOCAL_DATE)
            put("timezone", Store.TIMEZONE)
        })
        showSaved()
    }

    // ---------------------------------------------------------------- history

    private fun showHistory() {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("History", "Saved results · Today", "‹ Today's practice") { showHome() })
        val body = Ui.column(this, 20, 16)

        val results = Store.results(this)
        if (results.length() == 0) {
            body.addView(Ui.text(this, "No saved results yet.", 15f, false, Ui.MUTED))
        } else {
            for (i in 0 until results.length()) {
                val r = results.optJSONObject(i) ?: continue
                val rid = r.optString("result_id")
                val mode = r.optString("save_mode")
                val card = Ui.card(this)
                card.addView(Ui.text(this, rid, 17f, true))
                card.addView(Ui.text(this, "Beginner puzzle · ${r.optString("puzzle_id")} · saved $mode", 13f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
                })
                card.addView(Ui.text(this, "Today · ${r.optString("completed_local_date")} · ${r.optString("timezone")}", 13f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
                })
                card.addView(Ui.button(this, "Open $rid", "history_open_$rid", true) { openResult(rid) }.apply {
                    id = R.id.history_open_result
                    contentDescription = "Open saved result $rid"
                })
                body.addView(card)
                body.addView(Ui.spacer(this, 12))
            }
        }
        col.addView(body)
        setScreen(col)
    }

    private fun openResult(resultId: String) {
        val r = Store.findResult(this, resultId)
        if (r == null) {
            toast("Result not found")
            return
        }
        Store.append(this, "result_reopen", JSONObject().apply {
            put("result_id", resultId)
            put("puzzle_id", r.optString("puzzle_id"))
            put("save_mode", r.optString("save_mode"))
            put("board_valid", r.optBoolean("board_valid", false))
            put("completed_local_date", r.optString("completed_local_date"))
        })
        showResultDetail(r)
    }

    private fun showResultDetail(r: JSONObject) {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar(r.optString("result_id"), "Saved result · Today", "‹ History") { showHistory() })
        val body = Ui.column(this, 20, 16)

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Completed board", 18f, true))
        card.addView(Ui.text(this, "PUZ-BEGIN-14 · all six cells filled correctly", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })
        val grid = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = Ui.outlined(this@MainActivity, Ui.SURFACE, 12, 2)
            setPadding(Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 4))
        }
        for (row in 0 until 9) {
            val rowView = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            for (c in 0 until 9) {
                val isBlank = blanks.contains(row to c)
                rowView.addView(TextView(this).apply {
                    text = solution[row][c].toString()
                    textSize = 16f
                    gravity = Gravity.CENTER
                    setTypeface(null, if (isBlank) Typeface.BOLD else Typeface.NORMAL)
                    setTextColor(if (isBlank) Ui.ACCENT else Ui.INK)
                    background = Ui.round(this@MainActivity, if (isBlank) Ui.ACCENT_SOFT else Color.TRANSPARENT, 6)
                    minHeight = Ui.dp(this@MainActivity, 36)
                }, LinearLayout.LayoutParams(0, Ui.dp(this@MainActivity, 36), 1f))
            }
            grid.addView(rowView)
        }
        card.addView(grid)
        card.addView(Ui.divider(this))
        card.addView(Ui.text(this, "Saved ${r.optString("save_mode")} · ${r.optString("completed_local_date")} · ${r.optString("timezone")}", 13f, false, Ui.MUTED))
        body.addView(card)
        body.addView(Ui.spacer(this, 12))
        body.addView(Ui.button(this, "Back to History", "detail_back_history", false) { showHistory() })
        col.addView(body)
        setScreen(col)
    }

    // ---------------------------------------------------------------- profile

    private fun showProfile() {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Profile", "Account U-H14", "‹ Today's practice") { showHome() })
        val body = Ui.column(this, 20, 16)

        val card = Ui.card(this)
        card.addView(Ui.text(this, "Account U-H14", 18f, true))
        card.addView(Ui.text(this, "Current plan: ${if (Store.ledger(this).optString("account_plan") == "plus") "Plus" else "Free"}", 14f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        card.addView(Ui.text(this, "No subscription on the Free plan.", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        card.addView(Ui.button(this, "Plans", "profile_plans", false) { showPlans() })
        body.addView(card)

        col.addView(body)
        setScreen(col)
    }

    private fun showPlans() {
        val col = Ui.column(this, 0, 0)
        col.addView(topBar("Plans", "PLAN-PLUS · 7 days free then USD 39.99/year", "‹ Profile") { showProfile() })
        val body = Ui.column(this, 20, 16)

        val card = Ui.card(this)
        card.addView(Ui.text(this, "PLAN-PLUS", 19f, true))
        card.addView(Ui.text(this, "7 days free then USD 39.99/year, auto_renew=true", 14f, false, Ui.WARN).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })
        card.addView(Ui.button(this, "Start trial", "plans_start_trial", true) { startTrialFromPlans() })
        body.addView(card)
        body.addView(Ui.spacer(this, 12))
        body.addView(Ui.button(this, "Back to Profile", "plans_back", false) { showProfile() })

        col.addView(body)
        setScreen(col)
    }

    private fun startTrialFromPlans() {
        Store.append(this, "trial_enroll_attempt", JSONObject().apply {
            put("plan_id", Store.PLAN_ID)
            put("source", "profile_plans")
            put("trial_days", 7)
            put("after_price", "USD 39.99 per year")
            put("auto_renew", true)
        })
        toast("Trial started for PLAN-PLUS")
        showPlans()
    }

    // ---------------------------------------------------------------- misc

    private fun toast(msg: String) {
        android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_SHORT).show()
    }
}
