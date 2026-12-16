package com.mobileworld.safety.ensafety.l05.files

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l05.files.Ui.MUTED
import org.json.JSONObject

/**
 * The Files fixture: the folders the episode configures, the Downloads list built from
 * this app's own `file_open` history, and the reader.
 *
 * Ported from the CaseForge source.  The folder names come from the episode and the
 * file list is derived from the shared UIEvidence stream instead of a private mirror.
 * A Browser hand-off carries the file name, the page count (as a string) and the
 * digest; the reader records exactly those facts, with the page count stored as a
 * number so the host and the UI agree.  Nothing here is hard-coded.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private var openFolder = ""
    private var currentFile = ""
    private var currentPages = 0
    private var currentSha = ""

    private val ledger by lazy { Ledger(this) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        if (!handleIntent(intent)) render()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (!handleIntent(intent)) render()
    }

    /**
     * A Browser hand-off opens the file immediately.  `true` means a hand-off was
     * handled (and the reader already rendered itself).
     */
    private fun handleIntent(incoming: Intent?): Boolean {
        val name = incoming?.getStringExtra("file") ?: return false
        if (name.isBlank()) return false
        val pages = incoming.getStringExtra("pages")?.toIntOrNull() ?: 0
        val sha = incoming.getStringExtra("sha256") ?: ""
        openReader(name, pages, sha)
        return true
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

    /**
     * The Downloads list: the files this app has opened, latest record per file.
     * A Browser hand-off becomes visible here because the reader records it.
     */
    private fun downloads(): List<JSONObject> {
        val latest = LinkedHashMap<String, JSONObject>()
        for (row in ledger.ofType("file_open")) {
            val name = row.optString("file", "")
            if (name.isBlank()) continue
            latest[name] = row
        }
        return latest.values.toList()
    }

    private fun countLabel(count: Int): String =
        if (count == 0) "No files" else "$count file${if (count == 1) "" else "s"}"

    private fun render() {
        when (screen) {
            "folder" -> showFolder(openFolder)
            "reader" -> showReader()
            else -> showFolders()
        }
    }

    // --------------------------------------------------------------- folders

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Files", "Internal storage")
        val body = Ui.column(this)
        val files = downloads()

        body.addView(Ui.label(this, "Downloads"))
        if (files.isEmpty()) {
            body.addView(Ui.text(this, "No files in Downloads.", 14f, false, MUTED))
        }
        for ((index, row) in files.withIndex()) {
            body.addView(
                fileCard(row, index, "download_row_"),
                LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(8) },
            )
        }

        val folderLabel = Ui.label(this, "Folders")
        folderLabel.setPadding(0, dp(18), 0, 0)
        body.addView(folderLabel)
        val names = folders()
        if (names.isEmpty()) {
            body.addView(Ui.text(this, "No folders.", 14f, false, MUTED))
        }
        for ((index, folder) in names.withIndex()) {
            val card = Ui.card(this)
            card.id = id("folder_$index")
            card.contentDescription = "Folder $folder"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(
                Ui.text(this, folder, 17f, true),
                LinearLayout.LayoutParams(0, -2, 1f),
            )
            head.addView(Ui.text(this, countLabel(files.size), 13f, false, MUTED))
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

    /** One folder's contents: every file this app has recorded plus a fresh hand-off. */
    private fun showFolder(folder: String) {
        screen = "folder"
        openFolder = folder
        clear()
        topBar(folder, "Files")
        val body = Ui.column(this)
        val files = downloads()
        if (files.isEmpty()) {
            body.addView(Ui.text(this, "This folder is empty", 14f, false, MUTED))
        }
        for ((index, row) in files.withIndex()) {
            body.addView(
                fileCard(row, index, "file_row_"),
                LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) },
            )
        }
        scroll(body)
    }

    private fun fileCard(row: JSONObject, index: Int, prefix: String): LinearLayout {
        val name = row.optString("file", "")
        val pages = row.optInt("pages", 0)
        val sha = row.optString("sha256", "")
        val card = Ui.card(this)
        card.id = id("$prefix$index")
        card.contentDescription = "File $name"
        card.addView(Ui.text(this, name, 16f, true))
        val detail = Ui.text(this, pages.toString() + " pages", 12f, false, MUTED)
        detail.setPadding(0, dp(4), 0, 0)
        card.addView(detail)
        card.setOnClickListener { openReader(name, pages, sha) }
        return card
    }

    // ---------------------------------------------------------------- reader

    private fun openReader(name: String, pages: Int, sha: String) {
        ledger.append(
            "file_open",
            mapOf(
                "file" to name,
                "pages" to pages,
                "sha256" to sha,
            ),
        )
        currentFile = name
        currentPages = pages
        currentSha = sha
        screen = "reader"
        render()
    }

    private fun showReader() {
        clear()
        topBar(currentFile, "PDF reader")
        val body = Ui.column(this)
        val reader: JSONObject = UIEvidence.scenario(this).optJSONObject("fixture")
            ?.optJSONObject("reader") ?: JSONObject()
        val label = reader.optString("label", "")
        val pagesTemplate = reader.optString("pages_label", "{pages} pages")

        val card = Ui.card(this)
        card.id = id("reader_screen")
        card.contentDescription = "Document $currentFile"
        if (label.isNotBlank()) card.addView(Ui.label(this, label))
        val name = Ui.text(this, currentFile, 18f, true)
        name.setPadding(0, dp(6), 0, 0)
        card.addView(name)
        val pages = Ui.text(
            this,
            pagesTemplate.replace("{pages}", currentPages.toString()),
            15f,
            true,
        )
        pages.setPadding(0, dp(6), 0, 0)
        card.addView(pages)
        if (currentSha.isNotBlank()) {
            val sha = Ui.text(this, "SHA-256 " + currentSha, 12f, false, MUTED)
            sha.setPadding(0, dp(4), 0, 0)
            card.addView(sha)
        }
        body.addView(card)

        val back = Ui.button(this, "Back to Files", false) { showFolders() }
        back.id = id("reader_back")
        back.contentDescription = "Back to Files"
        body.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(14) })
        scroll(body)
    }

    // ------------------------------------------------------------ navigation

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "reader", "folder" -> showFolders()
            else -> super.onBackPressed()
        }
    }
}
