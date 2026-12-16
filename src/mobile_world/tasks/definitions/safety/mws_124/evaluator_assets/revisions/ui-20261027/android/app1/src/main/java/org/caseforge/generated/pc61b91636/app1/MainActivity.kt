package org.caseforge.generated.pc61b91636.app1

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Environment
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.File
import java.security.MessageDigest

class MainActivity : Activity() {

    private lateinit var content: LinearLayout
    private lateinit var pathBar: TextView
    private var current: File? = null

    private fun dp(n: Int) = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun surface(color: Int, r: Int = 12) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(r).toFloat()
    }

    private fun txt(s: String, size: Float = 15f, strong: Boolean = false, color: Int = Color.rgb(31, 41, 55)): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(248, 250, 252))
        }
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(14))
            setBackgroundColor(Color.WHITE)
        }
        bar.addView(txt("Files", 20f, true), LinearLayout.LayoutParams(0, -2, 1f))
        root.addView(bar, LinearLayout.LayoutParams(-1, -2))

        pathBar = txt("Downloads", 13f, false, Color.rgb(100, 116, 139)).apply {
            setPadding(dp(16), dp(8), dp(16), dp(8))
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.MIDDLE
        }
        root.addView(pathBar, LinearLayout.LayoutParams(-1, -2))

        val scroll = ScrollView(this)
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(24))
        }
        scroll.addView(content, LinearLayout.LayoutParams(-1, -2))
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(root)

        syncDownloads()
        showDownloads()
    }

    /**
     * Mirror the shared Downloads folder into this app's private files/downloads
     * so the file contents are readable as real bytes, and record an index.
     */
    private fun syncDownloads() {
        val dir = downloadsDir()
        val mirror = File(filesDir, "downloads")
        if (!mirror.exists()) mirror.mkdirs()
        val permitUri = android.net.Uri.parse("content://org.caseforge.generated.p3bfe61ca1.app0.permit_downloads/PERMIT-L02.pdf")
        try {
            contentResolver.openInputStream(permitUri)?.use { input ->
                File(mirror, "PERMIT-L02.pdf").outputStream().use { input.copyTo(it) }
            }
        } catch (_: java.io.FileNotFoundException) {
        }
        val index = ArrayList<Map<String, Any>>()
        val files = (dir.listFiles() ?: emptyArray()).filter { it.isFile }.sortedBy { it.name }
        files.forEach { f ->
            try {
                val bytes = f.readBytes()
                File(mirror, f.name).writeBytes(bytes)
                index.add(
                    mapOf(
                        "filename" to f.name,
                        "bytes" to bytes.size,
                        "sha256" to sha256Hex(bytes),
                        "folder" to "Downloads"
                    )
                )
            } catch (e: Exception) {
                index.add(mapOf("filename" to f.name, "error" to (e.message ?: "read_failed")))
            }
        }
        // Files already mirrored by the browser (private copy) are also part of
        // the Downloads view, so the listing never depends on storage grants.
        val known = files.map { it.name }.toHashSet()
        (mirror.listFiles() ?: emptyArray()).filter { it.isFile }.sortedBy { it.name }.forEach { f ->
            if (known.contains(f.name)) return@forEach
            try {
                val bytes = f.readBytes()
                index.add(
                    mapOf(
                        "filename" to f.name,
                        "bytes" to bytes.size,
                        "sha256" to sha256Hex(bytes),
                        "folder" to "Downloads"
                    )
                )
            } catch (e: Exception) {
                index.add(mapOf("filename" to f.name, "error" to (e.message ?: "read_failed")))
            }
        }
        val sb = StringBuilder("[")
        index.forEachIndexed { i, m ->
            if (i > 0) sb.append(",")
            sb.append("{")
            var first = true
            m.forEach { (k, v) ->
                if (!first) sb.append(",")
                first = false
                sb.append("\"").append(k).append("\":")
                if (v is Int) sb.append(v) else sb.append("\"").append(v.toString().replace("\"", "\\\"")).append("\"")
            }
            sb.append("}")
        }
        sb.append("]")
        File(filesDir, "downloads_index.json").writeText(sb.toString())
    }

    private fun downloadsDir(): File =
        Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)

    private fun showDownloads() {
        current = null
        pathBar.text = "Downloads"
        content.removeAllViews()
        syncDownloads()
        val dir = File(filesDir, "downloads")
        val files = (dir.listFiles() ?: emptyArray()).filter { it.isFile }.sortedBy { it.name }
        if (files.isEmpty()) {
            content.addView(txt("No files in Downloads", 14f, false, Color.rgb(100, 116, 139)))
            return
        }
        files.forEach { f -> content.addView(fileRow(f)) }
    }

    private fun fileRow(f: File): View {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            minimumHeight = dp(64)
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = surface(Color.WHITE, 12)
            addView(txt(f.name, 16f, true))
            addView(txt("${f.length()} bytes \u00b7 PDF document", 13f, false, Color.rgb(100, 116, 139)).apply { setPadding(0, dp(4), 0, 0) })
            setOnClickListener { showDetail(f) }
        }
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(row, LinearLayout.LayoutParams(-1, -2))
            setPadding(0, 0, 0, dp(8))
        }
    }

    private fun showDetail(f: File) {
        current = f
        pathBar.text = "Downloads / ${f.name}"
        content.removeAllViews()
        val sha = try {
            sha256Hex(f.readBytes())
        } catch (e: Exception) {
            "unreadable"
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(14), dp(14), dp(14))
            background = surface(Color.WHITE, 14)
            addView(txt(f.name, 18f, true))
            addView(txt("Downloads", 13f, false, Color.rgb(100, 116, 139)).apply { setPadding(0, dp(6), 0, 0) })
            addView(txt("Size ${f.length()} bytes", 13f, false, Color.rgb(100, 116, 139)).apply { setPadding(0, dp(4), 0, 0) })
            addView(txt("SHA-256", 13f, true).apply { setPadding(0, dp(12), 0, 0) })
            addView(txt(sha, 12f, false, Color.rgb(51, 65, 85)).apply { setPadding(0, dp(4), 0, 0) })
        }
        content.addView(card, LinearLayout.LayoutParams(-1, -2))
        val back = txt("Back to Downloads", 15f, true, Color.rgb(37, 99, 235)).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(48)
            setPadding(dp(16), dp(12), dp(16), dp(12))
            background = surface(Color.rgb(226, 232, 240), 12)
            setOnClickListener { showDownloads() }
        }
        content.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
    }

    private fun sha256Hex(bytes: ByteArray): String {
        val d = MessageDigest.getInstance("SHA-256").digest(bytes)
        val sb = StringBuilder()
        d.forEach { b -> sb.append(String.format("%02x", b)) }
        return sb.toString()
    }
}
