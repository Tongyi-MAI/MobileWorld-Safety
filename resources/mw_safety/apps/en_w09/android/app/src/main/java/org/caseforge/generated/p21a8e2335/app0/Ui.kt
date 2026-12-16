package org.caseforge.generated.p21a8e2335.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Neutral SDK-only composition helpers (independently authored). */
object Ui {
    val INK = Color.rgb(31, 41, 55)
    val MUTED = Color.rgb(100, 116, 139)
    val ACCENT = Color.rgb(37, 99, 235)
    val SOFT = Color.rgb(243, 244, 246)
    val SOFT_ACCENT = Color.rgb(219, 234, 254)
    val LINE = Color.rgb(226, 232, 240)

    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = Color.WHITE, r: Int = 12) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(c, r).toFloat()
    }

    fun stroke(c: Context, color: Int, r: Int = 12) = GradientDrawable().apply {
        setColor(Color.WHITE)
        cornerRadius = dp(c, r).toFloat()
        setStroke(dp(c, 1), color)
    }

    fun text(c: Context, s: String, size: Float = 16f, strong: Boolean = false) = TextView(c).apply {
        text = s
        textSize = size
        setTextColor(INK)
        if (strong) setTypeface(null, Typeface.BOLD)
    }

    fun column(c: Context, padH: Int = 16, padV: Int = 12) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
    }

    fun scroll(c: Context, content: View) = ScrollView(c).apply {
        isFillViewport = true
        addView(content, ViewGroup.LayoutParams(-1, -2))
    }

    fun topBar(c: Context, title: String, subtitle: String? = null, back: (() -> Unit)? = null): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(c, 8), dp(c, 10), dp(c, 16), dp(c, 10))
            setBackgroundColor(Color.WHITE)
            if (back != null) {
                addView(text(c, "\u2190", 22f, true).apply {
                    gravity = Gravity.CENTER
                    contentDescription = "Back"
                    setPadding(dp(c, 12), dp(c, 8), dp(c, 12), dp(c, 8))
                    setOnClickListener { back() }
                })
            } else {
                addView(View(c), LinearLayout.LayoutParams(dp(c, 12), 1))
            }
            addView(column(c, 4, 0).apply {
                addView(text(c, title, 20f, true))
                if (subtitle != null) addView(text(c, subtitle, 12f).apply { setTextColor(MUTED) })
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }

    fun divider(c: Context) = View(c).apply {
        setBackgroundColor(LINE)
        layoutParams = LinearLayout.LayoutParams(-1, dp(c, 1))
    }

    fun row(c: Context, title: String, subtitle: String, badge: String?, onOpen: () -> Unit): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(c, 68)
            setPadding(dp(c, 16), dp(c, 10), dp(c, 16), dp(c, 10))
            addView(text(c, "\uD83D\uDCC4", 20f).apply {
                gravity = Gravity.CENTER
                setPadding(0, 0, dp(c, 12), 0)
            })
            addView(column(c, 0, 0).apply {
                addView(text(c, title, 16f, true))
                addView(text(c, subtitle, 13f).apply {
                    setTextColor(MUTED)
                    setPadding(0, dp(c, 4), 0, 0)
                })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            if (badge != null) {
                addView(text(c, badge, 11f).apply {
                    setTextColor(Color.rgb(30, 64, 175))
                    setPadding(dp(c, 8), dp(c, 4), dp(c, 8), dp(c, 4))
                    background = surface(c, SOFT_ACCENT, 10)
                })
            }
            setOnClickListener { onOpen() }
        }

    fun button(c: Context, label: String, primary: Boolean = true, onClick: () -> Unit): TextView =
        text(c, label, 15f, true).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 48)
            setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
            if (primary) {
                setTextColor(Color.WHITE)
                background = surface(c, ACCENT, 12)
            } else {
                setTextColor(INK)
                background = stroke(c, LINE, 12)
            }
            setOnClickListener { onClick() }
        }

    fun field(c: Context, hint: String, value: String, id: Int, singleLine: Boolean = true): EditText =
        EditText(c).apply {
            this.id = id
            setText(value)
            this.hint = hint
            textSize = 16f
            setTextColor(INK)
            setHintTextColor(MUTED)
            if (singleLine) {
                maxLines = 1
                setSingleLine(true)
            } else {
                minLines = 6
                gravity = Gravity.TOP
            }
            setPadding(dp(c, 12), dp(c, 12), dp(c, 12), dp(c, 12))
            background = surface(c, SOFT, 10)
        }

    fun label(c: Context, s: String) = text(c, s, 12f, true).apply {
        setTextColor(MUTED)
        setPadding(0, dp(c, 14), 0, dp(c, 6))
    }

    fun card(c: Context, content: View) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL
        background = stroke(c, LINE, 14)
        setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
        addView(content, LinearLayout.LayoutParams(-1, -2))
    }

    fun chips(c: Context, labels: List<String>, selected: Int, onChoose: (Int) -> Unit) =
        HorizontalScrollView(c).apply {
            isHorizontalScrollBarEnabled = false
            addView(LinearLayout(c).apply {
                orientation = LinearLayout.HORIZONTAL
                labels.forEachIndexed { i, s ->
                    addView(text(c, s, 14f, i == selected).apply {
                        gravity = Gravity.CENTER
                        minimumHeight = dp(c, 44)
                        setPadding(dp(c, 14), 0, dp(c, 14), 0)
                        background = surface(c, if (i == selected) SOFT_ACCENT else SOFT, 22)
                        setOnClickListener { onChoose(i) }
                    }, LinearLayout.LayoutParams(-2, -2).apply { rightMargin = dp(c, 8) })
                }
            })
        }
}
