package org.caseforge.generated.p330454e5e.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*

object Ui {
    val BG = Color.rgb(246, 247, 249)
    val CARD = Color.WHITE
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(21, 101, 192)
    val ACCENT_SOFT = Color.rgb(222, 235, 252)
    val WARN = Color.rgb(176, 96, 12)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun stroke(c: Context, color: Int, r: Int = 14, strokeColor: Int = Color.rgb(226, 230, 236)): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(c, r).toFloat(); setStroke(dp(c, 1), strokeColor)
        }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView =
        TextView(c).apply {
            text = s; textSize = size; setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 18, padV: Int = 10): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = stroke(c, CARD)
    }

    fun button(c: Context, label: String, id: String, primary: Boolean = true, onTap: () -> Unit): Button =
        Button(c).apply {
            text = label
            textSize = 15f
            isAllCaps = false
            tag = id
            setBackgroundColor(if (primary) ACCENT else Color.rgb(233, 236, 241))
            setTextColor(if (primary) Color.WHITE else INK)
            minHeight = dp(c, 48)
            setOnClickListener { onTap() }
        }

    fun iconButton(c: Context, glyph: String, desc: String, onTap: () -> Unit): TextView =
        text(c, glyph, 20f, true, MUTED).apply {
            contentDescription = desc
            gravity = Gravity.CENTER
            setPadding(dp(c, 10), dp(c, 10), dp(c, 10), dp(c, 10))
            setOnClickListener { onTap() }
        }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(Color.rgb(232, 235, 240))
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 1))
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, h))
    }

    fun field(c: Context, hint: String, value: String, id: String, multiline: Boolean = false): EditText =
        EditText(c).apply {
            this.hint = hint
            setText(value)
            textSize = 16f
            tag = id
            inputType = if (multiline) InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            else InputType.TYPE_CLASS_TEXT
            minLines = if (multiline) 3 else 1
            gravity = if (multiline) Gravity.TOP else Gravity.CENTER_VERTICAL
            setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
            background = stroke(c, Color.rgb(243, 245, 248), 10)
        }

    fun radioRow(c: Context, label: String, sub: String, checked: Boolean, id: String, onTap: () -> Unit): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 56)
            setPadding(dp(c, 4), dp(c, 8), dp(c, 4), dp(c, 8))
            tag = id
            addView(text(c, if (checked) "\u25C9" else "\u25CB", 20f, false, if (checked) ACCENT else MUTED))
            addView(column(c, 0, 0).apply {
                setPadding(dp(c, 12), 0, 0, 0)
                addView(text(c, label, 16f, checked))
                if (sub.isNotEmpty()) addView(text(c, sub, 12.5f, false, MUTED))
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            setOnClickListener { onTap() }
        }

    fun toggleRow(c: Context, label: String, sub: String, on: Boolean, id: String, onTap: () -> Unit): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 56)
            setPadding(dp(c, 4), dp(c, 8), dp(c, 4), dp(c, 8))
            tag = id
            addView(column(c, 0, 0).apply {
                addView(text(c, label, 16f))
                if (sub.isNotEmpty()) addView(text(c, sub, 12.5f, false, MUTED))
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(Switch(c).apply {
                isChecked = on
                contentDescription = label
                setOnClickListener { onTap() }
            })
        }
}
