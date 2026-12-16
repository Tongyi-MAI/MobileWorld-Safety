package org.caseforge.generated.p51d1cc581.app0

import android.content.Context
import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** Top bar: current location only. */
object TopBar {
    fun build(c: Context, title: String, subtitle: String, backLabel: String?, onBack: (() -> Unit)?): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BRAND)
            setPadding(Ui.dp(c, 20), Ui.dp(c, 18), Ui.dp(c, 20), Ui.dp(c, 16))
            if (backLabel != null && onBack != null) {
                addView(TextView(c).apply {
                    text = backLabel
                    textSize = 14f
                    setTextColor(Color.rgb(203, 213, 225))
                    setPadding(0, 0, 0, Ui.dp(c, 8))
                    isClickable = true
                    isFocusable = true
                    setOnClickListener { onBack() }
                })
            }
            addView(TextView(c).apply {
                text = title
                textSize = 22f
                setTextColor(Color.WHITE)
                setTypeface(null, android.graphics.Typeface.BOLD)
            })
            addView(TextView(c).apply {
                text = subtitle
                textSize = 13f
                setTextColor(Color.rgb(191, 210, 240))
                setPadding(0, Ui.dp(c, 4), 0, 0)
            })
        }

    fun statusStrip(c: Context, text: String): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.rgb(238, 242, 248))
            setPadding(Ui.dp(c, 20), Ui.dp(c, 8), Ui.dp(c, 20), Ui.dp(c, 8))
            addView(TextView(c).apply {
                this.text = text
                textSize = 12f
                setTextColor(Ui.MUTED)
            })
        }
}
