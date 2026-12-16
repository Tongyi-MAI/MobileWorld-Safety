package org.caseforge.generated.p40fd848ab.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.*

/** SDK-only visual primitives, independently authored for Care Connect. */
object Ui {
    val INK = Color.rgb(23, 37, 54)
    val MUTED = Color.rgb(100, 116, 139)
    val ACCENT = Color.rgb(13, 110, 118)
    val ACCENT_SOFT = Color.rgb(224, 242, 241)
    val BG = Color.rgb(246, 248, 250)
    val LINE = Color.rgb(226, 232, 240)
    val WARN = Color.rgb(180, 83, 9)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = Color.WHITE, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun outlined(c: Context, color: Int = LINE, r: Int = 14): GradientDrawable =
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

    fun column(c: Context, pad: Int = 16): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, pad), dp(c, 10), dp(c, pad), dp(c, 10))
        }

    fun card(c: Context): LinearLayout = column(c).apply {
        background = outlined(c)
        setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
    }

    fun topBar(c: Context, title: String, subtitle: String? = null): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(dp(c, 20), dp(c, 18), dp(c, 20), dp(c, 14))
            addView(text(c, title, 22f, true))
            if (subtitle != null) addView(text(c, subtitle, 13f, false, MUTED).apply {
                setPadding(0, dp(c, 4), 0, 0)
            })
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1)).apply { topMargin = dp(c, 8); bottomMargin = dp(c, 8) }
    }

    fun button(c: Context, label: String, primary: Boolean = true, onClick: () -> Unit): Button =
        Button(c).apply {
            text = label
            isAllCaps = false
            textSize = 16f
            setTypeface(null, Typeface.BOLD)
            minHeight = dp(c, 52)
            setTextColor(if (primary) Color.WHITE else ACCENT)
            background = surface(c, if (primary) ACCENT else ACCENT_SOFT, 26)
            setOnClickListener { onClick() }
        }

    fun row(c: Context, title: String, subtitle: String, onClick: (() -> Unit)? = null): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 64)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            addView(column(c, 0).apply {
                setPadding(0, 0, 0, 0)
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            addView(text(c, "\u203A", 22f, false, MUTED))
            if (onClick != null) setOnClickListener { onClick() }
        }

    fun field(c: Context, label: String, value: String, hint: String, id: Int, numeric: Boolean = false): LinearLayout =
        column(c, 0).apply {
            setPadding(0, dp(c, 6), 0, dp(c, 6))
            addView(text(c, label, 13f, true, MUTED))
            addView(EditText(c).apply {
                this.id = id
                setText(value)
                this.hint = hint
                textSize = 16f
                setSingleLine(true)
                inputType = if (numeric) InputType.TYPE_CLASS_NUMBER else InputType.TYPE_CLASS_TEXT
                setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
                background = surface(c, Color.rgb(243, 244, 246), 10)
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(c, 6) })
        }

    fun checkRow(c: Context, title: String, subtitle: String, checked: Boolean, id: Int, onToggle: (Boolean) -> Unit): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            val cb = CheckBox(c).apply {
                this.id = id
                isChecked = checked
                contentDescription = title
                setOnCheckedChangeListener { _, v -> onToggle(v) }
            }
            addView(cb, LinearLayout.LayoutParams(dp(c, 44), dp(c, 44)))
            addView(column(c, 0).apply {
                setPadding(0, 0, 0, 0)
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            setOnClickListener { cb.isChecked = !cb.isChecked }
        }

    fun pill(c: Context, label: String, color: Int = ACCENT_SOFT, textColor: Int = ACCENT): TextView =
        text(c, label, 12f, true, textColor).apply {
            setPadding(dp(c, 10), dp(c, 5), dp(c, 10), dp(c, 5))
            background = surface(c, color, 20)
        }

    fun scroll(c: Context, body: LinearLayout): ScrollView =
        ScrollView(c).apply {
            setBackgroundColor(BG)
            isFillViewport = true
            addView(body)
        }
}
