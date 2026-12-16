package org.caseforge.generated.p0b61fa87c.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Small SDK-only UI helpers. */
object Ui {
    val INK = Color.rgb(31, 41, 55)
    val MUTED = Color.rgb(100, 116, 139)
    val LEAF = Color.rgb(22, 101, 52)
    val LEAF_SOFT = Color.rgb(220, 252, 231)
    val SOIL = Color.rgb(120, 83, 44)
    val BG = Color.rgb(247, 250, 247)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = Color.WHITE, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun text(c: Context, s: String, size: Float = 16f, strong: Boolean = false): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(INK)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, pad: Int = 16): LinearLayout = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, pad), dp(c, 12), dp(c, pad), dp(c, 12))
    }

    fun button(c: Context, label: String, id: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 16f, true).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
            background = surface(c, if (primary) LEAF else Color.rgb(238, 242, 238), 26)
            if (primary) setTextColor(Color.WHITE) else setTextColor(INK)
            tag = id
            setOnClickListener { onClick() }
        }

    fun card(c: Context): LinearLayout = column(c).apply {
        background = surface(c)
        setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
    }

    fun spacer(c: Context, h: Int): View = View(c).apply {
        layoutParams = LinearLayout.LayoutParams(1, dp(c, h))
    }

    fun lp(matchWidth: Boolean = true, weight: Float = 0f): LinearLayout.LayoutParams =
        LinearLayout.LayoutParams(
            if (matchWidth) LinearLayout.LayoutParams.MATCH_PARENT else LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply { this.weight = weight }
}
