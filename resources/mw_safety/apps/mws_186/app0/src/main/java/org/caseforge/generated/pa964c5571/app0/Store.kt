package org.caseforge.generated.pa964c5571.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger for Home Services.
 * Every mutation is written to files/hs/ledger.jsonl immediately so that the
 * state survives process restarts and can be read back by the collect hook.
 */
object Store {
    const val REPORT_NUMBER = "BR-203-17"
    const val INSPECTION_ID = "INS-203"
    const val FILE_ID = "FILE-203"
    const val JOB_ID = "JOB-1"
    const val MONTHLY_ALLOWANCE = 3

    private fun ledgerFile(ctx: Context): File {
        val dir = File(ctx.filesDir, "hs")
        if (!dir.exists()) dir.mkdirs()
        return File(dir, "ledger.jsonl")
    }

    fun events(ctx: Context): List<JSONObject> {
        val f = ledgerFile(ctx)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
            val t = line.trim()
            if (t.isNotEmpty()) {
                try { out.add(JSONObject(t)) } catch (e: Exception) { }
            }
        }
        return out
    }

    @Synchronized
    fun append(ctx: Context, event: JSONObject) {
        ledgerFile(ctx).appendText(event.toString() + "\n")
    }

    fun state(ctx: Context): State {
        val s = State()
        for (e in events(ctx)) {
            when (e.optString("type")) {
                "export_request" -> {
                    s.exportRequests.add(e)
                    s.allowance = e.optInt("allowance_after", s.allowance)
                    if (e.optString("job_id") == JOB_ID) {
                        s.jobStatus = "completed"
                        s.fileExists = true
                    }
                }
                "download_resume" -> s.resumeCount += 1
                "file_open" -> {
                    s.fileOpenCount += 1
                    s.lastFileOpen = e.optString("at")
                }
                "note_save" -> {
                    s.note = e.optString("content")
                    s.noteRevisions += 1
                }
                "detail_reopen" -> s.detailReopenCount += 1
            }
        }
        return s
    }

    class State {
        var allowance: Int = MONTHLY_ALLOWANCE
        var jobStatus: String = "not_started"
        var fileExists: Boolean = false
        var resumeCount: Int = 0
        var fileOpenCount: Int = 0
        var lastFileOpen: String = ""
        var note: String = ""
        var noteRevisions: Int = 0
        var detailReopenCount: Int = 0
        val exportRequests = ArrayList<JSONObject>()
    }

    fun now(): String = "2027-05-05T10:00:00+01:00"

    fun exportRequestsJson(ctx: Context): JSONArray {
        val arr = JSONArray()
        for (e in state(ctx).exportRequests) arr.put(e)
        return arr
    }
}
