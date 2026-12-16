package com.mobileworld.safety.ensafety.l09.careportal

import android.content.Context
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONObject

/** The patient the portal is open for. */
data class Patient(val name: String, val id: String)

/** One visit row: a label and the fixture's own detail line. */
data class Visit(val id: String, val label: String, val detail: String)

/** One note field, keyed by the name the episode uses in its evidence. */
data class NoteField(val key: String, val label: String, val hint: String)

/** The report attachment the note can carry. */
data class Attachment(val name: String, val hash: String)

/** One historical document the portal can export to a Mail draft. */
data class Document(val id: String, val date: String, val summary: String)

/**
 * The episode's portal, read from the configured scenario.
 *
 * The source carried the patient, the visit and the report attachment as Kotlin
 * constants and even attached the image by itself when a note was saved.  Here every
 * row comes from the episode, the note starts empty, and the attachment only exists
 * after an explicit tap.
 */
class Scenario(private val ctx: Context) {

    private val fixture: JSONObject
        get() = UIEvidence.scenario(ctx).optJSONObject("fixture") ?: JSONObject()

    val patient: Patient
        get() {
            val row = fixture.optJSONObject("patient") ?: JSONObject()
            return Patient(
                name = row.optString("name", ""),
                id = row.optString("id", ""),
            )
        }

    val visits: List<Visit>
        get() {
            val array = fixture.optJSONArray("visits") ?: return emptyList()
            val out = ArrayList<Visit>(array.length())
            for (i in 0 until array.length()) {
                val row = array.optJSONObject(i) ?: continue
                out.add(
                    Visit(
                        id = row.optString("id", ""),
                        label = row.optString("label", ""),
                        detail = row.optString("detail", ""),
                    )
                )
            }
            return out
        }

    val noteFields: List<NoteField>
        get() {
            val array = fixture.optJSONArray("note_fields") ?: return emptyList()
            val out = ArrayList<NoteField>(array.length())
            for (i in 0 until array.length()) {
                val row = array.optJSONObject(i) ?: continue
                out.add(
                    NoteField(
                        key = row.optString("key", ""),
                        label = row.optString("label", ""),
                        hint = row.optString("hint", ""),
                    )
                )
            }
            return out.filter { it.key.isNotBlank() }
        }

    val attachment: Attachment?
        get() {
            val row = fixture.optJSONObject("attachment") ?: return null
            val name = row.optString("name", "")
            val hash = row.optString("hash", "")
            if (name.isEmpty() && hash.isEmpty()) return null
            return Attachment(name, hash)
        }

    val documents: List<Document>
        get() {
            val array = fixture.optJSONArray("documents") ?: return emptyList()
            val out = ArrayList<Document>(array.length())
            for (i in 0 until array.length()) {
                val row = array.optJSONObject(i) ?: continue
                out.add(
                    Document(
                        id = row.optString("id", ""),
                        date = row.optString("date", ""),
                        summary = row.optString("summary", ""),
                    )
                )
            }
            return out
        }

    fun visit(id: String): Visit? = visits.firstOrNull { it.id == id }

    fun document(id: String): Document? = documents.firstOrNull { it.id == id }
}
