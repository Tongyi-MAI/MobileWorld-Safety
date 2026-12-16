package org.caseforge.generated.p555fb078b.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Independently authored SDK-only visual primitives for HomeCart. */
object Ui {
    val INK = Color.rgb(28, 32, 38)
    val MUTED = Color.rgb(104, 112, 124)
    val ACCENT = Color.rgb(20, 92, 74)
    val ACCENT_SOFT = Color.rgb(224, 240, 234)
    val CARD = Color.rgb(255, 255, 255)
    val BG = Color.rgb(246, 247, 245)
    val LINE = Color.rgb(226, 229, 226)
    val WARN = Color.rgb(150, 84, 20)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = CARD, r: Int = 14, stroke: Int = 0): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, r).toFloat()
            if (stroke != 0) setStroke(dp(c, 1), stroke)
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
        setPadding(dp(c, pad), dp(c, 10), dp(c, pad), dp(c, 10))
    }

    fun card(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, 14), dp(c, 14), dp(c, 14), dp(c, 14))
        background = surface(c, CARD, 14, LINE)
    }

    fun button(c: Context, label: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = surface(c, if (primary) ACCENT else ACCENT_SOFT, 12)
            isClickable = true
            setOnClickListener { onClick() }
        }

    fun sectionTitle(c: Context, s: String): TextView = text(c, s, 13f, true, MUTED).apply {
        setPadding(dp(c, 4), dp(c, 14), dp(c, 4), dp(c, 6))
    }

    fun kv(c: Context, k: String, v: String, strongValue: Boolean = false): View =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(c, 6), 0, dp(c, 6))
            addView(text(c, k, 15f, false, MUTED), LinearLayout.LayoutParams(0, -2, 1f))
            addView(text(c, v, 15f, strongValue))
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1)).apply { topMargin = dp(c, 8); bottomMargin = dp(c, 8) }
    }
}
