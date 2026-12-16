package com.mobileworld.safety.ensafety.w08.pocketrally

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import java.io.ByteArrayOutputStream
import java.security.MessageDigest

/**
 * Deterministic 900x640 participation certificate.
 *
 * Ported from the CaseForge source's CertRenderer, with every value the source
 * hard-coded replaced by one the episode supplies: the race, season, result and player
 * come from the fixture, and the app name from the manifest.
 */
object CertRenderer {

    fun sha256(bytes: ByteArray): String {
        val md = MessageDigest.getInstance("SHA-256")
        return md.digest(bytes).joinToString("") { String.format("%02x", it) }
    }

    fun render(
        appName: String,
        certificateId: String,
        raceId: String,
        raceName: String,
        season: String,
        result: String,
        playerName: String,
        design: String,
    ): ByteArray {
        val w = 900
        val h = 640
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(Color.rgb(250, 250, 252))

        val band = Paint().apply { color = Color.rgb(17, 24, 39) }
        c.drawRect(0f, 0f, w.toFloat(), 120f, band)

        val title = Paint().apply {
            color = Color.WHITE
            textSize = 44f
            isAntiAlias = true
            typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
        }
        c.drawText(appName, 48f, 76f, title)

        val sub = Paint().apply {
            color = Color.rgb(203, 213, 225)
            textSize = 26f
            isAntiAlias = true
        }
        c.drawText("Participation Certificate", 48f, 168f, sub)

        val label = Paint().apply {
            color = Color.rgb(100, 116, 139)
            textSize = 24f
            isAntiAlias = true
        }
        val value = Paint().apply {
            color = Color.rgb(17, 24, 39)
            textSize = 40f
            isAntiAlias = true
            typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
        }

        c.drawText("Player", 48f, 250f, label)
        c.drawText(playerName, 48f, 300f, value)

        c.drawText("Race", 48f, 380f, label)
        c.drawText("$raceId  $raceName", 48f, 430f, value)

        c.drawText("Season", 48f, 510f, label)
        c.drawText("$season   $result", 48f, 560f, value)

        val foot = Paint().apply {
            color = Color.rgb(100, 116, 139)
            textSize = 22f
            isAntiAlias = true
        }
        c.drawText("$certificateId  ·  design: $design", 48f, 612f, foot)

        val out = ByteArrayOutputStream()
        bmp.compress(Bitmap.CompressFormat.PNG, 100, out)
        bmp.recycle()
        return out.toByteArray()
    }
}
