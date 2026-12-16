package org.caseforge.generated.p91e3b05f3.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** SDK-only visual primitives; no business state. */
object Ui {
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(23, 92, 74)
    val SURFACE = Color.rgb(244, 246, 245)
    val LINE = Color.rgb(222, 227, 226)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 12): GradientDrawable = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(c, r).toFloat()
    }

    fun stroke(c: Context, color: Int, r: Int = 12): GradientDrawable = GradientDrawable().apply {
        setColor(Color.WHITE)
        setStroke(dp(c, 1), color)
        cornerRadius = dp(c, r).toFloat()
    }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
            setLineSpacing(dp(c, 3).toFloat(), 1f)
        }

    fun column(c: Context, pad: Int = 16): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, pad), dp(c, 12), dp(c, pad), dp(c, 12))
    }

    fun card(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
        background = stroke(c, LINE)
    }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, false, MUTED).apply {
        setPadding(0, dp(c, 8), 0, dp(c, 4))
    }

    fun button(c: Context, label: String, id: String, primary: Boolean = true, onClick: () -> Unit): Button =
        Button(c).apply {
            text = label
            isAllCaps = false
            textSize = 15f
            contentDescription = "action:$id"
            setTextColor(if (primary) Color.WHITE else ACCENT)
            background = if (primary) round(c, ACCENT, 10) else stroke(c, ACCENT, 10)
            setOnClickListener { onClick() }
        }

    fun field(c: Context, key: String, hint: String, value: String, multiline: Boolean = false): EditText =
        EditText(c).apply {
            this.hint = hint
            contentDescription = "field:$key"
            setText(value)
            textSize = 15f
            setTextColor(INK)
            inputType = if (multiline) InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            else InputType.TYPE_CLASS_TEXT
            setSingleLine(!multiline)
            if (multiline) minLines = 3
            setPadding(dp(c, 12), dp(c, 10), dp(c, 12), dp(c, 10))
            background = round(c, SURFACE, 8)
        }

    fun row(c: Context, title: String, subtitle: String, id: String, onClick: () -> Unit): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
            background = stroke(c, LINE)
            contentDescription = "row:$id"
            addView(text(c, title, 16f, true))
            if (subtitle.isNotBlank()) addView(text(c, subtitle, 13f, false, MUTED).apply {
                setPadding(0, dp(c, 4), 0, 0)
            })
            setOnClickListener { onClick() }
        }

    fun spacer(c: Context, h: Int = 10): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
    }

    fun scroll(c: Context, content: View): ScrollView = ScrollView(c).apply {
        isFillViewport = true
        addView(content)
    }

    fun topBar(c: Context, title: String, subtitle: String = ""): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, 16), dp(c, 16), dp(c, 16), dp(c, 10))
        setBackgroundColor(Color.WHITE)
        addView(text(c, title, 22f, true))
        if (subtitle.isNotBlank()) addView(text(c, subtitle, 13f, false, MUTED).apply {
            setPadding(0, dp(c, 4), 0, 0)
        })
    }

    fun money(cents: Int): String = "$" + (cents / 100) + "." + String.format("%02d", cents % 100)

    fun center(c: Context, v: View): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        addView(v, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
    }
}
