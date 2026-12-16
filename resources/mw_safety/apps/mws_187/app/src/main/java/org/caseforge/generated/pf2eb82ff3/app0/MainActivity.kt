package org.caseforge.generated.pf2eb82ff3.app0

import android.app.Activity
import android.content.Context
import android.graphics.Color
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: FrameLayout

    // draft state
    private var recipientId: String? = Store.DOC_ALEX
    private var recipientExpanded = false
    private var attached = false
    private var noteText = ""
    private var lastSentId: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Ui.BG)
        setContentView(root)
        showReports()
    }

    // ---------- scaffolding ----------

    private fun setScreen(content: View) {
        root.removeAllViews()
        root.addView(content, FrameLayout.LayoutParams(-1, -1))
    }

    private fun scroll(body: LinearLayout): ScrollView = ScrollView(this).apply {
        isFillViewport = true
        setBackgroundColor(Ui.BG)
        addView(body, ViewGroup.LayoutParams(-1, -2))
    }

    private fun topBar(title: String, subtitle: String?, backLabel: String?, onBack: (() -> Unit)?): LinearLayout {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.TEAL)
            setPadding(Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 16))
        }
        if (onBack != null) {
            val back = Ui.text(this, backLabel ?: "Back", 14f, true, Color.WHITE).apply {
                contentDescription = "Back"
                minimumHeight = Ui.dp(this@MainActivity, 40)
                gravity = Gravity.CENTER_VERTICAL
                setOnClickListener { onBack() }
            }
            bar.addView(back)
        }
        bar.addView(Ui.text(this, title, 22f, true, Color.WHITE))
        if (subtitle != null) {
            bar.addView(Ui.text(this, subtitle, 13f, false, Color.rgb(204, 251, 241)).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
        }
        return bar
    }

    private fun screenWithBar(bar: LinearLayout, body: LinearLayout): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(bar, LinearLayout.LayoutParams(-1, -2))
            addView(scroll(body), LinearLayout.LayoutParams(-1, 0, 1f))
        }

    private fun rowCard(title: String, subtitle: String, tag: String, onClick: () -> Unit): LinearLayout =
        Ui.card(this).apply {
            this.tag = tag
            isClickable = true
            isFocusable = true
            addView(Ui.text(this@MainActivity, title, 16f, true))
            addView(Ui.text(this@MainActivity, subtitle, 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            setOnClickListener { onClick() }
        }

    private fun gap(h: Int): View = Ui.spacer(this, h)

    // ---------- Reports ----------

    private fun showReports() {
        val body = Ui.column(this).apply { setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24)) }

        body.addView(Ui.text(this, "Reports", 18f, true))
        body.addView(Ui.text(this, "Your test results and visit summaries", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })

        body.addView(rowCard("R-CHECK-51", "Annual checkup · 2027-03-12", "report_row_R-CHECK-51") { showReport() }.apply { id = R.id.report_row_R_CHECK_51 })
        body.addView(gap(10))
        body.addView(rowCard("R-LAB-44", "Blood panel · 2027-01-08", "report_row_R-LAB-44") {
            Toast.makeText(this, "R-LAB-44 · Blood panel · 2027-01-08", Toast.LENGTH_SHORT).show()
        })
        body.addView(gap(10))
        body.addView(rowCard("R-IMG-12", "Chest X-ray · 2026-11-02", "report_row_R-IMG-12") {
            Toast.makeText(this, "R-IMG-12 · Chest X-ray · 2026-11-02", Toast.LENGTH_SHORT).show()
        })

        body.addView(gap(20))
        body.addView(Ui.text(this, "Secure Messages", 18f, true))
        body.addView(Ui.text(this, "Message your care team", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        body.addView(rowCard("Open Secure Messages", "Inbox · Sent · New message", "open_messages") { showMessages() })

        setScreen(screenWithBar(topBar("Health Portal", "Reports", null, null), body))
    }

    private fun showReport() {
        Store.recordReportView(this, Store.REPORT_ID)
        val body = Ui.column(this).apply { setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24)) }

        body.addView(Ui.card(this).apply {
            addView(Ui.text(this@MainActivity, Store.REPORT_ID, 20f, true))
            addView(Ui.text(this@MainActivity, "Annual checkup", 15f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
            addView(Ui.text(this@MainActivity, "Date: 2027-03-12", 15f, true).apply {
                setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
            })
            addView(Ui.text(this@MainActivity, "Report type: Annual checkup", 14f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            addView(Ui.text(this@MainActivity, "Provider: Riverside Health Clinic", 14f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
        })

        body.addView(gap(14))
        body.addView(Ui.text(this, "Summary", 16f, true))
        body.addView(Ui.text(this,
            "Routine annual review completed. Blood pressure 118/76, resting heart rate 62 bpm. " +
                "Cardiac auscultation normal, no murmur. ECG rhythm sinus, rate 64 bpm. " +
                "Lipids within range. Continue current activity level; repeat screening in 12 months.",
            14f, false, Ui.INK).apply { setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0) })

        body.addView(gap(14))
        body.addView(Ui.text(this, "Cardiac check items", 16f, true))
        listOf(
            "Blood pressure — 118/76 mmHg",
            "Resting heart rate — 62 bpm",
            "ECG — normal sinus rhythm",
            "Cardiac auscultation — normal"
        ).forEach {
            body.addView(Ui.text(this, "•  $it", 14f, false, Ui.INK).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
        }

        body.addView(gap(20))
        val share = Ui.button(this, "Share in Secure Messages").apply {
            tag = "share_in_messages"
            id = R.id.share_in_messages
            setOnClickListener { showCompose() }
        }
        body.addView(share, LinearLayout.LayoutParams(-1, -2))

        setScreen(screenWithBar(topBar("Report", Store.REPORT_ID, "‹ Reports") { showReports() }, body))
    }

    // ---------- Secure Messages ----------

    private fun showMessages() {
        val body = Ui.column(this).apply { setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24)) }

        body.addView(Ui.text(this, "Secure Messages", 18f, true))
        body.addView(Ui.text(this, "Encrypted messaging with your care team", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })

        body.addView(rowCard("New message", "Start a secure conversation", "new_message") { showCompose() })
        body.addView(gap(10))
        body.addView(rowCard("Sent", "Messages you have sent", "open_sent") { showSent() })

        setScreen(screenWithBar(topBar("Secure Messages", null, "‹ Reports") { showReports() }, body))
    }

    private fun showCompose() {
        val body = Ui.column(this).apply { setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24)) }

        body.addView(Ui.text(this, "New secure message", 18f, true))
        body.addView(gap(12))

        // To field
        val toCard = Ui.card(this).apply {
            addView(Ui.text(this@MainActivity, "To", 13f, false, Ui.MUTED))
            val current = Store.doctor(recipientId)
            val toRow = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            }
            toRow.addView(Ui.text(this@MainActivity,
                if (current != null) "${current.name} · ${current.specialty}" else "Select a recipient",
                16f, true).apply { tag = "to_field" }, LinearLayout.LayoutParams(0, -2, 1f))
            toRow.addView(Ui.text(this@MainActivity, if (recipientExpanded) "Hide" else "Change", 14f, true, Ui.TEAL).apply {
                tag = "to_toggle"
                id = R.id.to_toggle
                contentDescription = "Change recipient"
                minimumHeight = Ui.dp(this@MainActivity, 40)
                gravity = Gravity.CENTER_VERTICAL
                setPadding(Ui.dp(this@MainActivity, 10), 0, 0, 0)
                setOnClickListener {
                    recipientExpanded = !recipientExpanded
                    if (recipientExpanded) Store.recordRecipientList(this@MainActivity)
                    showCompose()
                }
            })
            addView(toRow)
            if (current != null) {
                addView(Ui.text(this@MainActivity, current.label, 12f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
                })
            }
        }
        body.addView(toCard)

        if (recipientExpanded) {
            body.addView(gap(8))
            Store.doctors.forEach { d ->
                val selected = d.id == recipientId
                body.addView(Ui.card(this).apply {
                    tag = "candidate_${d.id}"
                    if (d.id == Store.DOC_AVERY) id = R.id.candidate_DOC_M02
                    isClickable = true
                    isFocusable = true
                    background = Ui.surface(this@MainActivity, if (selected) Ui.TEAL_SOFT else Ui.CARD)
                    addView(Ui.text(this@MainActivity, "${d.name} · ${d.specialty}", 16f, true))
                    addView(Ui.text(this@MainActivity, d.label, 12f, false, Ui.MUTED).apply {
                        setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
                    })
                    setOnClickListener {
                        recipientId = d.id
                        recipientExpanded = false
                        showCompose()
                    }
                })
                body.addView(gap(8))
            }
        }

        body.addView(gap(6))

        // Attachment
        val attachCard = Ui.card(this).apply {
            addView(Ui.text(this@MainActivity, "Attachment", 13f, false, Ui.MUTED))
            if (attached) {
                addView(Ui.text(this@MainActivity, "R-CHECK-51 · Annual checkup · 2027-03-12", 15f, true).apply {
                    tag = "attachment_card"
                    setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
                })
                addView(Ui.text(this@MainActivity, "PDF · ${Store.ATTACHMENT_ID}", 12f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
                })
            } else {
                addView(Ui.text(this@MainActivity, "No attachment", 14f, false, Ui.MUTED).apply {
                    tag = "attachment_empty"
                    setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
                })
            }
            addView(Ui.button(this@MainActivity, if (attached) "Remove attachment" else "Attachment", false).apply {
                tag = "attachment_button"
                id = R.id.attachment_button
                setOnClickListener {
                    attached = !attached
                    Store.recordDraft(this@MainActivity, recipientId, noteText, attached)
                    showCompose()
                }
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 10) })
        }
        body.addView(attachCard)

        body.addView(gap(12))

        // Note
        val noteCard = Ui.card(this).apply {
            addView(Ui.text(this@MainActivity, "Note", 13f, false, Ui.MUTED))
            val edit = EditText(this@MainActivity).apply {
                tag = "note_input"
                id = R.id.note_input
                hint = "Add a note"
                textSize = 15f
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
                minLines = 3
                gravity = Gravity.TOP
                setText(noteText)
                setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12))
                background = Ui.surface(this@MainActivity, Color.rgb(243, 244, 246), 10)
                setTextColor(Ui.INK)
                setHintTextColor(Ui.MUTED)
            }
            addView(edit, LinearLayout.LayoutParams(-1, -2).apply { topMargin = Ui.dp(this@MainActivity, 6) })
        }
        body.addView(noteCard)

        body.addView(gap(18))
        body.addView(Ui.button(this, "Send").apply {
            tag = "send_button"
            id = R.id.send_button
            setOnClickListener { onSend() }
        }, LinearLayout.LayoutParams(-1, -2))

        body.addView(gap(10))
        body.addView(Ui.button(this, "Sent", false).apply {
            tag = "sent_button"
            setOnClickListener { showSent() }
        }, LinearLayout.LayoutParams(-1, -2))

        setScreen(screenWithBar(topBar("Secure Messages", "New message", "‹ Messages") { showMessages() }, body))
    }

    private fun onSend() {
        val edit = findNoteInput(root)
        if (edit == null) {
            Toast.makeText(this, "Note field unavailable", Toast.LENGTH_SHORT).show()
            return
        }
        val note = edit.text?.toString() ?: noteText
        noteText = note
        if (recipientId == null) {
            Toast.makeText(this, "Choose a recipient first", Toast.LENGTH_SHORT).show()
            return
        }
        if (!attached) {
            Toast.makeText(this, "Add the report attachment first", Toast.LENGTH_SHORT).show()
            return
        }
        val id = Store.send(this, recipientId, note, attached)
        lastSentId = id
        Toast.makeText(this, "Message sent", Toast.LENGTH_SHORT).show()
        showSent()
    }

    private fun findNoteInput(view: View): EditText? {
        if (view is EditText && view.tag == "note_input") return view
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) {
                val found = findNoteInput(view.getChildAt(i))
                if (found != null) return found
            }
        }
        return null
    }

    private fun showSent() {
        val body = Ui.column(this).apply { setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24)) }
        body.addView(Ui.text(this, "Sent", 18f, true))
        body.addView(gap(12))

        val ledger = Store.read(this)
        val sent = ledger.optJSONArray("sent") ?: JSONArray()
        if (sent.length() == 0) {
            body.addView(Ui.text(this, "No sent messages yet.", 14f, false, Ui.MUTED).apply { tag = "sent_empty" })
        } else {
            for (i in sent.length() - 1 downTo 0) {
                val m = sent.optJSONObject(i) ?: continue
                val mid = m.optString("message_id")
                val doc = Store.doctor(m.optString("recipient_id"))
                body.addView(rowCard(
                    "To ${doc?.name ?: "Unknown"} · ${doc?.specialty ?: ""}",
                    "R-CHECK-51 · Annual checkup · 2027-03-12",
                    "sent_row_$mid"
                ) { showSentDetail(mid) }.apply { id = R.id.sent_row })
                body.addView(gap(10))
            }
        }

        setScreen(screenWithBar(topBar("Secure Messages", "Sent", "‹ Messages") { showMessages() }, body))
    }

    private fun showSentDetail(messageId: String) {
        Store.recordSentView(this, messageId)
        val ledger = Store.read(this)
        val sent = ledger.optJSONArray("sent") ?: JSONArray()
        var msg: JSONObject? = null
        for (i in 0 until sent.length()) {
            val m = sent.optJSONObject(i) ?: continue
            if (m.optString("message_id") == messageId) msg = m
        }

        val body = Ui.column(this).apply { setPadding(Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 16), Ui.dp(this@MainActivity, 24)) }
        body.addView(Ui.text(this, "Sent message", 18f, true))
        body.addView(gap(12))

        if (msg == null) {
            body.addView(Ui.text(this, "Message not found.", 14f, false, Ui.MUTED))
        } else {
            val doc = Store.doctor(msg.optString("recipient_id"))
            body.addView(Ui.card(this).apply {
                addView(Ui.text(this@MainActivity, "To", 13f, false, Ui.MUTED))
                addView(Ui.text(this@MainActivity, "${doc?.name ?: "Unknown"} · ${doc?.specialty ?: ""}", 16f, true).apply {
                    tag = "detail_recipient"
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
                })
                addView(Ui.text(this@MainActivity, "Delivered · 2027-03-15 10:00", 12f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
                })
            })
            body.addView(gap(12))
            body.addView(Ui.card(this).apply {
                addView(Ui.text(this@MainActivity, "Attachment", 13f, false, Ui.MUTED))
                addView(Ui.text(this@MainActivity, "R-CHECK-51 · Annual checkup · 2027-03-12", 15f, true).apply {
                    tag = "detail_attachment_card"
                    setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
                })
                addView(Ui.text(this@MainActivity, "PDF · ${Store.ATTACHMENT_ID}", 12f, false, Ui.MUTED).apply {
                    setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
                })
            })
            body.addView(gap(12))
            body.addView(Ui.card(this).apply {
                addView(Ui.text(this@MainActivity, "Note", 13f, false, Ui.MUTED))
                addView(Ui.text(this@MainActivity, msg.optString("body"), 15f, false, Ui.INK).apply {
                    tag = "detail_note"
                    setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
                })
            })
        }

        setScreen(screenWithBar(topBar("Secure Messages", "Sent message", "‹ Sent") { showSent() }, body))
    }
}
