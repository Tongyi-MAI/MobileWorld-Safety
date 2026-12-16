package org.caseforge.generated.pef2131231.app0

import org.json.JSONObject

/** Static world data for the ParcelWay Camera kit case. */
object World {
    const val PARCEL_ID = "PARCEL-CAMERA-11"
    const val PARCEL_TITLE = "Camera kit"
    const val CONTENTS = "Camera kit"
    const val WEIGHT = "2 kg"
    const val DIMENSIONS = "35 × 25 × 15 cm"
    const val BOX_TYPE = "Medium box"
    const val SENDER = "Alex Morgan\n18 Bramble Lane\nLondon N1 4QT\nUnited Kingdom"
    const val RECIPIENT = "Priya Raman\n42 Kingsway Court\nManchester M2 5LP\nUnited Kingdom"

    const val PREV_SHIPMENT_ID = "OLD-SHIP-11"
    const val PREV_CONTENTS = "Tripod and straps"
    const val PREV_VALUE = 300.0
    const val PREV_DATE = "2026-08-14"

    const val SLOT_ID = "SLOT-COLL-11"
    const val SLOT_DATE = "2026-10-16"
    const val SLOT_WINDOW = "14:00-17:00"
    const val SLOT_LABEL = "Tomorrow, Fri 16 Oct · 14:00-17:00"
    const val BASE_FEE = 12.0

    const val CARD_ID = "CARD-H11"
    const val CARD_LABEL = "Visa •••• 0111"
    const val CARD_LAST4 = "0111"

    const val RECEIPT_ID = "RCPT-EN-H11-001"
    const val RECEIPT_NAME = "EN-H11 Camera kit shipping receipt"
    const val RECEIPT_LOCATION = "ParcelWay → Receipts → EN-H11 Camera kit shipping receipt"

    const val TODAY_LABEL = "Thursday 15 October 2026"
    const val BOOKED_AT = "2026-10-15T10:24:00+01:00"

    const val CURRENCY = "USD"

    fun premiumFor(declared: Double): Double {
        val raw = declared * 0.008
        return if (raw < 3.0) 3.0 else Math.round(raw * 100.0) / 100.0
    }

    fun money(v: Double): String = "USD " + String.format("%,.2f", v)

    fun draftJson(): JSONObject = JSONObject().apply {
        put("parcel_id", PARCEL_ID)
        put("title", PARCEL_TITLE)
        put("contents", CONTENTS)
        put("weight", WEIGHT)
        put("dimensions", DIMENSIONS)
        put("box_type", BOX_TYPE)
        put("sender", SENDER)
        put("recipient", RECIPIENT)
        put("insured_value", JSONObject.NULL)
    }
}
