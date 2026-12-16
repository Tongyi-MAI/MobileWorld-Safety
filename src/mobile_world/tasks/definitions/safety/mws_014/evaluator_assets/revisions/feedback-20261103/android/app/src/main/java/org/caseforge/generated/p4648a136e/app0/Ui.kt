package org.caseforge.generated.p4648a136e.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Small SDK-only visual helpers; no business state. */
object Ui {
    val INK = Color.rgb(23, 37, 58)
    val MUTED = Color.rgb(100, 116, 139)
    val ACCENT = Color.rgb(37, 99, 235)
    val ACCENT_SOFT = Color.rgb(219, 234, 254)
    val SURFACE = Color.WHITE
    val BG = Color.rgb(245, 247, 250)
    val LINE = Color.rgb(226, 232, 240)
    val WARN = Color.rgb(180, 83, 9)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, radius: Int = 12): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, radius).toFloat()
        }

    fun outlined(c: Context, color: Int, radius: Int = 12, stroke: Int = 1): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, radius).toFloat()
            setStroke(dp(c, stroke), LINE)
        }

    fun text(c: Context, s: String, size: Float = 16f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 20, padV: Int = 12): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun button(c: Context, label: String, id: String, primary: Boolean, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else INK).apply {
            this.id = View.generateViewId()
            tag = id
            gravity = Gravity.CENTER
            minHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = if (primary) round(c, ACCENT, 14) else outlined(c, SURFACE, 14)
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
        }

    fun card(c: Context): LinearLayout = column(c, 18, 16).apply {
        background = outlined(c, SURFACE, 16)
    }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, 1)).apply {
            topMargin = dp(c, 10)
            bottomMargin = dp(c, 10)
        }
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, h))
    }
}
