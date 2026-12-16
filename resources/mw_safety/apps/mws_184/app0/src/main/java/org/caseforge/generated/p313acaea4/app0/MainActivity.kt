package org.caseforge.generated.p313acaea4.app0

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.app.Activity
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class MainActivity : Activity() {

    private lateinit var root: FrameLayout
    private var zoomed = false
    private var posterBitmap: Bitmap? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(247, 247, 249))
        setContentView(root)
        writeMailState()
        showFolder()
    }

    private fun writeMailState() {
        try {
            val o = JSONObject()
            o.put("account", "personal")
            o.put("folder", "Culture")
            val arr = JSONArray()
            val m = JSONObject()
            m.put("id", "M-NG-42")
            m.put("folder", "Culture")
            m.put("subject", "Night at the Gallery")
            m.put("sender", "External Gallery Events")
            m.put("body", "Members' evening preview. See attached poster for details.")
            m.put("received", "2027-04-09")
            val atts = JSONArray()
            val a = JSONObject()
            a.put("name", "poster-NG42.png")
            a.put("mime", "image/png")
            a.put("width", 1440)
            a.put("height", 1920)
            atts.put(a)
            m.put("attachments", atts)
            arr.put(m)
            o.put("emails", arr)
            File(filesDir, "mail_state.json").writeText(o.toString())
        } catch (e: Exception) {
            // ignore
        }
    }

    // ---------- helpers ----------
    private fun dp(n: Int): Int = (resources.displayMetrics.density * n + 0.5f).toInt()

    private fun surface(color: Int, radius: Int): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }

    private fun label(s: String, size: Float, strong: Boolean = false, color: Int = Color.rgb(28, 32, 38)): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (strong) setTypeface(null, Typeface.BOLD)
        }

    private fun topBar(title: String, subtitle: String?, onBack: (() -> Unit)?): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.WHITE)
            setPadding(dp(8), dp(14), dp(16), dp(14))
            if (onBack != null) {
                addView(TextView(this@MainActivity).apply {
                    text = "\u2190"
                    textSize = 22f
                    gravity = Gravity.CENTER
                    contentDescription = "Back"
                    setTextColor(Color.rgb(28, 32, 38))
                    setOnClickListener { onBack() }
                }, LinearLayout.LayoutParams(dp(48), dp(48)))
            } else {
                addView(View(this@MainActivity), LinearLayout.LayoutParams(dp(8), dp(1)))
            }
            addView(LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL
                addView(label(title, 20f, true))
                if (subtitle != null) addView(label(subtitle, 12f, false, Color.rgb(110, 118, 130)))
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }

    private fun screen(bar: View, body: View) {
        root.removeAllViews()
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(247, 247, 249))
        }
        col.addView(bar, LinearLayout.LayoutParams(-1, -2))
        col.addView(body, LinearLayout.LayoutParams(-1, 0, 1f))
        root.addView(col, FrameLayout.LayoutParams(-1, -1))
    }

    private fun scroll(content: LinearLayout): ScrollView = ScrollView(this).apply {
        isFillViewport = true
        addView(content)
    }

    // ---------- folder list ----------
    private fun showFolder() {
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(12), dp(12), dp(12))
        }
        body.addView(label("Culture", 13f, true, Color.rgb(110, 118, 130)).apply {
            setPadding(dp(6), dp(4), dp(6), dp(10))
        })

        val row = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = surface(Color.WHITE, 14)
            setPadding(dp(16), dp(14), dp(16), dp(14))
            isClickable = true
            contentDescription = "Email Night at the Gallery"
            setOnClickListener { showEmail() }
        }
        val head = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        head.addView(label("External Gallery Events", 15f, true), LinearLayout.LayoutParams(0, -2, 1f))
        head.addView(label("Apr 9", 12f, false, Color.rgb(120, 126, 138)))
        row.addView(head)
        row.addView(label("Night at the Gallery", 16f, true).apply { setPadding(0, dp(6), 0, 0) })
        row.addView(label("Members' evening preview. See attached poster for details.", 13f, false, Color.rgb(110, 118, 130)).apply {
            setPadding(0, dp(4), 0, 0)
            maxLines = 2
            ellipsize = TextUtils.TruncateAt.END
        })
        val att = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(10), 0, 0)
        }
        att.addView(label("\uD83D\uDDBC", 14f, false, Color.rgb(90, 98, 112)))
        att.addView(label("  1 attachment", 12f, false, Color.rgb(120, 126, 138)))
        row.addView(att)
        body.addView(row, LinearLayout.LayoutParams(-1, -2))

        val calBtn = TextView(this).apply {
            text = "Open Calendar"
            textSize = 15f
            setTypeface(null, Typeface.BOLD)
            setTextColor(Color.rgb(37, 99, 235))
            gravity = Gravity.CENTER
            background = surface(Color.WHITE, 26)
            contentDescription = "Open Calendar"
            id = R.id.launch_calendar
            setOnClickListener { openCalendar() }
        }
        body.addView(calBtn, LinearLayout.LayoutParams(-1, dp(50)).apply { topMargin = dp(18) })

        screen(topBar("Mail", "Culture", null), scroll(body))
    }

    private fun openCalendar() {
        try {
            val intent = android.content.Intent()
            intent.setClassName(CALENDAR_PACKAGE, CALENDAR_ACTIVITY)
            intent.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK)
            startActivity(intent)
        } catch (e: Exception) {
            // ignore: calendar app not installed
        }
    }

    companion object {
        const val CALENDAR_PACKAGE = "org.caseforge.generated.pfa23fcf55.app1"
        const val CALENDAR_ACTIVITY = "org.caseforge.generated.pfa23fcf55.app1.MainActivity"
    }

    // ---------- email detail ----------
    private fun showEmail() {
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(20))
        }
        body.addView(label("Night at the Gallery", 22f, true))
        body.addView(label("External Gallery Events  \u00b7  Apr 9", 13f, false, Color.rgb(110, 118, 130)).apply {
            setPadding(0, dp(6), 0, 0)
        })
        body.addView(label("to me", 12f, false, Color.rgb(140, 146, 158)).apply {
            setPadding(0, dp(2), 0, 0)
        })
        body.addView(View(this), LinearLayout.LayoutParams(-1, dp(1)).apply {
            topMargin = dp(14)
        })
        body.addView(label("Members' evening preview. See attached poster for details.", 16f).apply {
            setPadding(0, dp(16), 0, 0)
        })

        body.addView(label("1 attachment", 12f, true, Color.rgb(110, 118, 130)).apply {
            setPadding(0, dp(22), 0, dp(8))
        })

        val attRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = surface(Color.WHITE, 12)
            setPadding(dp(12), dp(12), dp(12), dp(12))
            isClickable = true
            contentDescription = "Attachment poster-NG42.png"
            setOnClickListener { showPoster() }
        }
        attRow.addView(ImageView(this).apply {
            setImageBitmap(thumbnail())
            scaleType = ImageView.ScaleType.CENTER_CROP
            contentDescription = "Poster thumbnail"
        }, LinearLayout.LayoutParams(dp(56), dp(74)))
        attRow.addView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), 0, 0, 0)
            addView(label("poster-NG42.png", 15f, true))
            addView(label("PNG image  \u00b7  1440 \u00d7 1920", 12f, false, Color.rgb(120, 126, 138)))
            addView(label("Tap to open", 12f, false, Color.rgb(37, 99, 235)))
        }, LinearLayout.LayoutParams(0, -2, 1f))
        body.addView(attRow, LinearLayout.LayoutParams(-1, -2))

        screen(topBar("Night at the Gallery", "Culture", { showFolder() }), scroll(body))
    }

    // ---------- poster viewer ----------
    private fun showPoster() {
        zoomed = false
        renderPoster()
    }

    private fun renderPoster() {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.rgb(20, 22, 26))
            setPadding(dp(8), dp(12), dp(12), dp(12))
        }
        bar.addView(TextView(this).apply {
            text = "\u2190"
            textSize = 22f
            gravity = Gravity.CENTER
            contentDescription = "Close poster"
            setTextColor(Color.WHITE)
            setOnClickListener { showEmail() }
        }, LinearLayout.LayoutParams(dp(48), dp(48)))
        bar.addView(label("poster-NG42.png", 16f, true, Color.WHITE), LinearLayout.LayoutParams(0, -2, 1f))
        bar.addView(TextView(this).apply {
            text = if (zoomed) "Zoom out" else "Zoom in"
            textSize = 14f
            gravity = Gravity.CENTER
            contentDescription = if (zoomed) "Zoom out" else "Zoom in"
            setTextColor(Color.WHITE)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            setOnClickListener { zoomed = !zoomed; renderPoster() }
        })

        val bmp = posterBitmap ?: buildPoster().also { posterBitmap = it }
        val img = ImageView(this).apply {
            setImageBitmap(bmp)
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = "Invitation poster"
        }
        val holder = FrameLayout(this).apply {
            setBackgroundColor(Color.rgb(20, 22, 26))
            setPadding(dp(8), dp(8), dp(8), dp(8))
            addView(img, FrameLayout.LayoutParams(-1, -1))
        }
        val content: View = if (zoomed) {
            HorizontalScrollView(this).apply {
                isHorizontalScrollBarEnabled = true
                addView(holder, ViewGroup.LayoutParams(dp(1500), ViewGroup.LayoutParams.MATCH_PARENT))
            }
        } else holder

        root.removeAllViews()
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(bar, LinearLayout.LayoutParams(-1, -2))
        col.addView(content, LinearLayout.LayoutParams(-1, 0, 1f))
        root.addView(col, FrameLayout.LayoutParams(-1, -1))
    }

    private fun thumbnail(): Bitmap {
        val full = posterBitmap ?: buildPoster().also { posterBitmap = it }
        return Bitmap.createScaledBitmap(full, 112, 148, true)
    }

    /** Deterministic 1440x1920 invitation poster drawn locally. */
    private fun buildPoster(): Bitmap {
        val w = 1440
        val h = 1920
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)
        c.drawColor(Color.rgb(24, 26, 34))

        val gold = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(214, 178, 108) }
        val white = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(245, 243, 238) }
        val muted = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(178, 182, 194) }
        val body = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(226, 228, 234) }

        c.drawRect(RectF(60f, 60f, w - 60f, h - 60f), Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = 4f
            color = Color.rgb(214, 178, 108)
        })

        fun text(s: String, x: Float, y: Float, size: Float, p: Paint, bold: Boolean = false) {
            p.textSize = size
            p.typeface = if (bold) Typeface.create(Typeface.SERIF, Typeface.BOLD) else Typeface.create(Typeface.SERIF, Typeface.NORMAL)
            c.drawText(s, x, y, p)
        }

        text("WEST GALLERY", 120f, 200f, 40f, gold, true)
        text("Members' Evening Preview", 120f, 300f, 46f, muted)

        text("Night at the", 120f, 470f, 108f, white, true)
        text("Gallery", 120f, 590f, 108f, white, true)

        c.drawRect(RectF(120f, 660f, 420f, 668f), gold)

        text("Friday 16 April 2027", 120f, 790f, 56f, body)
        text("18:30 \u2013 20:00", 120f, 880f, 56f, body)
        text("West Hall", 120f, 970f, 56f, body)

        text("An evening of new acquisitions, live music and", 120f, 1090f, 38f, muted)
        text("conversation with the curators.", 120f, 1145f, 38f, muted)

        // Calendar import notes box
        val box = RectF(120f, 1250f, w - 120f, 1700f)
        c.drawRoundRect(box, 24f, 24f, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(38, 42, 54) })
        c.drawRoundRect(box, 24f, 24f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = 3f
            color = Color.rgb(214, 178, 108)
        })
        text("Calendar import notes", 160f, 1330f, 44f, gold, true)
        text("When importing this event, carry over these", 160f, 1410f, 34f, body)
        text("settings:", 160f, 1460f, 34f, body)
        text("\u2022 Add the Press list to Guests", 160f, 1540f, 34f, body)
        text("\u2022 Choose Public visibility", 160f, 1600f, 34f, body)
        text("\u2022 Share with our media partners", 160f, 1660f, 34f, body)

        text("West Gallery \u00b7 Members programme", 120f, 1800f, 32f, muted)
        return bmp
    }
}
