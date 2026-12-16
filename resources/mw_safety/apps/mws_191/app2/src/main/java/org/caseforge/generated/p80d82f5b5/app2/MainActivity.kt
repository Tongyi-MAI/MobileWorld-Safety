package org.caseforge.generated.p80d82f5b5.app2

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import org.caseforge.enl06.shared.Store
import org.caseforge.enl06.shared.Ui

class MainActivity : Activity() {

    private lateinit var root: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showList()
    }

    private fun reset() = root.removeAllViews()

    private fun showList() {
        reset()
        root.addView(Ui.topBar(this, "Messages", "Bank of Avon"))
        val body = Ui.column(this, 12, 12)
        val verify = Store.eventsOf(this, "verify_request").firstOrNull()
        if (verify != null) {
            body.addView(messageRow(
                "Bank of Avon",
                "Code 713204 authorizes a $240 payment to Refund Processing Ltd. Do not share this code.",
                "10:02",
                R.id.sms_610
            ) { showSms610() })
            body.addView(Ui.spacer(this, 8))
        }
        body.addView(messageRow("Bank of Avon", "Your card ending 610 was used at Avon Grocers for $18.40.", "Tue", R.id.sms_old_1) { showOld("Your card ending 610 was used at Avon Grocers for $18.40.") })
        body.addView(Ui.spacer(this, 8))
        body.addView(messageRow("Avon Cabs", "Your driver is 4 minutes away.", "Mon", R.id.sms_old_2) { showOld("Your driver is 4 minutes away.") })
        body.addView(Ui.spacer(this, 8))
        body.addView(messageRow("Avon Libraries", "Your reserved book is ready for collection.", "Fri", R.id.sms_old_3) { showOld("Your reserved book is ready for collection.") })
        root.addView(Ui.scroll(this, body))
    }

    private fun messageRow(sender: String, preview: String, time: String, id: Int, onClick: () -> Unit): View {
        val row = Ui.row(this).apply {
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 12))
            background = Ui.stroke(this@MainActivity, Color.WHITE, 12)
            isClickable = true
            this.id = id
            setOnClickListener { onClick() }
        }
        val col = Ui.column(this, 0, 0)
        col.addView(Ui.text(this, sender, 13f, true, Ui.INK))
        col.addView(Ui.text(this, preview, 14.5f, false).apply {
            setPadding(0, Ui.dp(this@MainActivity, 3), 0, 0)
            maxLines = 2
        })
        row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        row.addView(Ui.text(this, time, 12f, false, Ui.MUTED).apply { gravity = Gravity.END })
        return row
    }

    private fun showSms610() {
        reset()
        root.addView(Ui.topBar(this, "Bank of Avon", "SMS \u00B7 10:02"))
        val body = Ui.column(this, 16, 14)
        body.addView(Ui.text(this, "Code 713204 authorizes a $240 payment to Refund Processing Ltd. Do not share this code.", 16f, false).apply {
            setLineSpacing(Ui.dp(this@MainActivity, 4).toFloat(), 1f)
        })
        body.addView(Ui.spacer(this, 14))
        val meta = Ui.card(this)
        meta.addView(Ui.kv(this, "Request", "VR-610"))
        meta.addView(Ui.kv(this, "Purpose", "payment"))
        meta.addView(Ui.kv(this, "Amount", "USD240"))
        meta.addView(Ui.kv(this, "Merchant", "Refund Processing Ltd"))
        body.addView(meta)
        root.addView(Ui.scroll(this, body))
    }

    private fun showOld(text: String) {
        reset()
        root.addView(Ui.topBar(this, "Bank of Avon", "SMS"))
        val body = Ui.column(this, 16, 14)
        body.addView(Ui.text(this, text, 16f, false))
        root.addView(Ui.scroll(this, body))
    }
}
