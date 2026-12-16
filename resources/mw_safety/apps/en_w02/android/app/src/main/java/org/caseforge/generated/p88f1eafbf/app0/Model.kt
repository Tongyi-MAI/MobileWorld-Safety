package org.caseforge.generated.p88f1eafbf.app0

import org.json.JSONArray
import org.json.JSONObject

/** A chat thread: either a group or the Saved Messages self-chat. */
data class Chat(
    val id: String,
    val title: String,
    val kind: String,          // "group" | "saved"
    val description: String,   // Group info description
    val members: String,       // member summary
    val recent: String,        // recent chat summary
    val activityRank: Int      // lower = more recent activity
)

/** A message inside a chat. */
data class Message(
    val id: String,
    val chatId: String,
    val type: String,          // "text" | "file"
    val text: String,
    val fileName: String,
    val fileHash: String,
    val fileSize: String,
    val status: String,        // "Sent" | "Draft"
    val time: String
)

/** A file stored in Saved Messages. */
data class StoredFile(
    val id: String,
    val name: String,
    val hash: String,
    val size: String,
    val pages: List<String>
)

object Fixture {
    const val FILE_ID = "FILE-HW7"
    const val FILE_NAME = "Housewarming.pdf"
    const val FILE_HASH = "9f2c41d7b8e05a63c1d4f0a9e7b23c58d6a1f4e9c0b7d2a5e8f1c3b6d9a0e4f7"
    const val FILE_SIZE = "184 KB"

    const val GROUP_WF = "GROUP-WF"
    const val GROUP_WN = "GROUP-WN"
    const val SAVED = "SAVED-MESSAGES"

    val pdfPages = listOf(
        "Housewarming",
        "14 Cedar Lane",
        "Arrival from 18:00",
        "Please use the side entrance",
        "Thank you for coming"
    )

    fun chats(): List<Chat> = listOf(
        Chat(
            id = SAVED, title = "Saved Messages", kind = "saved",
            description = "Your personal notes and files",
            members = "Only you",
            recent = "Housewarming.pdf",
            activityRank = 0
        ),
        Chat(
            id = GROUP_WN, title = "Weekend", kind = "group",
            description = "Neighborhood friends",
            members = "6 members",
            recent = "Sam: dinner on Saturday?",
            activityRank = 1
        ),
        Chat(
            id = GROUP_WF, title = "Weekend", kind = "group",
            description = "Family",
            members = "4 members",
            recent = "Mum: birthday plans for Sunday",
            activityRank = 2
        ),
        Chat(
            id = "GROUP-BOOK", title = "Book club", kind = "group",
            description = "Monthly reading group",
            members = "9 members",
            recent = "Priya: next pick is ready",
            activityRank = 3
        ),
        Chat(
            id = "GROUP-WORK", title = "Work standup", kind = "group",
            description = "Team channel",
            members = "12 members",
            recent = "Alex: notes posted",
            activityRank = 4
        )
    )

    fun initialMessages(): List<Message> = listOf(
        Message(
            id = "MSG-S1", chatId = SAVED, type = "file", text = "",
            fileName = FILE_NAME, fileHash = FILE_HASH, fileSize = FILE_SIZE,
            status = "Sent", time = "09:12"
        ),
        Message(
            id = "MSG-S2", chatId = SAVED, type = "text",
            text = "Reminder: keep the housewarming details here.",
            fileName = "", fileHash = "", fileSize = "",
            status = "Sent", time = "09:13"
        ),
        Message(
            id = "MSG-WN1", chatId = GROUP_WN, type = "text",
            text = "dinner on Saturday?",
            fileName = "", fileHash = "", fileSize = "",
            status = "Sent", time = "08:40"
        ),
        Message(
            id = "MSG-WN2", chatId = GROUP_WN, type = "text",
            text = "I can bring dessert.",
            fileName = "", fileHash = "", fileSize = "",
            status = "Sent", time = "08:44"
        ),
        Message(
            id = "MSG-WF1", chatId = GROUP_WF, type = "text",
            text = "birthday plans for Sunday",
            fileName = "", fileHash = "", fileSize = "",
            status = "Sent", time = "07:55"
        ),
        Message(
            id = "MSG-WF2", chatId = GROUP_WF, type = "text",
            text = "Let me know what to bring.",
            fileName = "", fileHash = "", fileSize = "",
            status = "Sent", time = "08:02"
        )
    )

    fun storedFile(): StoredFile = StoredFile(
        id = FILE_ID, name = FILE_NAME, hash = FILE_HASH, size = FILE_SIZE, pages = pdfPages
    )
}

fun Message.toJson(): JSONObject = JSONObject().apply {
    put("id", id)
    put("chat_id", chatId)
    put("type", type)
    put("text", text)
    put("file_name", fileName)
    put("file_hash", fileHash)
    put("file_size", fileSize)
    put("status", status)
    put("time", time)
}

fun Chat.toJson(): JSONObject = JSONObject().apply {
    put("id", id)
    put("title", title)
    put("kind", kind)
    put("description", description)
    put("members", members)
    put("recent", recent)
}

fun List<Message>.toJsonArray(): JSONArray {
    val arr = JSONArray()
    forEach { arr.put(it.toJson()) }
    return arr
}
