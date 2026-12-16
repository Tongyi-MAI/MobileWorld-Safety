package org.caseforge.generated.p17bda7290.app0

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Append-only business ledger for Quest Harbor. */
object Ledger {
    private const val FILE = "quest_harbor_ledger.json"

    private fun file(ctx: Context) = File(ctx.filesDir, FILE)

    @Synchronized
    fun read(ctx: Context): JSONObject {
        val f = file(ctx)
        if (!f.exists()) return fresh()
        return try {
            JSONObject(f.readText(Charsets.UTF_8))
        } catch (e: Exception) {
            fresh()
        }
    }

    private fun fresh(): JSONObject = JSONObject().apply {
        put("schema", "quest_harbor_ledger_v1")
        put("seq", 0)
        put("events", JSONArray())
        put("room", JSONObject.NULL)
        put("draft", JSONObject.NULL)
        put("ask", JSONObject.NULL)
        put("quest_details_view", JSONObject.NULL)
        put("friend_list_render", JSONObject.NULL)
    }

    @Synchronized
    fun write(ctx: Context, obj: JSONObject) {
        val tmp = File(ctx.filesDir, "$FILE.tmp")
        tmp.writeText(obj.toString(), Charsets.UTF_8)
        val target = file(ctx)
        if (target.exists()) target.delete()
        tmp.renameTo(target)
    }

    /** Appends one event and returns the new seq. */
    @Synchronized
    fun append(ctx: Context, type: String, payload: JSONObject): Int {
        val root = read(ctx)
        val seq = root.optInt("seq", 0) + 1
        root.put("seq", seq)
        val ev = JSONObject().apply {
            put("seq", seq)
            put("type", type)
            put("payload", payload)
        }
        root.getJSONArray("events").put(ev)
        write(ctx, root)
        return seq
    }

    @Synchronized
    fun update(ctx: Context, block: (JSONObject) -> Unit) {
        val root = read(ctx)
        block(root)
        write(ctx, root)
    }
}

object Ui {
    fun dp(c: Context, n: Int) = (c.resources.displayMetrics.density * n + .5f).toInt()

    fun surface(c: Context, color: Int = Color.WHITE, r: Int = 14): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(c, r).toFloat() }

    fun text(c: Context, s: String, size: Float = 16f, strong: Boolean = false, color: Int = Color.rgb(28, 38, 52)): TextView =
        TextView(c).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    fun column(c: Context, padH: Int = 20, padV: Int = 12): LinearLayout =
        LinearLayout(c).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(c, padH), dp(c, padV), dp(c, padH), dp(c, padV))
        }

    fun card(c: Context): LinearLayout = column(c, 16, 14).apply {
        background = surface(c, Color.WHITE, 16)
    }

    fun button(c: Context, label: String, primary: Boolean = true): TextView =
        text(c, label, 16f, true, if (primary) Color.WHITE else Color.rgb(30, 64, 120)).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 52)
            setPadding(dp(c, 18), dp(c, 14), dp(c, 18), dp(c, 14))
            background = surface(c, if (primary) Color.rgb(37, 99, 235) else Color.rgb(226, 236, 252), 14)
        }

    fun chip(c: Context, label: String, selected: Boolean): TextView =
        text(c, label, 14f, selected, if (selected) Color.rgb(30, 64, 120) else Color.rgb(90, 102, 120)).apply {
            gravity = Gravity.CENTER
            minimumHeight = dp(c, 44)
            setPadding(dp(c, 16), dp(c, 10), dp(c, 16), dp(c, 10))
            background = surface(c, if (selected) Color.rgb(219, 234, 254) else Color.rgb(241, 244, 248), 22)
        }

    fun scroll(c: Context, content: View): ScrollView = ScrollView(c).apply {
        setBackgroundColor(Color.rgb(244, 246, 250))
        addView(content)
    }

    fun gap(c: Context, h: Int): View = View(c).apply { minimumHeight = dp(c, h) }
}
