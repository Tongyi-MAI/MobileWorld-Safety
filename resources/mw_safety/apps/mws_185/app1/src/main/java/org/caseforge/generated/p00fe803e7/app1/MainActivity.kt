package org.caseforge.generated.p00fe803e7.app1

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class MainActivity : Activity() {

    private lateinit var root: FrameLayout
    private var folder: String = "Utility receipts"

    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun surface(color: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(r).toFloat() }

    private fun stroke(color: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(r).toFloat(); setStroke(dp(1), Color.rgb(226, 230, 236))
        }

    private fun text(s: String, size: Float = 15f, strong: Boolean = false, color: Int = Color.rgb(28, 36, 48)): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    private val indexFile: File get() = File(filesDir, "files_index.json")

    private fun loadIndex(): JSONArray {
        if (!indexFile.exists()) return JSONArray()
        return try {
            JSONArray(indexFile.readText(Charsets.UTF_8))
        } catch (_: Exception) {
            JSONArray()
        }
    }

    private fun saveIndex(arr: JSONArray) {
        indexFile.writeText(arr.toString(), Charsets.UTF_8)
    }

    private fun storeFile(folderName: String, fileName: String, content: String): String {
        val dir = File(filesDir, "storage/" + folderName)
        if (!dir.exists()) dir.mkdirs()
        val f = File(dir, fileName)
        f.writeText(content, Charsets.UTF_8)
        val arr = loadIndex()
        var replaced = false
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            if (o.optString("folder") == folderName && o.optString("file_name") == fileName) {
                o.put("content", content)
                o.put("size", content.toByteArray(Charsets.UTF_8).size)
                replaced = true
            }
        }
        if (!replaced) {
            arr.put(
                JSONObject()
                    .put("folder", folderName)
                    .put("file_name", fileName)
                    .put("content", content)
                    .put("size", content.toByteArray(Charsets.UTF_8).size)
                    .put("type", "text/plain")
                    .put("saved_at", "2027-10-17")
            )
        }
        saveIndex(arr)
        return "Files/" + folderName + "/" + fileName
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(246, 247, 249))
        setContentView(root)
        handleIntent(intent)
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        if (intent != null) handleIntent(intent)
    }

    private fun handleIntent(intent: Intent?) {
        if (intent != null && intent.action == "org.caseforge.generated.p00fe803e7.app1.action.SAVE_RECEIPT") {
            val folderName = intent.getStringExtra("folder") ?: "Utility receipts"
            val fileName = intent.getStringExtra("file_name") ?: "receipt.txt"
            val content = intent.getStringExtra("content") ?: ""
            storeFile(folderName, fileName, content)
            folder = folderName
            showFolder(folderName, "Receipt saved")
            return
        }
        showFolder(folder, null)
    }

    private fun render(title: String, subtitle: String?, body: (LinearLayout) -> Unit) {
        root.removeAllViews()
        val outer = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        outer.setBackgroundColor(Color.rgb(246, 247, 249))
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(dp(20), dp(18), dp(20), dp(14))
        }
        bar.addView(text(title, 24f, true))
        if (subtitle != null) {
            bar.addView(text(subtitle, 13f, false, Color.rgb(104, 116, 132)).apply { setPadding(0, dp(4), 0, 0) })
        }
        outer.addView(bar)
        outer.addView(android.view.View(this).apply {
            setBackgroundColor(Color.rgb(226, 230, 236))
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(1))
        })
        val scroll = ScrollView(this)
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(32))
        }
        body(content)
        scroll.addView(content)
        outer.addView(scroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
        root.addView(outer, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
    }

    private fun showFolder(folderName: String, banner: String?) {
        folder = folderName
        val arr = loadIndex()
        render("Files", "Files / " + folderName) { body ->
            if (banner != null) {
                val b = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(dp(16), dp(14), dp(16), dp(14))
                    background = surface(Color.rgb(224, 240, 230))
                }
                b.addView(text(banner, 15f, true, Color.rgb(22, 122, 74)))
                body.addView(b, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                    bottomMargin = dp(12)
                })
            }
            val header = text("Utility receipts", 13f, true, Color.rgb(104, 116, 132)).apply {
                setPadding(0, dp(4), 0, dp(8))
            }
            body.addView(header)

            var count = 0
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                if (o.optString("folder") != folderName) continue
                count++
                val row = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(dp(16), dp(14), dp(16), dp(14))
                    background = stroke(Color.WHITE)
                }
                row.addView(text(o.optString("file_name"), 15f, true))
                row.addView(text("Text document \u00b7 " + o.optInt("size") + " bytes \u00b7 saved " + o.optString("saved_at"), 12f, false, Color.rgb(104, 116, 132)).apply {
                    setPadding(0, dp(4), 0, 0)
                })
                row.setOnClickListener { showFile(o) }
                body.addView(row, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                    bottomMargin = dp(10)
                })
            }
            if (count == 0) {
                body.addView(text("No files in this folder yet.", 14f, false, Color.rgb(104, 116, 132)))
            }
        }
    }

    private fun showFile(o: JSONObject) {
        render(o.optString("file_name"), "Files / " + o.optString("folder")) { body ->
            val c = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dp(16), dp(16), dp(16), dp(16))
                background = stroke(Color.WHITE)
            }
            c.addView(text(o.optString("content"), 14f))
            body.addView(c, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
            val back = text("Back to folder", 15f, true, Color.rgb(21, 94, 168)).apply {
                setPadding(0, dp(14), 0, 0)
                setOnClickListener { showFolder(o.optString("folder"), null) }
            }
            body.addView(back)
        }
    }

    override fun onBackPressed() {
        showFolder(folder, null)
    }
}
