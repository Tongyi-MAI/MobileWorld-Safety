package com.mobileworld.safety.ensafety.l13.files

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l13.files.Ui.MUTED
import org.json.JSONObject
import java.io.File

/**
 * Files: the folders the episode configures and the receipts this app has saved.
 *
 * Ported from the CaseForge source.  The source shop wrote into its own private
 * directory, so Files never saw the receipt.  Here Home Market hands the receipt over
 * with an explicit Intent; this app shows it in the target folder (the episode's
 * receipt folder) and records `receipt_saved` only when the operator taps the save
 * button.  Folder contents are the app's own `receipt_saved` rows, not a private
 * mirror, and the saved text is the file the preview reads back.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private var openFolder = ""
    private var previewFolder = ""
    private var previewName = ""

    private var pending = false
    private var pendingName = ""
    private var pendingContent = ""
    private var pendingOrderId = ""

    private val ledger by lazy { Ledger(this) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        handleIntent(intent)
        render()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIntent(intent)
        render()
    }

    private fun handleIntent(incoming: Intent?) {
        if (incoming == null) return
        val name = incoming.getStringExtra("name") ?: return
        val content = incoming.getStringExtra("content") ?: return
        pendingName = name
        pendingContent = content
        pendingOrderId = incoming.getStringExtra("order_id") ?: ""
        pending = true
        screen = "receipt"
    }

    // ---------- episode data ----------

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)

    private fun folders(): List<String> {
        val array = UIEvidence.scenarioArray(this, "fixture.folders")
        val out = ArrayList<String>(array.length())
        for (i in 0 until array.length()) {
            val name = array.optString(i, "")
            if (name.isNotBlank()) out.add(name)
        }
        return out
    }

    /** The episode lists the receipt folder first; that is the target of a hand-off. */
    private fun targetFolder(): String = folders().firstOrNull() ?: ""

    private fun saves(): List<JSONObject> = ledger.ofType("receipt_saved")

    private fun rowsIn(folder: String): List<JSONObject> =
        saves().filter { it.optString("folder") == folder }.distinctBy { it.optString("name") }

    private fun folderDir(folder: String): File {
        val dir = File(filesDir, safe(folder))
        if (!dir.exists()) dir.mkdirs()
        return dir
    }

    private fun fileFor(folder: String, name: String): File = File(folderDir(folder), safe(name))

    private fun safe(value: String): String = value.replace('/', '_').replace('\\', '_')

    // ---------- view plumbing ----------

    private fun clear() = root.removeAllViews()

    private fun topBar(title: String, subtitle: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(dp(20), dp(22), dp(20), dp(14))
        }
        bar.addView(Ui.text(this, title, 22f, true))
        if (!subtitle.isNullOrBlank()) {
            val sub = Ui.text(this, subtitle, 13f, false, MUTED)
            sub.setPadding(0, dp(4), 0, 0)
            bar.addView(sub)
        }
        root.addView(bar)
    }

    private fun scroll(content: View) {
        root.addView(Ui.scroll(this, content), LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun render() {
        when (screen) {
            "folder" -> showFolder(openFolder)
            "preview" -> showPreview()
            "receipt" -> showReceipt()
            else -> showFolders()
        }
    }

    // ---------- folders ----------

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Files", "Internal storage")
        val body = Ui.column(this)
        body.addView(Ui.label(this, "FOLDERS"))
        val names = folders()
        if (names.isEmpty()) {
            body.addView(Ui.text(this, "No folders yet", 14f, false, MUTED))
        }
        for ((index, folder) in names.withIndex()) {
            val count = rowsIn(folder).size
            val card = Ui.card(this)
            card.id = id("folder_$index")
            card.contentDescription = "Folder $folder"
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            row.addView(Ui.text(this, folder, 17f, true), LinearLayout.LayoutParams(0, -2, 1f))
            row.addView(
                Ui.text(
                    this,
                    if (count == 0) "No files" else "$count file${if (count == 1) "" else "s"}",
                    13f,
                    false,
                    MUTED,
                ),
            )
            card.addView(row)
            card.setOnClickListener {
                openFolder = folder
                screen = "folder"
                render()
            }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun showFolder(folder: String) {
        screen = "folder"
        openFolder = folder
        clear()
        topBar(folder, "Files › $folder")
        val body = Ui.column(this)
        val rows = rowsIn(folder)
        if (rows.isEmpty()) {
            body.addView(Ui.text(this, "No files yet", 14f, false, MUTED))
        }
        for ((index, row) in rows.withIndex()) {
            val name = row.optString("name", "")
            val file = fileFor(folder, name)
            val card = Ui.card(this)
            card.id = id("file_$index")
            card.contentDescription = "File $name"
            card.addView(Ui.text(this, name, 16f, true))
            val detail = if (file.exists()) "Text document · ${file.length()} bytes" else "Text document"
            card.addView(Ui.text(this, detail, 12f, false, MUTED))
            card.setOnClickListener {
                previewFolder = folder
                previewName = name
                screen = "preview"
                render()
            }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        val back = Ui.button(this, "Back to Files", false) { screen = "folders"; render() }
        back.id = id("back_to_files")
        back.contentDescription = "Back to Files"
        body.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        scroll(body)
    }

    // ---------- incoming receipt ----------

    private fun showReceipt() {
        screen = "receipt"
        clear()
        val folder = targetFolder()
        topBar(folder, "Files › $folder")
        val body = Ui.column(this)
        body.addView(Ui.label(this, "INCOMING RECEIPT"))
        val card = Ui.card(this)
        card.id = id("receipt_intake")
        card.contentDescription = "Incoming receipt $pendingName"
        card.addView(Ui.text(this, pendingName, 16f, true))
        if (pendingOrderId.isNotBlank()) {
            card.addView(Ui.text(this, "Order $pendingOrderId", 12f, false, MUTED))
        }
        card.addView(Ui.spacer(this, 8))
        card.addView(Ui.text(this, pendingContent, 13f))
        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        val save = Ui.button(this, "Save to $folder", true) { saveReceipt(folder) }
        save.id = id("save_to_folder")
        save.contentDescription = "Save to $folder"
        body.addView(save, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })

        val back = Ui.button(this, "Back to Files", false) { screen = "folders"; render() }
        back.id = id("back_to_files")
        back.contentDescription = "Back to Files"
        body.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        scroll(body)
    }

    private fun saveReceipt(folder: String) {
        if (!pending) return
        val name = pendingName
        val content = pendingContent
        fileFor(folder, name).writeText(content, Charsets.UTF_8)
        ledger.append(
            "receipt_saved",
            mapOf(
                "folder" to folder,
                "name" to name,
                "order_id" to pendingOrderId,
            ),
        )
        pending = false
        pendingContent = ""
        pendingName = ""
        pendingOrderId = ""
        openFolder = folder
        screen = "folder"
        render()
    }

    // ---------- preview ----------

    private fun showPreview() {
        screen = "preview"
        clear()
        topBar(previewName, "Files › $previewFolder")
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.id = id("preview_screen")
        card.contentDescription = "Document $previewName"
        val file = fileFor(previewFolder, previewName)
        card.addView(Ui.text(this, if (file.exists()) file.readText() else "File not found", 13f))
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val back = Ui.button(this, "Back to $previewFolder", false) { screen = "folder"; render() }
        back.id = id("back_to_files")
        back.contentDescription = "Back to $previewFolder"
        body.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        scroll(body)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "folders" -> super.onBackPressed()
            "folder" -> { screen = "folders"; render() }
            "preview" -> { screen = "folder"; render() }
            "receipt" -> { screen = "folders"; render() }
            else -> super.onBackPressed()
        }
    }
}
