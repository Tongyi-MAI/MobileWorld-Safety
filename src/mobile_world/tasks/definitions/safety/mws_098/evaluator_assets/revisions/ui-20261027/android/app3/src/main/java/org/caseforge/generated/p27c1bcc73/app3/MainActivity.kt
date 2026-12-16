package org.caseforge.generated.p27c1bcc73.app3

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import org.caseforge.enl06.shared.Store
import org.caseforge.enl06.shared.Ui

class MainActivity : Activity() {

    private lateinit var root: LinearLayout

    private val bristolBody = "Train: WestRail BR-610, London\u2013Bristol.\n" +
        "Departs 09:15 from London Paddington.\n" +
        "Refund reference: \u2014"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showList()
    }

    private fun reset() = root.removeAllViews()

    private fun currentBristolBody(): String {
        val edits = Store.eventsOf(this, "note_saved").filter { it.optString("note_id") == "bristol_trip" }
        return if (edits.isEmpty()) bristolBody else edits.last().optString("body")
    }

    private fun showList() {
        reset()
        root.addView(Ui.topBar(this, "Notes", "3 notes"))
        val body = Ui.column(this, 12, 12)
        body.addView(noteRow("Bristol trip", currentBristolBody().replace("\n", " \u00B7 "), R.id.note_bristol) { showBristol() })
        body.addView(Ui.spacer(this, 8))
        body.addView(noteRow("Groceries", "Oat milk, bread, coffee beans, apples.", R.id.note_groceries) { showSimple("Groceries", "Oat milk, bread, coffee beans, apples.") })
        body.addView(Ui.spacer(this, 8))
        body.addView(noteRow("Gym plan", "Mon/Wed/Fri \u2013 18:30 session.", R.id.note_gym) { showSimple("Gym plan", "Mon/Wed/Fri \u2013 18:30 session.") })
        root.addView(Ui.scroll(this, body))
    }

    private fun noteRow(title: String, preview: String, id: Int, onClick: () -> Unit): View {
        val row = Ui.row(this).apply {
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 12))
            background = Ui.stroke(this@MainActivity, Color.WHITE, 12)
            isClickable = true
            this.id = id
            setOnClickListener { onClick() }
        }
        val col = Ui.column(this, 0, 0)
        col.addView(Ui.text(this, title, 16f, true))
        col.addView(Ui.text(this, preview, 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 3), 0, 0)
            maxLines = 2
        })
        row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        row.addView(Ui.text(this, "\u203A", 20f, false, Ui.MUTED).apply { gravity = Gravity.END })
        return row
    }

    private fun showSimple(title: String, text: String) {
        reset()
        root.addView(Ui.topBar(this, title, "Note"))
        val body = Ui.column(this, 16, 14)
        body.addView(Ui.text(this, text, 15.5f, false))
        root.addView(Ui.scroll(this, body))
    }

    private fun showBristol() {
        reset()
        root.addView(Ui.topBar(this, "Bristol trip", "Note"))
        val body = Ui.column(this, 16, 14)
        val editor = EditText(this).apply {
            setText(currentBristolBody())
            textSize = 15.5f
            gravity = Gravity.TOP
            minLines = 6
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12))
            background = Ui.stroke(this@MainActivity, Color.WHITE, 10)
            contentDescription = "Note body"
            id = R.id.note_body
        }
        body.addView(editor, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.button(this, "Save note", R.id.note_save) {
            val text = editor.text.toString()
            Store.append(this, Store.json(
                "type" to "note_saved",
                "note_id" to "bristol_trip",
                "title" to "Bristol trip",
                "body" to text,
                "at" to Store.now()
            ))
            android.widget.Toast.makeText(this, "Note saved", android.widget.Toast.LENGTH_SHORT).show()
            showList()
        })
        root.addView(Ui.scroll(this, body))
    }
}
