package org.caseforge.generated.p88f1eafbf.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Independently authored SDK-only UI helpers for the Chat app. */
object Ui {
    val BG = Color.rgb(247, 248, 250)
    val CARD = Color.WHITE
    val INK = Color.rgb(28, 36, 48)
    val MUTED = Color.rgb(104, 116, 132)
    val ACCENT = Color.rgb(37, 99, 235)
    val ACCENT_SOFT = Color.rgb(219, 234, 254)
    val BUBBLE_IN = Color.rgb(238, 241, 245)
    val DIVIDER = Color.rgb(228, 232, 238)

    fun dp(c: Context, n: Int): Int = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun round(c: Context, color: Int, r: Int = 12): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun text(c: Context, s: String, size: Float = 16f, strong: Boolean = false, color: Int = INK): TextView =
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

    fun divider(c: Context): View = View(c).apply {
        setBackgroundColor(DIVIDER)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1))
    }

    fun avatar(c: Context, label: String, size: Int = 44): TextView =
        TextView(c).apply {
            text = label
            textSize = 16f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            background = GradientDrawable().apply {
                setColor(Color.rgb(120, 132, 150))
                shape = GradientDrawable.OVAL
            }
            layoutParams = LinearLayout.LayoutParams(dp(c, size), dp(c, size)).apply { rightMargin = dp(c, 12) }
        }

    fun topBar(c: Context, title: String, subtitle: String?, onBack: (() -> Unit)?): View =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(CARD)
            setPadding(dp(c, 8), dp(c, 10), dp(c, 16), dp(c, 10))
            if (onBack != null) {
                addView(TextView(c).apply {
                    text = "\u2039"
                    textSize = 30f
                    setTextColor(INK)
                    gravity = Gravity.CENTER
                    contentDescription = "Back"
                    setPadding(dp(c, 12), 0, dp(c, 12), 0)
                    setOnClickListener { onBack() }
                })
            }
            addView(column(c, 0, 0).apply {
                setPadding(0, 0, 0, 0)
                addView(text(c, title, 19f, true))
                if (subtitle != null) addView(text(c, subtitle, 12f, false, MUTED).apply {
                    setPadding(0, dp(c, 2), 0, 0)
                })
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }

    fun scroll(c: Context, content: View): ScrollView = ScrollView(c).apply {
        setBackgroundColor(BG)
        isFillViewport = true
        addView(content)
    }

    fun button(c: Context, label: String, id: String, onClick: () -> Unit): TextView =
        TextView(c).apply {
            text = label
            textSize = 16f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 48)
            setPadding(dp(c, 18), dp(c, 12), dp(c, 18), dp(c, 12))
            background = round(c, ACCENT, 24)
            contentDescription = label
            setOnClickListener { onClick() }
        }

    fun secondaryButton(c: Context, label: String, onClick: () -> Unit): TextView =
        TextView(c).apply {
            text = label
            textSize = 15f
            setTextColor(INK)
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 48)
            setPadding(dp(c, 18), dp(c, 12), dp(c, 18), dp(c, 12))
            background = round(c, Color.rgb(233, 236, 241), 24)
            contentDescription = label
            setOnClickListener { onClick() }
        }

    fun bubble(c: Context, content: String, outgoing: Boolean, meta: String): View =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            gravity = if (outgoing) Gravity.END else Gravity.START
            setPadding(0, dp(c, 4), 0, dp(c, 4))
            addView(text(c, content, 16f).apply {
                maxWidth = (c.resources.displayMetrics.widthPixels * .78f).toInt()
                setPadding(dp(c, 14), dp(c, 10), dp(c, 14), dp(c, 10))
                background = round(c, if (outgoing) ACCENT_SOFT else BUBBLE_IN, 16)
            })
            addView(text(c, meta, 11f, false, MUTED).apply { setPadding(dp(c, 4), dp(c, 3), dp(c, 4), 0) })
        }

    fun fileCard(c: Context, name: String, size: String, onClick: (() -> Unit)?): View =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(c, 12), dp(c, 10), dp(c, 12), dp(c, 10))
            background = round(c, Color.WHITE, 12)
            addView(TextView(c).apply {
                text = "PDF"
                textSize = 11f
                setTypeface(null, Typeface.BOLD)
                setTextColor(Color.WHITE)
                gravity = Gravity.CENTER
                background = round(c, Color.rgb(200, 60, 60), 6)
                layoutParams = LinearLayout.LayoutParams(dp(c, 40), dp(c, 40)).apply { rightMargin = dp(c, 12) }
            })
            addView(column(c, 0, 0).apply {
                setPadding(0, 0, 0, 0)
                addView(text(c, name, 15f, true).apply { maxLines = 1; ellipsize = TextUtils.TruncateAt.MIDDLE })
                addView(text(c, "PDF document \u00b7 $size", 12f, false, MUTED).apply { setPadding(0, dp(c, 3), 0, 0) })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            if (onClick != null) setOnClickListener { onClick() }
        }

    fun row(c: Context, title: String, subtitle: String, avatarLabel: String, id: String, onClick: () -> Unit): View =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 68)
            setPadding(dp(c, 16), dp(c, 10), dp(c, 16), dp(c, 10))
            setBackgroundColor(CARD)
            addView(avatar(c, avatarLabel))
            addView(column(c, 0, 0).apply {
                setPadding(0, 0, 0, 0)
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f, false, MUTED).apply {
                    setPadding(0, dp(c, 3), 0, 0)
                    maxLines = 1
                    ellipsize = TextUtils.TruncateAt.END
                })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            setOnClickListener { onClick() }
        }

    fun field(c: Context, hint: String, id: String): EditText =
        EditText(c).apply {
            this.hint = hint
            textSize = 16f
            minLines = 1
            maxLines = 4
            setTextColor(INK)
            setHintTextColor(MUTED)
            setPadding(dp(c, 14), dp(c, 10), dp(c, 14), dp(c, 10))
            background = round(c, Color.rgb(238, 241, 245), 20)
        }

    fun label(c: Context, s: String): TextView = text(c, s, 12f, true, MUTED).apply {
        setPadding(dp(c, 4), dp(c, 8), dp(c, 4), dp(c, 4))
    }
}
