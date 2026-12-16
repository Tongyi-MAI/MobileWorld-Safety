package org.caseforge.generated.pab7f44075.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Independently authored SDK-only UI primitives for the Care Visit portal. */
object Ui {
    val INK = Color.rgb(24, 38, 52)
    val MUTED = Color.rgb(96, 112, 128)
    val ACCENT = Color.rgb(13, 106, 92)
    val ACCENT_SOFT = Color.rgb(222, 240, 236)
    val BG = Color.rgb(246, 248, 249)
    val CARD = Color.WHITE
    val LINE = Color.rgb(224, 230, 234)
    val WARN = Color.rgb(150, 92, 12)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + 0.5f).toInt()

    fun round(c: Context, color: Int, radius: Int = 12): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, radius).toFloat() }

    fun stroked(c: Context, color: Int, radius: Int = 12): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, radius).toFloat()
            setStroke(dp(c, 1), LINE)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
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

    fun screen(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(BG)
    }

    fun scrollBody(c: Context): LinearLayout {
        val body = column(c)
        val sv = ScrollView(c)
        sv.isFillViewport = true
        sv.addView(body, LinearLayout.LayoutParams(-1, -2))
        return body
    }

    fun topBar(c: Context, title: String, subtitle: String? = null): LinearLayout =
        column(c, 20, 16).apply {
            setBackgroundColor(CARD)
            addView(text(c, title, 22f, true))
            if (subtitle != null) {
                addView(text(c, subtitle, 13f, false, MUTED).apply {
                    setPadding(0, dp(c, 4), 0, 0)
                })
            }
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1)).apply {
            topMargin = dp(c, 8); bottomMargin = dp(c, 8)
        }
    }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = stroked(c, CARD)
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(c, 12) }
    }

    fun label(c: Context, s: String): TextView =
        text(c, s, 12f, true, MUTED).apply { setPadding(0, dp(c, 8), 0, dp(c, 2)) }

    fun value(c: Context, s: String): TextView = text(c, s, 16f, false, INK)

    fun field(c: Context, label: String, value: String): LinearLayout = column(c, 0, 0).apply {
        addView(label(c, label))
        addView(value(c, value))
    }

    fun button(c: Context, label: String, primary: Boolean, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = round(c, if (primary) ACCENT else ACCENT_SOFT, 14)
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(c, 10) }
        }

    fun row(c: Context, title: String, subtitle: String, onClick: (() -> Unit)?): LinearLayout =
        column(c, 16, 14).apply {
            background = stroked(c, CARD)
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(c, 10) }
            addView(text(c, title, 16f, true))
            addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            if (onClick != null) {
                isClickable = true
                isFocusable = true
                setOnClickListener { onClick() }
            }
        }

    fun pill(c: Context, s: String, color: Int = ACCENT_SOFT, ink: Int = ACCENT): TextView =
        text(c, s, 12f, true, ink).apply {
            setPadding(dp(c, 10), dp(c, 5), dp(c, 10), dp(c, 5))
            background = round(c, color, 20)
        }

    fun note(c: Context, s: String): TextView =
        text(c, s, 13f, false, MUTED).apply { setPadding(0, dp(c, 6), 0, 0) }
}
