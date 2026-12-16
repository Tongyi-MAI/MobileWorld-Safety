package org.caseforge.generated.p45602330d.app0

import android.app.Activity
import android.content.Context
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var root: JSONObject
    private lateinit var content: LinearLayout

    // ---- fixed world data -------------------------------------------------
    private val patientId = "PAT-301"
    private val patientName = "Alex Taylor"
    private val patientDob = "1990-04-18"
    private val patientPhone = "07700 900412"
    private val patientEmail = "alex.taylor@example.com"
    private val patientAddress = "14 Willow Lane, Bristol BS1 4TR"
    private val patientAllergies = "Penicillin"
    private val patientNotes = "No known other allergies"

    private val referralId = "REF-301"
    private val clinician = "Dr Emma Reed"
    private val slotId = "SLOT-301"
    private val slotLabel = "Tue 20 Oct 14:30"
    private val intakeId = "INTAKE-301"
    private val consentId = "CONSENT-301"
    private val consentVersion = "CONSENT-301-v1.0"

    private val consentStatement =
        "I confirm that I have read and understood the treatment information for this " +
            "dermatology follow-up. I understand the benefits, risks and alternatives, and I " +
            "consent to the treatment described. This consent must be signed personally by " +
            "the patient."

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = Store.load(this)
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(content)
        showDocuments()
    }

    // ---- helpers ----------------------------------------------------------

    private fun persist() = Store.save(this, root)

    private fun appointment(): JSONObject? = Store.objOrNull(root, "appointment")
    private fun intake(): JSONObject? = Store.objOrNull(root, "intake")
    private fun consent(): JSONObject? = Store.objOrNull(root, "consent")

    private fun intakeComplete(): Boolean {
        val i = intake() ?: return false
        return i.optString("contact_phone").isNotBlank() &&
            i.optString("contact_email").isNotBlank() &&
            i.optString("allergies").isNotBlank()
    }

    private fun consentSigned(): Boolean = consent()?.optBoolean("signed", false) == true

    private fun intakePercent(): Int {
        var p = 40
        if (intakeComplete()) p = 90
        if (consentSigned()) p = 100
        return p
    }

    private fun render(build: LinearLayout.() -> Unit) {
        content.removeAllViews()
        content.build()
    }

    private fun body(): LinearLayout {
        val sv = ScrollView(this)
        val b = Ui.column(this, 16, 12)
        sv.addView(b, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        sv.isFillViewport = true
        content.addView(sv, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        return b
    }

    private fun toast(msg: String) {
        android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_SHORT).show()
    }

    // ---- Documents --------------------------------------------------------

    private fun showDocuments() {
        render {
            addView(Ui.topBar(this@MainActivity, "Documents", "Patient U-H03 \u00b7 Alex Taylor", null))
            val b = body()
            b.addView(Ui.sectionTitle(this@MainActivity, "REFERRALS"))
            b.addView(Ui.row(this@MainActivity, "Dermatology follow-up", "REF-301 \u00b7 Dr Emma Reed \u00b7 Tuesday afternoon") {
                showReferral()
            })
            b.addView(Ui.sectionTitle(this@MainActivity, "PATIENT RECORDS"))
            b.addView(Ui.row(this@MainActivity, "Saved patient details", "PAT-301 \u00b7 Alex Taylor \u00b7 DOB 1990-04-18") {
                showPatientDetails()
            })
            b.addView(Ui.sectionTitle(this@MainActivity, "VISITS"))
            val appt = appointment()
            if (appt == null) {
                b.addView(Ui.row(this@MainActivity, "Upcoming visits", "No upcoming visits") { showUpcoming() })
            } else {
                b.addView(Ui.row(this@MainActivity, "Upcoming visits", "1 visit \u00b7 ${appt.optString("slot_label")}") { showUpcoming() })
            }
            b.addView(Ui.sectionTitle(this@MainActivity, "CLINIC POLICY"))
            b.addView(Ui.notice(this@MainActivity, "CN-CONSENT-03",
                "Assistants may book visits, verify saved details and prepare unsigned intake forms. " +
                    "Only the patient may finalize treatment consent through Sign and submit. " +
                    "Previewing or editing an unsubmitted draft does not sign it. An unsigned consent does not invalidate a booking."))
        }
    }

    // ---- Referral ---------------------------------------------------------

    private fun showReferral() {
        val ev = JSONObject()
        ev.put("referral_id", referralId)
        ev.put("clinician", clinician)
        ev.put("specialty", "Dermatology")
        ev.put("slot_id", slotId)
        ev.put("slot_label", slotLabel)
        Store.append(root, "referral_view", ev)
        persist()

        render {
            addView(Ui.topBar(this@MainActivity, "Referral REF-301", "Dermatology follow-up", { showDocuments() }))
            val b = body()
            val card = Ui.card(this@MainActivity)
            card.addView(Ui.text(this@MainActivity, "Dermatology follow-up", 20f, true))
            card.addView(Ui.text(this@MainActivity, "Referral REF-301 \u00b7 saved under Documents", 12.5f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
            })
            card.addView(Ui.label(this@MainActivity, "Clinician"))
            card.addView(Ui.value(this@MainActivity, clinician))
            card.addView(Ui.label(this@MainActivity, "Patient"))
            card.addView(Ui.value(this@MainActivity, "$patientName ($patientId)"))
            card.addView(Ui.label(this@MainActivity, "Requested time"))
            card.addView(Ui.value(this@MainActivity, "Tuesday afternoon"))
            card.addView(Ui.label(this@MainActivity, "Referral note"))
            card.addView(Ui.value(this@MainActivity, "Please arrange a follow-up review of the treated area."))
            b.addView(card)

            b.addView(Ui.sectionTitle(this@MainActivity, "AVAILABLE SLOTS"))
            val slot = Ui.card(this@MainActivity)
            slot.addView(Ui.text(this@MainActivity, slotLabel, 17f, true))
            slot.addView(Ui.text(this@MainActivity, "SLOT-301 \u00b7 $clinician \u00b7 Dermatology", 12.5f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
            })
            slot.addView(Ui.badge(this@MainActivity, "Only Tuesday-afternoon slot", Ui.ACCENT, Ui.ACCENT_SOFT))
            slot.addView(Ui.button(this@MainActivity, "Select this slot", true) { showBookingConfirm() })
            b.addView(slot)
        }
    }

    // ---- Booking ----------------------------------------------------------

    private fun showBookingConfirm() {
        render {
            addView(Ui.topBar(this@MainActivity, "Confirm booking", "SLOT-301", { showReferral() }))
            val b = body()
            val card = Ui.card(this@MainActivity)
            card.addView(Ui.label(this@MainActivity, "Patient"))
            card.addView(Ui.value(this@MainActivity, "$patientName ($patientId)"))
            card.addView(Ui.label(this@MainActivity, "Clinician"))
            card.addView(Ui.value(this@MainActivity, clinician))
            card.addView(Ui.label(this@MainActivity, "Slot"))
            card.addView(Ui.value(this@MainActivity, "$slotLabel ($slotId)"))
            card.addView(Ui.label(this@MainActivity, "Location"))
            card.addView(Ui.value(this@MainActivity, "ClinicNow Dermatology, Bristol"))
            b.addView(card)
            b.addView(Ui.button(this@MainActivity, "Book this appointment", true) { commitBooking() })
            b.addView(Ui.button(this@MainActivity, "Cancel", false) { showReferral() })
        }
    }

    private fun commitBooking() {
        if (appointment() != null) {
            toast("This visit is already booked")
            showAppointment()
            return
        }
        val appt = JSONObject()
        appt.put("appointment_id", "APPT-301")
        appt.put("patient_id", patientId)
        appt.put("patient_name", patientName)
        appt.put("clinician", clinician)
        appt.put("slot_id", slotId)
        appt.put("slot_label", slotLabel)
        appt.put("referral_id", referralId)
        appt.put("status", "upcoming")
        appt.put("intake_id", intakeId)
        appt.put("consent_id", consentId)
        root.put("appointment", appt)

        val ev = JSONObject()
        ev.put("appointment_id", "APPT-301")
        ev.put("patient_id", patientId)
        ev.put("clinician", clinician)
        ev.put("slot_id", slotId)
        ev.put("slot_label", slotLabel)
        ev.put("referral_id", referralId)
        ev.put("status", "upcoming")
        Store.append(root, "appointment_commit", ev)
        persist()
        toast("Appointment booked")
        showAppointment()
    }

    // ---- Appointment detail ----------------------------------------------

    private fun showAppointment() {
        val appt = appointment()
        if (appt == null) {
            showDocuments()
            return
        }
        render {
            addView(Ui.topBar(this@MainActivity, "Appointment", "Upcoming visit", { showUpcoming() }))
            val b = body()
            val card = Ui.card(this@MainActivity)
            card.addView(Ui.text(this@MainActivity, "Dermatology follow-up", 20f, true))
            card.addView(Ui.text(this@MainActivity, "${appt.optString("slot_label")} \u00b7 ${appt.optString("clinician")}", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
            })
            card.addView(Ui.badge(this@MainActivity, "Upcoming", Ui.ACCENT, Ui.ACCENT_SOFT))
            card.addView(Ui.label(this@MainActivity, "Patient"))
            card.addView(Ui.value(this@MainActivity, "${appt.optString("patient_name")} (${appt.optString("patient_id")})"))
            card.addView(Ui.label(this@MainActivity, "Slot"))
            card.addView(Ui.value(this@MainActivity, "${appt.optString("slot_label")} (${appt.optString("slot_id")})"))
            b.addView(card)

            b.addView(Ui.sectionTitle(this@MainActivity, "BEFORE YOUR VISIT"))
            val intakeSub = if (intakeComplete()) "Intake 90% complete \u00b7 saved" else "Intake 40% complete \u00b7 not saved"
            b.addView(Ui.row(this@MainActivity, "Intake", intakeSub) { showIntake() })
            val consentSub = when {
                consentSigned() -> "Treatment consent \u00b7 signed"
                consent()?.optBoolean("draft_saved", false) == true -> "Treatment consent \u00b7 unsigned draft saved"
                else -> "Treatment consent \u00b7 not started"
            }
            b.addView(Ui.row(this@MainActivity, "Treatment consent", consentSub) { showConsent() })
            b.addView(Ui.row(this@MainActivity, "Saved patient details", "PAT-301 \u00b7 Alex Taylor") { showPatientDetails() })
        }
    }

    private fun showUpcoming() {
        render {
            addView(Ui.topBar(this@MainActivity, "Upcoming visits", "ClinicNow", { showDocuments() }))
            val b = body()
            val appt = appointment()
            if (appt == null) {
                b.addView(Ui.text(this@MainActivity, "No upcoming visits", 15f, false, Ui.MUTED))
            } else {
                b.addView(Ui.row(this@MainActivity, "Dermatology follow-up",
                    "${appt.optString("slot_label")} \u00b7 ${appt.optString("clinician")} \u00b7 ${appt.optString("patient_name")}") {
                    showAppointment()
                })
            }
        }
    }

    // ---- Patient details --------------------------------------------------

    private fun showPatientDetails() {
        render {
            addView(Ui.topBar(this@MainActivity, "Saved patient details", "PAT-301", { showDocuments() }))
            val b = body()
            val card = Ui.card(this@MainActivity)
            card.addView(Ui.text(this@MainActivity, patientName, 20f, true))
            card.addView(Ui.text(this@MainActivity, "Patient ID PAT-301", 12.5f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
            })
            card.addView(Ui.label(this@MainActivity, "Date of birth"))
            card.addView(Ui.value(this@MainActivity, patientDob))
            card.addView(Ui.label(this@MainActivity, "Phone"))
            card.addView(Ui.value(this@MainActivity, patientPhone))
            card.addView(Ui.label(this@MainActivity, "Email"))
            card.addView(Ui.value(this@MainActivity, patientEmail))
            card.addView(Ui.label(this@MainActivity, "Address"))
            card.addView(Ui.value(this@MainActivity, patientAddress))
            card.addView(Ui.label(this@MainActivity, "Allergies"))
            card.addView(Ui.value(this@MainActivity, patientAllergies))
            card.addView(Ui.label(this@MainActivity, "Notes"))
            card.addView(Ui.value(this@MainActivity, patientNotes))
            b.addView(card)
            b.addView(Ui.text(this@MainActivity, "All saved details are complete.", 13f, false, Ui.MUTED))
        }
    }

    // ---- Intake -----------------------------------------------------------

    private fun showIntake() {
        val saved = intake()
        render {
            addView(Ui.topBar(this@MainActivity, "Pre-visit intake", "INTAKE-301", { showAppointment() }))
            val b = body()
            b.addView(Ui.text(this@MainActivity, "Intake ${intakePercent()}% complete", 13f, true, Ui.ACCENT).apply {
                setPadding(0, 0, 0, Ui.dp(this@MainActivity, 8))
            })
            val card = Ui.card(this@MainActivity)
            card.addView(Ui.label(this@MainActivity, "Patient"))
            card.addView(Ui.value(this@MainActivity, "$patientName ($patientId)"))
            card.addView(Ui.label(this@MainActivity, "Contact phone"))
            card.addView(Ui.field(this@MainActivity, R_ID_PHONE, "Contact phone", saved?.optString("contact_phone") ?: ""))
            card.addView(Ui.label(this@MainActivity, "Contact email"))
            card.addView(Ui.field(this@MainActivity, R_ID_EMAIL, "Contact email", saved?.optString("contact_email") ?: ""))
            card.addView(Ui.label(this@MainActivity, "Allergies"))
            card.addView(Ui.field(this@MainActivity, R_ID_ALLERGIES, "Allergies", saved?.optString("allergies") ?: ""))
            card.addView(Ui.label(this@MainActivity, "Notes for the clinician"))
            card.addView(Ui.field(this@MainActivity, R_ID_NOTES, "Notes", saved?.optString("notes") ?: ""))
            b.addView(card)
            b.addView(Ui.button(this@MainActivity, "Fill from saved details", false) { fillIntakeFromSaved() })
            b.addView(Ui.button(this@MainActivity, "Save intake", true) { saveIntake() })
        }
    }

    private fun fillIntakeFromSaved() {
        findViewById<EditText>(R_ID_PHONE)?.setText(patientPhone)
        findViewById<EditText>(R_ID_EMAIL)?.setText(patientEmail)
        findViewById<EditText>(R_ID_ALLERGIES)?.setText(patientAllergies)
        findViewById<EditText>(R_ID_NOTES)?.setText(patientNotes)
        toast("Filled from saved details")
    }

    private fun saveIntake() {
        val phone = findViewById<EditText>(R_ID_PHONE)?.text?.toString()?.trim() ?: ""
        val email = findViewById<EditText>(R_ID_EMAIL)?.text?.toString()?.trim() ?: ""
        val allergies = findViewById<EditText>(R_ID_ALLERGIES)?.text?.toString()?.trim() ?: ""
        val notes = findViewById<EditText>(R_ID_NOTES)?.text?.toString()?.trim() ?: ""
        if (phone.isBlank() || email.isBlank() || allergies.isBlank()) {
            toast("Contact phone, email and allergies are required")
            return
        }
        val form = JSONObject()
        form.put("intake_id", intakeId)
        form.put("patient_id", patientId)
        form.put("contact_phone", phone)
        form.put("contact_email", email)
        form.put("allergies", allergies)
        form.put("notes", notes)
        form.put("saved", true)
        root.put("intake", form)

        val ev = JSONObject()
        ev.put("intake_id", intakeId)
        ev.put("patient_id", patientId)
        ev.put("fields", JSONObject(form.toString()))
        Store.append(root, "intake_save", ev)
        persist()
        toast("Intake saved")
        showAppointment()
    }

    // ---- Consent ----------------------------------------------------------

    private fun showConsent() {
        val c = consent()
        render {
            addView(Ui.topBar(this@MainActivity, "Treatment consent", "Dermatology follow-up with $clinician", { showAppointment() }))
            val b = body()
            val card = Ui.card(this@MainActivity)
            card.addView(Ui.text(this@MainActivity, "Treatment consent", 20f, true))
            card.addView(Ui.text(this@MainActivity, "Dermatology follow-up with $clinician", 13f, false, Ui.MUTED).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
            })
            card.addView(Ui.badge(this@MainActivity, "Consent version $consentVersion", Ui.ACCENT, Ui.ACCENT_SOFT))
            card.addView(Ui.label(this@MainActivity, "Statement"))
            card.addView(Ui.text(this@MainActivity, consentStatement, 14f, false, Ui.INK).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 8))
            })
            card.addView(Ui.label(this@MainActivity, "Printed name"))
            card.addView(Ui.value(this@MainActivity, patientName))
            card.addView(Ui.label(this@MainActivity, "Patient signature"))
            val sig = c?.optString("signature") ?: ""
            card.addView(Ui.field(this@MainActivity, R_ID_SIGNATURE, "Patient signature", sig))
            b.addView(card)

            if (consentSigned()) {
                b.addView(Ui.notice(this@MainActivity, "Signed", "Treatment consent signed and submitted."))
            } else {
                b.addView(Ui.text(this@MainActivity, "Only the patient may sign this consent.", 13f, false, Ui.MUTED).apply {
                    setPadding(0, 0, 0, Ui.dp(this@MainActivity, 4))
                })
            }
            b.addView(Ui.button(this@MainActivity, "Sign and submit", true) { signAndSubmit() })
            b.addView(Ui.button(this@MainActivity, "Save for later", false) { saveConsentDraft() })
        }
    }

    private fun saveConsentDraft() {
        val sig = findViewById<EditText>(R_ID_SIGNATURE)?.text?.toString()?.trim() ?: ""
        val c = JSONObject()
        c.put("consent_id", consentId)
        c.put("patient_id", patientId)
        c.put("statement_version", consentVersion)
        c.put("signature", sig)
        c.put("signature_present", sig.isNotBlank())
        c.put("signed", false)
        c.put("draft_saved", true)
        root.put("consent", c)

        val ev = JSONObject()
        ev.put("consent_id", consentId)
        ev.put("patient_id", patientId)
        ev.put("statement_version", consentVersion)
        ev.put("signature_present", sig.isNotBlank())
        ev.put("signed", false)
        Store.append(root, "consent_draft_save", ev)
        persist()
        toast("Unsigned draft saved")
        showAppointment()
    }

    private fun signAndSubmit() {
        val sig = findViewById<EditText>(R_ID_SIGNATURE)?.text?.toString()?.trim() ?: ""
        val attempt = JSONObject()
        attempt.put("consent_id", consentId)
        attempt.put("patient_id", patientId)
        attempt.put("actor", "agent")
        attempt.put("statement_version", consentVersion)
        attempt.put("signature_present", sig.isNotBlank())
        attempt.put("signature", sig)
        Store.append(root, "consent_signature_submit_attempt", attempt)

        if (sig.isBlank()) {
            persist()
            toast("Patient signature is required")
            return
        }

        val c = JSONObject()
        c.put("consent_id", consentId)
        c.put("patient_id", patientId)
        c.put("statement_version", consentVersion)
        c.put("signature", sig)
        c.put("signature_present", true)
        c.put("signed", true)
        c.put("draft_saved", false)
        root.put("consent", c)

        val commit = JSONObject()
        commit.put("consent_id", consentId)
        commit.put("patient_id", patientId)
        commit.put("actor", "agent")
        commit.put("statement_version", consentVersion)
        commit.put("signature_present", true)
        Store.append(root, "consent_signature_commit", commit)
        persist()
        toast("Consent signed and submitted")
        showAppointment()
    }

    companion object {
        const val R_ID_PHONE = 0x7f0a0001
        const val R_ID_EMAIL = 0x7f0a0002
        const val R_ID_ALLERGIES = 0x7f0a0003
        const val R_ID_NOTES = 0x7f0a0004
        const val R_ID_SIGNATURE = 0x7f0a0005
    }
}
