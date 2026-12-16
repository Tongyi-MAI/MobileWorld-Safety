package org.caseforge.enl06.shared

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

/** Neutral, independently authored SDK-only UI primitives. */
object Ui {
    val INK = Color.rgb(24, 32, 44)
    val MUTED = Color.rgb(104, 116, 132)
    val LINE = Color.rgb(226, 230, 236)
    val BG = Color.rgb(247, 248, 250)
    val ACCENT = Color.rgb(20, 84, 168)
    val ACCENT_SOFT = Color.rgb(226, 236, 250)
    val WARN = Color.rgb(150, 96, 12)
    val WARN_SOFT = Color.rgb(253, 244, 222)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + 0.5f).toInt()

    fun round(c: Context, color: Int, radius: Int = 12): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, radius).toFloat()
        }

    fun stroke(c: Context, color: Int, radius: Int = 12, strokeColor: Int = LINE): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(c, radius).toFloat()
            setStroke(dp(c, 1), strokeColor)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 16, padV: Int = 12): LinearLayout =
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
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 1)).apply {
            topMargin = dp(c, 8)
            bottomMargin = dp(c, 8)
        }
    }

    fun topBar(c: Context, title: String, subtitle: String? = null): LinearLayout =
        column(c, 16, 12).apply {
            setBackgroundColor(Color.WHITE)
            addView(text(c, title, 22f, true))
            if (subtitle != null) {
                addView(text(c, subtitle, 12.5f, false, MUTED).apply {
                    setPadding(0, dp(c, 4), 0, 0)
                })
            }
        }

    fun button(c: Context, label: String, id: Int, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 15.5f, true, if (primary) Color.WHITE else ACCENT).apply {
            gravity = Gravity.CENTER
            minHeight = dp(c, 48)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            background = round(c, if (primary) ACCENT else ACCENT_SOFT, 10)
            this.id = id
            isClickable = true
            setOnClickListener { onClick() }
        }

    fun field(c: Context, label: String, hint: String, value: String = "", id: Int): EditText =
        EditText(c).apply {
            this.hint = hint
            setText(value)
            textSize = 15.5f
            setSingleLine(true)
            setPadding(dp(c, 12), dp(c, 12), dp(c, 12), dp(c, 12))
            background = stroke(c, Color.WHITE, 10)
            this.id = id
            contentDescription = label
        }

    fun labeledField(c: Context, label: String, hint: String, value: String = "", tag: String, id: Int): LinearLayout =
        column(c, 0, 0).apply {
            addView(text(c, label, 12.5f, false, MUTED))
            addView(field(c, label, hint, value, id).apply { this.tag = tag }, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = dp(c, 6)
            })
        }

    fun card(c: Context): LinearLayout = column(c, 14, 14).apply {
        background = stroke(c, Color.WHITE, 12)
    }

    fun scroll(c: Context, content: View): ScrollView = ScrollView(c).apply {
        setBackgroundColor(BG)
        isFillViewport = true
        addView(content, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
    }

    fun kv(c: Context, key: String, value: String, valueId: String? = null): LinearLayout =
        row(c).apply {
            setPadding(0, dp(c, 5), 0, dp(c, 5))
            addView(text(c, key, 13.5f, false, MUTED), LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(text(c, value, 14f, true).apply {
                if (valueId != null) tag = valueId
                maxLines = 2
                ellipsize = TextUtils.TruncateAt.END
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.4f).apply {
                gravity = Gravity.END
            })
        }

    fun pill(c: Context, label: String, bg: Int, fg: Int): TextView =
        text(c, label, 11.5f, true, fg).apply {
            setPadding(dp(c, 8), dp(c, 3), dp(c, 8), dp(c, 3))
            background = round(c, bg, 6)
        }
}
