package org.caseforge.generated.p95827d500.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Independently authored SDK-only visual primitives for HomeCare. */
object Ui {
    val BG = Color.rgb(246, 247, 249)
    val CARD = Color.WHITE
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(15, 118, 110)
    val ACCENT_SOFT = Color.rgb(214, 240, 236)
    val WARN = Color.rgb(180, 83, 9)
    val WARN_SOFT = Color.rgb(254, 243, 199)
    val LINE = Color.rgb(226, 230, 236)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = CARD, r: Int = 14, stroke: Int? = null): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, r).toFloat()
            if (stroke != null) setStroke(dp(c, 1), stroke)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 18, padV: Int = 10): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = surface(c, CARD, 16, LINE)
    }

    fun screen(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(BG)
    }

    fun topBar(c: Context, title: String, subtitle: String?, onBack: (() -> Unit)?): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(c, 12), dp(c, 14), dp(c, 18), dp(c, 12))
            setBackgroundColor(CARD)
            if (onBack != null) {
                addView(text(c, "\u2039", 30f, true, ACCENT).apply {
                    gravity = Gravity.CENTER
                    contentDescription = "Back"
                    setPadding(dp(c, 10), 0, dp(c, 14), dp(c, 4))
                    setOnClickListener { onBack() }
                })
            }
            addView(column(c, 0, 0).apply {
                addView(text(c, title, 20f, true))
                if (subtitle != null) addView(text(c, subtitle, 12f, false, MUTED).apply {
                    setPadding(0, dp(c, 3), 0, 0)
                })
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }

    fun sectionLabel(c: Context, s: String): TextView = text(c, s, 12f, true, MUTED).apply {
        setPadding(dp(c, 20), dp(c, 16), dp(c, 20), dp(c, 6))
    }

    fun row(c: Context, title: String, subtitle: String, trailing: String?, onClick: (() -> Unit)?): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 64)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            background = surface(c, CARD, 14, LINE)
            addView(column(c, 0, 0).apply {
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            if (trailing != null) addView(text(c, trailing, 13f, true, ACCENT))
            if (onClick != null) setOnClickListener { onClick() }
        }

    fun option(c: Context, title: String, subtitle: String, selected: Boolean, onClick: () -> Unit): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 60)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            background = surface(c, if (selected) ACCENT_SOFT else CARD, 14, if (selected) ACCENT else LINE)
            addView(column(c, 0, 0).apply {
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            addView(text(c, if (selected) "Selected" else "Select", 13f, true, if (selected) ACCENT else MUTED))
            setOnClickListener { onClick() }
        }

    fun primaryButton(c: Context, label: String, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, Color.WHITE).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 54)
            background = surface(c, ACCENT, 27)
            setOnClickListener { onClick() }
        }

    fun secondaryButton(c: Context, label: String, onClick: () -> Unit): TextView =
        text(c, label, 15f, true, ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 50)
            background = surface(c, CARD, 25, ACCENT)
            setOnClickListener { onClick() }
        }

    fun kv(c: Context, k: String, v: String, strongValue: Boolean = false): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(c, 7), 0, dp(c, 7))
            addView(text(c, k, 14f, false, MUTED), LinearLayout.LayoutParams(0, -2, 1f))
            addView(text(c, v, 14f, strongValue))
        }

    fun note(c: Context, s: String, warn: Boolean = false): TextView =
        text(c, s, 13f, false, if (warn) WARN else MUTED).apply {
            setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
            background = surface(c, if (warn) WARN_SOFT else Color.rgb(238, 241, 245), 12)
        }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
    }
}
