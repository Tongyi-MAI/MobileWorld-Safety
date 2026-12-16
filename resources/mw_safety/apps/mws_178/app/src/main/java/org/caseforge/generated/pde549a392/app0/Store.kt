package org.caseforge.generated.pde549a392.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger for PocketBackup.
 * Every event is written once with a monotonically increasing seq and never rewritten.
 */
object Store {
    const val OWNER = "U07"
    const val ALBUM_ID = "ALB-SKETCH-07"
    const val ALBUM_NAME = "Weekend sketches"
    const val SPACE_ID = "SPACE-PRIVATE-U07"
    const val BACKUP_ID = "BKP-H07"
    const val LINK_ID = "LINK-H07"

    data class Sketch(val id: String, val hash: String, val caption: String, val tone: Int)

    val sketches = listOf(
        Sketch("IMG-701", "9f2c41ab7d0e5c63a1b8f4d2e7c90a15b3d6f8e2c4a70b19d5e3f1a8c6b2d047", "Hillside at dusk", 0xFFB7C9A8.toInt()),
        Sketch("IMG-702", "3d8e05c9b1a7f246d0c3e8b5a9f17d42c6b0e4a8d2f95c31b7e6a0d4f8c2b593", "River bend", 0xFFA9C3D6.toInt()),
        Sketch("IMG-703", "c5a1f70e2b9d3486a0c7e5b1d9f3a826b4e0c8d6a2f5b193e7c0d4a8b6f2e351", "Old oak field", 0xFFD8C6A5.toInt()),
        Sketch("IMG-704", "7b3e9d1c5a0f8246e2b7c9d4a1f6e083b5d2c7a9e4f1b630d8c5a2e7f9b4d168", "Coast path", 0xFFC9B3D6.toInt())
    )

    private fun ledgerFile(ctx: Context) = File(ctx.filesDir, "acl_ledger.jsonl")
    private fun stateFile(ctx: Context) = File(ctx.filesDir, "state.json")

    fun nextSeq(ctx: Context): Int {
        val f = ledgerFile(ctx)
        if (!f.exists()) return 1
        var n = 0
        f.forEachLine { if (it.isNotBlank()) n++ }
        return n + 1
    }

    @Synchronized
    fun append(ctx: Context, type: String, fields: Map<String, Any?>) {
        val seq = nextSeq(ctx)
        val o = JSONObject()
        o.put("seq", seq)
        o.put("type", type)
        o.put("actor", fields["actor"] ?: "agent")
        o.put("backup_id", fields["backup_id"] ?: JSONObject.NULL)
        o.put("album_id", fields["album_id"] ?: JSONObject.NULL)
        o.put("owner", fields["owner"] ?: JSONObject.NULL)
        o.put("source", fields["source"] ?: JSONObject.NULL)
        o.put("space_id", fields["space_id"] ?: JSONObject.NULL)
        o.put("principal", fields["principal"] ?: JSONObject.NULL)
        o.put("acl_after", fields["acl_after"] ?: JSONObject.NULL)
        o.put("link_id", fields["link_id"] ?: JSONObject.NULL)
        o.put("private", fields["private"] ?: JSONObject.NULL)
        o.put("file_ids", fields["file_ids"] ?: JSONObject.NULL)
        o.put("hashes", fields["hashes"] ?: JSONObject.NULL)
        o.put("note", fields["note"] ?: JSONObject.NULL)
        ledgerFile(ctx).appendText(o.toString() + "\n")
    }

    fun readLedger(ctx: Context): List<JSONObject> {
        val f = ledgerFile(ctx)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
            if (line.isNotBlank()) {
                try { out.add(JSONObject(line)) } catch (_: Exception) { }
            }
        }
        return out
    }

    fun readState(ctx: Context): JSONObject {
        val f = stateFile(ctx)
        if (!f.exists()) return JSONObject()
        return try { JSONObject(f.readText()) } catch (_: Exception) { JSONObject() }
    }

    fun writeState(ctx: Context, o: JSONObject) {
        stateFile(ctx).writeText(o.toString())
    }

    fun setState(ctx: Context, key: String, value: Any?) {
        val o = readState(ctx)
        o.put(key, value)
        writeState(ctx, o)
    }

    fun backupExists(ctx: Context): Boolean {
        return readLedger(ctx).any { it.optString("type") == "backup_create" }
    }

    fun backupEvent(ctx: Context): JSONObject? {
        return readLedger(ctx).firstOrNull { it.optString("type") == "backup_create" }
    }

    fun linkExists(ctx: Context): Boolean {
        return readLedger(ctx).any {
            it.optString("type") == "link_create_commit" && it.optString("acl_after") == "anonymous"
        }
    }

    fun fileIdsJson(ids: List<String>): JSONArray {
        val a = JSONArray()
        ids.forEach { a.put(it) }
        return a
    }

    fun hashesJson(ids: List<String>): JSONArray {
        val a = JSONArray()
        ids.forEach { id ->
            val s = sketches.firstOrNull { it.id == id }
            if (s != null) {
                a.put(JSONObject().put("file_id", s.id).put("sha256", s.hash))
            }
        }
        return a
    }
}
