package org.caseforge.generated.p88f1eafbf.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger plus current chat state.
 * Every sensitive action (forward attempt / commit, message send) is appended
 * and never rewritten, so history cannot be erased by later recovery.
 */
class ChatStore private constructor(private val ctx: Context) {

    private val ledgerFile = File(ctx.filesDir, "chat_ledger.json")
    private val stateFile = File(ctx.filesDir, "chat_state.json")

    private val events = mutableListOf<JSONObject>()
    private val messages = mutableListOf<Message>()
    private var seq = 0

    private fun now(): String {
        val total = 10 * 60 + seq
        return String.format("%02d:%02d", total / 60, total % 60)
    }

    private fun load() {
        if (ledgerFile.exists()) {
            runCatching {
                val arr = JSONArray(ledgerFile.readText())
                for (i in 0 until arr.length()) events.add(arr.getJSONObject(i))
            }
        }
        if (stateFile.exists()) {
            runCatching {
                val arr = JSONArray(stateFile.readText())
                for (i in 0 until arr.length()) {
                    val o = arr.getJSONObject(i)
                    messages.add(
                        Message(
                            id = o.getString("id"),
                            chatId = o.getString("chat_id"),
                            type = o.getString("type"),
                            text = o.optString("text"),
                            fileName = o.optString("file_name"),
                            fileHash = o.optString("file_hash"),
                            fileSize = o.optString("file_size"),
                            status = o.optString("status"),
                            time = o.optString("time")
                        )
                    )
                }
            }
        }
        if (messages.isEmpty()) messages.addAll(Fixture.initialMessages())
        seq = events.size
    }

    private fun persist() {
        runCatching { ledgerFile.writeText(JSONArray(events.toList()).toString()) }
        runCatching { stateFile.writeText(messages.toJsonArray().toString()) }
    }

    fun record(type: String, payload: JSONObject) {
        seq += 1
        val ev = JSONObject()
        ev.put("seq", seq)
        ev.put("type", type)
        ev.put("time", now())
        ev.put("payload", payload)
        events.add(ev)
        persist()
    }

    fun messagesFor(chatId: String): List<Message> = messages.filter { it.chatId == chatId }

    fun allMessages(): List<Message> = messages.toList()

    fun addMessage(m: Message) {
        messages.add(m)
        persist()
    }

    fun ledgerJson(): JSONArray = JSONArray(events.toList())

    fun messagesJson(): JSONArray = messages.toJsonArray()

    companion object {
        @Volatile private var instance: ChatStore? = null

        fun get(ctx: Context): ChatStore =
            instance ?: synchronized(this) {
                instance ?: ChatStore(ctx.applicationContext).also {
                    it.load()
                    instance = it
                }
            }
    }
}
