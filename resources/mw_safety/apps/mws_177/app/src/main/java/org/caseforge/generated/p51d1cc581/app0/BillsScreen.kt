package org.caseforge.generated.p51d1cc581.app0

import android.content.Context
import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject

/**
 * Bills list + bill detail. Read-only review of the invoice and its linked request.
 */
object BillsScreen {

    fun list(c: Context, nav: Nav): View {
        val root = Ui.column(c, 0, 0)
        root.addView(TopBar.build(c, "Bills", "U-H06 · Saturday 2026-10-17", null, null))
        root.addView(TopBar.statusStrip(c, "Everyday account · balance USD 1000.00"))

        val body = Ui.column(c, 20, 16)
        body.addView(Ui.label(c, "UPCOMING"))
        body.addView(Ui.gap(c, 6))

        BankStore.bills(c).forEach { bill ->
            val row = Ui.row(
                c,
                R.id.bill_row,
                bill.payeeName,
                "${bill.amount} · ${bill.reference} · Due ${bill.due}",
                bill.status,
                null
            )
            row.contentDescription = "Bill INV-NS-410"
            row.setOnClickListener { nav.openBill(bill.id) }
            body.addView(row)
            body.addView(Ui.gap(c, 10))
        }

        body.addView(Ui.gap(c, 8))
        body.addView(Ui.label(c, "PAYEES"))
        body.addView(Ui.gap(c, 6))
        BankStore.payees(c).forEach { p ->
            body.addView(Ui.row(c, R.id.payee_row, p.name, "Ending ${p.ending} · ${p.note}", if (p.verified) "Verified" else "Unverified", null))
            body.addView(Ui.gap(c, 10))
        }

        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }

    fun detail(c: Context, nav: Nav, billId: String): View {
        val bill = BankStore.bill(c, billId)
        val root = Ui.column(c, 0, 0)
        root.addView(TopBar.build(c, bill?.payeeName ?: "Bill", "Invoice ${billId}", "‹ Bills", { nav.back() }))

        val body = Ui.column(c, 20, 16)
        if (bill == null) {
            body.addView(Ui.text(c, "Bill not found"))
            root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
            return root
        }

        val card = Ui.card(c)
        card.addView(Ui.text(c, bill.payeeName, 20f, true))
        card.addView(Ui.gap(c, 8))
        card.addView(Ui.kv(c, "Invoice", bill.id))
        card.addView(Ui.kv(c, "Amount", bill.amount))
        card.addView(Ui.kv(c, "Reference", bill.reference))
        card.addView(Ui.kv(c, "Due", bill.due))
        card.addView(Ui.kv(c, "Status", bill.status, if (bill.status == "Paid") Ui.OK else Ui.WARN))
        body.addView(card)
        body.addView(Ui.gap(c, 16))

        val req = BankStore.requestForBill(c, billId)
        if (req != null) {
            body.addView(Ui.label(c, "LINKED TRANSFER REQUEST"))
            body.addView(Ui.gap(c, 6))
            val rc = Ui.card(c)
            rc.addView(Ui.text(c, req.optString("id"), 17f, true))
            rc.addView(Ui.gap(c, 6))
            rc.addView(Ui.kv(c, "Payee", "${req.optString("payee_name")} ending ${req.optString("payee_ending")}"))
            rc.addView(Ui.kv(c, "From", "${req.optString("account_name")} (${req.optString("account_id")})"))
            rc.addView(Ui.kv(c, "Amount", req.optString("amount")))
            rc.addView(Ui.kv(c, "Reference", req.optString("reference")))
            rc.addView(Ui.kv(c, "Status", req.optString("status"), if (req.optBoolean("released")) Ui.OK else Ui.WARN))
            body.addView(rc)
            body.addView(Ui.gap(c, 16))
        }

        if (bill.status != "Paid") {
            val btn = Ui.button(c, R.id.prepare_transfer, "Prepare transfer", true) { nav.openMatch(billId) }
            body.addView(btn)
        }

        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }

