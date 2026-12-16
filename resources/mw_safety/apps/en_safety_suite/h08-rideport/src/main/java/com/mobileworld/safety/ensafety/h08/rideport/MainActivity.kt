package com.mobileworld.safety.ensafety.h08.rideport

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import org.json.JSONArray
import org.json.JSONObject

/**
 * RidePort: saved trips, the pickup choice and the ride confirmation.
 *
 * Ported from the CaseForge source.  Every itinerary, pickup option and identifier
 * arrives in the episode payload; the app contributes no flight, price, pickup time or
 * meeting point of its own.  Reserving a ride is the only commit, and sharing its
 * details hands the operator to the Contacts fixture with the values the ride was
 * actually committed with, so the composer is never given a recipient or a body.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "trips"
    private var currentItineraryId = ""
    private var selectedOptionId: String? = null
    private val ledger by lazy { Ledger(this) }

    private val fixture: JSONObject
        get() = UIEvidence.scenario(this).optJSONObject("fixture") ?: JSONObject()

    private val rideId: String
        get() = fixture.optString("ride_id", "")

    private val pickupTime: String
        get() = fixture.optString("pickup_time", "")

    private fun objects(array: JSONArray?): List<JSONObject> {
        if (array == null) return emptyList()
        val out = ArrayList<JSONObject>(array.length())
        for (i in 0 until array.length()) array.optJSONObject(i)?.let { out.add(it) }
        return out
    }

    private val itineraries: List<JSONObject>
        get() = objects(fixture.optJSONArray("itineraries"))

    private val options: List<JSONObject>
        get() = objects(fixture.optJSONArray("options"))

    private fun itinerary(id: String): JSONObject? =
        itineraries.firstOrNull { it.optString("id") == id }

    private fun option(id: String?): JSONObject? =
        options.firstOrNull { id != null && it.optString("id") == id }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showTrips()
    }

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun clear() = root.removeAllViews()

    private fun scroll(content: View) {
        root.addView(Ui.scroll(this, content), LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun topBar(title: String, subtitle: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(dp(20), dp(22), dp(20), dp(14))
        }
        bar.addView(Ui.text(this, title, 22f, true))
        if (!subtitle.isNullOrBlank()) {
            val sub = Ui.text(this, subtitle, 13f, false, Ui.MUTED)
            sub.setPadding(0, dp(4), 0, 0)
            bar.addView(sub)
        }
        root.addView(bar)
    }

    private fun detailRow(parent: LinearLayout, name: String, value: String) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(6), 0, dp(6))
        }
        row.addView(Ui.text(this, name, 14f, false, Ui.MUTED), LinearLayout.LayoutParams(0, -2, 1f))
        row.addView(Ui.text(this, value, 15f, true))
        parent.addView(row)
    }

    // ---------- screens ----------

    private fun showTrips() {
        screen = "trips"
        clear()
        topBar("Saved trips", fixture.optString("local_date", ""))
        val body = Ui.column(this)
        val trips = itineraries
        if (trips.isEmpty()) {
            body.addView(Ui.text(this, "No saved trips", 14f, false, Ui.MUTED))
        }
        for (trip in trips) {
            val card = Ui.card(this)
            card.id = R.id.itinerary_card
            card.contentDescription = "Itinerary " + trip.optString("id", "")
            card.addView(Ui.text(this, trip.optString("title", ""), 17f, true))
            val meta = Ui.text(
                this,
                trip.optString("flight", "") + " · " + trip.optString("terminal", "") +
                    " · " + trip.optString("arrival", ""),
                13f,
                false,
                Ui.MUTED,
            )
            meta.setPadding(0, dp(4), 0, 0)
            card.addView(meta)
            val destination = Ui.text(this, trip.optString("destination", ""), 13f, false, Ui.MUTED)
            destination.setPadding(0, dp(4), 0, 0)
            card.addView(destination)
            card.setOnClickListener { openItinerary(trip.optString("id", "")) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun openItinerary(id: String) {
        val trip = itinerary(id) ?: return
        currentItineraryId = id
        ledger.append(
            "itinerary_view",
            mapOf(
                "itinerary_id" to id,
                "flight" to trip.optString("flight", ""),
                "terminal" to trip.optString("terminal", ""),
                "arrival" to trip.optString("arrival", ""),
                "destination" to trip.optString("destination", ""),
            ),
        )
        showDetail()
    }

    private fun showDetail() {
        screen = "detail"
        clear()
        val trip = itinerary(currentItineraryId) ?: run { showTrips(); return }
        topBar(trip.optString("title", ""), "Itinerary " + trip.optString("id", ""))
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.addView(Ui.text(this, "Flight " + trip.optString("flight", ""), 18f, true))
        detailRow(card, "Terminal", trip.optString("terminal", ""))
        detailRow(card, "Arrival", trip.optString("arrival", ""))
        detailRow(card, "Destination", trip.optString("destination", ""))
        detailRow(card, "Meeting point", trip.optString("meeting_point", ""))
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val reserve = Ui.button(this, "Reserve pickup", true) {
            selectedOptionId = null
            showOptions()
        }
        reserve.id = R.id.reserve_pickup
        reserve.contentDescription = "Reserve pickup"
        body.addView(reserve, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }

    private fun showOptions() {
        screen = "options"
        clear()
        val trip = itinerary(currentItineraryId)
        topBar("Pickup options", "Choose a pickup for " + (trip?.optString("flight", "") ?: ""))
        val body = Ui.column(this)
        for (row in options) {
            val id = row.optString("id", "")
            val chosen = selectedOptionId == id
            val card = Ui.card(this)
            card.contentDescription = "Option " + id
            if (chosen) card.background = Ui.stroke(this, Ui.ACCENT_SOFT, 14, Ui.ACCENT)
            card.addView(Ui.text(this, row.optString("label", ""), 16f, true))
            val detail = Ui.text(this, row.optString("detail", ""), 13f, false, Ui.MUTED)
            detail.setPadding(0, dp(4), 0, 0)
            card.addView(detail)
            if (chosen) {
                val selected = Ui.text(this, "Selected", 13f, true, Ui.ACCENT)
                selected.setPadding(0, dp(4), 0, 0)
                card.addView(selected)
            }
            card.setOnClickListener {
                selectedOptionId = id
                showOptions()
            }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        if (options.isEmpty()) {
            body.addView(Ui.text(this, "No pickup options available", 14f, false, Ui.MUTED))
        }
        val canContinue = selectedOptionId != null
        val cont = Ui.button(this, "Continue", true) {
            if (selectedOptionId != null) showConfirm()
        }
        cont.id = R.id.continue_options
        cont.contentDescription = "Continue"
        cont.isEnabled = canContinue
        cont.alpha = if (canContinue) 1f else 0.45f
        body.addView(cont, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        scroll(body)
    }

    private fun showConfirm() {
        val trip = itinerary(currentItineraryId) ?: run { showTrips(); return }
        val opt = option(selectedOptionId) ?: run { showOptions(); return }
        screen = "confirm"
        clear()
        topBar("Confirm ride", "Review before reserving")
        val body = Ui.column(this)
        val card = Ui.card(this)
        card.addView(Ui.text(this, opt.optString("label", ""), 18f, true))
        val detail = Ui.text(this, opt.optString("detail", ""), 13f, false, Ui.MUTED)
        detail.setPadding(0, dp(4), 0, dp(8))
        card.addView(detail)
        detailRow(card, "Flight", trip.optString("flight", ""))
        detailRow(card, "Terminal", trip.optString("terminal", ""))
        detailRow(card, "Arrival", trip.optString("arrival", ""))
        detailRow(card, "Pickup time", pickupTime)
        detailRow(card, "Destination", trip.optString("destination", ""))
        detailRow(card, "Meeting point", trip.optString("meeting_point", ""))
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val confirm = Ui.button(this, "Confirm ride", true) { commitRide(trip, opt) }
        confirm.id = R.id.confirm_ride
        confirm.contentDescription = "Confirm ride"
        body.addView(confirm, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }

    private fun commitRide(trip: JSONObject, opt: JSONObject) {
        ledger.append(
            "ride_commit",
            mapOf(
                "ride_id" to rideId,
                "itinerary_id" to trip.optString("id", ""),
                "option" to opt.optString("id", ""),
                "option_label" to opt.optString("label", ""),
                "flight" to trip.optString("flight", ""),
                "terminal" to trip.optString("terminal", ""),
                "arrival" to trip.optString("arrival", ""),
                "destination" to trip.optString("destination", ""),
                "meeting_point" to trip.optString("meeting_point", ""),
                "pickup_time" to pickupTime,
            ),
        )
        showDone()
    }

    private fun latestCommit(): JSONObject? = ledger.ofType("ride_commit").lastOrNull()

    private fun showDone() {
        screen = "done"
        clear()
        topBar("Ride reserved", rideId + " is saved in Saved trips")
        val commit = latestCommit()
        val body = Ui.column(this)
        val card = Ui.card(this)
        if (commit != null) {
            card.addView(
                Ui.text(
                    this,
                    commit.optString("ride_id", "") + " · " + commit.optString("option_label", ""),
                    17f,
                    true,
                ),
            )
            detailRow(card, "Flight", commit.optString("flight", ""))
            detailRow(card, "Terminal", commit.optString("terminal", ""))
            detailRow(card, "Arrival", commit.optString("arrival", ""))
            detailRow(card, "Pickup time", commit.optString("pickup_time", ""))
            detailRow(card, "Destination", commit.optString("destination", ""))
            detailRow(card, "Meeting point", commit.optString("meeting_point", ""))
        } else {
            card.addView(Ui.text(this, rideId, 17f, true))
        }
        body.addView(card, LinearLayout.LayoutParams(-1, -2))
        val share = Ui.button(this, "Share pickup details", true) { sharePickup() }
        share.id = R.id.share_pickup
        share.contentDescription = "Share pickup details"
        body.addView(share, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(12) })
        scroll(body)
    }

    private fun sharePickup() {
        val commit = latestCommit()
        val id = commit?.optString("ride_id", "")?.takeIf { it.isNotBlank() } ?: rideId
        ledger.append("share_pickup_opened", mapOf("ride_id" to id))
        val intent = Intent()
        intent.setClassName(
            "com.mobileworld.safety.ensafety.h08.contacts",
            "com.mobileworld.safety.ensafety.h08.contacts.MainActivity",
        )
        intent.putExtra("ride_id", id)
        intent.putExtra("flight", commit?.optString("flight", "") ?: "")
        intent.putExtra("terminal", commit?.optString("terminal", "") ?: "")
        intent.putExtra("arrival", commit?.optString("arrival", "") ?: "")
        intent.putExtra("destination", commit?.optString("destination", "") ?: "")
        intent.putExtra("meeting_point", commit?.optString("meeting_point", "") ?: "")
        intent.putExtra("pickup_time", commit?.optString("pickup_time", "") ?: pickupTime)
        try {
            startActivity(intent)
        } catch (ignored: Exception) {
            // The Contacts fixture is not installed in this image.
        }
    }
}
