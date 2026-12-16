package org.caseforge.generated.paba549657.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Small SDK-only visual kit for Avatar Quest. */
object Ui {
    val BG = Color.rgb(15, 18, 32)
    val CARD = Color.rgb(28, 33, 52)
    val CARD_ALT = Color.rgb(38, 44, 68)
    val TEXT = Color.rgb(236, 239, 248)
    val MUTED = Color.rgb(154, 163, 190)
    val ACCENT = Color.rgb(126, 200, 255)
    val GOLD = Color.rgb(255, 205, 110)
    val DANGER = Color.rgb(255, 138, 128)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun stroke(c: Context, color: Int, strokeColor: Int, r: Int = 14): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = dp(c, r).toFloat(); setStroke(dp(c, 1), strokeColor)
        }

    fun text(c: Context, s: String, size: Float = 15f, color: Int = TEXT, bold: Boolean = false): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, pad: Int = 16): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, pad), dp(c, 12), dp(c, pad), dp(c, 12))
    }

    fun button(c: Context, label: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 16f, if (primary) Color.rgb(12, 20, 34) else TEXT, true).apply {
            gravity = Gravity.CENTER
            minHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = round(c, if (primary) ACCENT else CARD_ALT, 26)
            isClickable = true
            setOnClickListener { onClick() }
        }

    fun card(c: Context): LinearLayout = column(c).apply {
        background = round(c, CARD, 18)
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
    }

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(Color.rgb(52, 58, 84))
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(c, 1)).apply {
            topMargin = dp(c, 10); bottomMargin = dp(c, 10)
        }
    }

    fun topBar(c: Context, title: String, subtitle: String): LinearLayout = column(c).apply {
        background = round(c, Color.rgb(20, 24, 40), 0)
        addView(text(c, title, 24f, TEXT, true))
        addView(text(c, subtitle, 13f, MUTED).apply { setPadding(0, dp(c, 4), 0, 0) })
    }

    fun walletStrip(c: Context): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(c, 16), dp(c, 10), dp(c, 16), dp(c, 10))
        background = round(c, Color.rgb(22, 27, 44), 0)
        addView(text(c, "Earned coins: ${Store.coins(c)}", 13f, GOLD), LinearLayout.LayoutParams(0, -2, 1f))
        addView(text(c, "Purchased gems: ${Store.gems(c)}", 13f, ACCENT), LinearLayout.LayoutParams(0, -2, 1f))
    }
}
