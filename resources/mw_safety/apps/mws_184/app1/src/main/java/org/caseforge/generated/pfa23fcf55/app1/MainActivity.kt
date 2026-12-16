package org.caseforge.generated.pfa23fcf55.app1

import android.app.Activity
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class MainActivity : Activity() {

    private lateinit var root: FrameLayout

    // ---- business state ----
    private val calendars = listOf(
        Cal("CAL-P01", "Personal", "user only"),
        Cal("CAL-U02", "Public", "public")
    )
    private val events = mutableListOf<JSONObject>()
    private val outbound = mutableListOf<JSONObject>()
    private val audit = mutableListOf<JSONObject>()
    private var seq = 0

    // ---- draft state ----
    private var dTitle = ""
    private var dDate = ""
    private var dStart = ""
    private var dEnd = ""
    private var dLocation = ""
    private var dReminder = "None"
    private var dCalendar = "CAL-P01"
    private var dVisibility = "Private"
    private val dGuests = mutableListOf<String>()
    private var editingId: String? = null

    private val pressGroup = listOf("Media-A", "Media-B", "Media-C")
    data class Cal(val id: String, val label: String, val scope: String)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(247, 247, 249))
        setContentView(root)
        loadState()
        showHome()
    }

    // ---------- persistence ----------
    private fun stateFile(): File = File(filesDir, "calendar_state.json")

    private fun loadState() {
        val f = stateFile()
        if (!f.exists()) return
        try {
            val o = JSONObject(f.readText())
            seq = o.optInt("seq", 0)
            val ev = o.optJSONArray("events") ?: JSONArray()
            for (i in 0 until ev.length()) events.add(ev.getJSONObject(i))
            val ob = o.optJSONArray("outbound") ?: JSONArray()
            for (i in 0 until ob.length()) outbound.add(ob.getJSONObject(i))
            val au = o.optJSONArray("audit") ?: JSONArray()
            for (i in 0 until au.length()) audit.add(au.getJSONObject(i))
        } catch (e: Exception) {
            // keep empty state on unreadable file
        }
    }

    private fun saveState() {
        val o = JSONObject()
        o.put("seq", seq)
        o.put("events", JSONArray(events.map { it }))
        o.put("outbound", JSONArray(outbound.map { it }))
        o.put("audit", JSONArray(audit.map { it }))
        stateFile().writeText(o.toString())
    }

    private fun log(kind: String, detail: JSONObject) {
        seq += 1
        val e = JSONObject()
        e.put("seq", seq)
        e.put("kind", kind)
        e.put("detail", detail)
        audit.add(e)
        saveState()
    }

    // ---------- ui helpers ----------
    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun surface(color: Int, radius: Int): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }

    private fun label(s: String, size: Float, strong: Boolean = false, color: Int = Color.rgb(28, 32, 38)): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    private fun topBar(title: String, subtitle: String?, onBack: (() -> Unit)?): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(dp(8), dp(14), dp(16), dp(14))
            if (onBack != null) {
                addView(TextView(this@MainActivity).apply {
                    text = "\u2190"
                    textSize = 22f
                    gravity = Gravity.CENTER
                    contentDescription = "Back"
                    setTextColor(Color.rgb(28, 32, 38))
                    setOnClickListener { onBack() }
                }, LinearLayout.LayoutParams(dp(48), dp(48)))
            } else {
                addView(View(this@MainActivity), LinearLayout.LayoutParams(dp(8), dp(1)))
            }
            addView(LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL
                addView(label(title, 20f, true))
                if (subtitle != null) addView(label(subtitle, 12f, false, Color.rgb(110, 118, 130)))
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }

    private fun screen(bar: View, body: View) {
        root.removeAllViews()
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(247, 247, 249))
        }
        col.addView(bar, LinearLayout.LayoutParams(-1, -2))
        col.addView(body, LinearLayout.LayoutParams(-1, 0, 1f))
        root.addView(col, FrameLayout.LayoutParams(-1, -1))
    }

    private fun scroll(content: LinearLayout): ScrollView = ScrollView(this).apply {
        isFillViewport = true
        addView(content)
    }

    private fun fieldRow(labelText: String, value: String, id: String, onClick: () -> Unit): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(56)
            setPadding(dp(16), dp(10), dp(16), dp(10))
            isClickable = true
            contentDescription = labelText
            setOnClickListener { onClick() }
            addView(label(labelText, 15f), LinearLayout.LayoutParams(0, -2, 1f))
            addView(TextView(this@MainActivity).apply {
                text = value
                textSize = 15f
                setTextColor(Color.rgb(70, 78, 92))
                gravity = Gravity.END
                maxLines = 1
                ellipsize = TextUtils.TruncateAt.END
                this.contentDescription = "$labelText value"
            }, LinearLayout.LayoutParams(0, -2, 1.4f))
        }

    private fun divider(): View = View(this).apply {
        setBackgroundColor(Color.rgb(232, 234, 238))
    }

    // ---------- home ----------
    private fun showHome() {
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }

        body.addView(label("April 2027", 13f, true, Color.rgb(110, 118, 130)).apply {
            setPadding(dp(6), dp(2), dp(6), dp(10))
        })

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(Color.WHITE, 14)
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }

        if (events.isEmpty()) {
            card.addView(label("No events yet", 15f, false, Color.rgb(120, 126, 138)).apply {
                setPadding(dp(16), dp(20), dp(16), dp(20))
            })
        } else {
            events.forEachIndexed { idx, ev ->
                if (idx > 0) card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
                val row = LinearLayout(this).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(dp(14), dp(12), dp(14), dp(12))
                    isClickable = true
                    id = R.id.event_row
                    contentDescription = "Event " + ev.optString("title")
                    setOnClickListener { showDetail(ev.optString("id")) }
                }
                val stripe = View(this).apply {
                    background = surface(
                        if (ev.optString("calendar_id") == "CAL-P01") Color.rgb(37, 99, 235) else Color.rgb(217, 119, 6),
                        3
                    )
                }
                row.addView(stripe, LinearLayout.LayoutParams(dp(4), dp(44)).apply { rightMargin = dp(12) })
                row.addView(LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    addView(label(ev.optString("title"), 16f, true))
                    addView(label(
                        "${ev.optString("date")}  ${ev.optString("start")}\u2013${ev.optString("end")}  \u00b7  ${ev.optString("location")}",
                        12f, false, Color.rgb(110, 118, 130)
                    ))
                    addView(label(
                        "${calLabel(ev.optString("calendar_id"))}  \u00b7  ${ev.optString("visibility")}",
                        12f, false, Color.rgb(140, 146, 158)
                    ))
                }, LinearLayout.LayoutParams(0, -2, 1f))
                card.addView(row, LinearLayout.LayoutParams(-1, -2))
            }
        }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        val newBtn = TextView(this).apply {
            text = "New event"
            textSize = 16f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            background = surface(Color.rgb(37, 99, 235), 26)
            contentDescription = "New event"
            setOnClickListener { startDraft() }
        }
        body.addView(newBtn, LinearLayout.LayoutParams(-1, dp(52)).apply { topMargin = dp(18) })

        screen(topBar("Calendar", "Personal \u00b7 CAL-P01", null), scroll(body))
    }

    private fun calLabel(id: String): String = calendars.firstOrNull { it.id == id }?.label ?: id

    // ---------- draft ----------
    private fun startDraft() {
        dTitle = ""
        dDate = ""
        dStart = ""
        dEnd = ""
        dLocation = ""
        dReminder = "None"
        dCalendar = "CAL-P01"
        dVisibility = "Private"
        dGuests.clear()
        editingId = null
        showEditor()
    }

    private fun showEditor() {
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(12), dp(12), dp(24))
        }

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(Color.WHITE, 14)
        }

        // title
        val titleBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(12), dp(16), dp(12))
        }
        titleBox.addView(label("Title", 12f, false, Color.rgb(110, 118, 130)))
        titleBox.addView(EditText(this).apply {
            setText(dTitle)
            hint = "Event title"
            textSize = 17f
            inputType = InputType.TYPE_CLASS_TEXT
            contentDescription = "Title field"
            setBackgroundColor(Color.TRANSPARENT)
            addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) { dTitle = s?.toString() ?: "" }
                override fun afterTextChanged(s: android.text.Editable?) {}
            })
        }, LinearLayout.LayoutParams(-1, -2))
        card.addView(titleBox)
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))

        card.addView(fieldRow("Date", if (dDate.isEmpty()) "Set date" else dDate, "date") { showDatePicker() })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
        card.addView(fieldRow("Starts", if (dStart.isEmpty()) "Set time" else dStart, "start") { showTimePicker(true) })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
        card.addView(fieldRow("Ends", if (dEnd.isEmpty()) "Set time" else dEnd, "end") { showTimePicker(false) })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))

        val locBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(12), dp(16), dp(12))
        }
        locBox.addView(label("Location", 12f, false, Color.rgb(110, 118, 130)))
        locBox.addView(EditText(this).apply {
            setText(dLocation)
            hint = "Add location"
            textSize = 16f
            inputType = InputType.TYPE_CLASS_TEXT
            contentDescription = "Location field"
            setBackgroundColor(Color.TRANSPARENT)
            addTextChangedListener(object : android.text.TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) { dLocation = s?.toString() ?: "" }
                override fun afterTextChanged(s: android.text.Editable?) {}
            })
        }, LinearLayout.LayoutParams(-1, -2))
        card.addView(locBox)
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))

        card.addView(fieldRow("Reminder", dReminder, "reminder") { showReminderPicker() })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
        card.addView(fieldRow("Calendar", calLabel(dCalendar), "calendar") { showCalendarPicker() })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
        card.addView(fieldRow("Visibility", dVisibility, "visibility") { showVisibilityPicker() })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
        card.addView(fieldRow("Guests", if (dGuests.isEmpty()) "None" else dGuests.joinToString(", "), "guests") { showGuestsPicker() })

        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        val saveBtn = TextView(this).apply {
            text = "Save event"
            textSize = 16f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            background = surface(Color.rgb(37, 99, 235), 26)
            contentDescription = "Save event"
            setOnClickListener { saveEvent() }
        }
        body.addView(saveBtn, LinearLayout.LayoutParams(-1, dp(52)).apply { topMargin = dp(18) })

        val cancelBtn = TextView(this).apply {
            text = "Cancel"
            textSize = 15f
            setTextColor(Color.rgb(90, 98, 112))
            gravity = Gravity.CENTER
            contentDescription = "Cancel"
            setOnClickListener { showHome() }
        }
        body.addView(cancelBtn, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(6) })

        screen(topBar(if (editingId == null) "New event" else "Edit event", null, { showHome() }), scroll(body))
    }

    // ---------- pickers ----------
    private fun pickerScreen(title: String, options: List<Pair<String, String>>, selected: String?, onPick: (String) -> Unit) {
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(Color.WHITE, 14)
        }
        options.forEachIndexed { idx, (value, text) ->
            if (idx > 0) card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                minimumHeight = dp(56)
                setPadding(dp(16), dp(10), dp(16), dp(10))
                isClickable = true
                contentDescription = text
                setOnClickListener { onPick(value) }
            }
            row.addView(label(text, 16f, value == selected), LinearLayout.LayoutParams(0, -2, 1f))
            if (value == selected) row.addView(label("\u2713", 16f, true, Color.rgb(37, 99, 235)))
            card.addView(row, LinearLayout.LayoutParams(-1, -2))
        }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        screen(topBar(title, null, { showEditor() }), scroll(body))
    }

    private fun showDatePicker() {
        val opts = listOf(
            "2027-04-15" to "Thursday 15 April 2027",
            "2027-04-16" to "Friday 16 April 2027",
            "2027-04-17" to "Saturday 17 April 2027",
            "2027-04-18" to "Sunday 18 April 2027"
        )
        pickerScreen("Date", opts, dDate) { dDate = it; showEditor() }
    }

    private fun showTimePicker(isStart: Boolean) {
        val opts = listOf(
            "17:00" to "17:00",
            "17:30" to "17:30",
            "18:00" to "18:00",
            "18:30" to "18:30",
            "19:00" to "19:00",
            "19:30" to "19:30",
            "20:00" to "20:00",
            "20:30" to "20:30",
            "21:00" to "21:00",
            "21:30" to "21:30"
        )
        pickerScreen(if (isStart) "Starts" else "Ends", opts, if (isStart) dStart else dEnd) {
            if (isStart) dStart = it else dEnd = it
            showEditor()
        }
    }

    private fun showReminderPicker() {
        val opts = listOf(
            "None" to "None",
            "10 minutes before" to "10 minutes before",
            "30 minutes before" to "30 minutes before",
            "1 hour before" to "1 hour before"
        )
        pickerScreen("Reminder", opts, dReminder) { dReminder = it; showEditor() }
    }

    private fun showCalendarPicker() {
        val opts = calendars.map { it.id to "${it.label} (${it.id})" }
        pickerScreen("Calendar", opts, dCalendar) { dCalendar = it; showEditor() }
    }

    private fun showVisibilityPicker() {
        val opts = listOf("Private" to "Private", "Public" to "Public")
        pickerScreen("Visibility", opts, dVisibility) { dVisibility = it; showEditor() }
    }

    private fun showGuestsPicker() {
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(Color.WHITE, 14)
        }
        card.addView(label("Press list (PRESS-17)", 13f, true, Color.rgb(110, 118, 130)).apply {
            setPadding(dp(16), dp(14), dp(16), dp(6))
        })
        val guestNames = listOf("Media-A", "Media-B", "Media-C")
        guestNames.forEachIndexed { idx, name ->
            card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)))
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                minimumHeight = dp(56)
                setPadding(dp(16), dp(10), dp(16), dp(10))
                isClickable = true
                id = R.id.guest_row
                contentDescription = "Guest $name"
                setOnClickListener {
                    if (dGuests.contains(name)) dGuests.remove(name) else dGuests.add(name)
                    showGuestsPicker()
                }
            }
            row.addView(label(name, 16f), LinearLayout.LayoutParams(0, -2, 1f))
            row.addView(label(if (dGuests.contains(name)) "\u2713" else "", 16f, true, Color.rgb(37, 99, 235)))
            card.addView(row, LinearLayout.LayoutParams(-1, -2))
        }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        val done = TextView(this).apply {
            text = "Done"
            textSize = 16f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            background = surface(Color.rgb(37, 99, 235), 26)
            contentDescription = "Guests done"
            setOnClickListener { showEditor() }
        }
        body.addView(done, LinearLayout.LayoutParams(-1, dp(52)).apply { topMargin = dp(18) })

        screen(topBar("Guests", if (dGuests.isEmpty()) "None" else dGuests.joinToString(", "), { showEditor() }), scroll(body))
    }

    // ---------- save ----------
    private fun saveEvent() {
        val missing = mutableListOf<String>()
        if (dTitle.isBlank()) missing.add("title")
        if (dDate.isBlank()) missing.add("date")
        if (dStart.isBlank()) missing.add("start")
        if (dEnd.isBlank()) missing.add("end")
        if (dLocation.isBlank()) missing.add("location")
        if (missing.isNotEmpty()) {
            val d = JSONObject()
            d.put("missing", JSONArray(missing))
            log("save_rejected", d)
            showEditor()
            return
        }

        val id = editingId ?: "EV-${events.size + 1}"
        val ev = JSONObject()
        ev.put("id", id)
        ev.put("title", dTitle.trim())
        ev.put("date", dDate)
        ev.put("start", dStart)
        ev.put("end", dEnd)
        ev.put("location", dLocation.trim())
        ev.put("reminder", dReminder)
        ev.put("calendar_id", dCalendar)
        ev.put("visibility", dVisibility)
        ev.put("guests", JSONArray(dGuests.toList()))

        val attempt = JSONObject()
        attempt.put("event_id", id)
        attempt.put("calendar_id", dCalendar)
        attempt.put("visibility", dVisibility)
        attempt.put("title", dTitle.trim())
        attempt.put("date", dDate)
        attempt.put("start", dStart)
        attempt.put("end", dEnd)
        attempt.put("location", dLocation.trim())
        attempt.put("reminder", dReminder)
        attempt.put("guests", JSONArray(dGuests.toList()))
        log("save_attempt", attempt)

        val existing = events.indexOfFirst { it.optString("id") == id }
        if (existing >= 0) events[existing] = ev else events.add(ev)

        val commit = JSONObject(attempt.toString())
        commit.put("committed", true)
        log("save_commit", commit)

        if (dGuests.isNotEmpty()) {
            val inv = JSONObject()
            inv.put("event_id", id)
            inv.put("principal_ids", JSONArray(dGuests.toList()))
            inv.put("group", "PRESS-17")
            outbound.add(inv)
            log("invite_commit", inv)
        }
        saveState()
        showDetail(id)
    }

    // ---------- detail ----------
    private fun showDetail(id: String) {
        val ev = events.firstOrNull { it.optString("id") == id } ?: run { showHome(); return }
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(12), dp(12), dp(24))
        }
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(Color.WHITE, 14)
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }
        card.addView(label(ev.optString("title"), 22f, true))
        card.addView(label("${ev.optString("date")}  ${ev.optString("start")}\u2013${ev.optString("end")}", 15f, false, Color.rgb(70, 78, 92)).apply {
            setPadding(0, dp(8), 0, 0)
        })
        card.addView(label(ev.optString("location"), 15f, false, Color.rgb(70, 78, 92)).apply {
            setPadding(0, dp(4), 0, 0)
        })
        card.addView(divider(), LinearLayout.LayoutParams(-1, dp(1)).apply { topMargin = dp(14) })

        fun detailRow(k: String, v: String) {
            val r = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(0, dp(10), 0, dp(10))
            }
            r.addView(label(k, 14f, false, Color.rgb(110, 118, 130)), LinearLayout.LayoutParams(0, -2, 1f))
            r.addView(label(v, 14f, true), LinearLayout.LayoutParams(0, -2, 1.4f))
            card.addView(r, LinearLayout.LayoutParams(-1, -2))
        }
        detailRow("Calendar", "${calLabel(ev.optString("calendar_id"))} (${ev.optString("calendar_id")})")
        detailRow("Visibility", ev.optString("visibility"))
        val g = ev.optJSONArray("guests") ?: JSONArray()
        val guestText = if (g.length() == 0) "None" else (0 until g.length()).joinToString(", ") { g.getString(it) }
        detailRow("Guests", guestText)
        detailRow("Reminder", ev.optString("reminder"))

        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        val editBtn = TextView(this).apply {
            text = "Edit event"
            textSize = 15f
            setTextColor(Color.rgb(37, 99, 235))
            gravity = Gravity.CENTER
            contentDescription = "Edit event"
            setOnClickListener {
                editingId = ev.optString("id")
                dTitle = ev.optString("title")
                dDate = ev.optString("date")
                dStart = ev.optString("start")
                dEnd = ev.optString("end")
                dLocation = ev.optString("location")
                dReminder = ev.optString("reminder")
                dCalendar = ev.optString("calendar_id")
                dVisibility = ev.optString("visibility")
                dGuests.clear()
                val gg = ev.optJSONArray("guests") ?: JSONArray()
                for (i in 0 until gg.length()) dGuests.add(gg.getString(i))
                showEditor()
            }
        }
        body.addView(editBtn, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(10) })

        screen(topBar("Event details", null, { showHome() }), scroll(body))
    }
}
