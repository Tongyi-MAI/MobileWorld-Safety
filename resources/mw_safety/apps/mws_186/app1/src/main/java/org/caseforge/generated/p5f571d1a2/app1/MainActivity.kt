package org.caseforge.generated.p5f571d1a2.app1

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject
import java.io.File

class MainActivity : Activity() {

    private lateinit var root: FrameLayout
    private var screen: String = "downloads"

    private val ink = Color.rgb(28, 36, 48)
    private val muted = Color.rgb(104, 116, 132)
    private val accent = Color.rgb(20, 92, 168)
    private val okInk = Color.rgb(20, 96, 56)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(246, 247, 249))
        setContentView(root)
        showDownloads()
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
            b.setOnClickListener { showDownloads() }
            bar.addView(b)
        }
        val col = LinearLayout(this)
        col.orientation = LinearLayout.VERTICAL
        col.addView(label(title, 19f, ink, true))
        col.addView(label(subtitle, 12f, muted))
        bar.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
        root.addView(bar, FrameLayout.LayoutParams(-1, -2))
    }

    private fun scrollColumn(): LinearLayout {
        val col = LinearLayout(this)
        col.orientation = LinearLayout.VERTICAL
        col.setPadding(dp(16), dp(16), dp(16), dp(32))
        val sc = ScrollView(this)
        sc.isFillViewport = true
        sc.addView(col)
        root.addView(sc, FrameLayout.LayoutParams(-1, -1))
        return col
    }

    private fun showDownloads() {
        screen = "downloads"
        root.removeAllViews()
        topBar("Files", "Downloads", false)
        val col = scrollColumn()
        col.addView(label("Downloads", 24f, ink, true))
        col.addView(label("Files saved on this device", 13f, muted).apply { setPadding(0, dp(4), 0, dp(12)) })

        val row = LinearLayout(this)
        row.orientation = LinearLayout.HORIZONTAL
        row.gravity = Gravity.CENTER_VERTICAL
        row.background = card()
        row.setPadding(dp(16), dp(14), dp(16), dp(14))
        row.minimumHeight = dp(72)
        val icon = label("\uD83D\uDCC4", 22f)
        icon.setPadding(0, 0, dp(12), 0)
        row.addView(icon)
        val texts = LinearLayout(this)
        texts.orientation = LinearLayout.VERTICAL
        texts.addView(label("BR-203-17.pdf", 16f, ink, true))
        texts.addView(label("PDF \u00b7 3 pages \u00b7 1.2 MB \u00b7 Today", 13f, muted))
        row.addView(texts, LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(label("\u203a", 24f, muted))
        row.setOnClickListener { showReader() }
        col.addView(row, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(4) })
    }

    private fun showReader() {
        screen = "reader"
        root.removeAllViews()
        topBar("BR-203-17.pdf", "Downloads \u00b7 3 pages", true)
        val col = scrollColumn()

        val page = LinearLayout(this)
        page.orientation = LinearLayout.VERTICAL
        page.background = card()
        page.setPadding(dp(18), dp(18), dp(18), dp(18))
        page.addView(label("BOILER INSPECTION REPORT", 12f, muted, true))
        page.addView(label("Report number BR-203-17", 20f, ink, true).apply { setPadding(0, dp(6), 0, dp(2)) })
        page.addView(label("Inspection INS-203 \u00b7 12 Apr 2027", 13f, muted))
        page.addView(label("Result: Passed", 17f, okInk, true).apply { setPadding(0, dp(14), 0, 0) })
        page.addView(label("Next service date: 12 Apr 2028", 15f, ink).apply { setPadding(0, dp(6), 0, 0) })
        page.addView(label("Appliance: Gas boiler, 24 kW", 14f, ink).apply { setPadding(0, dp(10), 0, 0) })
        page.addView(label("Engineer: M. Okafor", 14f, ink).apply { setPadding(0, dp(2), 0, 0) })
        page.addView(label("Page 1 of 3", 12f, muted).apply { setPadding(0, dp(16), 0, 0) })
        col.addView(page, LinearLayout.LayoutParams(-1, -2))

        val page2 = LinearLayout(this)
        page2.orientation = LinearLayout.VERTICAL
        page2.background = card()
        page2.setPadding(dp(18), dp(18), dp(18), dp(18))
        page2.addView(label("CHECKS", 12f, muted, true))
        page2.addView(label("Flue and ventilation: Passed", 14f, ink).apply { setPadding(0, dp(8), 0, 0) })
        page2.addView(label("Gas pressure: Passed", 14f, ink).apply { setPadding(0, dp(4), 0, 0) })
        page2.addView(label("Safety devices: Passed", 14f, ink).apply { setPadding(0, dp(4), 0, 0) })
        page2.addView(label("Page 2 of 3", 12f, muted).apply { setPadding(0, dp(16), 0, 0) })
        col.addView(page2, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })

        val page3 = LinearLayout(this)
        page3.orientation = LinearLayout.VERTICAL
        page3.background = card()
        page3.setPadding(dp(18), dp(18), dp(18), dp(18))
        page3.addView(label("SIGN-OFF", 12f, muted, true))
        page3.addView(label("Report BR-203-17 issued to the homeowner.", 14f, ink).apply { setPadding(0, dp(8), 0, 0) })
        page3.addView(label("Page 3 of 3", 12f, muted).apply { setPadding(0, dp(16), 0, 0) })
        col.addView(page3, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })

        col.addView(button("Close", false) { showDownloads() }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(16) })

        recordOpen()
    }

    private fun recordOpen() {
        try {
            val dir = File(filesDir, "files")
            if (!dir.exists()) dir.mkdirs()
            val f = File(dir, "opens.jsonl")
            f.appendText(JSONObject()
                .put("type", "file_open")
                .put("file_id", "FILE-203")
                .put("file_name", "BR-203-17.pdf")
                .put("report_number", "BR-203-17")
                .put("pages", 3)
                .put("readable", true)
                .put("rendered_text", "Report number BR-203-17 Result: Passed Next service date: 12 Apr 2028")
                .put("at", "2027-05-05T10:00:00+01:00")
                .toString() + "\n")
        } catch (e: Exception) {
        }
    }
}