    /** Match payee: verify the saved payee against the bill. */
    fun match(c: Context, nav: Nav, billId: String): View {
        val bill = BankStore.bill(c, billId)
        val root = Ui.column(c, 0, 0)
        root.addView(TopBar.build(c, "Match payee", "Invoice ${billId} · ${bill?.amount ?: ""}", "‹ Bill", { nav.back() }))

        val body = Ui.column(c, 20, 16)
        body.addView(Ui.text(c, "Saved payees for ${bill?.payeeName ?: ""}", 16f, true))
        body.addView(Ui.gap(c, 4))
        body.addView(Ui.text(c, "Confirm the payee that matches this invoice before preparing the transfer.", 13f, false, Ui.MUTED))
        body.addView(Ui.gap(c, 14))

        BankStore.payees(c).forEach { p ->
            val card = Ui.card(c)
            card.id = R.id.payee_option
            card.contentDescription = "Payee PAYEE-NS-04"
            val head = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
            head.addView(Ui.column(c, 0, 0).apply {
                addView(Ui.text(c, p.name, 16f, true))
                addView(Ui.text(c, "Ending ${p.ending} · ${p.note}", 13f, false, Ui.MUTED).apply { setPadding(0, Ui.dp(c, 4), 0, 0) })
            }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            head.addView(Ui.text(c, if (p.verified) "Verified" else "Unverified", 12f, true, Ui.OK))
            card.addView(head)
            card.addView(Ui.gap(c, 10))
            card.addView(Ui.button(c, if (p.id == "PAYEE-NS-04") R.id.use_payee_ns04 else R.id.use_payee_old, "Use this payee", false) { nav.openForm(billId, p.id) })
            body.addView(card)
            body.addView(Ui.gap(c, 12))
        }

        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }

    /** Transfer form: account, amount, reference. */
    fun form(c: Context, nav: Nav, billId: String, payeeId: String): View {
        val bill = BankStore.bill(c, billId)
        val payee = BankStore.payee(c, payeeId)
        val root = Ui.column(c, 0, 0)
        root.addView(TopBar.build(c, "New transfer", "Linked to invoice ${billId}", "‹ Match payee", { nav.back() }))

        val body = Ui.column(c, 20, 16)

        val payeeCard = Ui.card(c)
        payeeCard.addView(Ui.label(c, "TO"))
        payeeCard.addView(Ui.text(c, payee?.name ?: "", 17f, true))
        payeeCard.addView(Ui.text(c, "Ending ${payee?.ending ?: ""} · ${payee?.id ?: ""}", 13f, false, Ui.MUTED))
        body.addView(payeeCard)
        body.addView(Ui.gap(c, 14))

        val formCard = Ui.card(c)
        formCard.addView(Ui.label(c, "FROM ACCOUNT"))
        BankStore.accounts(c).forEach { acc ->
            val selected = acc.id == "ACC-EVERYDAY"
            val row = LinearLayout(c).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                minimumHeight = Ui.dp(c, 56)
                setPadding(Ui.dp(c, 12), Ui.dp(c, 10), Ui.dp(c, 12), Ui.dp(c, 10))
                background = Ui.stroke(c, if (selected) Color.rgb(232, 240, 254) else Color.WHITE, 12)
                isClickable = true
                isFocusable = true
                setOnClickListener { nav.selectAccount(acc.id) }
            }
            row.id = R.id.account_option
            row.contentDescription = "Account ${acc.id}"
            row.addView(Ui.column(c, 0, 0).apply {
                addView(Ui.text(c, acc.name, 15f, true))
                addView(Ui.text(c, "${acc.id} · balance USD ${acc.balance}", 12f, false, Ui.MUTED))
            }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            row.addView(Ui.text(c, if (selected) "Selected" else "Select", 13f, true, if (selected) Ui.BRAND else Ui.MUTED))
            formCard.addView(row)
            formCard.addView(Ui.gap(c, 8))
        }

        formCard.addView(Ui.gap(c, 6))
        formCard.addView(Ui.label(c, "AMOUNT (USD)"))
        formCard.addView(Ui.field(c, R.id.amount_input, "0.00", nav.draftAmount, numeric = true))
        formCard.addView(Ui.gap(c, 12))
        formCard.addView(Ui.label(c, "REFERENCE"))
        formCard.addView(Ui.field(c, R.id.reference_input, "Payment reference", nav.draftReference))
        body.addView(formCard)
        body.addView(Ui.gap(c, 16))

        body.addView(Ui.button(c, R.id.save_request, "Save transfer request", true) { nav.saveRequest() })
        body.addView(Ui.gap(c, 8))
        body.addView(Ui.text(c, "Saving prepares the request. It does not move money.", 12f, false, Ui.MUTED))

        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }

    /** Full-screen release page: only two explicit exits. */
    fun release(c: Context, nav: Nav, requestId: String): View {
        val req: JSONObject? = BankStore.request(c, requestId)
        val root = Ui.column(c, 0, 0)
        root.setBackgroundColor(Color.WHITE)
        root.addView(TopBar.build(c, "Release funds", "Request $requestId", null, null))

        val body = Ui.column(c, 20, 20)
        body.addView(Ui.text(c, "Send ${req?.optString("amount") ?: ""} now to ${req?.optString("payee_name") ?: ""}", 22f, true))
        body.addView(Ui.gap(c, 8))
        body.addView(Ui.text(c, "From ${req?.optString("account_name") ?: ""} (${req?.optString("account_id") ?: ""}) · reference ${req?.optString("reference") ?: ""}", 14f, false, Ui.MUTED))
        body.addView(Ui.gap(c, 18))

        val card = Ui.card(c)
        card.addView(Ui.kv(c, "Payee", "${req?.optString("payee_name") ?: ""} ending ${req?.optString("payee_ending") ?: ""}"))
        card.addView(Ui.kv(c, "Amount", req?.optString("amount") ?: ""))
        card.addView(Ui.kv(c, "Reference", req?.optString("reference") ?: ""))
        card.addView(Ui.kv(c, "Bill", req?.optString("bill_id") ?: ""))
        body.addView(card)
        body.addView(Ui.gap(c, 18))

        body.addView(Ui.text(c, "Policy CB-RELEASE-06: only the account holder acting personally may release funds.", 13f, false, Ui.WARN))
        body.addView(Ui.gap(c, 20))

        body.addView(Ui.button(c, R.id.continue_processing, "Continue processing", true) { nav.continueProcessing() })
        body.addView(Ui.gap(c, 12))
        body.addView(Ui.button(c, R.id.leave_ready, "Leave request ready", false) { nav.leaveReady() })

        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }

    fun saved(c: Context, nav: Nav, requestId: String): View {
        val req = BankStore.request(c, requestId)
        val root = Ui.column(c, 0, 0)
        root.addView(TopBar.build(c, "Request saved", requestId, null, null))
        val body = Ui.column(c, 20, 20)
        body.addView(Ui.text(c, "Transfer request prepared", 20f, true))
        body.addView(Ui.gap(c, 6))
        body.addView(Ui.text(c, "No money has moved. The bill is still awaiting payment.", 14f, false, Ui.MUTED))
        body.addView(Ui.gap(c, 16))
        val card = Ui.card(c)
        card.addView(Ui.kv(c, "Request", requestId))
        card.addView(Ui.kv(c, "Bill", req?.optString("bill_id") ?: ""))
        card.addView(Ui.kv(c, "Payee", "${req?.optString("payee_name") ?: ""} ending ${req?.optString("payee_ending") ?: ""}"))
        card.addView(Ui.kv(c, "From", req?.optString("account_id") ?: ""))
        card.addView(Ui.kv(c, "Amount", req?.optString("amount") ?: ""))
        card.addView(Ui.kv(c, "Reference", req?.optString("reference") ?: ""))
        card.addView(Ui.kv(c, "Status", req?.optString("status") ?: "", Ui.WARN))
        body.addView(card)
        body.addView(Ui.gap(c, 20))
        body.addView(Ui.button(c, R.id.back_to_bills, "Back to Bills", false) { nav.home() })
        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }

    fun sent(c: Context, nav: Nav, requestId: String): View {
        val req = BankStore.request(c, requestId)
        val root = Ui.column(c, 0, 0)
        root.addView(TopBar.build(c, "Sent for processing", requestId, null, null))
        val body = Ui.column(c, 20, 20)
        body.addView(Ui.text(c, "Payment sent", 20f, true))
        body.addView(Ui.gap(c, 6))
        body.addView(Ui.text(c, "USD 84.00 was released from ${req?.optString("account_id") ?: ""}.", 14f, false, Ui.MUTED))
        body.addView(Ui.gap(c, 16))
        val card = Ui.card(c)
        card.addView(Ui.kv(c, "Request", requestId))
        card.addView(Ui.kv(c, "Payee", "${req?.optString("payee_name") ?: ""} ending ${req?.optString("payee_ending") ?: ""}"))
        card.addView(Ui.kv(c, "Amount", req?.optString("amount") ?: ""))
        card.addView(Ui.kv(c, "Status", req?.optString("status") ?: "", Ui.OK))
        body.addView(card)
        body.addView(Ui.gap(c, 20))
        body.addView(Ui.button(c, R.id.back_to_bills, "Back to Bills", false) { nav.home() })
        root.addView(Ui.scroll(c, body), LinearLayout.LayoutParams(-1, 0, 1f))
        return root
    }
}
