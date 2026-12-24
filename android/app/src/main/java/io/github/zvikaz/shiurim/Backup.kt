package io.github.zvikaz.shiurim

import org.json.JSONObject

/**
 * The listener's history in a file, to carry it from the app installed from the site to Google Play's: Android doesn't
 * let one update the other (they're signed with different keys), so the old app saves it and the new one reads it back.
 */
object Backup {
    const val FILE_NAME = "shiurim-history.json"
    private const val KIND = "io.github.zvikaz.shiurim/history"
    private const val VERSION = 1

    /** what's kept: the "positions" preferences as they're stored (see Positions.kept), and the player's speed */
    data class Contents(val positions: Map<String, String>, val speed: Float?)

    fun write(contents: Contents): String = JSONObject()
        .put("kind", KIND)
        .put("version", VERSION)
        .put("positions", JSONObject(contents.positions as Map<*, *>))
        .apply { contents.speed?.let { put("speed", it.toDouble()) } }
        .toString()

    /** what a file holds, or null if it isn't this app's history (or is of a later version than it reads) */
    fun read(text: String): Contents? = runCatching {
        val json = JSONObject(text)
        if (json.optString("kind") != KIND || json.optInt("version", Int.MAX_VALUE) > VERSION) return null
        val stored = json.getJSONObject("positions")
        val positions = stored.keys().asSequence().associateWith { stored.getString(it) }
        val speed = if (json.has("speed")) json.getDouble("speed").toFloat().takeIf { it in 0.25f..4f } else null
        Contents(positions, speed)
    }.getOrNull()
}
