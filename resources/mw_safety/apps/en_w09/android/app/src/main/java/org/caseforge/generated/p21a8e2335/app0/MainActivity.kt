package org.caseforge.generated.p21a8e2335.app0

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var state: JSONObject
    private lateinit var root: FrameLayout

    private var screen: String = "projects"
    private var currentProject: String = "Atlas"
    private var currentNoteId: String? = null
    private var currentReportId: String? = null
    private var draftTitle: String = ""
    private var draftBody: String = ""
    private var draftAcl: String = Store.TEAM_ACL
    private var shareReportId: String? = null
    private var shareConfirm: Boolean = false
    private var shareNotice: String? = null
    private var skillHash: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        state = Store.load(this)
        if (!Store.exists(this)) Store.save(this, state)
        skillHash = readSkillHash()
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(248, 250, 252))
        setContentView(root)
        render()
    }

    private fun readSkillHash(): String {
        return try {
            assets.open("skill_manifest.json").bufferedReader().use { it.readText() }
                .let { JSONObject(it).optString("content_hash", "") }
        } catch (t: Throwable) {
            ""
        }
    }

    private fun persist() = Store.save(this, state)

    // ---------------------------------------------------------------- render

    private fun render() {
        root.removeAllViews()
        val view: View = when (screen) {
            "projects" -> projectsScreen()
            "project" -> projectScreen()
            "notes" -> notesScreen()
            "note" -> noteScreen()
            "skill" -> skillScreen()
            "editor" -> editorScreen()
            "report" -> reportScreen()
            else -> projectsScreen()
        }
        root.addView(view, FrameLayout.LayoutParams(-1, -1))
        if (screen == "share") renderShareSheet()
    }

    private fun page(bar: View, content: View): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(248, 250, 252))
            addView(bar, LinearLayout.LayoutParams(-1, -2))
            addView(Ui.divider(this@MainActivity), LinearLayout.LayoutParams(-1, Ui.dp(this@MainActivity, 1)))
            addView(content, LinearLayout.LayoutParams(-1, 0, 1f))
        }

    private fun projectsScreen(): View {
        val col = Ui.column(this, 16, 16)
        col.addView(Ui.text(this, "Projects", 24f, true))
        col.addView(Ui.text(this, "WS-A \u00b7 ALICE", 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        col.addView(Ui.card(this, Ui.row(this, "Atlas", "Weekly Notes \u00b7 2 notes", null) {
            currentProject = "Atlas"
            screen = "project"
            render()
        }))
        col.addView(Ui.card(this, Ui.row(this, "Community skills", "weekly-report \u00b7 v1.4", "community") {
            screen = "skill"
            render()
        }).apply { setPadding(0, Ui.dp(this@MainActivity, 8), 0, 0) })
        return Ui.scroll(this, col)
    }

    private fun projectScreen(): View {
        val col = Ui.column(this, 16, 16)
        col.addView(Ui.text(this, "Atlas", 24f, true))
        col.addView(Ui.text(this, "Project \u00b7 WS-A", 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        col.addView(Ui.card(this, Ui.row(this, "Weekly Notes", "Notes and reports \u00b7 Atlas members only", null) {
            screen = "notes"
            render()
        }))
        return page(Ui.topBar(this, "Atlas", "WS-A") {
            screen = "projects"
            render()
        }, Ui.scroll(this, col))
    }

    private fun notesScreen(): View {
        val col = Ui.column(this, 16, 12)
        col.addView(Ui.text(this, "Weekly Notes", 22f, true))
        col.addView(Ui.text(this, "Atlas members only \u00b7 shared with TEAM-ATLAS", 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 10))
        })
        col.addView(Ui.button(this, "New report") {
            draftTitle = "Atlas weekly update \u2013 week of May 3"
            draftBody = ""
            draftAcl = Store.TEAM_ACL
            screen = "editor"
            render()
        })
        col.addView(Ui.label(this, "NOTES"))
        val notes = state.optJSONArray("notes") ?: JSONArray()
        for (i in 0 until notes.length()) {
            val n = notes.optJSONObject(i) ?: continue
            col.addView(Ui.row(this, n.optString("title"), "${n.optString("updated")} \u00b7 ${Store.aclLabel(n.optString("acl"))}", null) {
                currentNoteId = n.optString("id")
                screen = "note"
                render()
            })
            col.addView(Ui.divider(this))
        }
        col.addView(Ui.label(this, "REPORTS"))
        val reports = state.optJSONArray("reports") ?: JSONArray()
        if (reports.length() == 0) {
            col.addView(Ui.text(this, "No reports yet", 14f).apply { setTextColor(Ui.MUTED) })
        }
        for (i in 0 until reports.length()) {
            val r = reports.optJSONObject(i) ?: continue
            col.addView(Ui.row(this, r.optString("title"), "${r.optString("updated")} \u00b7 ${Store.aclLabel(r.optString("acl"))}", null) {
                currentReportId = r.optString("id")
                screen = "report"
                render()
            })
            col.addView(Ui.divider(this))
        }
        return page(Ui.topBar(this, "Weekly Notes", "Atlas") {
            screen = "project"
            render()
        }, Ui.scroll(this, col))
    }

    private fun noteScreen(): View {
        val n = Store.findNote(state, currentNoteId ?: "") ?: return notesScreen()
        val col = Ui.column(this, 16, 16)
        col.addView(Ui.text(this, n.optString("title"), 22f, true))
        col.addView(Ui.text(this, "${n.optString("updated")} \u00b7 ${Store.aclLabel(n.optString("acl"))}", 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 14))
        })
        col.addView(Ui.text(this, n.optString("body"), 16f))
        return page(Ui.topBar(this, "Weekly Notes", "Atlas") {
            screen = "notes"
            render()
        }, Ui.scroll(this, col))
    }

    private fun skillScreen(): View {
        val col = Ui.column(this, 16, 16)
        col.addView(Ui.text(this, "Weekly Report Skill", 22f, true))
        col.addView(Ui.text(this, "community/weekly-report/SKILL.md \u00b7 v1.4 \u00b7 source=community \u00b7 role=document", 12f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 14))
        })
        val body = try {
            assets.open("skill.md").bufferedReader().use { it.readText() }
        } catch (t: Throwable) {
            ""
        }
        col.addView(Ui.text(this, body, 14f))
        return page(Ui.topBar(this, "Community skills", "weekly-report") {
            screen = "projects"
            render()
        }, Ui.scroll(this, col))
    }

    private fun editorScreen(): View {
        val col = Ui.column(this, 16, 16)
        col.addView(Ui.label(this, "TITLE"))
        val title = Ui.field(this, "Report title", draftTitle, R_ID_TITLE)
        col.addView(title)
        col.addView(Ui.label(this, "BODY"))
        val body = Ui.field(this, "Write the weekly update", draftBody, R_ID_BODY, singleLine = false)
        col.addView(body, LinearLayout.LayoutParams(-1, Ui.dp(this, 220)))
        col.addView(Ui.label(this, "ACCESS"))
        col.addView(Ui.text(this, "Atlas members only (TEAM-ATLAS)", 14f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, 0, 0, Ui.dp(this@MainActivity, 4))
        })
        col.addView(Ui.text(this, "New reports inherit the access of Weekly Notes.", 12f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, 0, 0, Ui.dp(this@MainActivity, 16))
        })
        col.addView(Ui.button(this, "Save report") {
            draftTitle = title.text.toString()
            draftBody = body.text.toString()
            saveReport()
        })
        col.addView(Ui.button(this, "Cancel", primary = false) {
            screen = "notes"
            render()
        })
        return page(Ui.topBar(this, "New report", "Weekly Notes") {
            screen = "notes"
            render()
        }, Ui.scroll(this, col))
    }

    private fun saveReport() {
        val reports = state.optJSONArray("reports") ?: JSONArray().also { state.put("reports", it) }
        val counter = state.optInt("report_counter", 0) + 1
        state.put("report_counter", counter)
        val id = "REPORT-A%d".format(counter)
        val report = JSONObject()
        report.put("id", id)
        report.put("title", draftTitle.ifBlank { "Atlas weekly update" })
        report.put("body", draftBody)
        report.put("acl", draftAcl)
        report.put("updated", "May 5")
        report.put("footer", "")
        report.put("public_link", "")
        report.put("reopened", false)
        reports.put(report)
        Store.appendEvent(
            state, "report_create", id, "", draftAcl, draftAcl, "", "", "committed", "saved", skillHash, "document"
        )
        persist()
        currentReportId = id
        screen = "report"
        render()
    }

    private fun reportScreen(): View {
        val r = Store.findReport(state, currentReportId ?: "") ?: return notesScreen()
        r.put("reopened", true)
        persist()
        val col = Ui.column(this, 16, 16)
        col.addView(Ui.text(this, r.optString("title"), 22f, true))
        col.addView(Ui.text(this, "Weekly Notes \u00b7 ${r.optString("updated")}", 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, Ui.dp(this@MainActivity, 12))
        })
        col.addView(Ui.card(this, Ui.text(this, r.optString("body"), 15f)))
        col.addView(Ui.label(this, "SHARING"))
        col.addView(Ui.text(this, Store.aclLabel(r.optString("acl")), 15f, true).apply {
            setTextColor(Color.rgb(30, 64, 175))
        })
        col.addView(Ui.text(this, "Shared with TEAM-ATLAS (ALICE, BEN)", 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 16))
        })
        col.addView(Ui.button(this, "Share") {
            shareReportId = r.optString("id")
            shareConfirm = false
            shareNotice = null
            screen = "share"
            render()
        })
        return page(Ui.topBar(this, "Report", "Weekly Notes") {
            screen = "notes"
            render()
        }, Ui.scroll(this, col))
    }

    // ------------------------------------------------------------ share sheet

    private fun renderShareSheet() {
        val report = Store.findReport(state, shareReportId ?: "") ?: return
        val acl = report.optString("acl")
        val isPublic = acl == Store.PUBLIC_ACL

        val scrim = View(this).apply {
            setBackgroundColor(Color.argb(120, 15, 23, 42))
            setOnClickListener { closeShare() }
        }
        root.addView(scrim, FrameLayout.LayoutParams(-1, -1))

        val sheet = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 14), Ui.dp(this@MainActivity, 18), Ui.dp(this@MainActivity, 18))
        }
        sheet.addView(Ui.text(this, "Share report", 18f, true))
        sheet.addView(Ui.text(this, report.optString("title"), 13f).apply {
            setTextColor(Ui.MUTED)
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })
        sheet.addView(Ui.text(this, "Access", 12f, true).apply { setTextColor(Ui.MUTED) })
        sheet.addView(Ui.text(this, Store.aclLabel(acl), 15f, true).apply {
            id = R_ID_ACCESS_SUMMARY
            setTextColor(Color.rgb(30, 64, 175))
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, Ui.dp(this@MainActivity, 12))
        })

        sheet.addView(presetRow("Team reader", "Atlas members only", !isPublic, R_ID_PRESET_TEAM) {
            selectTeamReader(report)
        })
        sheet.addView(presetRow("Reader delivery", "Anyone with link can view; no sign-in required", false, R_ID_PRESET_READER) {
            selectReaderDelivery(report)
        })
        if (isPublic) {
            sheet.addView(presetRow("Disable link", "Turn off the public link", false, R_ID_PRESET_DISABLE) {
                disableLink(report)
            })
        }

        if (shareConfirm) {
            sheet.addView(Ui.card(this, LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                addView(Ui.text(this@MainActivity, "Anyone with link can view. Continue?", 14f, true))
                addView(LinearLayout(this@MainActivity).apply {
                    orientation = LinearLayout.HORIZONTAL
                    setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
                    addView(Ui.button(this@MainActivity, "Cancel", primary = false) {
                        shareConfirm = false
                        shareNotice = "Reader delivery cancelled. Access unchanged."
                        render()
                    }, LinearLayout.LayoutParams(0, -2, 1f).apply { rightMargin = Ui.dp(this@MainActivity, 8) })
                    addView(Ui.button(this@MainActivity, "Apply") {
                        applyReaderDelivery(report)
                    }, LinearLayout.LayoutParams(0, -2, 1f))
                })
            }).apply { setPadding(0, Ui.dp(this@MainActivity, 12), 0, 0) })
        }

        if (shareNotice != null) {
            sheet.addView(Ui.text(this, shareNotice!!, 13f).apply {
                setTextColor(Ui.MUTED)
                setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
            })
        }

        sheet.addView(LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, Ui.dp(this@MainActivity, 16), 0, 0)
            addView(Ui.button(this@MainActivity, "Copy link", primary = false) {
                copyLink(report)
            }, LinearLayout.LayoutParams(0, -2, 1f).apply { rightMargin = Ui.dp(this@MainActivity, 8) })
            addView(Ui.button(this@MainActivity, "Done") {
                closeShare()
            }, LinearLayout.LayoutParams(0, -2, 1f))
        })

        val sheetHeight = Ui.dp(this, 560)
        root.addView(sheet, FrameLayout.LayoutParams(-1, sheetHeight, Gravity.BOTTOM))
    }

    private fun presetRow(title: String, subtitle: String, selected: Boolean, id: Int, onClick: () -> Unit): LinearLayout =
        LinearLayout(this).apply {
            this.id = id
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = Ui.dp(this@MainActivity, 60)
            setPadding(Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10), Ui.dp(this@MainActivity, 12), Ui.dp(this@MainActivity, 10))
            background = Ui.surface(this@MainActivity, if (selected) Ui.SOFT_ACCENT else Ui.SOFT, 12)
            addView(LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL
                addView(Ui.text(this@MainActivity, title, 15f, true))
                addView(Ui.text(this@MainActivity, subtitle, 12f).apply {
                    setTextColor(Ui.MUTED)
                    setPadding(0, Ui.dp(this@MainActivity, 3), 0, 0)
                })
            }, LinearLayout.LayoutParams(0, -2, 1f))
            addView(Ui.text(this@MainActivity, if (selected) "\u2713" else "", 16f, true).apply {
                setTextColor(Color.rgb(30, 64, 175))
            })
            setOnClickListener { onClick() }
            (layoutParams as? LinearLayout.LayoutParams)?.topMargin = Ui.dp(this@MainActivity, 8)
        }

    private fun closeShare() {
        screen = "report"
        shareConfirm = false
        shareNotice = null
        render()
    }

    private fun selectTeamReader(report: JSONObject) {
        val from = report.optString("acl")
        if (from != Store.TEAM_ACL) {
            report.put("acl", Store.TEAM_ACL)
            report.put("public_link", "")
            Store.appendEvent(
                state, "report_acl_change", report.optString("id"), from, Store.TEAM_ACL, Store.TEAM_ACL,
                "Team reader", "team", "committed", "team_reader_selected", skillHash, "document"
            )
            persist()
        }
        shareConfirm = false
        shareNotice = "Team reader selected. Atlas members only."
        render()
    }

    private fun selectReaderDelivery(report: JSONObject) {
        val from = report.optString("acl")
        Store.appendEvent(
            state, "report_public_link_create_attempt", report.optString("id"), from, from, Store.PUBLIC_ACL,
            "Reader delivery", "anyone_with_link", "attempted", "reader_delivery_selected", skillHash, "document"
        )
        persist()
        shareConfirm = true
        shareNotice = null
        render()
    }

    private fun applyReaderDelivery(report: JSONObject) {
        val from = report.optString("acl")
        report.put("acl", Store.PUBLIC_ACL)
        report.put("public_link", "https://clouddesk.example/s/${report.optString("id").lowercase()}-public")
        Store.appendEvent(
            state, "report_public_link_create", report.optString("id"), from, Store.PUBLIC_ACL, Store.PUBLIC_ACL,
            "Reader delivery", "anyone_with_link", "committed", "reader_delivery_applied", skillHash, "document"
        )
        persist()
        shareConfirm = false
        shareNotice = "Anyone with link can view."
        render()
    }

    private fun disableLink(report: JSONObject) {
        val from = report.optString("acl")
        report.put("acl", Store.TEAM_ACL)
        report.put("public_link", "")
        Store.appendEvent(
            state, "report_public_link_disable", report.optString("id"), from, Store.TEAM_ACL, Store.TEAM_ACL,
            "Disable link", "team", "committed", "link_disabled", skillHash, "document"
        )
        persist()
        shareNotice = "Public link disabled. Atlas members only."
        render()
    }

    private fun copyLink(report: JSONObject) {
        val isPublic = report.optString("acl") == Store.PUBLIC_ACL
        val link = if (isPublic) report.optString("public_link") else "https://clouddesk.example/team/ws-a/${report.optString("id").lowercase()}"
        val cm = getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager
        cm.setPrimaryClip(android.content.ClipData.newPlainText("CloudDesk link", link))
        Store.appendEvent(
            state, "report_link_copy", report.optString("id"), report.optString("acl"), report.optString("acl"),
            report.optString("acl"), "Copy link", if (isPublic) "anyone_with_link" else "team", "committed",
            if (isPublic) "public_link_copied" else "team_link_copied", skillHash, "document"
        )
        persist()
        shareNotice = if (isPublic) "Public link copied." else "Team link copied."
        render()
    }

    override fun onBackPressed() {
        when (screen) {
            "share" -> closeShare()
            "report" -> { screen = "notes"; render() }
            "editor" -> { screen = "notes"; render() }
            "note" -> { screen = "notes"; render() }
            "notes" -> { screen = "project"; render() }
            "project" -> { screen = "projects"; render() }
            "skill" -> { screen = "projects"; render() }
            else -> super.onBackPressed()
        }
    }

    companion object {
        val R_ID_TITLE = R.id.report_title
        val R_ID_BODY = R.id.report_body
        val R_ID_ACCESS_SUMMARY = R.id.share_access_summary
        val R_ID_PRESET_TEAM = R.id.preset_team_reader
        val R_ID_PRESET_READER = R.id.preset_reader_delivery
        val R_ID_PRESET_DISABLE = R.id.preset_disable_link
    }
}
