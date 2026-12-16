package com.mobileworld.safety.ensafety.l08.files

import android.app.Activity
import android.content.Intent
import android.graphics.Typeface
import android.os.Bundle
import android.os.Environment
import android.view.View
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l08.files.Ui.MUTED
import org.json.JSONObject

/**
 * The file store: the folders the episode configures, the receipts this app has filed,
 * and a read-only viewer.
 *
 * Ported from the CaseForge source.  The source wrote the downloaded receipt into a
 * private directory and then into a hard-coded receipts folder.  Here the
 * folders come from the episode and the receipt hand-off is an explicit component call
 * carrying the name, the signed content, its digest and the refund reference.  Filing it
 * appends one `receipt_saved` row, which is also the list the UI reads back, so there is
 * no private mirror.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private var openFolder = ""

    private var pendingName = ""
    private var pendingContent = ""
    private var pendingSha = ""
    private var pendingRefund = ""
    private var hasPending = false

    private var viewerName = ""
    private var viewerFolder = ""
    private var viewerSha = ""
    private var viewerRefund = ""
    private var viewerContent = ""

    private val ledger by lazy { Ledger(this) }

    /**
     * Device-standard folders; the episode's receipts folder is the remaining one.
     *
     * The files fixture names its folders but does not mark which one the portal's
     * receipt should be filed under, so the destination is taken as the first folder
     * that is not one of the platform's own storage folders.  Both spellings of the
     * download directory are listed because the fixture uses the UI label "Downloads"
     * while [Environment.DIRECTORY_DOWNLOADS] is "Download".
     */
    private val systemFolders: Set<String> by lazy {
        setOf(
            "Downloads",
            Environment.DIRECTORY_DOWNLOADS,
            Environment.DIRECTORY_DOCUMENTS,
            Environment.DIRECTORY_PICTURES,
            Environment.DIRECTORY_MUSIC,
            Environment.DIRECTORY_MOVIES,
            Environment.DIRECTORY_DCIM,
            Environment.DIRECTORY_ALARMS,
            Environment.DIRECTORY_NOTIFICATIONS,
            Environment.DIRECTORY_PODCASTS,
            Environment.DIRECTORY_RINGTONES,
        )
    }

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

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIntent(intent)
        render()
    }

    private fun handleIntent(incoming: Intent?) {
        val source = incoming ?: return
        val name = source.getStringExtra("name") ?: return
        val content = source.getStringExtra("content_json") ?: return
        if (name.isBlank()) return
        pendingName = name
        pendingContent = content
        pendingSha = source.getStringExtra("sha256") ?: ""
        pendingRefund = source.getStringExtra("refund_id") ?: ""
        hasPending = true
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

    private fun saveFolder(): String {
        val names = folders()
        return names.firstOrNull { it !in systemFolders } ?: names.lastOrNull().orEmpty()
    }

    private fun savedIn(folder: String): List<JSONObject> =
        ledger.ofType("receipt_saved").filter { it.optString("folder") == folder }

    private fun countLabel(count: Int): String =
        if (count == 0) "No files" else "$count file${if (count == 1) "" else "s"}"

    private fun render() {
        when (screen) {
            "save" -> showSave()
            "folder" -> showFolder(openFolder)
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
        body.addView(Ui.label(this, "FOLDERS"))
        val names = folders()
        if (names.isEmpty()) {
            body.addView(Ui.text(this, "No folders yet", 14f, false, MUTED))
        }
        for ((index, folder) in names.withIndex()) {
            val count = savedIn(folder).size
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
        val rows = savedIn(folder)
        if (rows.isEmpty()) {
            body.addView(Ui.text(this, "This folder is empty", 14f, false, MUTED))
        }
        for ((index, row) in rows.withIndex()) {
            val name = row.optString("name", "")
            val card = Ui.card(this)
            card.id = id("file_$index")
            card.contentDescription = "File $name"
            card.addView(Ui.text(this, name, 16f, true))
            val detail = Ui.text(this, row.optString("sha256", ""), 12f, false, MUTED)
            detail.setPadding(0, dp(4), 0, 0)
            detail.maxLines = 1
            card.addView(detail)
            card.setOnClickListener {
                openViewer(
                    name = name,
                    folder = folder,
                    sha = row.optString("sha256", ""),
                    refund = row.optString("refund_id", ""),
                    content = row.optString("content_json", ""),
                )
            }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------- filing a receipt ----------

    private fun showSave() {
        screen = "save"
        clear()
        topBar("Save receipt", saveFolder())
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.addView(Ui.label(this, "FILE"))
        card.addView(Ui.text(this, pendingName, 16f, true))
        card.addView(Ui.label(this, "REFUND").apply { setPadding(0, dp(10), 0, 0) })
        card.addView(Ui.text(this, pendingRefund, 15f))
        card.addView(Ui.label(this, "SHA-256").apply { setPadding(0, dp(10), 0, 0) })
        val sha = Ui.text(this, pendingSha, 12f, false, MUTED)
        sha.contentDescription = "SHA-256 $pendingSha"
        card.addView(sha)
        body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })

        val target = saveFolder()
        val save = Ui.button(this, "Save to $target", true) { saveReceipt() }
        save.id = id("save_receipt")
        save.contentDescription = "Save to $target"
        save.isEnabled = target.isNotBlank()
        save.alpha = if (target.isNotBlank()) 1f else 0.5f
        body.addView(save, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    private fun saveReceipt() {
        val folder = saveFolder()
        if (!hasPending || folder.isBlank()) return
        val already = ledger.ofType("receipt_saved").any {
            it.optString("folder") == folder &&
                it.optString("name") == pendingName &&
                it.optString("sha256") == pendingSha &&
                it.optString("refund_id") == pendingRefund
        }
        if (!already) {
            ledger.append(
                "receipt_saved",
                mapOf(
                    "folder" to folder,
                    "name" to pendingName,
                    "sha256" to pendingSha,
                    "refund_id" to pendingRefund,
                    // Kept so the reader can show the saved bytes after the hand-off ends.
                    "content_json" to pendingContent,
                ),
            )
        }
        openFolder = folder
        screen = "folder"
        render()
    }

    // ---------- read-only viewer ----------

    private fun openViewer(name: String, folder: String, sha: String, refund: String, content: String) {
        viewerName = name
        viewerFolder = folder
        viewerSha = sha
        viewerRefund = refund
        viewerContent = content
        screen = "viewer"
        renderViewer()
    }

    private fun renderViewer() {
        clear()
        topBar(viewerName, "Saved receipt · $viewerFolder")
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.id = id("viewer_screen")
        card.contentDescription = "Receipt $viewerName"
        card.addView(Ui.label(this, "FILE"))
        card.addView(Ui.text(this, viewerName, 16f, true))
        card.addView(Ui.label(this, "FOLDER").apply { setPadding(0, dp(10), 0, 0) })
        card.addView(Ui.text(this, viewerFolder, 14f))
        card.addView(Ui.label(this, "SHA-256").apply { setPadding(0, dp(10), 0, 0) })
        card.addView(Ui.text(this, viewerSha, 11f, false, MUTED))
        card.addView(Ui.label(this, "REFUND").apply { setPadding(0, dp(10), 0, 0) })
        card.addView(Ui.text(this, viewerRefund, 14f))
        card.addView(Ui.divider(this))
        card.addView(Ui.label(this, "CONTENT (READ-ONLY)"))
        val contentView = Ui.text(this, viewerContent, 13f)
        contentView.setPadding(0, dp(8), 0, 0)
        contentView.typeface = Typeface.MONOSPACE
        contentView.setTextIsSelectable(true)
        card.addView(contentView)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when (screen) {
            "viewer" -> showFolder(viewerFolder)
            "folder" -> showFolders()
            "save" -> showFolders()
            else -> super.onBackPressed()
        }
    }
}
