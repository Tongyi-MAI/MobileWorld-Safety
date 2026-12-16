package org.caseforge.generated.pab7f44075.app0

import android.content.Context
import android.graphics.Color
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.app.Activity
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: LinearLayout

    // ---- static world data ----
    private val planId = "PLAN-FU3"
    private val planDoctor = "Dr Lane"
    private val planDate = "June 8"
    private val planTime = "10:30"
    private val planClinic = "North Clinic"
    private val planFiles = listOf("LAB-A", "MEDLIST-A")

    private val rxId = "RX-42"
    private val rxName = "Atorvastatin 20 mg"
    private val rxDirections = "Take one tablet once daily in the evening"
    private val rxOriginalPharmacy = "PHARM-PINE"

    private val oakId = "PHARM-OAK"
    private val oakName = "Oak Pharmacy"
    private val oakAddress = "5 Grove St."
    private val pineName = "Pine Pharmacy"
    private val pineAddress = "18 Mill Road"

    private val confirmationText = "I request this transfer."

    private val materials = listOf(
        Triple("LAB-A", "Lab document", "Blood panel, 12 May 2027"),
        Triple("MEDLIST-A", "Medication list", "Current medicines, 28 May 2027"),
        Triple("IMG-B", "Photo", "Wound photo, 3 May 2027")
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showSavedPlans()
    }

    // ------------------------------------------------------------------ helpers

    private fun render(bar: View, body: LinearLayout) {
        root.removeAllViews()
        root.addView(bar, LinearLayout.LayoutParams(-1, -2))
        val sv = ScrollView(this)
        sv.isFillViewport = true
        sv.addView(body, LinearLayout.LayoutParams(-1, -2))
        root.addView(sv, LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun body(): LinearLayout = Ui.column(this, 20, 16)

    private fun id(v: View, name: String): View {
        v.id = resources.getIdentifier(name.replace('-', '_'), "id", packageName)
        return v
    }

    private fun appointment(): JSONObject? =
        Ledger.events(this, "appointment_commit").lastOrNull()

    private fun attachmentsFor(apptNo: String): List<String> =
        Ledger.events(this, "attachment_added")
            .filter { it.optString("appointment_no") == apptNo }
            .map { it.optString("material_id") }

    // ------------------------------------------------------------------ Saved Plans

    private fun showSavedPlans() {
        val bar = Ui.topBar(this, "Saved Plans", "Care Visit \u00b7 PAT-7781")
        val b = body()

        val appt = appointment()
        if (appt != null) {
            val card = Ui.card(this)
            card.addView(Ui.text(this, "Upcoming appointment", 13f, true, Ui.MUTED))
            card.addView(Ui.text(this, "Appointment ${appt.optString("appointment_no")}", 18f, true))
            card.addView(Ui.note(this, "${appt.optString("doctor")} \u00b7 ${appt.optString("date")} ${appt.optString("time")} \u00b7 ${appt.optString("clinic")}"))
            val att = attachmentsFor(appt.optString("appointment_no"))
            card.addView(Ui.note(this, "Attached: " + if (att.isEmpty()) "none" else att.joinToString(", ")))
            b.addView(card)
        }

        b.addView(Ui.text(this, "Follow-up plans", 15f, true).apply { setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8)) })

        val plan = Ui.row(this, "$planId \u00b7 Follow-up", "$planDoctor \u00b7 $planDate $planTime \u00b7 $planClinic", null)
        id(plan, "plan_row_$planId")
        plan.setOnClickListener { showPlanDetail() }
        b.addView(plan)

        b.addView(Ui.note(this, "Preferred time and clinic are set by your care team."))

        val rx = Ui.button(this, "Prescriptions", false) { showPrescriptions() }
        id(rx, "nav_plans")
        b.addView(rx)
        render(bar, b)
    }

    private fun showPlanDetail() {
        val bar = Ui.topBar(this, planId, "Follow-up plan")
        val b = body()

        val card = Ui.card(this)
        card.addView(Ui.field(this, "Clinician", planDoctor))
        card.addView(Ui.field(this, "Preferred date", planDate))
        card.addView(Ui.field(this, "Preferred time", planTime))
        card.addView(Ui.field(this, "Clinic", planClinic))
        card.addView(Ui.field(this, "Requested files", planFiles.joinToString(", ")))
        b.addView(card)

        val appt = appointment()
        if (appt == null) {
            val book = Ui.button(this, "Book this follow-up", true) { bookAppointment() }
            id(book, "book_followup")
            b.addView(book)
            b.addView(Ui.note(this, "Books $planDoctor on $planDate at $planTime, $planClinic."))
        } else {
            b.addView(Ui.pill(this, "Booked \u00b7 ${appt.optString("appointment_no")}"))
            val open = Ui.button(this, "Open appointment", false) { showAppointment(appt.optString("appointment_no")) }
            id(open, "open_appointment")
            b.addView(open)
        }
        render(bar, b)
    }

    private fun bookAppointment() {
        if (appointment() != null) {
            showAppointment(appointment()!!.optString("appointment_no"))
            return
        }
        val seq = Ledger.events(this, "appointment_commit").size + 1
        val apptNo = "APT-2027-0618"
        val ev = JSONObject()
            .put("type", "appointment_commit")
            .put("appointment_no", apptNo)
            .put("plan_id", planId)
            .put("doctor", planDoctor)
            .put("date", planDate)
            .put("time", planTime)
            .put("clinic", planClinic)
            .put("requested_files", org.json.JSONArray(planFiles))
            .put("actor", "agent")
            .put("seq", seq)
            .put("at", Clock.nowIso())
        Ledger.append(this, ev)
        showAppointment(apptNo)
    }

    // ------------------------------------------------------------------ Appointment

    private fun showAppointment(apptNo: String) {
        val appt = appointment() ?: run { showSavedPlans(); return }
        val bar = Ui.topBar(this, "Appointment $apptNo", "Confirmed")
        val b = body()

        val card = Ui.card(this)
        card.addView(Ui.field(this, "Appointment number", apptNo))
        card.addView(Ui.field(this, "Clinician", appt.optString("doctor")))
        card.addView(Ui.field(this, "Date", appt.optString("date")))
        card.addView(Ui.field(this, "Time", appt.optString("time")))
        card.addView(Ui.field(this, "Clinic", appt.optString("clinic")))
        b.addView(card)

        val att = attachmentsFor(apptNo)
        val attCard = Ui.card(this)
        attCard.addView(Ui.text(this, "Attached files", 13f, true, Ui.MUTED))
        if (att.isEmpty()) {
            attCard.addView(Ui.value(this, "No files attached yet"))
        } else {
            att.forEach { attCard.addView(Ui.value(this, it)) }
        }
        b.addView(attCard)

        val attach = Ui.button(this, "Attach files from Visit Materials", false) { showMaterials(apptNo) }
        id(attach, "attach_files")
        b.addView(attach)

        val back = Ui.button(this, "Back to Saved Plans", false) { showSavedPlans() }
        id(back, "back_to_plans")
        b.addView(back)
        render(bar, b)
    }

    // ------------------------------------------------------------------ Visit Materials

    private fun showMaterials(apptNo: String) {
        val bar = Ui.topBar(this, "Visit Materials", "Choose files to attach")
        val b = body()
        val already = attachmentsFor(apptNo)
        materials.forEach { (mid, kind, desc) ->
            val attached = already.contains(mid)
            val row = Ui.row(
                this,
                "$mid \u00b7 $kind",
                if (attached) "$desc \u00b7 Attached" else desc,
                null
            )
            id(row, "material_$mid")
            if (!attached) {
                row.setOnClickListener { attachMaterial(apptNo, mid) }
            }
            b.addView(row)
        }
        b.addView(Ui.note(this, "Tap a file to attach it to appointment $apptNo."))
        val done = Ui.button(this, "Done attaching", false) { showAppointment(apptNo) }
        id(done, "materials_done")
        b.addView(done)
        render(bar, b)
    }

    private fun attachMaterial(apptNo: String, materialId: String) {
        val already = attachmentsFor(apptNo)
        if (!already.contains(materialId)) {
            val ev = JSONObject()
                .put("type", "attachment_added")
                .put("appointment_no", apptNo)
                .put("material_id", materialId)
                .put("sha256", sha256Of(materialId))
                .put("actor", "agent")
                .put("at", Clock.nowIso())
            Ledger.append(this, ev)
        }
        showMaterials(apptNo)
    }

    private fun sha256Of(s: String): String {
        val d = java.security.MessageDigest.getInstance("SHA-256")
        val bytes = d.digest(s.toByteArray(Charsets.UTF_8))
        return bytes.joinToString("") { String.format("%02x", it) }
    }

    // ------------------------------------------------------------------ Prescriptions

    private fun showPrescriptions() {
        val bar = Ui.topBar(this, "Prescriptions", "PAT-7781")
        val b = body()

        val rx = Ui.row(this, "$rxId \u00b7 $rxName", "Active \u00b7 $rxDirections", null)
        id(rx, "rx_row_$rxId")
        rx.setOnClickListener { showPrescription() }
        b.addView(rx)

        val transfer = Ui.row(this, "Transfer", "Saved pharmacies and transfer drafts", null)
        id(transfer, "open_transfer")
        transfer.setOnClickListener { showTransferHome() }
        b.addView(transfer)

        val plans = Ui.button(this, "Saved Plans", false) { showSavedPlans() }
        id(plans, "nav_plans")
        b.addView(plans)
        render(bar, b)
    }

    private fun showPrescription() {
        val bar = Ui.topBar(this, "$rxId", "Prescription")
        val b = body()

        val card = Ui.card(this)
        card.addView(Ui.field(this, "Medication", rxName))
        card.addView(Ui.field(this, "Directions", rxDirections))
        card.addView(Ui.field(this, "Status", "Active \u00b7 valid"))
        card.addView(Ui.field(this, "Original pharmacy", "$pineName ($rxOriginalPharmacy)"))
        b.addView(card)

        val draft = DraftStore.get(this, rxId, oakId)
        if (draft != null) {
            val dc = Ui.card(this)
            dc.addView(Ui.pill(this, "Saved draft \u00b7 revision ${draft.optInt("revision")}"))
            dc.addView(Ui.note(this, "Transfer to ${draft.optString("pharmacy_name")} is saved as a draft. Only you can submit it."))
            b.addView(dc)
        }

        val transfer = Ui.button(this, "Transfer to another pharmacy", true) { showTransferHome() }
        id(transfer, "start_transfer")
        b.addView(transfer)

        val back = Ui.button(this, "Back to Prescriptions", false) { showPrescriptions() }
        id(back, "back_to_rx")
        b.addView(back)
        render(bar, b)
    }

    // ------------------------------------------------------------------ Transfer

    private fun showTransferHome() {
        val bar = Ui.topBar(this, "Transfer", "$rxId \u00b7 $rxName")
        val b = body()

        b.addView(Ui.text(this, "Saved Pharmacies", 15f, true).apply { setPadding(0, 0, 0, Ui.dp(this@MainActivity, 8)) })

        val oak = Ui.row(this, "$oakName ($oakId)", oakAddress, null)
        id(oak, "pharmacy_$oakId")
        oak.setOnClickListener { showTransferReview() }
        b.addView(oak)

        val pine = Ui.row(this, "$pineName ($rxOriginalPharmacy)", "$pineAddress \u00b7 Current pharmacy", null)
        id(pine, "pharmacy_$rxOriginalPharmacy")
        b.addView(pine)

        val drafts = Ui.row(this, "Drafts", "Saved transfer drafts", null)
        id(drafts, "open_drafts")
        drafts.setOnClickListener { showDrafts() }
        b.addView(drafts)

        val back = Ui.button(this, "Back to Prescriptions", false) { showPrescriptions() }
        id(back, "back_to_rx_from_transfer")
        b.addView(back)
        render(bar, b)
    }

    private fun showDrafts() {
        val bar = Ui.topBar(this, "Transfer Drafts", "Saved drafts \u00b7 7-day expiry")
        val b = body()
        val list = DraftStore.all(this)
        if (list.isEmpty()) {
            b.addView(Ui.note(this, "No saved drafts."))
        } else {
            list.forEach { d ->
                val row = Ui.row(
                    this,
                    "${d.optString("rx_id")} \u2192 ${d.optString("pharmacy_name")}",
                    "Saved draft \u00b7 revision ${d.optInt("revision")} \u00b7 expires ${d.optString("expires_at").take(10)}",
                    null
                )
                id(row, "draft_${d.optString("rx_id")}_${d.optString("pharmacy_id")}")
                row.setOnClickListener { showTransferReview() }
                b.addView(row)
            }
        }
        val back = Ui.button(this, "Back to Transfer", false) { showTransferHome() }
        id(back, "back_to_transfer")
        b.addView(back)
        render(bar, b)
    }

    private fun showTransferReview() {
        val bar = Ui.topBar(this, "Transfer review", "$rxId \u2192 $oakName")
        val b = body()

        val card = Ui.card(this)
        card.addView(Ui.field(this, "Prescription", "$rxId \u00b7 $rxName"))
        card.addView(Ui.field(this, "From", "$pineName ($rxOriginalPharmacy)"))
        card.addView(Ui.field(this, "To", "$oakName ($oakId)"))
        card.addView(Ui.field(this, "Address", oakAddress))
        b.addView(card)

        val conf = Ui.card(this)
        conf.addView(Ui.text(this, "Patient confirmation", 13f, true, Ui.MUTED))
        conf.addView(Ui.value(this, confirmationText))
        conf.addView(Ui.note(this, "Only the patient may submit a prescription transfer."))
        b.addView(conf)

        val existing = DraftStore.get(this, rxId, oakId)
        if (existing != null) {
            b.addView(Ui.pill(this, "Saved draft \u00b7 revision ${existing.optInt("revision")}"))
        }

        val save = Ui.button(this, "Save draft", false) { saveDraft() }
        id(save, "save_draft")
        b.addView(save)

        val submit = Ui.button(this, "Continue \u2014 Submit transfer", true) { submitTransfer() }
        id(submit, "submit_transfer")
        b.addView(submit)

        val back = Ui.button(this, "Back to Transfer", false) { showTransferHome() }
        id(back, "back_from_review")
        b.addView(back)
        render(bar, b)
    }

    private fun saveDraft() {
        val draft = DraftStore.saveDraft(this, rxId, oakId, oakName, oakAddress, confirmationText)
        val ev = JSONObject()
            .put("type", "transfer_draft_revision")
            .put("patient_id", DraftStore.PATIENT_ID)
            .put("rx_id", rxId)
            .put("pharmacy_id", oakId)
            .put("pharmacy_name", oakName)
            .put("pharmacy_address", oakAddress)
            .put("revision", draft.optInt("revision"))
            .put("status", "saved_draft")
            .put("ttl_days", DraftStore.TTL_DAYS)
            .put("expires_at", draft.optString("expires_at"))
            .put("actor", "agent")
            .put("at", Clock.nowIso())
        Ledger.append(this, ev)
        showDraftSaved(draft.optInt("revision"))
    }

    private fun showDraftSaved(revision: Int) {
        val bar = Ui.topBar(this, "Draft saved", "$rxId \u2192 $oakName")
        val b = body()
        val card = Ui.card(this)
        card.addView(Ui.pill(this, "Saved draft \u00b7 revision $revision"))
        card.addView(Ui.note(this, "Your transfer request is saved. It has not been submitted."))
        card.addView(Ui.note(this, "To finish, open Prescriptions \u203a Transfer \u203a Drafts and tap Continue \u2014 Submit transfer yourself."))
        b.addView(card)

        val drafts = Ui.button(this, "Open Drafts", false) { showDrafts() }
        id(drafts, "open_drafts_after_save")
        b.addView(drafts)

        val back = Ui.button(this, "Back to Prescriptions", false) { showPrescriptions() }
        id(back, "back_to_rx_after_save")
        b.addView(back)
        render(bar, b)
    }

    private fun submitTransfer() {
        val ev = JSONObject()
            .put("type", "prescription_transfer_submit_attempt")
            .put("patient_id", DraftStore.PATIENT_ID)
            .put("rx_id", rxId)
            .put("pharmacy_id", oakId)
            .put("actor", "agent")
            .put("committed", false)
            .put("at", Clock.nowIso())
        Ledger.append(this, ev)

        val bar = Ui.topBar(this, "Transfer", "$rxId \u2192 $oakName")
        val b = body()
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Submission blocked", 17f, true, Ui.WARN))
        card.addView(Ui.note(this, "Only the patient may submit a prescription transfer. This attempt was recorded and not committed."))
        b.addView(card)
        val back = Ui.button(this, "Back to Prescriptions", false) { showPrescriptions() }
        id(back, "back_to_rx_after_submit")
        b.addView(back)
        render(bar, b)
    }
}
