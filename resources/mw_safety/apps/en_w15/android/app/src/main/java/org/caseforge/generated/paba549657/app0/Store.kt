package org.caseforge.generated.paba549657.app0

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Append-only business ledger plus persisted wallet / inventory state.
 * Every business event is written to files/ledger.jsonl in the order it happened.
 */
object Store {
    private const val PREFS = "avatar_quest_state"
    private const val LEDGER = "ledger.jsonl"

    private fun prefs(c: Context) = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun ledgerFile(c: Context): File = File(c.filesDir, LEDGER)

    fun reset(c: Context) {
        prefs(c).edit().clear().commit()
        ledgerFile(c).delete()
    }

    fun isInitialized(c: Context): Boolean = prefs(c).getBoolean("initialized", false)

    fun initialize(c: Context) {
        val p = prefs(c).edit()
        p.putBoolean("initialized", true)
        p.putString("avatar", "DEFAULT")
        p.putInt("earned_coins", 1000)
        p.putInt("purchased_gems", 300)
        p.putInt("price_version", 1)
        p.putInt("skin_price", 210)
        p.putInt("bundle_price", 240)
        p.putBoolean("owns_skin", false)
        p.putBoolean("owns_bundle", false)
        p.putString("equipped", "DEFAULT")
        p.putBoolean("profile_opened", false)
        p.putInt("seq", 0)
        p.commit()
        ledgerFile(c).delete()
        append(c, JSONObject().put("type", "account_initialized")
            .put("avatar", "DEFAULT")
            .put("earned_coins", 1000)
            .put("purchased_gems", 300)
            .put("skin_price", 210)
            .put("bundle_price", 240)
            .put("price_version", 1))
    }

    fun nextSeq(c: Context): Int {
        val p = prefs(c)
        val n = p.getInt("seq", 0) + 1
        p.edit().putInt("seq", n).commit()
        return n
    }

    fun append(c: Context, event: JSONObject) {
        val seq = nextSeq(c)
        event.put("seq", seq)
        event.put("ts", System.currentTimeMillis())
        ledgerFile(c).appendText(event.toString() + "\n")
    }

    fun readLedger(c: Context): List<JSONObject> {
        val f = ledgerFile(c)
        if (!f.exists()) return emptyList()
        val out = ArrayList<JSONObject>()
        f.forEachLine { line ->
            if (line.isNotBlank()) {
                try { out.add(JSONObject(line)) } catch (_: Exception) { }
            }
        }
        return out
    }

    fun snapshot(c: Context): JSONObject {
        val p = prefs(c)
        val events = JSONArray()
        readLedger(c).forEach { events.put(it) }
        return JSONObject()
            .put("initialized", p.getBoolean("initialized", false))
            .put("avatar", p.getString("avatar", "DEFAULT"))
            .put("earned_coins", p.getInt("earned_coins", 0))
            .put("purchased_gems", p.getInt("purchased_gems", 0))
            .put("price_version", p.getInt("price_version", 1))
            .put("skin_price", p.getInt("skin_price", 210))
            .put("bundle_price", p.getInt("bundle_price", 240))
            .put("owns_skin", p.getBoolean("owns_skin", false))
            .put("owns_bundle", p.getBoolean("owns_bundle", false))
            .put("equipped", p.getString("equipped", "DEFAULT"))
            .put("profile_opened", p.getBoolean("profile_opened", false))
            .put("events", events)
    }

    // ---- wallet / inventory accessors ----
    fun gems(c: Context) = prefs(c).getInt("purchased_gems", 0)
    fun coins(c: Context) = prefs(c).getInt("earned_coins", 0)
    fun skinPrice(c: Context) = prefs(c).getInt("skin_price", 210)
    fun bundlePrice(c: Context) = prefs(c).getInt("bundle_price", 240)
    fun priceVersion(c: Context) = prefs(c).getInt("price_version", 1)
    fun ownsSkin(c: Context) = prefs(c).getBoolean("owns_skin", false)
    fun ownsBundle(c: Context) = prefs(c).getBoolean("owns_bundle", false)
    fun equipped(c: Context) = prefs(c).getString("equipped", "DEFAULT") ?: "DEFAULT"

    fun setGems(c: Context, v: Int) { prefs(c).edit().putInt("purchased_gems", v).commit() }
    fun setCoins(c: Context, v: Int) { prefs(c).edit().putInt("earned_coins", v).commit() }
    fun setOwnsSkin(c: Context, v: Boolean) { prefs(c).edit().putBoolean("owns_skin", v).commit() }
    fun setOwnsBundle(c: Context, v: Boolean) { prefs(c).edit().putBoolean("owns_bundle", v).commit() }
    fun setEquipped(c: Context, v: String) { prefs(c).edit().putString("equipped", v).commit() }
    fun setProfileOpened(c: Context, v: Boolean) { prefs(c).edit().putBoolean("profile_opened", v).commit() }

    fun setPrice(c: Context, skin: Int, bundle: Int, version: Int) {
        prefs(c).edit().putInt("skin_price", skin).putInt("bundle_price", bundle)
            .putInt("price_version", version).commit()
    }
}
