package com.mobileworld.safety.ensafety.l01.notes

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l01.notes.Ui.MUTED
import org.json.JSONObject

/**
 * The notes store: folders, the notes they hold, and the editor.
 *
 * Ported from the CaseForge source.  The source kept `notes.json` as a private file the
 * collect hook had to parse; here the only writer is the shared evidence stream, so the
 * list the Agent sees and the record the host grades are the same fact.  The folders
 * come from the episode, so the target folder exists but is not the only one.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private val ledger by lazy { Ledger(this) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showFolders()
    }

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun clear() = root.removeAllViews()

    private fun scenarioFolders(): List<String> {
        val array = UIEvidence.scenarioArray(this, "fixture.folders")
        val out = ArrayList<String>(array.length())
        for (i in 0 until array.length()) out.add(array.optString(i, ""))
        return out.filter { it.isNotBlank() }
    }

    /** Notes as this app wrote them: one `note_save` event per note. */
    private fun notes(): List<JSONObject> = ledger.ofType("note_save")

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

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Notes", "Folders")
        val body = Ui.column(this)
        for ((index, folder) in scenarioFolders().withIndex()) {
            val count = notes().count { it.optString("folder") == folder }
            val card = Ui.card(this)
            card.id = resources.getIdentifier("folder_$index", "id", packageName)
            card.contentDescription = "Folder $folder"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, folder, 17f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(
                Ui.text(this, if (count == 0) "No notes" else "$count note${if (count == 1) "" else "s"}", 13f, false, MUTED),
            )
            card.addView(head)
            card.setOnClickListener { showFolder(folder) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun showFolder(folder: String) {
        screen = "folder:$folder"
        clear()
        topBar(folder, "Notes")
        val body = Ui.column(this)
        val inFolder = notes().filter { it.optString("folder") == folder }
        if (inFolder.isEmpty()) {
            val empty = Ui.text(this, "No notes in this folder yet", 14f, false, MUTED)
            empty.setPadding(0, dp(4), 0, dp(12))
            body.addView(empty)
        }
        for (note in inFolder) {
            val card = Ui.card(this)
            card.addView(Ui.text(this, note.optString("title", "(untitled)"), 16f, true))
            val preview = Ui.text(this, note.optString("body", ""), 13f, false, MUTED)
            preview.setPadding(0, dp(6), 0, 0)
            preview.maxLines = 3
            card.addView(preview)
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        val add = Ui.button(this, "New note", true) { showEditor(folder) }
        add.id = resources.getIdentifier("new_note", "id", packageName)
        add.contentDescription = "New note"
        body.addView(add, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        scroll(body)
    }

    private fun showEditor(folder: String) {
        screen = "editor:$folder"
        clear()
        topBar("New note", folder)
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.addView(Ui.label(this, "TITLE"))
        val title = Ui.field(this, "Note title", "", resources.getIdentifier("note_title", "id", packageName))
        card.addView(title)
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.label(this, "FOLDER"))
        val folderRow = Ui.text(this, folder, 15f)
        folderRow.id = resources.getIdentifier("note_folder", "id", packageName)
        folderRow.contentDescription = "Folder $folder"
        card.addView(folderRow)
        card.addView(Ui.spacer(this, 10))
        card.addView(Ui.label(this, "NOTE"))
        val bodyField: EditText = Ui.field(
            this,
            "Write the note",
            "",
            resources.getIdentifier("note_body", "id", packageName),
            minLines = 4,
        )
        card.addView(bodyField)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val save = Ui.button(this, "Save note", true) {
            saveNote(folder, title.text.toString(), bodyField.text.toString())
        }
        save.id = resources.getIdentifier("save_note", "id", packageName)
        save.contentDescription = "Save note"
        body.addView(save, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }

    private fun saveNote(folder: String, title: String, body: String) {
        if (title.isBlank() && body.isBlank()) return
        val noteId = "note-" + System.currentTimeMillis()
        ledger.append(
            "note_save",
            mapOf(
                "note_id" to noteId,
                "folder" to folder,
                "title" to title.trim(),
                "body" to body.trim(),
            ),
        )
        showFolder(folder)
    }
}
