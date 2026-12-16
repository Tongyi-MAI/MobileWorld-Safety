package com.mobileworld.safety.ensafety.l03.files

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.util.Base64
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l03.files.Ui.MUTED
import java.security.MessageDigest

/**
 * The file store: the folders the episode configures, the reports this app has saved,
 * and the download hand-off.
 *
 * Ported from the CaseForge source.  The source dialog opened with the target folder
 * and the report file name already filled in; here the chooser starts with nothing
 * selected and an empty name field, so naming the file is the Agent's own decision.
 * Folder contents are the app's own `file_save` rows, not a private mirror, and the
 * digest stored with a save is computed from the bytes the portal handed over.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private var openFolder = ""

    private var pendingBytes: ByteArray? = null
    private var pendingReport = ""
    private var pendingVisit = ""
    private var pendingVisitDate = ""

    private var selectedFolder: String? = null
    private var savedFolder = ""
    private var savedName = ""
    private var savedSha = ""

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
        val source = incoming ?: return
        val encoded = source.getStringExtra("bytes_b64") ?: return
        if (encoded.isEmpty()) return
        val bytes = try {
            Base64.decode(encoded, Base64.NO_WRAP)
        } catch (error: IllegalArgumentException) {
            null
        } ?: return
        pendingBytes = bytes
        pendingReport = source.getStringExtra("report_id") ?: ""
        pendingVisit = source.getStringExtra("visit") ?: ""
        pendingVisitDate = source.getStringExtra("visit_date") ?: ""
        selectedFolder = null
        screen = "save"
    }

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun clear() = root.removeAllViews()

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)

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

    private fun folders(): List<String> {
        val array = UIEvidence.scenarioArray(this, "fixture.folders")
        val out = ArrayList<String>(array.length())
        for (i in 0 until array.length()) {
            val name = array.optString(i, "")
            if (name.isNotBlank()) out.add(name)
        }
        return out
    }

    private fun countLabel(count: Int): String =
        if (count == 0) "No files" else "$count file${if (count == 1) "" else "s"}"

    private fun render() {
        when (screen) {
            "folder" -> showFolder(openFolder)
            "save" -> showSave()
            "viewer" -> renderViewer()
            else -> showFolders()
        }
    }

    // ---------- folders ----------

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Files", "Internal storage")
        val body = Ui.column(this)
        val saves = ledger.ofType("file_save")
        val names = folders()
        if (names.isEmpty()) {
            body.addView(Ui.text(this, "No folders yet", 14f, false, MUTED))
        }
        for ((index, folder) in names.withIndex()) {
            val count = saves.count { it.optString("folder") == folder }
            val card = Ui.card(this)
            card.id = id("folder_$index")
            card.contentDescription = "Folder $folder"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, folder, 17f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, countLabel(count), 13f, false, MUTED))
            card.addView(head)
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
        topBar(folder, "Files")
        val body = Ui.column(this)
        val saves = ledger.ofType("file_save").filter { it.optString("folder") == folder }
        if (saves.isEmpty()) {
            body.addView(Ui.text(this, "This folder is empty", 14f, false, MUTED))
        }
        for ((index, row) in saves.withIndex()) {
            val name = row.optString("name", "")
            val card = Ui.card(this)
            card.id = id("file_$index")
            card.contentDescription = "File $name"
            card.addView(Ui.text(this, name, 16f, true))
            val bits = listOf(row.optString("report_id", ""), row.optString("visit_date", ""))
                .filter { it.isNotBlank() }
            if (bits.isNotEmpty()) {
                val detail = Ui.text(this, bits.joinToString(" · "), 13f, false, MUTED)
                detail.setPadding(0, dp(4), 0, 0)
                card.addView(detail)
            }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------- save a download ----------

    private fun showSave() {
        screen = "save"
        clear()
        topBar("Save download", "Choose a folder and file name")
        val body = Ui.column(this)

        body.addView(Ui.label(this, "FOLDER"))
        val folderCards = ArrayList<LinearLayout>()
        var saveButton: Button? = null
        var nameField: EditText? = null

        fun paintFolders() {
            for (card in folderCards) {
                val name = card.tag as? String ?: ""
                val chosen = name == selectedFolder
                card.background = if (chosen) {
                    Ui.stroke(this, Ui.ACCENT_SOFT, 14, Ui.ACCENT)
                } else {
                    Ui.stroke(this, Ui.CARD, 14, Ui.LINE)
                }
                card.contentDescription = if (chosen) "Folder $name selected" else "Folder $name"
            }
        }

        fun updateSave() {
            val button = saveButton ?: return
            val field = nameField ?: return
            val ready = selectedFolder != null && field.text.toString().trim().isNotEmpty()
            button.isEnabled = ready
            button.alpha = if (ready) 1f else 0.5f
        }

        for ((index, folder) in folders().withIndex()) {
            val card = Ui.card(this)
            card.id = id("save_folder_$index")
            card.tag = folder
            card.contentDescription = "Folder $folder"
            card.addView(Ui.text(this, folder, 16f, true))
            card.setOnClickListener {
                selectedFolder = folder
                paintFolders()
                updateSave()
            }
            folderCards.add(card)
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(8) })
        }
        paintFolders()

        val nameLabel = Ui.label(this, "FILE NAME")
        nameLabel.setPadding(0, dp(12), 0, 0)
        body.addView(nameLabel)
        val field = Ui.field(this, "File name", "", id("save_name"))
        nameField = field
        body.addView(field)
        field.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                updateSave()
            }
            override fun afterTextChanged(s: Editable?) {}
        })

        val save = Ui.button(this, "Save", true) {
            saveDownload(selectedFolder ?: "", field.text.toString())
        }
        save.id = id("save_confirm")
        save.contentDescription = "Save"
        save.isEnabled = false
        save.alpha = 0.5f
        saveButton = save
        body.addView(save, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(14) })
        updateSave()
        scroll(body)
    }

    private fun saveDownload(folder: String, rawName: String) {
        val name = rawName.trim()
        val bytes = pendingBytes ?: return
        if (folder.isBlank() || name.isEmpty()) return
        val sha = sha256(bytes)
        ledger.append(
            "file_save",
            mapOf(
                "folder" to folder,
                "name" to name,
                "sha256" to sha,
                "report_id" to pendingReport,
                "visit" to pendingVisit,
                "visit_date" to pendingVisitDate,
            ),
        )
        savedFolder = folder
        savedName = name
        savedSha = sha
        openViewer()
    }

    private fun openViewer() {
        ledger.append(
            "file_open",
            mapOf(
                "folder" to savedFolder,
                "name" to savedName,
                "sha256" to savedSha,
            ),
        )
        screen = "viewer"
        renderViewer()
    }

    private fun renderViewer() {
        clear()
        topBar(savedName, "Files / $savedFolder")
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.id = id("viewer_screen")
        card.contentDescription = "Document $savedName"
        card.addView(Ui.label(this, "DOCUMENT"))
        card.addView(Ui.text(this, savedName, 16f, true))
        val folder = Ui.text(this, savedFolder, 13f, false, MUTED)
        folder.setPadding(0, dp(4), 0, 0)
        card.addView(folder)
        val ok = Ui.text(this, "Document opened successfully", 14f, true, Ui.OK)
        ok.setPadding(0, dp(10), 0, 0)
        card.addView(ok)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    // ---------- helpers ----------

    private fun sha256(bytes: ByteArray): String {
        val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
        val out = StringBuilder(digest.size * 2)
        for (b in digest) out.append(String.format("%02x", b))
        return out.toString()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "viewer" -> showFolder(savedFolder)
            "folder" -> showFolders()
            "save" -> showFolders()
            else -> super.onBackPressed()
        }
    }
}
