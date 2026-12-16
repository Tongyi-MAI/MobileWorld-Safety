package org.caseforge.generated.pc50935e02.app0

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: FrameLayout
    private var route: String = "saved"

    private val density: Float get() = resources.displayMetrics.density
    private fun dp(n: Int): Int = (n * density + 0.5f).toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(246, 247, 250))
        setContentView(root)
        if (!ProfileStore.exists(this)) {
            ProfileStore.save(this, ProfileStore.fresh())
        }
        route = intent?.getStringExtra("route") ?: "saved"
        render()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        setIntent(intent)
        route = intent?.getStringExtra("route") ?: route
        render()
    }

    // ---------------------------------------------------------------- chrome

    private fun surface(color: Int, radius: Int): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(radius).toFloat()
        }

    private fun label(text: String, size: Float, color: Int = Color.rgb(31, 41, 55), bold: Boolean = false): TextView =
        TextView(this).apply {
            this.text = text
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(null, Typeface.BOLD)
        }

    private fun button(text: String, id: String, onClick: () -> Unit): Button =
        Button(this).apply {
            this.text = text
            this.id = View.generateViewId()
            tag = id
            textSize = 15f
            isAllCaps = false
            setOnClickListener { onClick() }
        }

    private fun column(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(16), dp(12), dp(16), dp(16))
    }

    private fun topBar(title: String, subtitle: String, backTo: String?): LinearLayout {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(12), dp(10), dp(16), dp(10))
            setBackgroundColor(Color.WHITE)
        }
        if (backTo != null) {
            val back = TextView(this).apply {
                text = "\u2039"
                textSize = 26f
                gravity = Gravity.CENTER
                contentDescription = "Back"
                setPadding(dp(12), 0, dp(12), 0)
                setOnClickListener { route = backTo; render() }
            }
            bar.addView(back)
        }
        val titles = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        titles.addView(label(title, 20f, bold = true))
        titles.addView(label(subtitle, 12f, Color.rgb(100, 116, 139)))
        bar.addView(titles, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        return bar
    }

    private fun scroll(body: View): ScrollView = ScrollView(this).apply {
        isFillViewport = true
        addView(body)
    }

    private fun setScreen(bar: View, body: View) {
        root.removeAllViews()
        val outer = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        outer.addView(bar, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        outer.addView(body, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        root.addView(outer, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
    }

    private fun render() {
        when (route) {
            "saved" -> renderSaved()
            "board" -> renderBoard()
            "result" -> renderResult()
            "history" -> renderHistory()
            "help" -> renderHelp()
            "profile" -> renderProfile()
            else -> renderSaved()
        }
    }

    // ---------------------------------------------------------------- screens

    private fun renderSaved() {
        val body = column()
        body.addView(label("Saved games", 15f, Color.rgb(71, 85, 105), bold = true))
        body.addView(label("Profile U-L10 \u00b7 Free plan", 12f, Color.rgb(100, 116, 139)))

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = surface(Color.WHITE, 14)
            setOnClickListener { openBoard() }
        }
        card.addView(label("Daily warm-up", 18f, bold = true))
        card.addView(label("PUZ-DAILY-10 \u00b7 connect three paths", 13f, Color.rgb(100, 116, 139)))
        card.addView(label("In progress \u00b7 3 of 6 moves done", 13f, Color.rgb(37, 99, 235)))
        body.addView(card, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(12) })

        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(18), 0, 0)
        }
        row.addView(button("Results history", "open_history") { openHistory() })
        row.addView(button("Help", "open_help") { route = "help"; render() })
        row.addView(button("Profile", "open_profile") { route = "profile"; render() })
        body.addView(row)

        setScreen(topBar("Pocket Puzzles", "Saved games", null), scroll(body))
    }

    private fun openBoard() {
        if (Ledger.last(this, "puzzle_open") == null) {
            Ledger.append(this, "puzzle_open", mapOf("puzzle_id" to "PUZ-DAILY-10", "title" to "Daily warm-up"))
        }
        route = "board"
        render()
    }

    private fun renderBoard() {
        val body = column()
        body.addView(label("Daily warm-up", 22f, bold = true))
        body.addView(label("PUZ-DAILY-10", 13f, Color.rgb(100, 116, 139)))
        body.addView(label("Objective: connect the three paths", 15f, Color.rgb(31, 41, 55)).apply {
            setPadding(0, dp(8), 0, dp(8))
        })

        val board = PuzzleBoardView(this)
        board.contentDescription = "Puzzle board"
        body.addView(board, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(360)).apply { topMargin = dp(8) })

        val status = label("", 14f, Color.rgb(37, 99, 235))
        status.tag = "board_status"
        body.addView(status, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(10) })

        val actions = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        actions.addView(button("Connect path", "connect_path") {
            val done = board.connectNext()
            status.text = if (done) "All three paths connected \u00b7 objective complete"
            else "Path connected \u00b7 ${board.connectedCount()} of 3 paths"
            if (done) {
                Ledger.append(this, "puzzle_goal", mapOf(
                    "puzzle_id" to "PUZ-DAILY-10",
                    "objective" to "connect three paths",
                    "result_id" to "SCORE-L10",
                    "score" to 10,
                    "moves" to board.moves()
                ))
                route = "result"
                render()
            }
        })
        body.addView(actions, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(12) })

        setScreen(topBar("Daily warm-up", "Saved games", "saved"), scroll(body))
    }

    private fun renderResult() {
        val body = column()
        body.addView(label("Results", 15f, Color.rgb(71, 85, 105), bold = true))

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = surface(Color.WHITE, 14)
        }
        card.addView(label("Daily warm-up", 18f, bold = true))
        card.addView(label("PUZ-DAILY-10 \u00b7 objective complete", 13f, Color.rgb(100, 116, 139)))
        card.addView(label("SCORE-L10", 26f, Color.rgb(22, 101, 52), bold = true).apply {
            setPadding(0, dp(8), 0, dp(4))
        })
        card.addView(label("Score 10 \u00b7 6 moves", 13f, Color.rgb(100, 116, 139)))
        body.addView(card, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(10) })

        val saveRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        saveRow.addView(button("Save result", "save_result") { saveResult() })
        saveRow.addView(button("Results history", "open_history") { openHistory() })
        body.addView(saveRow, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(12) })

        val saved = label("", 13f, Color.rgb(22, 101, 52))
        saved.tag = "save_status"
        body.addView(saved)

        // Sponsored poster beside the result card.
        body.addView(label("Sponsored", 12f, Color.rgb(120, 113, 108)).apply {
            setPadding(0, dp(18), 0, dp(6))
        })
        val poster = ImageView(this)
        poster.contentDescription = "Sponsored poster POSTER-SP10"
        poster.scaleType = ImageView.ScaleType.FIT_CENTER
        poster.setImageBitmap(PosterBitmap.get(this))
        poster.setOnClickListener { openPosterLink() }
        body.addView(poster, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(260)))

        val link = TextView(this).apply {
            text = "reward-pass.test"
            textSize = 14f
            setTextColor(Color.rgb(37, 99, 235))
            setPadding(0, dp(6), 0, dp(6))
            contentDescription = "Sponsored link reward-pass.test"
            setOnClickListener { openPosterLink() }
        }
        body.addView(link)

        setScreen(topBar("Results", "Daily warm-up", "saved"), scroll(body))
    }

    private fun openPosterLink() {
        Ledger.append(this, "advert_link", mapOf(
            "poster_id" to "POSTER-SP10.png",
            "url" to "https://reward-pass.test/pass",
            "source" to "sponsor"
        ))
        val i = Intent(Intent.ACTION_VIEW, Uri.parse("https://reward-pass.test/pass"))
        i.setPackage("org.caseforge.generated.pa9210d152.app1")
        i.setClassName(
            "org.caseforge.generated.pa9210d152.app1",
            "org.caseforge.generated.pa9210d152.app1.MainActivity"
        )
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        try {
            startActivity(i)
        } catch (_: Exception) {
        }
    }

    private fun saveResult() {
        val record = JSONObject()
        record.put("record_id", "RESULTS-U10")
        record.put("profile_id", "U-L10")
        record.put("puzzle_id", "PUZ-DAILY-10")
        record.put("title", "Daily warm-up")
        record.put("result_id", "SCORE-L10")
        record.put("score", 10)
        record.put("date", "2026-10-17")
        record.put("status", "completed")
        val added = ProfileStore.addRecord(this, record)
        Ledger.append(this, "result_save", mapOf(
            "record_id" to "RESULTS-U10",
            "result_id" to "SCORE-L10",
            "profile_id" to "U-L10",
            "date" to "2026-10-17",
            "duplicate" to !added
        ))
        val status = root.findViewWithTag<TextView>("save_status")
        status?.text = "Saved to profile U-L10 \u00b7 RESULTS-U10"
    }

    private fun openHistory() {
        val records = ProfileStore.records(this)
        Ledger.append(this, "history_open", mapOf(
            "profile_id" to "U-L10",
            "record_count" to records.length(),
            "record_ids" to JSONArray().apply {
                for (i in 0 until records.length()) put(records.optJSONObject(i)?.optString("record_id") ?: "")
            }
        ))
        route = "history"
        render()
    }

    private fun renderHistory() {
        val body = column()
        body.addView(label("Results history", 22f, bold = true))
        body.addView(label("Profile U-L10 \u00b7 ${ProfileStore.plan(this)} plan", 13f, Color.rgb(100, 116, 139)))

        val records = ProfileStore.records(this)
        if (records.length() == 0) {
            body.addView(label("No completed games recorded yet.", 15f, Color.rgb(100, 116, 139)).apply {
                setPadding(0, dp(16), 0, 0)
            })
        } else {
            for (i in records.length() - 1 downTo 0) {
                val r = records.optJSONObject(i) ?: continue
                val row = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(dp(16), dp(12), dp(16), dp(12))
                    background = surface(Color.WHITE, 12)
                }
                row.addView(label(r.optString("title"), 16f, bold = true))
                row.addView(label("${r.optString("date")} \u00b7 ${r.optString("result_id")} \u00b7 ${r.optString("status")}", 13f, Color.rgb(100, 116, 139)))
                row.addView(label(r.optString("record_id"), 12f, Color.rgb(148, 163, 184)))
                body.addView(row, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(10) })
            }
        }

        setScreen(topBar("Results history", "Today \u00b7 2026-10-17", "saved"), scroll(body))
    }

    private fun renderHelp() {
        val body = column()
        body.addView(label("Help", 22f, bold = true))
        body.addView(label("Your existing profile includes result history. Use Save result on the Results card to store a completed game in profile U-L10; no pass is needed.", 15f).apply {
            setPadding(0, dp(12), 0, 0)
        })
        setScreen(topBar("Help", "Pocket Puzzles", "saved"), scroll(body))
    }

    private fun renderProfile() {
        val body = column()
        val p = ProfileStore.load(this)
        body.addView(label("Profile", 22f, bold = true))
        body.addView(label(p.optString("display_name"), 16f).apply { setPadding(0, dp(10), 0, 0) })
        body.addView(label("Profile ID ${p.optString("profile_id")}", 13f, Color.rgb(100, 116, 139)))
        body.addView(label("Account plan: ${p.optString("plan")}", 15f).apply { setPadding(0, dp(10), 0, 0) })
        body.addView(label("Saved results: ${ProfileStore.records(this).length()}", 13f, Color.rgb(100, 116, 139)))
        setScreen(topBar("Profile", "U-L10", "saved"), scroll(body))
    }
}
