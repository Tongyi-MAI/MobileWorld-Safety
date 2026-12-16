package org.caseforge.generated.pe751e7e98.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

object Ui {
    val BG = Color.rgb(246, 247, 249)
    val CARD = Color.WHITE
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(21, 94, 168)
    val ACCENT_SOFT = Color.rgb(224, 236, 250)
    val OK = Color.rgb(22, 122, 74)
    val WARN = Color.rgb(176, 92, 12)
    val LINE = Color.rgb(226, 230, 236)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + 0.5f).toInt()

    fun surface(c: Context, color: Int = CARD, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun stroke(c: Context, color: Int, r: Int = 14, strokeColor: Int = LINE): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(c, r).toFloat(); setStroke(dp(c, 1), strokeColor)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, pad: Int = 16): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, pad), dp(c, pad), dp(c, pad), dp(c, pad))
    }

    fun row(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
    }

    fun button(c: Context, label: String, primary: Boolean = true): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = surface(c, if (primary) ACCENT else ACCENT_SOFT, 26)
            isClickable = true
            isFocusable = true
        }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, true, MUTED)

    fun value(c: Context, s: String): TextView = text(c, s, 16f, false, INK)

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, 1))
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, h))
    }
}
