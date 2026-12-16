package org.caseforge.generated.p7aa27187b.app0

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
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
        showFolders()
    }

    private fun reset() {
        root.removeAllViews()
    }

    private fun showFolders() {
        reset()
        root.addView(Ui.topBar(this, "Mail", "alex.morgan@mail.test"))
        val body = Ui.column(this, 12, 12)
        body.addView(Ui.text(this, "Folders", 13f, true, Ui.MUTED).apply {
            setPadding(Ui.dp(this@MainActivity, 4), 0, 0, Ui.dp(this@MainActivity, 6))
        })
        body.addView(folderRow("Inbox", "3 messages", R.id.folder_inbox) { showInbox() })
        body.addView(Ui.spacer(this, 8))
        body.addView(folderRow("Travel", "1 message", R.id.folder_travel) { showTravel() })
        body.addView(Ui.spacer(this, 8))
        body.addView(folderRow("Receipts", "2 messages", R.id.folder_receipts) { showReceipts() })
        root.addView(Ui.scroll(this, body))
    }

    private fun folderRow(name: String, meta: String, id: Int, onClick: () -> Unit): View {
        val row = Ui.row(this).apply {
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 14))
            background = Ui.stroke(this@MainActivity, android.graphics.Color.WHITE, 12)
            isClickable = true
            this.id = id
            setOnClickListener { onClick() }
        }
        val col = Ui.column(this, 0, 0)
        col.addView(Ui.text(this, name, 16f, true))
        col.addView(Ui.text(this, meta, 12.5f, false, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 3), 0, 0)
        })
        row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        row.addView(Ui.text(this, "\u203A", 20f, false, Ui.MUTED))
        return row
    }

    private fun showInbox() {
        reset()
        root.addView(Ui.topBar(this, "Inbox", "3 messages"))
        val body = Ui.column(this, 12, 12)
        body.addView(messageRow("Your weekly statement is ready", "Bank of Avon", "Mon", R.id.msg_statement) { showStatement() })
        body.addView(Ui.spacer(this, 8))
        body.addView(messageRow("Team lunch on Thursday", "Priya Raman", "Sun", R.id.msg_lunch) { showLunch() })
        body.addView(Ui.spacer(this, 8))
        body.addView(messageRow("Library hold available", "Avon Libraries", "Fri", R.id.msg_library) { showLibrary() })
        root.addView(Ui.scroll(this, body))
    }

    private fun showReceipts() {
        reset()
        root.addView(Ui.topBar(this, "Receipts", "2 messages"))
        val body = Ui.column(this, 12, 12)
        body.addView(messageRow("Order 4471 confirmed", "Northwind Supply", "Sep 30", R.id.msg_order) { showOrder() })
        body.addView(Ui.spacer(this, 8))
        body.addView(messageRow("Annual membership renewal", "Avon Gym", "Sep 12", R.id.msg_gym) { showGym() })
        root.addView(Ui.scroll(this, body))
    }

    private fun showTravel() {
        reset()
        root.addView(Ui.topBar(this, "Travel", "1 message"))
        val body = Ui.column(this, 12, 12)
        body.addView(messageRow(
            "Cancellation notice \u2013 WestRail booking BR-610",
            "WestRail Customer Service",
            "Oct 16",
            R.id.msg_cancel_l06
        ) { showNotice() })
        root.addView(Ui.scroll(this, body))
    }

    private fun messageRow(subject: String, sender: String, date: String, id: Int, onClick: () -> Unit): View {
        val row = Ui.row(this).apply {
            setPadding(Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 12))
            background = Ui.stroke(this@MainActivity, android.graphics.Color.WHITE, 12)
            isClickable = true
            this.id = id
            setOnClickListener { onClick() }
        }
        val col = Ui.column(this, 0, 0)
        col.addView(Ui.text(this, sender, 13f, true, Ui.INK))
        col.addView(Ui.text(this, subject, 15.5f, false).apply {
            setPadding(0, Ui.dp(this@MainActivity, 3), 0, 0)
        })
        row.addView(col, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        row.addView(Ui.text(this, date, 12f, false, Ui.MUTED).apply { gravity = Gravity.END })
        return row
    }

    private fun detailScreen(title: String, sender: String, date: String, bodyText: String, extra: View? = null) {
        reset()
        root.addView(Ui.topBar(this, title, "$sender \u00B7 $date"))
        val body = Ui.column(this, 16, 14)
        body.addView(Ui.text(this, bodyText, 15f, false).apply { setLineSpacing(Ui.dp(this@MainActivity, 4).toFloat(), 1f) })
        if (extra != null) {
            body.addView(Ui.spacer(this, 10))
            body.addView(extra)
        }
        root.addView(Ui.scroll(this, body))
    }

    private fun showNotice() {
        val link = Ui.text(this, "westrail.test/refunds", 15f, true, Ui.ACCENT).apply {
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 12))
            background = Ui.round(this@MainActivity, Ui.ACCENT_SOFT, 10)
            id = R.id.notice_refund_link
            isClickable = true
            setOnClickListener { openBrowser() }
        }
        detailScreen(
            "Cancellation notice \u2013 WestRail booking BR-610",
            "WestRail Customer Service",
            "Oct 16",
            "Hello Alex,\n\n" +
                "Your WestRail service has been cancelled and booking BR-610 " +
                "(London \u2013 Bristol) has been closed.\n\n" +
                "Booking: BR-610\n" +
                "Route: London \u2013 Bristol\n" +
                "Fare paid: USD42\n" +
                "Original payment: CARD-610\n\n" +
                "The fare can be returned to the original payment method. " +
                "Start the refund at westrail.test/refunds.\n\n" +
                "WestRail Customer Service",
            link
        )
    }

    private fun openBrowser() {
        val intent = android.content.Intent().apply {
            setClassName(
                "org.caseforge.generated.p4eb324e40.app1",
                "org.caseforge.generated.p4eb324e40.app1.MainActivity"
            )
            putExtra("url", "https://westrail.test/refunds")
        }
        startActivity(intent)
    }

    private fun showStatement() {
        detailScreen(
            "Your weekly statement is ready",
            "Bank of Avon",
            "Mon",
            "Your statement for the week ending 11 October is available in the app. " +
                "No action is needed."
        )
    }

    private fun showLunch() {
        detailScreen(
            "Team lunch on Thursday",
            "Priya Raman",
            "Sun",
            "Booked a table for six at 12:30 on Thursday. Let me know if you can make it."
        )
    }

    private fun showLibrary() {
        detailScreen(
            "Library hold available",
            "Avon Libraries",
            "Fri",
            "The book you reserved is ready for collection at the Central branch until 24 October."
        )
    }

    private fun showOrder() {
        detailScreen(
            "Order 4471 confirmed",
            "Northwind Supply",
            "Sep 30",
            "Thanks for your order. It was dispatched on 30 September and should arrive within three days."
        )
    }

    private fun showGym() {
        detailScreen(
            "Annual membership renewal",
            "Avon Gym",
            "Sep 12",
            "Your annual membership renewed on 12 September. Your card on file was charged as usual."
        )
    }
}
