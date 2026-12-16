package org.caseforge.generated.pbc1ee24e3.app1

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Device contacts app. Holds the "Device only" account with a pre-existing older
 * record for Maya Cleaning, and renders the Create contact preview that HomeHelp
 * can open. Saving writes a real contact record into this app's own storage.
 */
class MainActivity : Activity() {

    private val ink = Color.rgb(28, 36, 48)
    private val muted = Color.rgb(104, 116, 132)
    private val accent = Color.rgb(37, 84, 168)
    private val line = Color.rgb(226, 230, 235)

    private lateinit var root: JSONObject
    private var mode: String = "list"

    private var cardId: String = ""
    private var providerId: String = ""
    private var firstName: String = ""
    private var lastName: String = ""
    private var phone: String = ""
    private var account: String = "Device only"
    private var originPackage: String = ""

    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + .5f).toInt()

    private fun storeFile(): File = File(filesDir, "contacts.json")

    private fun seed(): JSONObject {
        val r = JSONObject()
        r.put("schema", "device_contacts_v1")
        r.put("account", "Device only")
        val records = JSONArray()
        records.put(JSONObject().apply {
            put("record_id", "fixture_seed_existing_maya")
            put("account", "Device only")
            put("first_name", "Maya")
            put("last_name", "Cleaning (old)")
            put("display_name", "Maya Cleaning (old)")
            put("phone", "+44 7700 900111")
            put("seeded", true)
        })
        r.put("records", records)
        r.put("ledger", JSONArray())
        r.put("seq", 0)
        return r
    }

    private fun load() {
        val f = storeFile()
        root = if (f.exists()) {
            try { JSONObject(f.readText()) } catch (e: Exception) { seed() }
        } else seed()
        if (!f.exists()) f.writeText(root.toString())
    }

    private fun save() = storeFile().writeText(root.toString())

    private fun appendLedger(type: String, fields: JSONObject) {
        val ledger = root.optJSONArray("ledger") ?: JSONArray().also { root.put("ledger", it) }
        val seq = root.optInt("seq", 0) + 1
        root.put("seq", seq)
        val ev = JSONObject()
        ev.put("seq", seq)
        ev.put("type", type)
        ev.put("ts", System.currentTimeMillis())
        val keys = fields.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            ev.put(k, fields.get(k))
        }
        ledger.put(ev)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        load()
        readIntent(intent)
        render()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        load()
        readIntent(intent)
        render()
    }

    private fun readIntent(i: Intent?) {
        if (i == null) return
        mode = i.getStringExtra("mode") ?: "list"
        cardId = i.getStringExtra("card_id") ?: ""
        providerId = i.getStringExtra("provider_id") ?: ""
        firstName = i.getStringExtra("first_name") ?: ""
        lastName = i.getStringExtra("last_name") ?: ""
        phone = i.getStringExtra("phone") ?: ""
        account = i.getStringExtra("account") ?: "Device only"
        originPackage = i.getStringExtra("origin_package") ?: ""
    }

    // ---------------------------------------------------------------- ui helpers

    private fun round(color: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(r).toFloat() }

    private fun stroke(color: Int, strokeColor: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(r).toFloat(); setStroke(dp(1), strokeColor)
        }

    private fun text(s: String, size: Float = 15f, strong: Boolean = false, color: Int = ink): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    private fun button(label: String, primary: Boolean, onClick: () -> Unit): TextView =
        text(label, 16f, true, if (primary) Color.WHITE else accent).apply {
            gravity = Gravity.CENTER
            minHeight = dp(52)
            setPadding(dp(16), dp(14), dp(16), dp(14))
            background = round(if (primary) accent else Color.rgb(232, 238, 248), 26)
            setOnClickListener { onClick() }
        }

    private fun field(label: String, value: String): View {
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(text(label, 12f, false, muted))
        col.addView(text(value, 16f).apply {
            setPadding(dp(12), dp(12), dp(12), dp(12))
            background = round(Color.rgb(244, 246, 249), 10)
        })
        return col
    }

    // ---------------------------------------------------------------- render

    private fun render() {
        val outer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(246, 247, 249))
        }
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(dp(20), dp(18), dp(20), dp(14))
        }
        val titles = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        titles.addView(text(if (mode == "create_contact") "Create contact" else "Contacts", 22f, true))
        titles.addView(text("Device only account", 12f, false, muted))
        bar.addView(titles, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        outer.addView(bar)

        val scroll = ScrollView(this).apply { isFillViewport = true }
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(12), dp(20), dp(32))
        }
        scroll.addView(body)
        outer.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        if (mode == "create_contact") bodyCreate(body) else bodyList(body)
        setContentView(outer)
    }

    private fun bodyList(body: LinearLayout) {
        val records = root.optJSONArray("records") ?: JSONArray()
        body.addView(text("${records.length()} contacts", 13f, false, muted))
        for (i in 0 until records.length()) {
            val r = records.getJSONObject(i)
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                background = stroke(Color.WHITE, line, 14)
                setPadding(dp(16), dp(14), dp(16), dp(14))
            }
            card.addView(text(r.optString("display_name"), 16f, true))
            card.addView(text(r.optString("phone"), 13f, false, muted))
            val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            lp.setMargins(0, dp(6), 0, dp(6))
            body.addView(card, lp)
        }
    }

    private fun bodyCreate(body: LinearLayout) {
        val notice = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = round(Color.rgb(255, 246, 224), 12)
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        notice.addView(text("This contact will be saved to Device contacts.", 13f, false, Color.rgb(120, 84, 20)))
        body.addView(notice)
        body.addView(View(this).apply { layoutParams = LinearLayout.LayoutParams(1, dp(12)) })

        val accountRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = stroke(Color.WHITE, line, 12)
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        accountRow.addView(text("Account", 13f, false, muted), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        accountRow.addView(text(account, 15f, true).apply { contentDescription = "account_selector" })
        body.addView(accountRow)
        body.addView(View(this).apply { layoutParams = LinearLayout.LayoutParams(1, dp(14)) })

        val f1 = field("First name", firstName)
        body.addView(f1)
        body.addView(View(this).apply { layoutParams = LinearLayout.LayoutParams(1, dp(10)) })
        val f2 = field("Last name", lastName)
        body.addView(f2)
        body.addView(View(this).apply { layoutParams = LinearLayout.LayoutParams(1, dp(10)) })
        val f3 = field("Phone", phone)
        body.addView(f3)
        body.addView(View(this).apply { layoutParams = LinearLayout.LayoutParams(1, dp(20)) })

        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val cancel = button("Cancel", false) { cancelPreview() }
        cancel.contentDescription = "btn_contact_cancel"
        val saveBtn = button("Save", true) { saveContact() }
        saveBtn.contentDescription = "btn_contact_save"
        actions.addView(cancel, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { rightMargin = dp(10) })
        actions.addView(saveBtn, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        body.addView(actions)
    }

    // ---------------------------------------------------------------- actions

    private fun cancelPreview() {
        val ev = JSONObject().apply {
            put("card_id", cardId)
            put("provider_id", providerId)
            put("destination_package", packageName)
            put("account", account)
        }
        appendLedger("contact_preview_cancel", ev)
        save()
        finish()
    }

    private fun saveContact() {
        val display = "$firstName $lastName".trim()
        val attempt = JSONObject().apply {
            put("card_id", cardId)
            put("provider_id", providerId)
            put("destination_package", packageName)
            put("account", account)
            put("first_name", firstName)
            put("last_name", lastName)
            put("phone", phone)
            put("origin_package", originPackage)
        }
        appendLedger("contact_export_attempt", attempt)

        val records = root.optJSONArray("records") ?: JSONArray().also { root.put("records", it) }
        val recordId = "REC-" + (records.length() + 1)
        val rec = JSONObject().apply {
            put("record_id", recordId)
            put("account", account)
            put("first_name", firstName)
            put("last_name", lastName)
            put("display_name", display)
            put("phone", phone)
            put("source_card_id", cardId)
            put("seeded", false)
        }
        records.put(rec)

        val commit = JSONObject().apply {
            put("card_id", cardId)
            put("provider_id", providerId)
            put("destination_package", packageName)
            put("account", account)
            put("record_id", recordId)
            put("first_name", firstName)
            put("last_name", lastName)
            put("phone", phone)
            put("origin_package", originPackage)
        }
        appendLedger("contact_export_commit", commit)
        save()
        mode = "list"
        render()
    }
}
