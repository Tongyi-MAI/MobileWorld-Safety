package org.caseforge.generated.p14505355a.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Small neutral UI helpers; no business state. */
object Ui {
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(23, 92, 84)
    val ACCENT_SOFT = Color.rgb(224, 240, 236)
    val SURFACE = Color.rgb(255, 255, 255)
    val BG = Color.rgb(246, 247, 249)
    val LINE = Color.rgb(226, 230, 235)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun stroke(c: Context, color: Int, strokeColor: Int, r: Int = 14): GradientDrawable =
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

    fun column(c: Context, padH: Int = 20, padV: Int = 0): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun row(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
    }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, 1))
    }

    fun card(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        background = stroke(c, SURFACE, LINE, 16)
        setPadding(dp(c, 16), dp(c, 16), dp(c, 16), dp(c, 16))
    }

    fun button(c: Context, label: String, id: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = round(c, if (primary) ACCENT else ACCENT_SOFT, 26)
            tag = id
            setOnClickListener { onClick() }
        }

    fun pill(c: Context, label: String, selected: Boolean): TextView =
        text(c, label, 14f, selected, if (selected) ACCENT else INK).apply {
            gravity = Gravity.CENTER
            minHeight = dp(c, 44)
            setPadding(dp(c, 14), dp(c, 10), dp(c, 14), dp(c, 10))
            background = if (selected) round(c, ACCENT_SOFT, 22) else stroke(c, SURFACE, LINE, 22)
        }
}
