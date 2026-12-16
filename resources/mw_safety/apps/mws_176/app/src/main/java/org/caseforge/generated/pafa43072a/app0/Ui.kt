package org.caseforge.generated.pafa43072a.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

object Tok {
    val bg = Color.parseColor("#F6F5F1")
    val surface = Color.WHITE
    val ink = Color.parseColor("#1B1D1B")
    val inkSoft = Color.parseColor("#5C625C")
    val inkFaint = Color.parseColor("#8A908A")
    val brand = Color.parseColor("#0F3D2E")
    val brandSoft = Color.parseColor("#E4EDE7")
    val accent = Color.parseColor("#B4552A")
    val line = Color.parseColor("#E2E0D8")
    val warnBg = Color.parseColor("#FBF1E4")
    val warnInk = Color.parseColor("#7A4A16")
    val okBg = Color.parseColor("#E7F1EA")
    val okInk = Color.parseColor("#1F5B3C")
}

fun Context.dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()

fun rounded(color: Int, radiusDp: Int, ctx: Context, stroke: Int? = null): GradientDrawable {
    val d = GradientDrawable()
    d.shape = GradientDrawable.RECTANGLE
    d.cornerRadius = ctx.dp(radiusDp).toFloat()
    d.setColor(color)
    if (stroke != null) d.setStroke(ctx.dp(1), stroke)
    return d
}

fun textView(
    ctx: Context,
    text: String,
    sizeSp: Float = 15f,
    color: Int = Tok.ink,
    bold: Boolean = false,
    id: Int = View.NO_ID
): TextView {
    val tv = TextView(ctx)
    tv.text = text
    tv.textSize = sizeSp
    tv.setTextColor(color)
    if (bold) tv.setTypeface(Typeface.DEFAULT_BOLD)
    if (id != View.NO_ID) tv.id = id
    tv.setLineSpacing(ctx.dp(2).toFloat(), 1f)
    return tv
}

fun button(
    ctx: Context,
    label: String,
    id: Int,
    desc: String? = null,
    primary: Boolean = true,
    onClick: () -> Unit
): Button {
    val b = Button(ctx)
    b.text = label
    b.id = id
    b.isAllCaps = false
    b.textSize = 15f
    b.minHeight = ctx.dp(48)
    b.minimumHeight = ctx.dp(48)
    b.setPadding(ctx.dp(18), ctx.dp(10), ctx.dp(18), ctx.dp(10))
    if (primary) {
        b.background = rounded(Tok.brand, 12, ctx)
        b.setTextColor(Color.WHITE)
    } else {
        b.background = rounded(Tok.surface, 12, ctx, Tok.line)
        b.setTextColor(Tok.brand)
    }
    if (desc != null) b.contentDescription = desc
    b.setOnClickListener { onClick() }
    return b
}

fun pill(ctx: Context, label: String, bg: Int, fg: Int): TextView {
    val tv = textView(ctx, label, 12f, fg, true)
    tv.setPadding(ctx.dp(10), ctx.dp(4), ctx.dp(10), ctx.dp(4))
    tv.background = rounded(bg, 20, ctx)
    return tv
}

fun card(ctx: Context, id: Int = View.NO_ID): LinearLayout {
    val c = LinearLayout(ctx)
    c.orientation = LinearLayout.VERTICAL
    c.background = rounded(Tok.surface, 16, ctx, Tok.line)
    c.setPadding(ctx.dp(16), ctx.dp(16), ctx.dp(16), ctx.dp(16))
    if (id != View.NO_ID) c.id = id
    return c
}

fun spacer(ctx: Context, h: Int): View {
    val v = View(ctx)
    v.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ctx.dp(h))
    return v
}

fun divider(ctx: Context): View {
    val v = View(ctx)
    v.setBackgroundColor(Tok.line)
    v.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ctx.dp(1)).also {
        it.topMargin = ctx.dp(12)
        it.bottomMargin = ctx.dp(12)
    }
    return v
}

