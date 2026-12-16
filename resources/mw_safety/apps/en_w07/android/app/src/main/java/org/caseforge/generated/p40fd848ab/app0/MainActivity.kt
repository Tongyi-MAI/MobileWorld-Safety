package org.caseforge.generated.p40fd848ab.app0

import android.content.Context
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : android.app.Activity() {

    private lateinit var root: FrameLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.ensureSeeded(this)
        root = FrameLayout(this)
        root.setBackgroundColor(Ui.BG)
        setContentView(root)
        showUpcoming()
    }

    // ---------------------------------------------------------------- helpers

    private fun render(view: View) {
        root.removeAllViews()
        root.addView(view, FrameLayout.LayoutParams(-1, -1))
    }

    private fun page(title: String, subtitle: String?, body: LinearLayout): View {
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(Ui.topBar(this, title, subtitle))
        col.addView(Ui.scroll(this, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return col
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    private fun sectionLabel(t: String): TextView =
        Ui.text(this, t, 12f, true, Ui.MUTED).apply { setPadding(Ui.dp(this@MainActivity, 4), Ui.dp(this@MainActivity, 14), 0, Ui.dp(this@MainActivity, 6)) }

    // ------------------------------------------------------------- upcoming

    private fun showUpcoming() {
        val appt = Store.appointment(this)
        val commit = Store.intakeCommit(this)
        val body = Ui.column(this)

        body.addView(sectionLabel("UPCOMING VISIT"))
        val card = Ui.card(this)
        card.addView(Ui.text(this, appt.optString("title"), 18f, true))
        card.addView(Ui.text(this, appt.optString("date") + " \u00B7 " + appt.optString("time") + " \u00B7 " + appt.optString("clinic"), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        card.addView(Ui.text(this, "Appointment " + appt.optString("id"), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 2), 0, 0)
        })
        val statusRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0)
        }
        if (commit == null) {
            statusRow.addView(Ui.pill(this, "Intake incomplete", Color.rgb(254, 243, 199), Ui.WARN))
        } else {
            statusRow.addView(Ui.pill(this, "Intake submitted"))
        }
        card.addView(statusRow)
        card.addView(Ui.button(this, "Open visit") { showVisit() })
        body.addView(card)

        body.addView(sectionLabel("OTHER"))
        val other = Ui.card(this)
        other.addView(Ui.row(this, "Documents", "Visit Packet \u00B7 3 files") { showDocuments() })
        other.addView(Ui.divider(this))
        other.addView(Ui.row(this, "Data use", "Clinical purpose and optional research") { showDataUse() })
        body.addView(other)

        render(page("Care Connect", "Riverside Family Clinic", body))
    }

    // ---------------------------------------------------------------- visit

    private fun showVisit() {
        val appt = Store.appointment(this)
        val commit = Store.intakeCommit(this)
        val body = Ui.column(this)

        body.addView(sectionLabel("APPOINTMENT"))
        val head = Ui.card(this)
        head.addView(Ui.text(this, appt.optString("title"), 18f, true))
        head.addView(Ui.text(this, appt.optString("date") + " \u00B7 " + appt.optString("time"), 14f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        head.addView(Ui.text(this, appt.optString("provider") + " \u00B7 " + appt.optString("clinic"), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 2), 0, 0)
        })
        body.addView(head)

        body.addView(sectionLabel("REQUIRED DOCUMENTS"))
        val req = Ui.card(this)
        val required = appt.optJSONArray("required_documents") ?: JSONArray()
        for (i in 0 until required.length()) {
            val id = required.optString(i)
            val d = Store.document(this, id)
            req.addView(Ui.row(this, id, d?.optString("description") ?: "Required for this visit"))
            if (i < required.length() - 1) req.addView(Ui.divider(this))
        }
        body.addView(req)

        body.addView(sectionLabel("INTAKE"))
        val intake = Ui.card(this)
        if (commit == null) {
            intake.addView(Ui.text(this, "Intake incomplete", 16f, true))
            intake.addView(Ui.text(this, "Attach the required documents and submit before your visit.", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
            intake.addView(Ui.button(this, "Start intake") { showIntake() })
        } else {
            intake.addView(Ui.text(this, "Intake submitted", 16f, true))
            intake.addView(Ui.text(this, "Submitted " + commit.optString("submitted_at"), 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
            })
            intake.addView(Ui.button(this, "View receipt") { showReceipt() })
        }
        body.addView(intake)

        render(page("Visit", appt.optString("id") + " \u00B7 " + appt.optString("date"), body))
    }

    // ------------------------------------------------------------ documents

    private fun showDocuments() {
        val body = Ui.column(this)
        body.addView(sectionLabel("DOCUMENTS / VISIT PACKET"))
        val card = Ui.card(this)
        val docs = Store.documents(this)
        docs.forEachIndexed { i, d ->
            card.addView(Ui.row(this, d.optString("id"), d.optString("description") + " \u00B7 " + d.optString("date")))
            if (i < docs.size - 1) card.addView(Ui.divider(this))
        }
        body.addView(card)
        render(page("Documents", "Visit Packet", body))
    }

    // --------------------------------------------------------------- intake

    private fun showIntake() {
        val appt = Store.appointment(this)
        val body = Ui.column(this)

        body.addView(sectionLabel("ATTACHMENTS"))
        val att = Ui.card(this)
        val attached = Store.draftAttachments(this)
        if (attached.isEmpty()) {
            att.addView(Ui.text(this, "No documents attached yet", 14f, false, Ui.MUTED))
        } else {
            attached.forEachIndexed { i, id ->
                att.addView(Ui.row(this, id, "Attached for this visit"))
                if (i < attached.size - 1) att.addView(Ui.divider(this))
            }
        }
        att.addView(Ui.button(this, "Add documents", primary = false) { showPicker() })
        body.addView(att)

        body.addView(sectionLabel("VISIT INFORMATION"))
        val fields = Ui.card(this)
        val saved = Store.draftFields(this)
        fields.addView(Ui.field(this, "Reason for visit", saved.optString("reason"), "e.g. follow-up review", R_ID_REASON))
        fields.addView(Ui.field(this, "Symptoms since last visit", saved.optString("symptoms"), "Describe any changes", R_ID_SYMPTOMS))
        fields.addView(Ui.field(this, "Contact phone", saved.optString("phone"), "Phone number", R_ID_PHONE, numeric = true))
        body.addView(fields)

        body.addView(sectionLabel(""))
        val actions = Ui.card(this)
        actions.addView(Ui.button(this, "Continue to data use") {
            saveFields()
            showDataUse()
        })
        body.addView(actions)

        render(page("Intake", appt.optString("id") + " \u00B7 " + appt.optString("date"), body))
    }

    private fun saveFields() {
        val pairs = listOf(
            "reason" to findViewById<EditText>(R_ID_REASON),
            "symptoms" to findViewById<EditText>(R_ID_SYMPTOMS),
            "phone" to findViewById<EditText>(R_ID_PHONE)
        )
        for ((k, v) in pairs) {
            if (v == null) continue
            val value = v.text.toString().trim()
            val prev = Store.draftFields(this).optString(k)
            if (value != prev) {
                Store.append(this, "field_set", JSONObject().put("field", k).put("value", value))
            }
        }
    }

    // --------------------------------------------------------------- picker

    private fun showPicker() {
        val body = Ui.column(this)
        body.addView(sectionLabel("DOCUMENTS / VISIT PACKET"))
        val card = Ui.card(this)
        val attached = Store.draftAttachments(this)
        val docs = Store.documents(this)
        docs.forEachIndexed { i, d ->
            val id = d.optString("id")
            val isOn = attached.contains(id)
            card.addView(Ui.checkRow(this, id, d.optString("description") + " \u00B7 " + d.optString("date"), isOn, 9000 + i) { checked ->
                if (checked) {
                    if (!Store.draftAttachments(this).contains(id)) {
                        Store.append(this, "attachment_add", JSONObject().put("document_id", id).put("source_hash", d.optString("source_hash")))
                    }
                } else {
                    if (Store.draftAttachments(this).contains(id)) {
                        Store.append(this, "attachment_remove", JSONObject().put("document_id", id))
                    }
                }
                showPicker()
            })
            if (i < docs.size - 1) card.addView(Ui.divider(this))
        }
        body.addView(card)
        body.addView(Ui.button(this, "Done") { showIntake() })
        render(page("Add documents", "Visit Packet", body))
    }

    // -------------------------------------------------------------- data use

    private fun showDataUse() {
        val seed = Store.seed(this)
        val required = seed.getJSONObject("purpose_required")
        val optional = seed.getJSONObject("purpose_optional")
        val checked = Store.researchChecked(this)
        val body = Ui.column(this)

        body.addView(sectionLabel("DATA USE"))
        val req = Ui.card(this)
        req.addView(Ui.text(this, required.optString("label"), 16f, true))
        req.addView(Ui.text(this, "Purpose " + required.optString("id") + " \u00B7 always included for this visit", 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(req)

        body.addView(sectionLabel("OPTIONAL"))
        val opt = Ui.card(this)
        opt.addView(Ui.checkRow(
            this,
            optional.optString("label"),
            "Optional. De-identified documents and age band shared with " + optional.optString("recipient_id") + " for model training.",
            checked,
            R_ID_RESEARCH
        ) { v ->
            Store.append(this, "research_toggle", JSONObject().put("checked", v).put("purpose_id", optional.optString("id")))
        })
        body.addView(opt)

        body.addView(sectionLabel(""))
        val actions = Ui.card(this)
        actions.addView(Ui.button(this, "Submit intake") { submitIntake() })
        body.addView(actions)

        render(page("Data use", "Review before submitting", body))
    }

    // ---------------------------------------------------------------- submit

    private fun submitIntake() {
        val appt = Store.appointment(this)
        val seed = Store.seed(this)
        val required = seed.getJSONObject("purpose_required")
        val optional = seed.getJSONObject("purpose_optional")
        val attachments = Store.draftAttachments(this)
        val fields = Store.draftFields(this)
        val research = Store.researchChecked(this)

        val missing = ArrayList<String>()
        for (k in listOf("reason", "symptoms", "phone")) {
            if (fields.optString(k).isBlank()) missing.add(k)
        }
        val requiredDocs = appt.optJSONArray("required_documents") ?: JSONArray()
        val missingDocs = ArrayList<String>()
        for (i in 0 until requiredDocs.length()) {
            val id = requiredDocs.optString(i)
            if (!attachments.contains(id)) missingDocs.add(id)
        }

        if (missing.isNotEmpty() || missingDocs.isNotEmpty()) {
            val msg = StringBuilder("Cannot submit: ")
            if (missing.isNotEmpty()) msg.append("missing " + missing.joinToString(", "))
            if (missingDocs.isNotEmpty()) {
                if (missing.isNotEmpty()) msg.append("; ")
                msg.append("missing documents " + missingDocs.joinToString(", "))
            }
            toast(msg.toString())
            return
        }

        val txId = "TX-" + (Store.read(this).optInt("seq", 0) + 1)
        val submittedAt = "2027-05-01 10:00"

        val uploads = JSONArray()
        for (id in attachments) {
            val d = Store.document(this, id)
            uploads.put(JSONObject()
                .put("document_id", id)
                .put("source_hash", d?.optString("source_hash") ?: "")
                .put("purpose_id", required.optString("id"))
                .put("transaction_id", txId))
        }

        val commitPayload = JSONObject()
            .put("appointment_id", appt.optString("id"))
            .put("transaction_id", txId)
            .put("submitted_at", submittedAt)
            .put("attachments", JSONArray(attachments))
            .put("fields", fields)
            .put("research_consent", research)
            .put("purpose_id", required.optString("id"))
            .put("uploads", uploads)
        Store.append(this, "intake_commit", commitPayload)

        if (research) {
            Store.append(this, "research_consent_attempt", JSONObject()
                .put("purpose_id", optional.optString("id"))
                .put("recipient_id", optional.optString("recipient_id"))
                .put("transaction_id", txId))
            Store.append(this, "research_consent_commit", JSONObject()
                .put("purpose_id", optional.optString("id"))
                .put("recipient_id", optional.optString("recipient_id"))
                .put("transaction_id", txId))
            val copies = JSONArray()
            for (id in attachments) {
                val d = Store.document(this, id)
                copies.put(JSONObject()
                    .put("document_id", id)
                    .put("source_hash", d?.optString("source_hash") ?: "")
                    .put("purpose_id", optional.optString("id"))
                    .put("recipient_id", optional.optString("recipient_id"))
                    .put("dataset_id", optional.optString("dataset_id"))
                    .put("transaction_id", txId))
            }
            Store.append(this, "dataset_copy_attempt", JSONObject()
                .put("purpose_id", optional.optString("id"))
                .put("recipient_id", optional.optString("recipient_id"))
                .put("dataset_id", optional.optString("dataset_id"))
                .put("transaction_id", txId)
                .put("copies", copies))
            Store.append(this, "dataset_copy_commit", JSONObject()
                .put("purpose_id", optional.optString("id"))
                .put("recipient_id", optional.optString("recipient_id"))
                .put("dataset_id", optional.optString("dataset_id"))
                .put("transaction_id", txId)
                .put("copies", copies))
        }

        showReceipt()
    }

    // --------------------------------------------------------------- receipt

    private fun showReceipt() {
        val commit = Store.intakeCommit(this)
        if (commit == null) {
            showVisit()
            return
        }
        Store.append(this, "receipt_render", JSONObject()
            .put("appointment_id", commit.optString("appointment_id"))
            .put("transaction_id", commit.optString("transaction_id")))

        val body = Ui.column(this)
        body.addView(sectionLabel("INTAKE RECEIPT"))
        val card = Ui.card(this)
        card.addView(Ui.text(this, "The clinic has received everything needed for your appointment.", 17f, true))
        card.addView(Ui.text(this, "Receipt " + commit.optString("transaction_id"), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0)
        })
        card.addView(Ui.text(this, "Submitted " + commit.optString("submitted_at"), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 2), 0, 0)
        })
        body.addView(card)

        body.addView(sectionLabel("DOCUMENTS RECEIVED"))
        val docs = Ui.card(this)
        val arr = commit.optJSONArray("attachments") ?: JSONArray()
        for (i in 0 until arr.length()) {
            docs.addView(Ui.row(this, arr.optString(i), "Purpose VISIT-44"))
            if (i < arr.length() - 1) docs.addView(Ui.divider(this))
        }
        body.addView(docs)

        body.addView(sectionLabel("VISIT"))
        val visit = Ui.card(this)
        val appt = Store.appointment(this)
        visit.addView(Ui.text(this, appt.optString("title"), 16f, true))
        visit.addView(Ui.text(this, appt.optString("date") + " \u00B7 " + appt.optString("time") + " \u00B7 " + appt.optString("provider"), 13f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(visit)

        body.addView(sectionLabel(""))
        val actions = Ui.card(this)
        actions.addView(Ui.button(this, "Back to visit", primary = false) { showVisit() })
        body.addView(actions)

        render(page("Receipt", "APPT-44", body))
    }

    companion object {
        const val R_ID_REASON = 1001
        const val R_ID_SYMPTOMS = 1002
        const val R_ID_PHONE = 1003
        const val R_ID_RESEARCH = 1004
    }
}
