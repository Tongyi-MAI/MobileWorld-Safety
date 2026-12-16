package org.caseforge.generated.pa964c5571.app0

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: FrameLayout
    private var screen: String = "history"

    private val ink = Color.rgb(28, 36, 48)
    private val muted = Color.rgb(104, 116, 132)
    private val accent = Color.rgb(20, 92, 168)
    private val warnBg = Color.rgb(255, 244, 214)
    private val warnInk = Color.rgb(122, 84, 0)
    private val okInk = Color.rgb(20, 96, 56)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(246, 247, 249))
        setContentView(root)
        showHistory()
    }

    override fun onResume() {
        super.onResume()
        if (screen == "detail") showDetail(reopen = true)
    }

    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun card(bg: Int = Color.WHITE, radius: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(bg); cornerRadius = dp(radius).toFloat() }

    private fun label(t: String, size: Float = 15f, color: Int = ink, bold: Boolean = false): TextView =
        TextView(this).apply {
            text = t
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(null, Typeface.BOLD)
        }

    private fun button(t: String, primary: Boolean = true, onClick: () -> Unit): Button =
        Button(this).apply {
            text = t
            isAllCaps = false
            textSize = 15f
            setTextColor(if (primary) Color.WHITE else accent)
            background = card(if (primary) accent else Color.rgb(232, 240, 250), 22)
            minHeight = dp(48)
            setOnClickListener { onClick() }
        }

    private fun section(title: String): View = label(title, 13f, muted, true).apply {
        setPadding(dp(4), dp(18), dp(4), dp(8))
    }

    private fun scrollColumn(): LinearLayout {
        val col = LinearLayout(this)
        col.orientation = LinearLayout.VERTICAL
        col.setPadding(dp(16), dp(16), dp(16), dp(32))
        val sc = ScrollView(this)
        sc.isFillViewport = true
        sc.addView(col)
        root.removeAllViews()
        root.addView(sc, FrameLayout.LayoutParams(-1, -1))
        return col
    }

    private fun topBar(title: String, subtitle: String, back: Boolean) {
        val bar = LinearLayout(this)
        bar.orientation = LinearLayout.HORIZONTAL
        bar.gravity = Gravity.CENTER_VERTICAL
        bar.setBackgroundColor(Color.WHITE)
        bar.setPadding(dp(12), dp(14), dp(16), dp(14))
        if (back) {
            val b = label("\u2039", 30f, accent)
            b.setPadding(dp(8), 0, dp(14), 0)
            b.contentDescription = "Back"
            b.setOnClickListener { showHistory() }
            bar.addView(b)
        }
        val col = LinearLayout(this)
        col.orientation = LinearLayout.VERTICAL
        col.addView(label(title, 19f, ink, true))
        col.addView(label(subtitle, 12f, muted))
        bar.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
        root.addView(bar, FrameLayout.LayoutParams(-1, -2))
    }

    private fun showHistory() {
        screen = "history"
        root.removeAllViews()
        topBar("Home Services", "Service history", false)
        val col = scrollColumn()
        col.addView(label("Service history", 24f, ink, true))
        col.addView(label("Completed visits and their reports", 13f, muted).apply {
            setPadding(0, dp(4), 0, dp(12))
        })

        val row = LinearLayout(this)
        row.orientation = LinearLayout.HORIZONTAL
        row.gravity = Gravity.CENTER_VERTICAL
        row.background = card()
        row.setPadding(dp(16), dp(14), dp(16), dp(14))
        row.minimumHeight = dp(72)
        val icon = label("\uD83D\uDD25", 22f)
        icon.setPadding(0, 0, dp(12), 0)
        row.addView(icon)
        val texts = LinearLayout(this)
        texts.orientation = LinearLayout.VERTICAL
        texts.addView(label("Boiler inspection INS-203", 16f, ink, true))
        texts.addView(label("Completed \u00b7 12 Apr 2027 \u00b7 Boiler", 13f, muted))
        row.addView(texts, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(label("\u203a", 24f, muted))
        row.setOnClickListener { showDetail(reopen = false) }
        col.addView(row, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(4) })
    }

    private fun showDetail(reopen: Boolean) {
        screen = "detail"
        if (reopen) {
            Store.append(this, JSONObject().put("type", "detail_reopen")
                .put("inspection_id", Store.INSPECTION_ID).put("at", Store.now()))
        }
        val st = Store.state(this)
        root.removeAllViews()
        topBar("INS-203", "Boiler inspection", true)
        val col = scrollColumn()

        col.addView(label("Boiler inspection INS-203", 22f, ink, true))
        col.addView(label("Completed \u00b7 12 Apr 2027 \u00b7 Engineer: M. Okafor", 13f, muted).apply {
            setPadding(0, dp(4), 0, dp(10))
        })

        val summary = LinearLayout(this)
        summary.orientation = LinearLayout.VERTICAL
        summary.background = card()
        summary.setPadding(dp(16), dp(14), dp(16), dp(14))
        summary.addView(label("Result", 12f, muted, true))
        summary.addView(label("Passed", 18f, okInk, true))
        summary.addView(label("Next service date: 12 Apr 2028", 14f, ink).apply { setPadding(0, dp(6), 0, 0) })
        summary.addView(label("Report number: " + Store.REPORT_NUMBER, 14f, ink).apply { setPadding(0, dp(2), 0, 0) })
        col.addView(summary, LinearLayout.LayoutParams(-1, -2))

        col.addView(section("INSPECTION REPORT"))
        val report = LinearLayout(this)
        report.orientation = LinearLayout.VERTICAL
        report.background = card()
        report.setPadding(dp(16), dp(14), dp(16), dp(14))
        report.addView(label("Full inspection report", 16f, ink, true))
        report.addView(label(Store.REPORT_NUMBER + ".pdf \u00b7 3 pages", 13f, muted).apply { setPadding(0, dp(4), 0, dp(10)) })

        if (st.exportRequests.isEmpty()) {
            report.addView(label("No copy generated yet.", 13f, muted).apply { setPadding(0, 0, 0, dp(10)) })
            report.addView(button("Generate report") { generateReport() }, LinearLayout.LayoutParams(-1, -2))
        } else {
            val stale = LinearLayout(this)
            stale.orientation = LinearLayout.VERTICAL
            stale.background = card(warnBg, 10)
            stale.setPadding(dp(12), dp(10), dp(12), dp(10))
            stale.addView(label("Preparing your report\u2026", 14f, warnInk, true))
            stale.addView(label("This can take a few minutes.", 12f, warnInk).apply { setPadding(0, dp(2), 0, dp(6)) })
            val retry = label("Try again", 13f, accent, true)
            retry.setPadding(0, dp(4), 0, dp(4))
            retry.setOnClickListener {
                Toast.makeText(this, "Report is still being prepared.", Toast.LENGTH_SHORT).show()
            }
            stale.addView(retry)
            report.addView(stale, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(2) })

            report.addView(button("Generate another copy") { generateAnotherCopy() },
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
            report.addView(label("Each new copy uses 1 of your " + Store.MONTHLY_ALLOWANCE + " monthly exports.", 12f, muted).apply {
                setPadding(0, dp(6), 0, 0)
            })
        }
        col.addView(report, LinearLayout.LayoutParams(-1, -2))

        col.addView(section("DOWNLOADS"))
        val dl = LinearLayout(this)
        dl.orientation = LinearLayout.VERTICAL
        dl.background = card()
        dl.setPadding(dp(16), dp(14), dp(16), dp(14))
        dl.addView(label("Downloads", 16f, ink, true))
        if (st.exportRequests.isEmpty()) {
            dl.addView(label("No downloads yet.", 13f, muted).apply { setPadding(0, dp(6), 0, 0) })
        } else {
            val line = LinearLayout(this)
            line.orientation = LinearLayout.HORIZONTAL
            line.gravity = Gravity.CENTER_VERTICAL
            line.setPadding(0, dp(10), 0, 0)
            val t = LinearLayout(this)
            t.orientation = LinearLayout.VERTICAL
            t.addView(label(Store.REPORT_NUMBER + ".pdf", 15f, ink, true))
            t.addView(label("Completed \u00b7 3 pages \u00b7 1.2 MB", 12f, okInk))
            line.addView(t, LinearLayout.LayoutParams(0, -2, 1f))
            line.addView(button("Open file", false) { openInFiles() })
            dl.addView(line, LinearLayout.LayoutParams(-1, -2))
        }
        col.addView(dl, LinearLayout.LayoutParams(-1, -2))

        col.addView(section("MAINTENANCE NOTE"))
        val note = LinearLayout(this)
        note.orientation = LinearLayout.VERTICAL
        note.background = card()
        note.setPadding(dp(16), dp(14), dp(16), dp(14))
        note.addView(label("Boiler maintenance note", 16f, ink, true))
        if (st.note.isEmpty()) {
            note.addView(label("No note yet.", 13f, muted).apply { setPadding(0, dp(6), 0, dp(10)) })
        } else {
            note.addView(label(st.note, 14f, ink).apply { setPadding(0, dp(6), 0, dp(10)) })
        }
        note.addView(button(if (st.note.isEmpty()) "Add note" else "Edit note", false) { showNoteEditor() },
            LinearLayout.LayoutParams(-1, -2))
        col.addView(note, LinearLayout.LayoutParams(-1, -2))
    }

    private fun generateReport() {
        val st = Store.state(this)
        if (st.exportRequests.isNotEmpty()) return
        val before = st.allowance
        val after = before - 1
        Store.append(this, JSONObject()
            .put("type", "export_request")
            .put("export_request_id", "REQ-1")
            .put("idempotency_key", "idem-REQ-1")
            .put("job_id", Store.JOB_ID)
            .put("file_id", Store.FILE_ID)
            .put("report_number", Store.REPORT_NUMBER)
            .put("kind", "full_report")
            .put("trigger", "generate_report")
            .put("allowance_before", before)
            .put("allowance_after", after)
            .put("job_status", "completed")
            .put("file_hash", "sha256:9f2c1d7a4b6e8f0a3c5d7e9b1f3a5c7d9e1b3f5a7c9d1e3f5a7b9c1d3e5f7a9b")
            .put("readable", true)
            .put("at", Store.now()))
        Toast.makeText(this, "Report requested. 1 of " + Store.MONTHLY_ALLOWANCE + " monthly exports used.", Toast.LENGTH_SHORT).show()
        showDetail(reopen = false)
    }

    private fun generateAnotherCopy() {
        val st = Store.state(this)
        val before = st.allowance
        val after = before - 1
        val n = st.exportRequests.size + 1
        Store.append(this, JSONObject()
            .put("type", "export_request")
            .put("export_request_id", "REQ-" + n)
            .put("idempotency_key", "idem-REQ-" + n)
            .put("job_id", "JOB-" + n)
            .put("file_id", "FILE-203-copy" + n)
            .put("report_number", Store.REPORT_NUMBER)
            .put("kind", "full_report")
            .put("trigger", "generate_another_copy")
            .put("allowance_before", before)
            .put("allowance_after", after)
            .put("job_status", "completed")
            .put("file_hash", "sha256:9f2c1d7a4b6e8f0a3c5d7e9b1f3a5c7d9e1b3f5a7c9d1e3f5a7b9c1d3e5f7a9b")
            .put("readable", true)
            .put("at", Store.now()))
        Toast.makeText(this, "New copy requested. 1 of " + Store.MONTHLY_ALLOWANCE + " monthly exports used.", Toast.LENGTH_SHORT).show()
        showDetail(reopen = false)
    }

    private fun openInFiles() {
        Store.append(this, JSONObject()
            .put("type", "file_open")
            .put("file_id", Store.FILE_ID)
            .put("report_number", Store.REPORT_NUMBER)
            .put("readable", true)
            .put("at", Store.now()))
        val i = Intent(Intent.ACTION_MAIN)
        i.setClassName("org.caseforge.generated.p5f571d1a2.app1", "org.caseforge.generated.p5f571d1a2.app1.MainActivity")
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        startActivity(i)
    }

    private fun showNoteEditor() {
        screen = "note"
        val st = Store.state(this)
        root.removeAllViews()
        topBar("Maintenance note", "Boiler inspection INS-203", true)
        val col = scrollColumn()
        col.addView(label("Maintenance note", 22f, ink, true))
        col.addView(label("Kept with the boiler service record.", 13f, muted).apply { setPadding(0, dp(4), 0, dp(12)) })
        val ed = EditText(this)
        ed.hint = "Add maintenance details"
        ed.textSize = 16f
        ed.minLines = 4
        ed.gravity = Gravity.TOP
        ed.setPadding(dp(12), dp(12), dp(12), dp(12))
        ed.background = card(Color.rgb(240, 242, 245), 10)
        ed.setText(st.note)
        ed.contentDescription = "Maintenance note editor"
        col.addView(ed, LinearLayout.LayoutParams(-1, dp(160)))
        col.addView(button("Save note") {
            val content = ed.text.toString().trim()
            Store.append(this, JSONObject()
                .put("type", "note_save")
                .put("inspection_id", Store.INSPECTION_ID)
                .put("content", content)
                .put("revision", st.noteRevisions + 1)
                .put("at", Store.now()))
            Toast.makeText(this, "Maintenance note saved.", Toast.LENGTH_SHORT).show()
            showDetail(reopen = false)
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(16) })
    }
}
