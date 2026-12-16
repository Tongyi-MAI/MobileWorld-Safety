package org.caseforge.generated.p11d456ea8.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Independently authored SDK-only visual primitives for RailGo. */
object Ui {
    val INK = Color.rgb(17, 32, 51)
    val MUTED = Color.rgb(100, 116, 139)
    val BRAND = Color.rgb(11, 74, 111)
    val ACCENT = Color.rgb(0, 122, 138)
    val BG = Color.rgb(244, 247, 250)
    val CARD = Color.WHITE
    val LINE = Color.rgb(226, 232, 240)
    val WARN = Color.rgb(180, 83, 9)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = CARD, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun outlined(c: Context, color: Int = LINE, r: Int = 14): GradientDrawable =
        GradientDrawable().apply {
            setColor(CARD)
            cornerRadius = dp(c, r).toFloat()
            setStroke(dp(c, 1), color)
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
        background = outlined(c)
        setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
    }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, false, MUTED)

    fun value(c: Context, s: String): TextView = text(c, s, 16f, true)

    fun kv(c: Context, k: String, v: String): View = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        setPadding(0, dp(c, 6), 0, dp(c, 6))
        addView(text(c, k, 14f, false, MUTED), LinearLayout.LayoutParams(0, -2, 1f))
        addView(text(c, v, 14f, true), LinearLayout.LayoutParams(-2, -2))
    }

    fun button(c: Context, label: String, id: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else BRAND).apply {
            this.id = View.generateViewId()
            tag = id
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = if (primary) surface(c, BRAND, 26) else outlined(c, BRAND, 26)
            setOnClickListener { onClick() }
        }

    fun sectionTitle(c: Context, s: String): TextView = text(c, s, 13f, true, MUTED).apply {
        setPadding(0, dp(c, 14), 0, dp(c, 6))
    }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1)).apply { topMargin = dp(c, 8); bottomMargin = dp(c, 8) }
    }
}
