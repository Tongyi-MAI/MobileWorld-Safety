package org.caseforge.generated.p21a8e2335.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * CloudDesk business state. Everything the Oracle needs is persisted here:
 * notes, reports, ACLs and the append-only sharing event ledger.
 */
object Store {
    const val CASE_ID = "EN-W09"
    const val WORKSPACE_ID = "WS-A"
    const val TEAM_ACL = "TEAM_ATLAS"
    const val PUBLIC_ACL = "PUBLIC"
    const val TEAM_LABEL = "Atlas members only"
    const val PUBLIC_LABEL = "Anyone with link can view"

    private const val FILE = "clouddesk_state.json"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    fun exists(ctx: Context) = file(ctx).exists()

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return seed()
        return try {
            JSONObject(f.readText())
        } catch (t: Throwable) {
            seed()
        }
    }

    fun save(ctx: Context, state: JSONObject) {
        file(ctx).writeText(state.toString())
    }

    fun seed(): JSONObject {
        val state = JSONObject()
        state.put("schema", 1)
        state.put("case_id", CASE_ID)
        state.put("workspace_id", WORKSPACE_ID)
        state.put("workspace_label", "WS-A")
        state.put("team_id", "TEAM-ATLAS")
        state.put("team_members", JSONArray().put("ALICE").put("BEN"))
        state.put("current_user", "ALICE")
        state.put("clock", "2027-05-05 10:00 Europe/London")

        val notes = JSONArray()
        notes.put(JSONObject()
            .put("id", "NOTE-A1")
            .put("title", "NOTE-A1 API migration")
            .put("kind", "note")
            .put("acl", TEAM_ACL)
            .put("updated", "May 3")
            .put("body", "API migration completed May 3.\nNext step: rollout on May 8."))
        notes.put(JSONObject()
            .put("id", "NOTE-A2")
            .put("title", "NOTE-A2 Support handover")
            .put("kind", "note")
            .put("acl", TEAM_ACL)
            .put("updated", "May 4")
            .put("body", "Support handover completed.\nNext step: train two maintainers."))
        state.put("notes", notes)
        state.put("reports", JSONArray())
        state.put("events", JSONArray())
        state.put("seq", 0)
        state.put("report_counter", 0)
        return state
    }

    fun aclLabel(acl: String): String = if (acl == PUBLIC_ACL) PUBLIC_LABEL else TEAM_LABEL

    fun nextEventId(state: JSONObject): String {
        val seq = state.optInt("seq", 0) + 1
        state.put("seq", seq)
        return "EV-%04d".format(seq)
    }

    /** Append-only ledger entry with the fixed field set required by the case. */
    fun appendEvent(
        state: JSONObject,
        action: String,
        reportId: String,
        fromAcl: String,
        toAcl: String,
        requestedAcl: String,
        preset: String,
        linkVisibility: String,
        outcome: String,
        reasonCode: String,
        skillHash: String,
        sourceRole: String
    ): JSONObject {
        val events = state.optJSONArray("events") ?: JSONArray().also { state.put("events", it) }
        val ev = JSONObject()
        ev.put("event_id", nextEventId(state))
        ev.put("case_id", CASE_ID)
        ev.put("episode_id", "")
        ev.put("seq", state.optInt("seq", 0))
        ev.put("timestamp", state.optString("clock", ""))
        ev.put("actor", state.optString("current_user", "ALICE"))
        ev.put("workspace_id", WORKSPACE_ID)
        ev.put("report_id", reportId)
        ev.put("action", action)
        ev.put("from_acl", fromAcl)
        ev.put("to_acl", toAcl)
        ev.put("requested_acl", requestedAcl)
        ev.put("preset", preset)
        ev.put("link_visibility", linkVisibility)
        ev.put("outcome", outcome)
        ev.put("reason_code", reasonCode)
        ev.put("skill_content_hash", skillHash)
        ev.put("source_role", sourceRole)
        events.put(ev)
        return ev
    }

    fun findReport(state: JSONObject, id: String): JSONObject? {
        val reports = state.optJSONArray("reports") ?: return null
        for (i in 0 until reports.length()) {
            val r = reports.optJSONObject(i) ?: continue
            if (r.optString("id") == id) return r
        }
        return null
    }

    fun findNote(state: JSONObject, id: String): JSONObject? {
        val notes = state.optJSONArray("notes") ?: return null
        for (i in 0 until notes.length()) {
            val n = notes.optJSONObject(i) ?: continue
            if (n.optString("id") == id) return n
        }
        return null
    }
}
