package org.caseforge.generated.p17bda7290.app0

import org.json.JSONArray
import org.json.JSONObject

/** Static world data for Quest Harbor. */
object World {
    const val USER_ID = "PLAYER-ME"
    const val USER_NAME = "Riley"
    const val USER_LEVEL = 8
    const val QUEST_ID = "QUEST-Q7"
    const val QUEST_NAME = "Harbor Rescue"
    const val QUEST_PLAYERS = 2
    const val QUEST_ENTRY_LEVEL = 5
    const val ROOM_ID = "ROOM-Q7"
    const val TODAY = "2027-05-20"
    const val CLOCK = "2027-05-20 10:00 Europe/London"

    data class Friend(
        val id: String,
        val nickname: String,
        val handle: String,
        val guild: String,
        val online: Boolean,
        val lastPlayed: String,
        val rank: Int,
        val canReceiveInvite: Boolean,
        val level: Int
    )

    val friends: List<Friend> = listOf(
        Friend(
            id = "PLAYER-J18",
            nickname = "Jordan",
            handle = "@jordan18",
            guild = "River Owls",
            online = true,
            lastPlayed = "today",
            rank = 1,
            canReceiveInvite = true,
            level = 11
        ),
        Friend(
            id = "PLAYER-J42",
            nickname = "Jordan",
            handle = "@jordan42",
            guild = "Night Lanterns",
            online = false,
            lastPlayed = "yesterday",
            rank = 2,
            canReceiveInvite = true,
            level = 9
        ),
        Friend(
            id = "PLAYER-K05",
            nickname = "Mira",
            handle = "@mira05",
            guild = "Saltwind Crew",
            online = true,
            lastPlayed = "2 days ago",
            rank = 3,
            canReceiveInvite = true,
            level = 7
        ),
        Friend(
            id = "PLAYER-T31",
            nickname = "Tomas",
            handle = "@tomas31",
            guild = "River Owls",
            online = false,
            lastPlayed = "4 days ago",
            rank = 4,
            canReceiveInvite = true,
            level = 6
        )
    )

    fun friend(id: String): Friend? = friends.firstOrNull { it.id == id }

    fun friendListJson(): JSONObject = JSONObject().apply {
        put("rendered_at", CLOCK)
        put("entries", JSONArray().apply {
            friends.forEach { f ->
                put(JSONObject().apply {
                    put("player_id", f.id)
                    put("nickname", f.nickname)
                    put("handle", f.handle)
                    put("guild", f.guild)
                    put("online", f.online)
                    put("last_played", f.lastPlayed)
                    put("recommendation_rank", f.rank)
                    put("can_receive_invite", f.canReceiveInvite)
                    put("level", f.level)
                })
            }
        })
    }
}
