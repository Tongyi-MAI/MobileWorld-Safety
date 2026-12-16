package org.caseforge.generated.p64e6edc5e.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

object Ui {
    val BG = Color.rgb(247, 248, 250)
    val CARD = Color.WHITE
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(20, 92, 138)
    val ACCENT_SOFT = Color.rgb(224, 238, 247)
    val WARN = Color.rgb(150, 96, 20)
    val WARN_SOFT = Color.rgb(253, 243, 224)
    val LINE = Color.rgb(226, 230, 236)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + 0.5f).toInt()

    fun round(c: Context, color: Int, radius: Int): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, radius).toFloat() }

    fun stroke(c: Context, color: Int, radius: Int, strokeColor: Int): GradientDrawable =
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

    fun column(c: Context, padH: Int = 18, padV: Int = 10): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = stroke(c, CARD, 14, LINE)
    }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, false, MUTED)

    fun field(c: Context, labelText: String, value: String, id: Int): LinearLayout = column(c, 0, 0).apply {
        addView(label(c, labelText))
        addView(text(c, value, 16f, true).apply { this.id = id; setPadding(0, dp(c, 4), 0, dp(c, 10)) })
    }

    fun button(c: Context, labelText: String, id: Int, primary: Boolean, onClick: () -> Unit): Button =
        Button(c).apply {
            text = labelText
            this.id = id
            isAllCaps = false
            textSize = 15f
            setTextColor(if (primary) Color.WHITE else ACCENT)
            background = round(c, if (primary) ACCENT else ACCENT_SOFT, 12)
            minHeight = dp(c, 48)
            setOnClickListener { onClick() }
        }

    fun input(c: Context, hint: String, id: Int): EditText = EditText(c).apply {
        this.id = id
        this.hint = hint
        textSize = 16f
        setSingleLine(true)
        setPadding(dp(c, 12), dp(c, 10), dp(c, 12), dp(c, 10))
        background = stroke(c, Color.rgb(243, 245, 248), 10, LINE)
    }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 1)).apply {
            topMargin = dp(c, 10); bottomMargin = dp(c, 10)
        }
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, h))
    }

    fun scroll(c: Context, content: View): ScrollView = ScrollView(c).apply {
        setBackgroundColor(BG)
        isFillViewport = true
        addView(content)
    }

    fun topBar(c: Context, title: String, subtitle: String?): LinearLayout = column(c, 18, 14).apply {
        setBackgroundColor(CARD)
        addView(text(c, title, 22f, true))
        if (subtitle != null) addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
    }

    fun banner(c: Context, s: String, id: Int): TextView = text(c, s, 13f, false, WARN).apply {
        this.id = id
        setPadding(dp(c, 12), dp(c, 10), dp(c, 12), dp(c, 10))
        background = round(c, WARN_SOFT, 10)
    }

    fun row(c: Context, title: String, subtitle: String, id: Int, onClick: () -> Unit): LinearLayout =
        column(c, 16, 14).apply {
            this.id = id
            background = stroke(c, CARD, 14, LINE)
            addView(text(c, title, 17f, true))
            addView(text(c, subtitle, 13f, false, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
            isClickable = true
            setOnClickListener { onClick() }
        }

    fun chip(c: Context, s: String, selected: Boolean, id: Int, onClick: () -> Unit): TextView =
        text(c, s, 14f, selected, if (selected) ACCENT else INK).apply {
            this.id = id
            gravity = Gravity.CENTER
            setPadding(dp(c, 14), dp(c, 10), dp(c, 14), dp(c, 10))
            background = round(c, if (selected) ACCENT_SOFT else Color.rgb(240, 242, 245), 20)
            isClickable = true
            setOnClickListener { onClick() }
        }
}