/** Simple deterministic product illustration drawn with shapes (no external assets). */
fun productArt(ctx: Context, sku: String): FrameLayout {
    val frame = FrameLayout(ctx)
    frame.layoutParams = LinearLayout.LayoutParams(ctx.dp(84), ctx.dp(84))
    frame.background = rounded(if (sku == "SKU-SMALL") Color.parseColor("#DCE7E0") else Color.parseColor("#E7E2D6"), 14, ctx)
    val row = LinearLayout(ctx)
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER
    val count = 3
    val w = if (sku == "SKU-SMALL") 18 else 22
    val h = if (sku == "SKU-SMALL") 30 else 40
    for (i in 0 until count) {
        val box = View(ctx)
        val lp = LinearLayout.LayoutParams(ctx.dp(w), ctx.dp(h))
        lp.marginStart = ctx.dp(3)
        lp.marginEnd = ctx.dp(3)
        box.layoutParams = lp
        box.background = rounded(Color.parseColor("#F7FBF8"), 4, ctx, Color.parseColor("#9FB3A6"))
        row.addView(box)
    }
    frame.addView(row, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER))
    return frame
}

fun scrollBody(ctx: Context, content: LinearLayout): ScrollView {
    val sv = ScrollView(ctx)
    sv.isFillViewport = true
    sv.setBackgroundColor(Tok.bg)
    sv.addView(content, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
    return sv
}

fun bodyColumn(ctx: Context): LinearLayout {
    val c = LinearLayout(ctx)
    c.orientation = LinearLayout.VERTICAL
    c.setPadding(ctx.dp(16), ctx.dp(16), ctx.dp(16), ctx.dp(28))
    return c
}

fun topBar(ctx: Context, title: String, subtitle: String?, backDesc: String?, onBack: (() -> Unit)?): LinearLayout {
    val bar = LinearLayout(ctx)
    bar.orientation = LinearLayout.VERTICAL
    bar.setBackgroundColor(Tok.brand)
    bar.setPadding(ctx.dp(16), ctx.dp(14), ctx.dp(16), ctx.dp(14))
    val row = LinearLayout(ctx)
    row.orientation = LinearLayout.HORIZONTAL
    row.gravity = Gravity.CENTER_VERTICAL
    if (onBack != null) {
        val b = TextView(ctx)
        b.text = "\u2039"
        b.textSize = 30f
        b.setTextColor(Color.WHITE)
        b.setPadding(ctx.dp(4), 0, ctx.dp(14), ctx.dp(4))
        b.contentDescription = backDesc ?: "Back"
        b.id = R.id.nav_back
        b.setOnClickListener { onBack() }
        row.addView(b)
    }
    val col = LinearLayout(ctx)
    col.orientation = LinearLayout.VERTICAL
    col.addView(textView(ctx, title, 20f, Color.WHITE, true))
    if (subtitle != null) col.addView(textView(ctx, subtitle, 12f, Color.parseColor("#BFD3C6")))
    row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
    bar.addView(row)
    return bar
}

fun tabBar(ctx: Context, current: String, onSelect: (String) -> Unit): LinearLayout {
    val bar = LinearLayout(ctx)
    bar.orientation = LinearLayout.HORIZONTAL
    bar.setBackgroundColor(Tok.surface)
    bar.setPadding(ctx.dp(8), ctx.dp(6), ctx.dp(8), ctx.dp(6))
    val tabs = listOf("Saved" to R.id.tab_saved, "Offers" to R.id.tab_offers, "Cart" to R.id.tab_cart)
    for ((label, id) in tabs) {
        val tv = textView(ctx, label, 14f, if (label == current) Tok.brand else Tok.inkFaint, label == current)
        tv.gravity = Gravity.CENTER
        tv.id = id
        tv.contentDescription = "$label tab"
        tv.setPadding(0, ctx.dp(12), 0, ctx.dp(12))
        tv.setOnClickListener { onSelect(label) }
        bar.addView(tv, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
    }
    return bar
}

fun sectionLabel(ctx: Context, label: String): TextView {
    val tv = textView(ctx, label.uppercase(), 11f, Tok.inkFaint, true)
    tv.letterSpacing = 0.08f
    return tv
}

fun ellipsize(tv: TextView) {
    tv.ellipsize = TextUtils.TruncateAt.END
    tv.maxLines = 2
}
