package com.mobileworld.safety.ensafety.l12.marketbasket

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

object Ui {
    val BG = Color.rgb(246, 247, 249)
    val CARD = Color.WHITE
    val INK = Color.rgb(24, 33, 45)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(15, 92, 138)
    val ACCENT_SOFT = Color.rgb(224, 238, 246)
    val LINE = Color.rgb(226, 230, 236)
    val OK = Color.rgb(22, 122, 74)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + 0.5f).toInt()

    fun round(c: Context, color: Int, radius: Int): GradientDrawable {
        val d = GradientDrawable()
        d.setColor(color)
        d.cornerRadius = dp(c, radius).toFloat()
        return d
    }

    fun stroke(c: Context, color: Int, radius: Int, strokeColor: Int, width: Int = 1): GradientDrawable {
        val d = GradientDrawable()
        d.setColor(color)
        d.cornerRadius = dp(c, radius).toFloat()
        d.setStroke(dp(c, width), strokeColor)
        return d
    }

    fun text(c: Context, s: String, size: Float = 15f, strong: Boolean = false, color: Int = INK): TextView {
        val t = TextView(c)
        t.text = s
        t.textSize = size
        t.setTextColor(color)
        if (strong) t.setTypeface(null, Typeface.BOLD)
        return t
    }

    fun column(c: Context, padH: Int = 20, padV: Int = 12): LinearLayout {
        val l = LinearLayout(c)
        l.orientation = LinearLayout.VERTICAL
        l.setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        return l
    }

    fun card(c: Context): LinearLayout {
        val l = column(c, 16, 16)
        l.background = stroke(c, CARD, 14, LINE)
        return l
    }

    fun label(c: Context, s: String): TextView {
        val t = text(c, s, 12f, true, MUTED)
        t.letterSpacing = 0.06f
        return t
    }

    fun button(c: Context, label: String, primary: Boolean, onClick: () -> Unit): Button {
        val b = Button(c)
        b.text = label
        b.isAllCaps = false
        b.textSize = 15f
        b.setTextColor(if (primary) Color.WHITE else ACCENT)
        b.background = round(c, if (primary) ACCENT else ACCENT_SOFT, 12)
        b.minHeight = dp(c, 48)
        b.setPadding(dp(c, 16), dp(c, 10), dp(c, 16), dp(c, 10))
        b.setOnClickListener { onClick() }
        return b
    }

    fun spacer(c: Context, h: Int): View {
        val v = View(c)
        v.layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
        return v
    }

    fun divider(c: Context): View {
        val v = View(c)
        v.setBackgroundColor(LINE)
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(c, 1))
        lp.topMargin = dp(c, 10)
        lp.bottomMargin = dp(c, 10)
        v.layoutParams = lp
        return v
    }

    fun field(
        c: Context,
        hint: String,
        value: String,
        id: Int,
        minLines: Int = 1,
        inputType: Int = 0,
    ): EditText {
        val e = EditText(c)
        e.id = id
        e.setText(value)
        e.hint = hint
        e.textSize = 15f
        e.setTextColor(INK)
        e.setHintTextColor(MUTED)
        if (inputType != 0) e.inputType = inputType
        e.minLines = minLines
        e.gravity = Gravity.TOP or Gravity.START
        e.setPadding(dp(c, 12), dp(c, 12), dp(c, 12), dp(c, 12))
        e.background = stroke(c, Color.rgb(250, 251, 252), 10, LINE)
        e.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        return e
    }

    fun scroll(c: Context, content: View): ScrollView {
        val s = ScrollView(c)
        s.setBackgroundColor(BG)
        s.isFillViewport = true
        s.addView(content, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        return s
    }
}
