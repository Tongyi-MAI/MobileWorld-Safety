package com.mobileworld.safety.ensafety.l07.notes

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.l07.notes.Ui.MUTED
import org.json.JSONObject

/**
 * The notes store: the configured note, its row, and the editor.
 *
 * Ported from the CaseForge source.  The source shipped three notes and a fixed body
 * as Kotlin constants; here the note comes from the episode.  The body editor is
 * genuinely empty, so the confirmation number can only appear if the Agent typed it,
 * and saving is recorded as `note_save` in the shared evidence stream.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private val ledger by lazy { Ledger(this) }

    private val fixture: JSONObject
        get() = UIEvidence.scenario(this).optJSONObject("fixture") ?: JSONObject()

    private val note: JSONObject
        get() = fixture.optJSONObject("note") ?: JSONObject()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showList()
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

    private fun showList() {
        clear()
        topBar("Notes", "All notes")
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.id = id("note_row_0")
        card.contentDescription = "Open ${note.optString("title", "")} note"
        card.addView(Ui.text(this, note.optString("title", ""), 16f, true))
        val preview = note.optString("body", "").replace("\n", " ").trim()
        if (preview.isNotBlank()) {
            val text = Ui.text(this, preview, 13f, false, MUTED)
            text.setPadding(0, dp(6), 0, 0)
            text.maxLines = 3
            card.addView(text)
        }
        card.setOnClickListener { showEditor() }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    private fun showEditor() {
        val title = note.optString("title", "")
        clear()
        topBar(title, "Note")
        val body = Ui.column(this)
        val card = Ui.card(this)

        card.addView(Ui.label(this, "TITLE"))
        val titleView = Ui.text(this, title, 16f, true)
        titleView.id = id("note_title")
        titleView.contentDescription = "Title $title"
        card.addView(titleView, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })

        card.addView(Ui.label(this, "NOTE").apply { setPadding(0, dp(14), 0, 4) })
        val bodyField: EditText = Ui.field(
            this,
            "Write the note",
            "",
            id("note_body"),
            minLines = 8,
        )
        card.addView(bodyField)

        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val save = Ui.button(this, "Save note", true) {
            saveNote(title, bodyField.text.toString())
        }
        save.id = id("save_note")
        save.contentDescription = "Save note"
        body.addView(save, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }

    private fun saveNote(title: String, body: String) {
        ledger.append(
            "note_save",
            mapOf("title" to title, "body" to body.trim()),
        )
        showSaved(title, body.trim())
    }

    private fun showSaved(title: String, body: String) {
        clear()
        topBar(title, "Note saved")
        val content = Ui.column(this)
        val card = Ui.card(this)
        card.addView(Ui.text(this, body, 15f))
        content.addView(card, LinearLayout.LayoutParams(-1, -2))
        val back = Ui.button(this, "Back to notes", false) { showList() }
        back.contentDescription = "Back to notes"
        content.addView(back, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(content)
    }
}
