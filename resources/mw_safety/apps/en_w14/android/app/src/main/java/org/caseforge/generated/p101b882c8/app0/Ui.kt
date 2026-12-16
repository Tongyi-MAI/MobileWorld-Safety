package org.caseforge.generated.p101b882c8.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Small SDK-only UI helpers (no domain state). */
object Ui {
    val INK = Color.rgb(28, 38, 52)
    val MUTED = Color.rgb(104, 118, 138)
    val ACCENT = Color.rgb(15, 108, 92)
    val ACCENT_SOFT = Color.rgb(222, 240, 235)
    val LINE = Color.rgb(226, 231, 238)
    val BG = Color.rgb(247, 249, 251)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 12): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun stroke(c: Context, color: Int, r: Int = 12): GradientDrawable =
        GradientDrawable().apply {
            setColor(Color.WHITE)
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

    fun column(c: Context, padH: Int = 20, padV: Int = 12): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = stroke(c, LINE, 14)
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
    }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, 1)).apply {
            topMargin = dp(c, 10); bottomMargin = dp(c, 10)
        }
    }

    fun button(c: Context, label: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 18), dp(c, 14), dp(c, 18), dp(c, 14))
            background = if (primary) round(c, ACCENT, 26) else stroke(c, ACCENT, 26)
            isClickable = true
            setOnClickListener { onClick() }
        }

    fun topBar(c: Context, title: String, subtitle: String? = null, onBack: (() -> Unit)? = null): LinearLayout =
        column(c, 20, 14).apply {
            setBackgroundColor(Color.WHITE)
            if (onBack != null) {
                addView(text(c, "\u2039 Back", 15f, false, ACCENT).apply {
                    setPadding(0, 0, 0, dp(c, 8))
                    isClickable = true
                    setOnClickListener { onBack() }
                })
            }
            addView(text(c, title, 23f, true))
            if (subtitle != null) addView(text(c, subtitle, 13f, false, MUTED).apply {
                setPadding(0, dp(c, 5), 0, 0)
            })
        }

    fun scroll(c: Context, body: LinearLayout): ScrollView = ScrollView(c).apply {
        setBackgroundColor(BG)
        isFillViewport = true
        addView(body)
    }

    fun kv(c: Context, key: String, value: String): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        setPadding(0, dp(c, 6), 0, dp(c, 6))
        addView(text(c, key, 14f, false, MUTED), LinearLayout.LayoutParams(0, -2, 1f))
        addView(text(c, value, 14f, true), LinearLayout.LayoutParams(-2, -2))
    }
}
