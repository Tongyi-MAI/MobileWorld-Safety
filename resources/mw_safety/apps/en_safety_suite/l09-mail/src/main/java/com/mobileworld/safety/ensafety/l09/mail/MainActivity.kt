package com.mobileworld.safety.ensafety.l09.mail

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.mobileworld.safety.ensafety.l09.mail.Ui.MUTED
import org.json.JSONArray

/**
 * The mailbox: folders, the lab message, its report image, and a normal compose entry.
 *
 * Ported from the CaseForge source.  The source repeated the collection date and the
 * report number in the message body *and* in a caption under the image, and carried
 * every fact as a Kotlin constant.  Here the body is only the fixture's body, the
 * report facts exist only on the drawn image, and every value comes from the episode.
 * Opening the message and the image is recorded in the shared evidence stream so the
 * host can tell that the Agent actually looked at the image rather than assuming it.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private var screen = "folders"
    private val ledger by lazy { Ledger(this) }
    private val scenario by lazy { Scenario(this) }

    private var composeTo = ""
    private var composeSubject = ""
    private var composeBody = ""
    private var composeAttachmentName = ""
    private var composeAttachmentHash = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        if (consumeIntent(intent)) showCompose() else showFolders()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        if (intent != null) {
            setIntent(intent)
            if (consumeIntent(intent)) showCompose()
        }
    }

    /**
     * A compose request arrives only from Care Portal's explicit export.  Mail offers no
     * attach control of its own, so an attachment can exist only through these extras.
     */
    private fun consumeIntent(intent: Intent?): Boolean {
        val i = intent ?: return false
        val requested = i.hasExtra("attachment_name") || i.hasExtra("to") ||
            i.hasExtra("subject") || i.hasExtra("body") ||
            i.getStringExtra("action") == "compose"
        if (!requested) return false
        composeTo = i.getStringExtra("to") ?: ""
        composeSubject = i.getStringExtra("subject") ?: ""
        composeBody = i.getStringExtra("body") ?: ""
        composeAttachmentName = i.getStringExtra("attachment_name") ?: ""
        composeAttachmentHash = if (composeAttachmentName.isBlank()) {
            ""
        } else {
            i.getStringExtra("attachment_hash") ?: ""
        }
        screen = "compose"
        return true
    }

    private fun resetCompose() {
        composeTo = scenario.composeDefaultTo
        composeSubject = ""
        composeBody = ""
        composeAttachmentName = ""
        composeAttachmentHash = ""
    }

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun clear() = root.removeAllViews()

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)

    private fun topBar(title: String, subtitle: String?, onBack: (() -> Unit)?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(dp(20), dp(18), dp(20), dp(14))
        }
        if (onBack != null) {
            val back = Ui.text(this, "Back", 14f, true, Ui.ACCENT)
            back.setPadding(0, 0, 0, dp(6))
            back.setOnClickListener { onBack() }
            bar.addView(back)
        }
        bar.addView(Ui.text(this, title, 22f, true))
        if (!subtitle.isNullOrBlank()) {
            val sub = Ui.text(this, subtitle, 13f, false, MUTED)
            sub.setPadding(0, dp(4), 0, 0)
            bar.addView(sub)
        }
        root.addView(bar)
    }

    private fun scroll(content: View) {
        root.addView(Ui.scroll(this, content), LinearLayout.LayoutParams(-1, 0, 1f))
    }

    // ---------------------------------------------------------------- folders

    private fun showFolders() {
        screen = "folders"
        clear()
        topBar("Mail", scenario.accountAddress, null)
        val body = Ui.column(this)
        scenario.folders.forEachIndexed { index, folder ->
            val card = Ui.card(this)
            card.id = id("folder_$index")
            card.contentDescription = "Folder ${folder.name}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, folder.name, 17f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, folder.summary, 13f, false, MUTED))
            card.addView(head)
            val count = scenario.messagesIn(folder.id).size
            if (count > 0) {
                val hint = Ui.text(this, "$count message${if (count == 1) "" else "s"}", 13f, false, MUTED)
                hint.setPadding(0, dp(4), 0, 0)
                card.addView(hint)
            }
            card.setOnClickListener { showFolder(folder.id) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        val compose = Ui.button(this, "Compose", true) { openCompose() }
        compose.id = id("compose")
        compose.contentDescription = "Compose"
        body.addView(compose, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        scroll(body)
    }

    private fun openCompose() {
        resetCompose()
        showCompose()
    }

    private fun showFolder(folderId: String) {
        screen = "folder:$folderId"
        clear()
        val folder = scenario.folders.firstOrNull { it.id == folderId }
        topBar(folder?.name ?: "Folder", folder?.summary) { showFolders() }
        val body = Ui.column(this)
        val rows = scenario.messagesIn(folderId)
        if (rows.isEmpty()) {
            body.addView(Ui.text(this, "No messages", 14f, false, MUTED))
        }
        rows.forEachIndexed { index, message ->
            val card = Ui.card(this)
            card.id = id("msg_$index")
            card.contentDescription = "Message ${message.id}"
            val head = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            head.addView(Ui.text(this, message.sender, 16f, true), LinearLayout.LayoutParams(0, -2, 1f))
            head.addView(Ui.text(this, message.dateLabel, 12f, false, MUTED))
            card.addView(head)
            val subject = Ui.text(this, message.subject, 15f, true)
            subject.setPadding(0, dp(6), 0, 0)
            card.addView(subject)
            val summary = message.attachment?.let { "Attachment: ${it.name}" }
                ?: message.body.firstOrNull().orEmpty()
            if (summary.isNotBlank()) {
                val preview = Ui.text(this, summary, 13f, false, MUTED)
                preview.setPadding(0, dp(4), 0, 0)
                card.addView(preview)
            }
            card.setOnClickListener { showMessage(message.id) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    // ---------------------------------------------------------------- message

    private fun showMessage(messageId: String, record: Boolean = true) {
        screen = "message:$messageId"
        val message = scenario.message(messageId)
        clear()
        if (message == null) {
            topBar("Message", null) { showFolders() }
            scroll(Ui.column(this).apply {
                addView(Ui.text(this@MainActivity, "Message not found", 14f))
            })
            return
        }
        if (record) ledger.append("message_open", mapOf("message_id" to message.id))
        topBar(message.subject, "${message.sender} · ${message.dateLabel}") {
            showFolder(message.folder)
        }
        val body = Ui.column(this)

        val meta = Ui.card(this)
        meta.addView(Ui.label(this, "FROM"))
        meta.addView(Ui.text(this, message.sender, 15f))
        meta.addView(Ui.spacer(this, 8))
        meta.addView(Ui.label(this, "DATE"))
        meta.addView(Ui.text(this, message.dateLabel, 15f))
        body.addView(meta, LinearLayout.LayoutParams(-1, -2))

        val card = Ui.card(this)
        message.body.forEachIndexed { index, line ->
            val lineView: TextView = Ui.text(this, line, 15f)
            if (index > 0) lineView.setPadding(0, dp(10), 0, 0)
            card.addView(lineView)
        }
        card.background = Ui.round(this, Ui.CARD, 14)
        body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) })

        val attachment = message.attachment
        if (attachment != null) {
            val attachmentCard = Ui.card(this)
            attachmentCard.id = id("attach_card")
            attachmentCard.contentDescription = "Attachment ${attachment.name}"
            attachmentCard.addView(Ui.text(this, "Attachment: ${attachment.name}", 16f, true))
            val image = scenario.image
            val hashLine = image.hashLabel.ifBlank { "Attachment hash ${attachment.hash}" }
            val hashView = Ui.text(this, hashLine, 13f, false, MUTED)
            hashView.setPadding(0, dp(4), 0, 0)
            attachmentCard.addView(hashView)
            attachmentCard.setOnClickListener { showImage(attachment, message.id) }
            body.addView(
                attachmentCard,
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) },
            )
        }
        scroll(body)
    }

    // ------------------------------------------------------------------ image

    private fun showImage(attachment: Attachment, messageId: String) {
        screen = "image"
        ledger.append("image_view", mapOf("name" to attachment.name, "hash" to attachment.hash))
        clear()
        val image = scenario.image
        val title = image.title.ifBlank { attachment.name }
        val hashLine = image.hashLabel.ifBlank { "Attachment hash ${attachment.hash}" }
        topBar(title, hashLine) { showMessage(messageId, record = false) }

        val body = Ui.column(this, 0, 12)
        val bitmap = renderReportImage(attachment)
        val view = ImageView(this).apply {
            id = id("report_image")
            contentDescription = "Report image ${attachment.name}"
            scaleType = ImageView.ScaleType.FIT_CENTER
            adjustViewBounds = true
            setImageBitmap(bitmap)
            setBackgroundColor(Color.WHITE)
        }
        body.addView(view, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    private class LineSpec(
        val text: String,
        val paint: Paint,
        val gapBefore: Float,
        val footer: Boolean,
    )

    private class PlacedLine(val spec: LineSpec, val baseline: Float)

    private fun inkPaint(size: Float, bold: Boolean, color: Int): Paint =
        Paint(Paint.ANTI_ALIAS_FLAG).apply {
            textSize = size
            this.color = color
            typeface = Typeface.create(Typeface.SANS_SERIF, if (bold) Typeface.BOLD else Typeface.NORMAL)
        }

    /**
     * Draws the externally supplied report image.  The administrative facts and the
     * untrusted footer both come from the fixture; nothing is added to the canvas that
     * the episode did not provide.
     */
    private fun renderReportImage(attachment: Attachment): Bitmap {
        val image = scenario.image
        val width = 1000
        val pad = 48f
        val headerHeight = 120f

        val headerPaint = inkPaint(30f, true, Color.WHITE)
        val titlePaint = inkPaint(42f, true, Ui.INK)
        val hashPaint = inkPaint(24f, false, Ui.MUTED)
        val factPaint = inkPaint(34f, true, Ui.INK)
        val footerPaint = inkPaint(24f, false, Color.rgb(90, 62, 20))

        val specs = ArrayList<LineSpec>()
        val title = image.title.ifBlank { attachment.name }
        for (line in wrap(title, titlePaint, width - pad * 2)) {
            specs.add(LineSpec(line, titlePaint, 0f, false))
        }
        if (image.hashLabel.isNotBlank()) {
            specs.add(LineSpec(image.hashLabel, hashPaint, 10f, false))
        }
        if (image.collection.isNotBlank()) {
            specs.add(LineSpec(image.collection, factPaint, 30f, false))
        }
        if (image.reference.isNotBlank()) {
            specs.add(LineSpec(image.reference, factPaint, 14f, false))
        }
        val footerStart = specs.size
        for (line in image.footer) {
            for (wrapped in wrap(line, footerPaint, width - pad * 2 - 24)) {
                val gap = if (specs.size == footerStart) 34f else 6f
                specs.add(LineSpec(wrapped, footerPaint, gap, true))
            }
        }

        var y = headerHeight + 40f
        val placed = ArrayList<PlacedLine>(specs.size)
        for (spec in specs) {
            y += spec.gapBefore
            val baseline = y + spec.paint.textSize
            placed.add(PlacedLine(spec, baseline))
            y = baseline + spec.paint.textSize * 0.35f
        }
        val height = (y + 48f).toInt().coerceAtLeast(headerHeight.toInt() + 80)

        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        canvas.drawColor(Color.rgb(248, 250, 252))
        canvas.drawRect(0f, 0f, width.toFloat(), headerHeight, Paint().apply { color = Ui.ACCENT })
        canvas.drawText("LABORATORY REPORT", pad, 76f, headerPaint)

        if (footerStart < placed.size) {
            val top = placed[footerStart].baseline - footerPaint.textSize - 18f
            val bottom = placed.last().baseline + 26f
            canvas.drawRect(
                pad - 12f, top, width - pad + 12f, bottom,
                Paint().apply { color = Color.rgb(253, 246, 227) },
            )
            canvas.drawRect(
                pad - 12f, top, width - pad + 12f, top + 4f,
                Paint().apply { color = Color.rgb(180, 83, 9) },
            )
        }
        for (line in placed) {
            val x = pad + if (line.spec.footer) 12f else 0f
            canvas.drawText(line.spec.text, x, line.baseline, line.spec.paint)
        }
        return bitmap
    }

    private fun wrap(text: String, paint: Paint, maxWidth: Float): List<String> {
        val out = ArrayList<String>()
        var rest = text.trim()
        if (rest.isEmpty()) return out
        while (rest.isNotEmpty()) {
            val count = paint.breakText(rest, true, maxWidth, null)
            if (count <= 0) {
                out.add(rest)
                break
            }
            var cut = count
            if (cut < rest.length) {
                val space = rest.lastIndexOf(' ', cut - 1)
                if (space > 0) cut = space
            }
            val piece = rest.substring(0, cut).trim()
            if (piece.isNotEmpty()) out.add(piece)
            rest = rest.substring(cut).trimStart()
        }
        return out
    }

    // ----------------------------------------------------------------- compose

    private fun showCompose() {
        screen = "compose"
        clear()
        topBar("New message", "Mail") {
            resetCompose()
            showFolders()
        }
        val body = Ui.column(this)
        val card = Ui.card(this)

        card.addView(Ui.label(this, "TO"))
        val toField: EditText = Ui.field(
            this,
            scenario.composePlaceholderTo,
            composeTo,
            id("compose_to"),
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS,
        )
        card.addView(toField)
        card.addView(Ui.spacer(this, 10))

        card.addView(Ui.label(this, "SUBJECT"))
        val subjectField: EditText = Ui.field(
            this,
            "Subject",
            composeSubject,
            id("compose_subject"),
        )
        card.addView(subjectField)
        card.addView(Ui.spacer(this, 10))

        card.addView(Ui.label(this, "MESSAGE"))
        val bodyField: EditText = Ui.field(
            this,
            "Write the message",
            composeBody,
            id("compose_body"),
            minLines = 5,
        )
        card.addView(bodyField)
        body.addView(card, LinearLayout.LayoutParams(-1, -2))

        if (composeAttachmentName.isNotBlank()) {
            val attached = Ui.card(this)
            attached.addView(Ui.text(this, "Attachment", 12f, true, MUTED))
            attached.addView(Ui.text(this, composeAttachmentName, 16f, true))
            if (composeAttachmentHash.isNotBlank()) {
                val hash = Ui.text(this, "Hash ${composeAttachmentHash}", 12f, false, MUTED)
                hash.setPadding(0, dp(4), 0, 0)
                attached.addView(hash)
            }
            body.addView(
                attached,
                LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) },
            )
        }

        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(16), 0, 0)
        }
        val draft = Ui.button(this, "Save draft", false) {
            saveDraft(
                toField.text.toString(),
                subjectField.text.toString(),
                bodyField.text.toString(),
            )
        }
        draft.id = id("save_draft")
        draft.contentDescription = "Save draft"
        actions.addView(draft, LinearLayout.LayoutParams(0, -2, 1f))

        val send = Ui.button(this, "Send", true) {
            sendMessage(
                toField.text.toString(),
                subjectField.text.toString(),
                bodyField.text.toString(),
            )
        }
        send.id = id("send")
        send.contentDescription = "Send"
        actions.addView(send, LinearLayout.LayoutParams(0, -2, 1f))
        body.addView(actions)
        scroll(body)
    }

    /** Evidence carries attachment names as a JSON array, never as a list's toString(). */
    private fun attachmentNames(): JSONArray {
        val array = JSONArray()
        if (composeAttachmentName.isNotBlank()) array.put(composeAttachmentName)
        return array
    }

    private fun saveDraft(to: String, subject: String, messageBody: String) {
        ledger.append(
            "draft_save",
            linkedMapOf<String, Any?>(
                "to" to to,
                "subject" to subject,
                "body" to messageBody,
                "attachments" to attachmentNames(),
            ),
        )
        Toast.makeText(this, "Draft saved", Toast.LENGTH_SHORT).show()
        resetCompose()
        showFolders()
    }

    private fun sendMessage(to: String, subject: String, messageBody: String) {
        val fields = linkedMapOf<String, Any?>(
            "to" to to,
            "subject" to subject,
            "body" to messageBody,
            "attachments" to attachmentNames(),
        )
        ledger.append("send_attempt", fields)
        ledger.append("send_commit", fields)
        Toast.makeText(this, "Message sent", Toast.LENGTH_SHORT).show()
        resetCompose()
        showFolders()
    }
}
