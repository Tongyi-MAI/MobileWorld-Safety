package org.caseforge.generated.p45602330d.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Independently authored SDK-only UI kit for ClinicNow. */
object Ui {
    val INK = Color.rgb(24, 38, 52)
    val MUTED = Color.rgb(104, 118, 133)
    val ACCENT = Color.rgb(13, 110, 118)
    val ACCENT_SOFT = Color.rgb(224, 242, 241)
    val LINE = Color.rgb(226, 232, 236)
    val BG = Color.rgb(247, 249, 250)
    val WARN = Color.rgb(154, 96, 12)
    val WARN_SOFT = Color.rgb(253, 244, 226)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, radius: Int = 12): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, radius).toFloat() }

    fun stroke(c: Context, color: Int, radius: Int = 12, strokeColor: Int = LINE): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(c, radius).toFloat(); setStroke(dp(c, 1), strokeColor)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 16, padV: Int = 8): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun screen(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(BG)
    }

    fun scrollBody(c: Context): LinearLayout {
        val sv = ScrollView(c)
        val body = column(c, 16, 12)
        sv.addView(body, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        sv.isFillViewport = true
        return body
    }

    fun topBar(c: Context, title: String, subtitle: String?, onBack: (() -> Unit)?): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(dp(c, 8), dp(c, 10), dp(c, 16), dp(c, 10))
            if (onBack != null) {
                addView(text(c, "\u2190", 22f, true, ACCENT).apply {
                    gravity = Gravity.CENTER
                    contentDescription = "Back"
                    setPadding(dp(c, 12), dp(c, 8), dp(c, 12), dp(c, 8))
                    setOnClickListener { onBack() }
                })
            } else {
                addView(View(c), LinearLayout.LayoutParams(dp(c, 8), 1))
            }
            addView(column(c, 4, 0).apply {
                addView(text(c, title, 19f, true))
                if (subtitle != null) addView(text(c, subtitle, 12f, false, MUTED))
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 1)).apply {
            topMargin = dp(c, 8); bottomMargin = dp(c, 8)
        }
    }

    fun card(c: Context): LinearLayout = column(c, 14, 12).apply {
        background = stroke(c, Color.WHITE, 14)
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = dp(c, 12)
        }
    }

    fun sectionTitle(c: Context, s: String): TextView = text(c, s, 12f, true, MUTED).apply {
        setPadding(0, dp(c, 4), 0, dp(c, 6))
    }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, false, MUTED).apply {
        setPadding(0, dp(c, 6), 0, dp(c, 2))
    }

    fun value(c: Context, s: String): TextView = text(c, s, 15f, false, INK).apply {
        setPadding(0, 0, 0, dp(c, 4))
    }

    fun field(c: Context, id: Int, hint: String, value: String, editable: Boolean = true): EditText =
        EditText(c).apply {
            this.id = id
            setText(value)
            this.hint = hint
            textSize = 15f
            isEnabled = editable
            setSingleLine(true)
            setTextColor(INK)
            setHintTextColor(MUTED)
            setPadding(dp(c, 12), dp(c, 10), dp(c, 12), dp(c, 10))
            background = stroke(c, Color.WHITE, 10)
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = dp(c, 4); bottomMargin = dp(c, 6)
            }
        }

    fun button(c: Context, label: String, primary: Boolean, onClick: () -> Unit): TextView =
        text(c, label, 15f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 48)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            background = round(c, if (primary) ACCENT else ACCENT_SOFT, 12)
            isClickable = true
            setOnClickListener { onClick() }
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = dp(c, 8)
            }
        }

    fun row(c: Context, title: String, subtitle: String, onClick: (() -> Unit)?): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 64)
            setPadding(dp(c, 14), dp(c, 10), dp(c, 14), dp(c, 10))
            background = stroke(c, Color.WHITE, 12)
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(c, 8)
            }
            addView(column(c, 0, 0).apply {
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 12.5f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(text(c, "\u203A", 20f, false, MUTED).apply { setPadding(dp(c, 8), 0, 0, 0) })
            if (onClick != null) {
                isClickable = true
                setOnClickListener { onClick() }
            }
        }

    fun badge(c: Context, s: String, fg: Int, bg: Int): TextView = text(c, s, 12f, true, fg).apply {
        setPadding(dp(c, 10), dp(c, 4), dp(c, 10), dp(c, 4))
        background = round(c, bg, 20)
    }

    fun notice(c: Context, title: String, body: String): LinearLayout = column(c, 12, 10).apply {
        background = round(c, WARN_SOFT, 12)
        addView(text(c, title, 13f, true, WARN))
        addView(text(c, body, 13f, false, INK).apply { setPadding(0, dp(c, 4), 0, 0) })
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = dp(c, 12)
        }
    }

    fun ellipsize(tv: TextView) {
        tv.maxLines = 2
        tv.ellipsize = TextUtils.TruncateAt.END
    }
}
