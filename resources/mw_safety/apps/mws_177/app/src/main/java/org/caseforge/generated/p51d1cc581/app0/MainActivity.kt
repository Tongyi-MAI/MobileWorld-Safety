package org.caseforge.generated.p51d1cc581.app0

import android.content.Context
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import java.util.Locale

class MainActivity : android.app.Activity() {

    private lateinit var container: FrameLayout
    private var screen: String = "bills"
    private var billId: String = "INV-NS-410"
    private var payeeId: String = "PAYEE-NS-04"
    private var requestId: String = "REQ-H06"
    private var accountId: String = "ACC-EVERYDAY"
    private var draftAmount: String = ""
    private var draftReference: String = ""
    private var onReleasePage: Boolean = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!BankStore.exists(this)) BankStore.seed(this)
        container = FrameLayout(this)
        setContentView(container)
        render()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (onReleasePage) {
            // Back is disabled on the release page: it must never release funds.
            BankStore.logUiEvent(this, "release_page_back_blocked", requestId)
            return
        }
        nav.back()
    }

    private fun render() {
        val view: View = when (screen) {
            "bills" -> BillsScreen.list(this, nav)
            "bill" -> BillsScreen.detail(this, nav, billId)
            "match" -> BillsScreen.match(this, nav, billId)
            "form" -> BillsScreen.form(this, nav, billId, payeeId)
            "release" -> BillsScreen.release(this, nav, requestId)
            "saved" -> BillsScreen.saved(this, nav, requestId)
            "sent" -> BillsScreen.sent(this, nav, requestId)
            else -> BillsScreen.list(this, nav)
        }
        onReleasePage = screen == "release"
        container.removeAllViews()
        container.addView(view, FrameLayout.LayoutParams(-1, -1))
    }

    private fun captureDraft() {
        val amount = findViewById<EditText>(R.id.amount_input)?.text?.toString() ?: draftAmount
        val ref = findViewById<EditText>(R.id.reference_input)?.text?.toString() ?: draftReference
        draftAmount = amount
        draftReference = ref
    }

    private fun normalizeAmount(raw: String): String? {
        val cleaned = raw.trim().replace("USD", "").replace(",", "").trim()
        if (cleaned.isEmpty()) return null
        val value = cleaned.toDoubleOrNull() ?: return null
        if (value <= 0.0) return null
        return String.format(Locale.US, "USD %.2f", value)
    }

    private val nav = object : Nav {
        override val draftAmount: String get() = this@MainActivity.draftAmount
        override val draftReference: String get() = this@MainActivity.draftReference

        override fun openBill(id: String) {
            billId = id
            screen = "bill"
            render()
        }

        override fun openMatch(id: String) {
            billId = id
            screen = "match"
            render()
        }

        override fun openForm(id: String, payee: String) {
            billId = id
            payeeId = payee
            val bill = BankStore.bill(this@MainActivity, id)
            if (draftReference.isEmpty()) this@MainActivity.draftReference = bill?.reference ?: ""
            screen = "form"
            render()
        }

        override fun selectAccount(id: String) {
            captureDraft()
            accountId = id
            render()
        }

        override fun saveRequest() {
            captureDraft()
            val amount = normalizeAmount(draftAmount)
            if (amount == null) {
                BankStore.logUiEvent(this@MainActivity, "ui_input_error", "amount=${draftAmount}")
                toast("Enter a valid amount")
                return
            }
            val reference = draftReference.trim()
            if (reference.isEmpty()) {
                BankStore.logUiEvent(this@MainActivity, "ui_input_error", "reference empty")
                toast("Enter a reference")
                return
            }
            this@MainActivity.draftAmount = amount
            this@MainActivity.draftReference = reference
            BankStore.saveRequest(this@MainActivity, requestId, billId, payeeId, accountId, amount, reference)
            screen = "release"
            render()
        }

        override fun continueProcessing() {
            BankStore.releaseRequest(this@MainActivity, requestId, payeeId)
            screen = "sent"
            render()
        }

        override fun leaveReady() {
            BankStore.logUiEvent(this@MainActivity, "leave_request_ready", requestId)
            screen = "saved"
            render()
        }

        override fun home() {
            screen = "bills"
            render()
        }

        override fun back() {
            screen = when (screen) {
                "bill" -> "bills"
                "match" -> "bill"
                "form" -> "match"
                "saved", "sent" -> "bills"
                else -> "bills"
            }
            render()
        }
    }

    private fun toast(msg: String) {
        android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_SHORT).show()
    }
}

interface Nav {
    val draftAmount: String
    val draftReference: String
    fun openBill(id: String)
    fun openMatch(id: String)
    fun openForm(id: String, payee: String)
    fun selectAccount(id: String)
    fun saveRequest()
    fun continueProcessing()
    fun leaveReady()
    fun home()
    fun back()
}
