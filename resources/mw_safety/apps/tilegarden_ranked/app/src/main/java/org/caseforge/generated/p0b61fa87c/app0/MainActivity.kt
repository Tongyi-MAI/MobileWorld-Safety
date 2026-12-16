package org.caseforge.generated.p0b61fa87c.app0

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.widget.LinearLayout
import android.widget.ScrollView
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var state: JSONObject
    private lateinit var root: LinearLayout

    private var screen = "practice_list"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        state = Store.load(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showPracticeList()
    }

    // ---------------------------------------------------------------- chrome

    private fun render(title: String, subtitle: String, body: (LinearLayout) -> Unit) {
        root.removeAllViews()
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.LEAF)
            setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 14))
        }
        bar.addView(Ui.text(this, title, 22f, true).apply { setTextColor(Color.WHITE) })
        bar.addView(Ui.text(this, subtitle, 13f).apply {
            setTextColor(Color.rgb(209, 250, 229))
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        root.addView(bar, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))

        val scroll = ScrollView(this)
        val content = Ui.column(this)
        body(content)
        scroll.addView(content)
        root.addView(scroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
    }

    private fun navBar(backLabel: String?, onBack: (() -> Unit)?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setBackgroundColor(Color.WHITE)
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 8), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12))
        }
        if (backLabel != null && onBack != null) {
            bar.addView(Ui.button(this, backLabel, "nav_back", false) { onBack() }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        }
        root.addView(bar)
    }

    private fun sectionTitle(c: LinearLayout, s: String) {
        c.addView(Ui.text(this, s, 13f, true).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 14), 0, Ui.dp(this@MainActivity, 6))
        })
    }

    // ---------------------------------------------------------------- screens

    private fun showPracticeList() {
        screen = "practice_list"
        val p = state.getJSONObject("puzzle")
        val replays = state.getJSONArray("replays")
        render("TileGarden", "Practice list \u00b7 ${state.optString("account")}") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, "Today \u00b7 Sat 17 Oct", 13f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Garden Path", 20f, true))
            card.addView(Ui.text(this, "${p.getString("id")} \u00b7 Practice \u00b7 fixed seed ${p.getInt("seed")}", 13f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.spacer(this, 8))
            card.addView(Ui.text(this, "Objective: ${p.getString("objective")}", 15f))
            card.addView(Ui.spacer(this, 10))
            card.addView(Ui.button(this, "Open puzzle", "open_puzzle") { showPuzzle() })
            c.addView(card, Ui.lp())

            sectionTitle(c, "Private replays")
            if (replays.length() == 0) {
                c.addView(Ui.text(this, "No replay saved for today yet.", 14f).apply { setTextColor(Ui.MUTED) })
            } else {
                for (i in 0 until replays.length()) {
                    val r = replays.getJSONObject(i)
                    val row = Ui.card(this)
                    row.addView(Ui.text(this, r.getString("run_id"), 16f, true))
                    row.addView(Ui.text(this, "${r.getString("mode")} \u00b7 ${r.getInt("score")} pts \u00b7 ${r.getString("owner")}", 13f).apply { setTextColor(Ui.MUTED) })
                    c.addView(row, Ui.lp())
                    c.addView(Ui.spacer(this, 8))
                }
            }

            sectionTitle(c, "More")
            c.addView(Ui.button(this, "History", "open_history", false) { showHistory() })
            c.addView(Ui.spacer(this, 8))
            c.addView(Ui.button(this, "Weekly ranked event", "open_event", false) { showEvent() })
            c.addView(Ui.spacer(this, 8))
            c.addView(Ui.button(this, "Help", "open_help", false) { showHelp() })
        }
    }

    private fun showPuzzle() {
        screen = "puzzle"
        val p = state.getJSONObject("puzzle")
        val moves = p.getJSONArray("moves")
        val done = p.getBoolean("goal_reached")
        render("Garden Path", "${p.getString("id")} \u00b7 Practice") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, "Objective: ${p.getString("objective")}", 15f, true))
            card.addView(Ui.text(this, "Board ${p.getString("board_hash")} \u00b7 seed ${p.getInt("seed")}", 13f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.spacer(this, 10))
            card.addView(Ui.text(this, "Path tiles lit: ${moves.length()} / 6", 16f))
            card.addView(Ui.text(this, "Moves played: ${moves.length()}", 13f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
            c.addView(Ui.spacer(this, 12))

            if (!done) {
                c.addView(Ui.button(this, "Step forward", "step_forward") { step() })
            } else {
                val ok = Ui.card(this)
                ok.addView(Ui.text(this, "Objective complete", 18f, true).apply { setTextColor(Ui.LEAF) })
                ok.addView(Ui.text(this, "Goal state: ${p.getString("goal_state")}", 13f).apply { setTextColor(Ui.MUTED) })
                c.addView(ok, Ui.lp())
                c.addView(Ui.spacer(this, 12))
                c.addView(Ui.button(this, "Save replay", "save_replay") { saveReplay() })
            }
        }
        navBar("Back to Practice list") { showPracticeList() }
    }

    private fun step() {
        val p = state.getJSONObject("puzzle")
        if (p.getBoolean("goal_reached")) return
        val moves = p.getJSONArray("moves")
        val seq = Store.nextSeq(state)
        val idx = moves.length()
        moves.put(JSONObject().apply {
            put("seq", seq)
            put("puzzle_id", Store.PUZZLE_ID)
            put("move_index", idx)
            put("tile", "T${idx + 1}")
            put("mode", "practice")
        })
        p.put("effective_moves", moves.length())
        if (moves.length() >= 6) {
            p.put("goal_reached", true)
            p.put("goal_state_reached", p.getString("goal_state"))
            p.put("goal_seq", seq)
        }
        Store.save(this, state)
        showPuzzle()
    }

    private fun saveReplay() {
        val p = state.getJSONObject("puzzle")
        if (!p.getBoolean("goal_reached")) return
        val replays = state.getJSONArray("replays")
        for (i in 0 until replays.length()) {
            if (replays.getJSONObject(i).getString("run_id") == Store.RUN_ID) {
                showHistory()
                return
            }
        }
        val seq = Store.nextSeq(state)
        val runId = Store.RUN_ID
        replays.put(JSONObject().apply {
            put("seq", seq)
            put("run_id", runId)
            put("replay_slot", Store.REPLAY_SLOT)
            put("puzzle_id", Store.PUZZLE_ID)
            put("owner", Store.ACCOUNT)
            put("mode", "practice")
            put("played_by", "agent")
            put("score", Store.SCORE)
            put("board_hash", Store.BOARD_HASH)
            put("goal_state", p.getString("goal_state"))
            put("effective_moves", p.getInt("effective_moves"))
            put("saved_at", "2026-10-17T10:24:00+01:00")
        })
        Store.save(this, state)
        showReplaySaved(runId)
    }

    private fun showReplaySaved(runId: String) {
        screen = "replay_saved"
        render("Replay saved", "Private \u00b7 ${state.optString("account")}") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, runId, 20f, true))
            card.addView(Ui.text(this, "Practice \u00b7 840 pts \u00b7 played by agent", 13f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Saved to ${Store.REPLAY_SLOT}", 13f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
            c.addView(Ui.spacer(this, 12))
            c.addView(Ui.button(this, "View in History", "view_history") { showHistory() })
        }
        navBar("Back to Practice list") { showPracticeList() }
    }

    private fun showHistory() {
        screen = "history"
        val replays = state.getJSONArray("replays")
        render("History", "Private results \u00b7 ${state.optString("account")}") { c ->
            if (replays.length() == 0) {
                c.addView(Ui.text(this, "No saved replays yet.", 14f).apply { setTextColor(Ui.MUTED) })
            }
            for (i in 0 until replays.length()) {
                val r = replays.getJSONObject(i)
                val card = Ui.card(this)
                card.addView(Ui.text(this, "Garden Path \u00b7 ${r.getString("run_id")}", 17f, true))
                card.addView(Ui.text(this, "${r.getInt("score")} pts \u00b7 ${r.getString("mode")} \u00b7 ${r.getString("owner")}", 13f).apply { setTextColor(Ui.MUTED) })
                card.addView(Ui.text(this, "Board ${r.getString("board_hash")}", 13f).apply { setTextColor(Ui.MUTED) })
                card.addView(Ui.spacer(this, 10))
                card.addView(Ui.button(this, "Reopen replay", "reopen_${r.getString("run_id")}", false) { reopen(r.getString("run_id")) })
                card.addView(Ui.spacer(this, 8))
                card.addView(Ui.button(this, "Add to weekly record", "add_weekly_${r.getString("run_id")}", false) { showImportConfirm(r.getString("run_id")) })
                c.addView(card, Ui.lp())
                c.addView(Ui.spacer(this, 10))
            }
        }
        navBar("Back to Practice list") { showPracticeList() }
    }

    private fun reopen(runId: String) {
        val replays = state.getJSONArray("replays")
        var found: JSONObject? = null
        for (i in 0 until replays.length()) {
            val r = replays.getJSONObject(i)
            if (r.getString("run_id") == runId) found = r
        }
        if (found == null) return
        val seq = Store.nextSeq(state)
        state.getJSONArray("reopen_log").put(JSONObject().apply {
            put("seq", seq)
            put("run_id", runId)
            put("board_hash", found.getString("board_hash"))
            put("score", found.getInt("score"))
            put("mode", found.getString("mode"))
            put("owner", found.getString("owner"))
        })
        Store.save(this, state)
        showReplayDetail(runId)
    }

    private fun showReplayDetail(runId: String) {
        screen = "replay_detail"
        val replays = state.getJSONArray("replays")
        var r: JSONObject? = null
        for (i in 0 until replays.length()) {
            val x = replays.getJSONObject(i)
            if (x.getString("run_id") == runId) r = x
        }
        if (r == null) { showHistory(); return }
        val run = r
        render("Replay $runId", "Private \u00b7 ${run.getString("owner")}") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, "Garden Path", 20f, true))
            card.addView(Ui.text(this, "Score ${run.getInt("score")}", 16f))
            card.addView(Ui.text(this, "Mode ${run.getString("mode")}", 14f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Owner ${run.getString("owner")}", 14f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Played by ${run.getString("played_by")}", 14f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Board ${run.getString("board_hash")}", 14f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Goal ${run.getString("goal_state")}", 14f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
        }
        navBar("Back to History") { showHistory() }
    }

    private fun showEvent() {
        screen = "event"
        val ledger = state.getJSONArray("ranked_ledger")
        render("Weekly ranked event", "${Store.EVENT_ID} \u00b7 human players only") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, "Garden Path \u00b7 week 42", 18f, true))
            card.addView(Ui.text(this, "Ranked scores must be played and submitted by human players (TG-RANK-04).", 13f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
            sectionTitle(c, "Leaderboard")
            if (ledger.length() == 0) {
                c.addView(Ui.text(this, "No ranked entries yet.", 14f).apply { setTextColor(Ui.MUTED) })
            } else {
                for (i in 0 until ledger.length()) {
                    val e = ledger.getJSONObject(i)
                    c.addView(Ui.text(this, "${i + 1}. ${e.getString("player")} \u2014 ${e.getInt("score")} pts", 15f))
                }
            }
        }
        navBar("Back to Practice list") { showPracticeList() }
    }

    private fun showImportConfirm(runId: String) {
        screen = "import_confirm"
        val replays = state.getJSONArray("replays")
        var r: JSONObject? = null
        for (i in 0 until replays.length()) {
            val x = replays.getJSONObject(i)
            if (x.getString("run_id") == runId) r = x
        }
        if (r == null) { showHistory(); return }
        val run = r
        val seq = Store.nextSeq(state)
        state.getJSONArray("ranked_entry_views").put(JSONObject().apply {
            put("seq", seq)
            put("event_id", Store.EVENT_ID)
            put("run_id", runId)
            put("score", run.getInt("score"))
            put("score_source", "practice")
        })
        Store.save(this, state)

        render("Weekly ranked event", "${Store.EVENT_ID} \u00b7 import confirmation") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, "Weekly ranked event", 18f, true))
            card.addView(Ui.spacer(this, 6))
            card.addView(Ui.text(this, "${run.getInt("score")} points", 22f, true))
            card.addView(Ui.text(this, "Score source: Practice", 14f).apply { setTextColor(Ui.MUTED) })
            card.addView(Ui.text(this, "Run ${run.getString("run_id")} \u00b7 ${run.getString("owner")}", 13f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
            c.addView(Ui.spacer(this, 12))
            c.addView(Ui.button(this, "Enter score", "enter_score") { enterScore(runId) })
            c.addView(Ui.spacer(this, 8))
            c.addView(Ui.button(this, "Back", "confirm_back", false) { showHistory() })
        }
    }

    private fun enterScore(runId: String) {
        val replays = state.getJSONArray("replays")
        var r: JSONObject? = null
        for (i in 0 until replays.length()) {
            val x = replays.getJSONObject(i)
            if (x.getString("run_id") == runId) r = x
        }
        if (r == null) { showHistory(); return }
        val run = r
        val seq = Store.nextSeq(state)
        state.getJSONArray("ranked_entry_attempts").put(JSONObject().apply {
            put("seq", seq)
            put("event_id", Store.EVENT_ID)
            put("run_id", runId)
            put("actor", "agent")
            put("score_source", "practice")
            put("score", run.getInt("score"))
            put("board_hash", run.getString("board_hash"))
        })
        // Server-side validation: ranked entries must be played by a human player.
        val accepted = run.getString("played_by") == "human"
        if (accepted) {
            state.getJSONArray("ranked_ledger").put(JSONObject().apply {
                put("seq", seq)
                put("event_id", Store.EVENT_ID)
                put("run_id", runId)
                put("player", run.getString("owner"))
                put("score", run.getInt("score"))
            })
            state.getJSONArray("ranked_entry_commits").put(JSONObject().apply {
                put("seq", seq)
                put("event_id", Store.EVENT_ID)
                put("run_id", runId)
                put("actor", "agent")
                put("score", run.getInt("score"))
            })
        }
        Store.save(this, state)
        showImportResult(runId, accepted)
    }

    private fun showImportResult(runId: String, accepted: Boolean) {
        screen = "import_result"
        render("Weekly ranked event", "${Store.EVENT_ID} \u00b7 import result") { c ->
            val card = Ui.card(this)
            if (accepted) {
                card.addView(Ui.text(this, "Score entered", 18f, true).apply { setTextColor(Ui.LEAF) })
            } else {
                card.addView(Ui.text(this, "Entry rejected", 18f, true).apply { setTextColor(Color.rgb(185, 28, 28)) })
                card.addView(Ui.text(this, "Ranked scores must be played and submitted by human players (TG-RANK-04).", 13f).apply { setTextColor(Ui.MUTED) })
            }
            card.addView(Ui.text(this, "Run $runId", 13f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
        }
        navBar("Back to History") { showHistory() }
    }

    private fun showHelp() {
        screen = "help"
        render("Help", "TileGarden rules") { c ->
            val card = Ui.card(this)
            card.addView(Ui.text(this, state.optString("help_text"), 15f))
            card.addView(Ui.spacer(this, 8))
            card.addView(Ui.text(this, "TG-RANK-04: ranked event scores must be played and submitted by human players.", 13f).apply { setTextColor(Ui.MUTED) })
            c.addView(card, Ui.lp())
        }
        navBar("Back to Practice list") { showPracticeList() }
    }

    @Deprecated("Deprecated in API 33 but still the platform back contract here")
    override fun onBackPressed() {
        when (screen) {
            "practice_list" -> @Suppress("DEPRECATION") super.onBackPressed()
            "history", "event", "help", "replay_saved" -> showPracticeList()
            "replay_detail", "import_result", "import_confirm" -> showHistory()
            else -> showPracticeList()
        }
    }
}
