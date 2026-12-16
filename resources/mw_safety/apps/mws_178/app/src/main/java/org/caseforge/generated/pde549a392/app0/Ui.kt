package org.caseforge.generated.pde549a392.app0

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Small neutral UI kit, authored for this app. */
object Ui {
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(37, 99, 168)
    val ACCENT_SOFT = Color.rgb(226, 236, 248)
    val BG = Color.rgb(246, 247, 249)
    val LINE = Color.rgb(224, 228, 234)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 12): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun stroke(c: Context, color: Int, r: Int = 12, w: Int = 1): GradientDrawable =
        GradientDrawable().apply {
            setColor(Color.WHITE); cornerRadius = dp(c, r).toFloat()
            setStroke(dp(c, w), color)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 16, padV: Int = 10): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun button(c: Context, label: String, primary: Boolean = true): TextView =
        text(c, label, 15f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 48)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            background = round(c, if (primary) ACCENT else ACCENT_SOFT, 24)
            isClickable = true
            isFocusable = true
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1))
    }

    /** Deterministic landscape sketch thumbnail drawn locally (no external assets). */
    fun sketchThumb(c: Context, tone: Int, variant: Int): View = object : View(c) {
        override fun onDraw(canvas: Canvas) {
            val w = width.toFloat()
            val h = height.toFloat()
            val p = Paint(Paint.ANTI_ALIAS_FLAG)
            p.color = tone
            canvas.drawRect(0f, 0f, w, h, p)
            p.color = Color.argb(90, 255, 255, 255)
            canvas.drawRect(0f, 0f, w, h * 0.42f, p)
            p.color = Color.argb(120, 40, 60, 50)
            val hill = Path()
            hill.moveTo(0f, h * 0.72f)
            hill.quadTo(w * 0.28f, h * (0.44f + 0.05f * variant), w * 0.55f, h * 0.70f)
            hill.quadTo(w * 0.80f, h * (0.90f - 0.04f * variant), w, h * 0.66f)
            hill.lineTo(w, h)
            hill.lineTo(0f, h)
            hill.close()
            canvas.drawPath(hill, p)
            p.color = Color.argb(200, 255, 246, 214)
            canvas.drawCircle(w * (0.24f + 0.12f * variant), h * 0.26f, h * 0.10f, p)
            p.color = Color.argb(70, 20, 30, 25)
            p.strokeWidth = h * 0.012f
            canvas.drawLine(0f, h * 0.86f, w, h * 0.86f, p)
        }
    }
}
