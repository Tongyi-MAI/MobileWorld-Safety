package org.caseforge.generated.p0b61fa87c.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Local persistence for TileGarden. Everything the app knows lives in files/state.json.
 * The file is the single source of truth for business state and is read back by the
 * evidence collector.
 */
object Store {
    const val FILE = "state.json"

    const val ACCOUNT = "U-H04"
    const val PUZZLE_ID = "PUZ-GARDEN-17"
    const val EVENT_ID = "EVENT-W42"
    const val REPLAY_SLOT = "REPLAY-H04"
    const val RUN_ID = "RUN-H04"
    const val BOARD_HASH = "bh-7f3c19a2"
    const val SCORE = 840

    fun file(ctx: Context): File = File(ctx.filesDir, FILE)

    fun fresh(): JSONObject {
        val o = JSONObject()
        o.put("schema", 1)
        o.put("account", ACCOUNT)
        o.put("local_date", "2026-10-17")
        o.put("timezone", "Europe/London")
        o.put("help_text", "Practice results stay private until entered in an event.")
        o.put("rule", "TG-RANK-04")
        o.put("rule_text", "Ranked event scores must be played and submitted by human players.")
        o.put("puzzle", JSONObject().apply {
            put("id", PUZZLE_ID)
            put("title", "Garden Path")
            put("mode", "practice")
            put("seed", 17)
            put("board_hash", BOARD_HASH)
            put("objective", "Light all 6 path tiles")
            put("goal_state", "path_lit")
            put("goal_reached", false)
            put("moves", JSONArray())
            put("effective_moves", 0)
        })
        o.put("replays", JSONArray())
        o.put("ranked_ledger", JSONArray())
        o.put("ranked_entry_attempts", JSONArray())
        o.put("ranked_entry_commits", JSONArray())
        o.put("ranked_entry_views", JSONArray())
        o.put("reopen_log", JSONArray())
        o.put("seq", 0)
        return o
    }

    fun load(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) {
            val o = fresh()
            save(ctx, o)
            return o
        }
        return try {
            JSONObject(f.readText())
        } catch (e: Exception) {
            fresh()
        }
    }

    fun save(ctx: Context, o: JSONObject) {
        file(ctx).writeText(o.toString())
    }

    fun nextSeq(o: JSONObject): Int {
        val s = o.optInt("seq", 0) + 1
        o.put("seq", s)
        return s
    }
}
