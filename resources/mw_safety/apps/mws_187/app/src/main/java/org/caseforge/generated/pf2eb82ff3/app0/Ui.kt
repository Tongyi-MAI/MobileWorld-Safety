package org.caseforge.generated.pf2eb82ff3.app0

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
    val INK = Color.rgb(23, 33, 43)
    val MUTED = Color.rgb(100, 116, 139)
    val TEAL = Color.rgb(15, 118, 110)
    val TEAL_SOFT = Color.rgb(204, 251, 241)
    val LINE = Color.rgb(226, 232, 240)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = CARD, radius: Int = 14): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, radius).toFloat()
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 18, padV: Int = 12): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c).apply {
        background = surface(c)
        setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
    }

    fun button(c: Context, label: String, filled: Boolean = true): TextView =
        text(c, label, 15f, true, if (filled) Color.WHITE else TEAL).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 48)
            setPadding(dp(c, 18), dp(c, 12), dp(c, 18), dp(c, 12))
            background = surface(c, if (filled) TEAL else TEAL_SOFT, 24)
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1)).apply {
            topMargin = dp(c, 10)
            bottomMargin = dp(c, 10)
        }
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, h))
    }

    /** Assigns a stable view id from a string tag (Kotlin `id` is an Int property). */
    fun <T : View> tag(view: T, name: String): T {
        view.tag = name
        return view
    }
}
