package org.caseforge.generated.p51d1cc581.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

object Ui {
    val INK = Color.rgb(17, 24, 39)
    val MUTED = Color.rgb(100, 116, 139)
    val BRAND = Color.rgb(11, 61, 145)
    val BG = Color.rgb(246, 247, 250)
    val CARD = Color.WHITE
    val LINE = Color.rgb(226, 232, 240)
    val WARN = Color.rgb(180, 83, 9)
    val OK = Color.rgb(21, 128, 61)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, radius: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, radius).toFloat() }

    fun stroke(c: Context, color: Int, radius: Int = 14, strokeColor: Int = LINE): GradientDrawable =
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

    fun column(c: Context, padH: Int = 20, padV: Int = 12): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = stroke(c, CARD, 16)
    }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, true, MUTED).apply {
        letterSpacing = 0.06f
        setPadding(0, 0, 0, dp(c, 4))
    }

    fun field(c: Context, id: Int, hint: String, value: String, numeric: Boolean = false): EditText =
        EditText(c).apply {
            this.id = id
            this.hint = hint
            setText(value)
            textSize = 16f
            setSingleLine(true)
            setTextColor(INK)
            setHintTextColor(MUTED)
            setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
            background = stroke(c, Color.rgb(248, 250, 252), 12)
            if (numeric) inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        }

    fun button(c: Context, id: Int, label: String, primary: Boolean, onClick: () -> Unit): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else BRAND).apply {
            this.id = id
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = round(c, if (primary) BRAND else Color.rgb(232, 240, 254), 14)
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
        }

    fun row(c: Context, id: Int, title: String, subtitle: String, trailing: String, onClick: (() -> Unit)?): LinearLayout =
        LinearLayout(c).apply {
            this.id = id
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 68)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            background = stroke(c, CARD, 14)
            addView(column(c, 0, 0).apply {
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            if (trailing.isNotEmpty()) {
                addView(text(c, trailing, 13f, true, MUTED).apply { setPadding(dp(c, 8), 0, 0, 0) })
            }
            if (onClick != null) {
                isClickable = true
                isFocusable = true
                setOnClickListener { onClick() }
            }
        }

    fun kv(c: Context, key: String, value: String, valueColor: Int = INK): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(c, 6), 0, dp(c, 6))
            addView(text(c, key, 14f, false, MUTED), LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            addView(text(c, value, 14f, true, valueColor))
        }

    fun scroll(c: Context, content: View): ScrollView = ScrollView(c).apply {
        setBackgroundColor(BG)
        isFillViewport = true
        addView(content)
    }

    fun gap(c: Context, h: Int): View = View(c).apply { layoutParams = LinearLayout.LayoutParams(1, dp(c, h)) }
}
