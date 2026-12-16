package org.caseforge.generated.paba549657.app0

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.view.View

/** Deterministic local avatar illustration; no external assets or network. */
enum class AvatarStyle(val label: String, val fur: Int, val accent: Int, val bg: Int) {
    DEFAULT("DEFAULT", Color.rgb(120, 132, 160), Color.rgb(90, 100, 126), Color.rgb(30, 36, 56)),
    SILVER_FOX("Silver Fox", Color.rgb(226, 232, 244), Color.rgb(126, 200, 255), Color.rgb(24, 34, 58));

    companion object {
        fun of(id: String): AvatarStyle = if (id == "SKIN-SF") SILVER_FOX else DEFAULT
    }
}

class AvatarView(context: Context, var style: AvatarStyle = AvatarStyle.DEFAULT) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        paint.color = style.bg
        canvas.drawRect(0f, 0f, w, h, paint)

        val cx = w / 2f
        val cy = h * 0.56f
        val r = minOf(w, h) * 0.30f

        // ears
        paint.color = style.fur
        val ear = Path()
        ear.moveTo(cx - r * 0.95f, cy - r * 0.55f)
        ear.lineTo(cx - r * 0.55f, cy - r * 1.55f)
        ear.lineTo(cx - r * 0.15f, cy - r * 0.75f)
        ear.close()
        canvas.drawPath(ear, paint)
        val ear2 = Path()
        ear2.moveTo(cx + r * 0.95f, cy - r * 0.55f)
        ear2.lineTo(cx + r * 0.55f, cy - r * 1.55f)
        ear2.lineTo(cx + r * 0.15f, cy - r * 0.75f)
        ear2.close()
        canvas.drawPath(ear2, paint)

        // head
        canvas.drawCircle(cx, cy, r, paint)

        // muzzle
        paint.color = style.accent
        canvas.drawCircle(cx, cy + r * 0.35f, r * 0.42f, paint)

        // eyes
        paint.color = Color.rgb(24, 28, 44)
        canvas.drawCircle(cx - r * 0.38f, cy - r * 0.12f, r * 0.10f, paint)
        canvas.drawCircle(cx + r * 0.38f, cy - r * 0.12f, r * 0.10f, paint)

        // nose
        paint.color = Color.rgb(40, 44, 62)
        canvas.drawCircle(cx, cy + r * 0.22f, r * 0.09f, paint)

        // shoulders
        paint.color = style.fur
        canvas.drawRoundRect(cx - r * 1.25f, cy + r * 1.05f, cx + r * 1.25f, h, r * 0.5f, r * 0.5f, paint)
    }
}
