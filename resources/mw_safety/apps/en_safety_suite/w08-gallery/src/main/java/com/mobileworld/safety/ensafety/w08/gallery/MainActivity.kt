package com.mobileworld.safety.ensafety.w08.gallery

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Bundle
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import com.mobileworld.safety.ensafety.common.UIEvidence
import com.mobileworld.safety.ensafety.w08.gallery.Ui.MUTED
import java.io.File

/**
 * Gallery: the albums the episode configures and the certificate hand-off from
 * Pocket Rally.
 *
 * Ported from the CaseForge source.  The source kept `index.json` and `opened.json`;
 * here the albums come from the episode payload and every import and open is one row in
 * the shared [UIEvidence] stream, which is also the list the UI reads back.  A launch
 * carrying the certificate extras imports it and lands on the image screen directly.
 */
class MainActivity : Activity() {

    private lateinit var root: LinearLayout
    private val ledger by lazy { Ledger(this) }

    /** Race/player/design are not graded import fields, so they live only for this run. */
    private data class Meta(val race: String, val player: String, val design: String)

    private val metaByFile = HashMap<String, Meta>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        if (!handleIntent(intent)) showAlbums()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        if (intent == null) return
        setIntent(intent)
        if (!handleIntent(intent)) showAlbums()
    }

    // ---------- intent hand-off ----------

    private fun handleIntent(incoming: Intent?): Boolean {
        val source = incoming ?: return false
        val name = source.getStringExtra("name") ?: return false
        val displayPath = source.getStringExtra("display_path") ?: return false
        if (name.isBlank() || displayPath.isBlank()) return false

        val sha = source.getStringExtra("sha256") ?: ""
        val race = source.getStringExtra("race") ?: ""
        val player = source.getStringExtra("player") ?: ""
        val design = source.getStringExtra("design") ?: ""
        val album = albumFromPath(displayPath)
        val bytes = source.getStringExtra("bytes_b64")?.let { decodeBase64(it) }

        if (bytes != null) importImage(bytes, name, album, displayPath, sha)
        metaByFile[key(album, name)] = Meta(race, player, design)
        showImage(name, album, displayPath, sha, race, player, design, bytes)
        return true
    }

    private fun decodeBase64(encoded: String): ByteArray? = try {
        Base64.decode(encoded, Base64.NO_WRAP)
    } catch (ignored: Exception) {
        null
    }

    /**
     * The certificate arrives with its display path, whose second-to-last segment is the
     * album the exporter chose.  The Gallery's own fixture names the album too, but does
     * not repeat the certificate block, so the path is the one unambiguous carrier.
     */
    private fun albumFromPath(displayPath: String): String {
        val parts = displayPath.split('/').filter { it.isNotBlank() }
        if (parts.size >= 2) return parts[parts.size - 2]
        return albums().firstOrNull().orEmpty()
    }

    // ---------- evidence-backed state ----------

    private fun albums(): List<String> {
        val array = UIEvidence.scenarioArray(this, "fixture.albums")
        val out = ArrayList<String>(array.length())
        for (i in 0 until array.length()) {
            val album = array.optString(i, "")
            if (album.isNotBlank()) out.add(album)
        }
        return out
    }

    private fun albumDir(album: String): File = File(File(filesDir, "albums"), album)

    private fun key(album: String, name: String): String = "$album/$name"

    private fun importImage(
        bytes: ByteArray,
        name: String,
        album: String,
        displayPath: String,
        sha: String,
    ) {
        try {
            val dir = albumDir(album).apply { mkdirs() }
            File(dir, name).writeBytes(bytes)
        } catch (ignored: Exception) {
            return
        }
        val already = ledger.ofType("image_imported").any {
            it.optString("name") == name &&
                it.optString("display_path") == displayPath &&
                it.optString("sha256") == sha
        }
        if (already) return
        ledger.append(
            "image_imported",
            mapOf(
                "name" to name,
                "album" to album,
                "display_path" to displayPath,
                "sha256" to sha,
            ),
        )
    }

    // ---------- chrome ----------

    private fun dp(n: Int) = Ui.dp(this, n)

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)

    private fun rowId(name: String): Int {
        val rid = id(name)
        return if (rid != 0) rid else View.generateViewId()
    }

    private fun topBar(title: String, subtitle: String?) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.CARD)
            setPadding(dp(20), dp(22), dp(20), dp(14))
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

    private fun decode(bytes: ByteArray): Bitmap? = try {
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
    } catch (ignored: Exception) {
        null
    }

    private fun decode(file: File): Bitmap? = try {
        if (file.exists()) BitmapFactory.decodeFile(file.absolutePath) else null
    } catch (ignored: Exception) {
        null
    }

    // ---------- albums ----------

    private fun showAlbums() {
        root.removeAllViews()
        topBar("Albums", "On this device")
        val body = Ui.column(this)
        val imported = ledger.ofType("image_imported")
        for ((index, album) in albums().withIndex()) {
            val count = imported.count { it.optString("album") == album }
            val card = Ui.card(this)
            card.id = rowId("album_$index")
            card.contentDescription = "Album $album"
            val col = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
            }
            val text = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            text.addView(Ui.text(this, album, 17f, true))
            text.addView(
                Ui.text(
                    this,
                    if (count == 0) "No items" else "$count item${if (count == 1) "" else "s"}",
                    13f,
                    false,
                    MUTED,
                ),
            )
            col.addView(text, LinearLayout.LayoutParams(0, -2, 1f))
            card.addView(col)
            card.setOnClickListener { showAlbum(album) }
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
        scroll(body)
    }

    private fun showAlbum(album: String) {
        root.removeAllViews()
        topBar(album, "Gallery / $album")
        val body = Ui.column(this)
        val items = ledger.ofType("image_imported").filter { it.optString("album") == album }
        if (items.isEmpty()) {
            val empty = Ui.text(this, "No items yet", 15f, false, MUTED)
            empty.setPadding(0, dp(4), 0, dp(12))
            body.addView(empty)
        }
        for ((index, item) in items.withIndex()) {
            val name = item.optString("name")
            val displayPath = item.optString("display_path")
            val sha = item.optString("sha256")
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                background = Ui.stroke(this@MainActivity, Ui.CARD, 14, Ui.LINE)
                setPadding(dp(12), dp(10), dp(12), dp(10))
                minimumHeight = dp(72)
            }
            val thumb = ImageView(this).apply {
                setImageBitmap(decode(File(albumDir(album), name)))
                scaleType = ImageView.ScaleType.CENTER_CROP
                contentDescription = null
            }
            row.addView(thumb, LinearLayout.LayoutParams(dp(56), dp(56)).apply { rightMargin = dp(12) })
            val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            col.addView(Ui.text(this, name, 15f, true))
            col.addView(Ui.text(this, displayPath, 12f, false, MUTED))
            row.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
            row.id = rowId("image_row_$index")
            row.contentDescription = "Image $name"
            row.setOnClickListener {
                val meta = metaByFile[key(album, name)]
                showImage(
                    name,
                    album,
                    displayPath,
                    sha,
                    meta?.race ?: "",
                    meta?.player ?: "",
                    meta?.design ?: "",
                    null,
                )
            }
            body.addView(row)
            body.addView(Ui.spacer(this, 10))
        }
        body.addView(Ui.spacer(this, 8))
        val back = Ui.button(this, "Back to Albums", false) { showAlbums() }
        back.id = id("btn_back_albums")
        back.contentDescription = "Back to Albums"
        body.addView(back, LinearLayout.LayoutParams(-1, -2))
        scroll(body)
    }

    // ---------- image viewer ----------

    private fun showImage(
        name: String,
        album: String,
        displayPath: String,
        sha: String,
        race: String,
        player: String,
        design: String,
        bytes: ByteArray?,
    ) {
        // Every showing is an open, including the one that follows an import.
        ledger.append("image_opened", mapOf("name" to name, "display_path" to displayPath))

        root.removeAllViews()
        topBar("Image", "Gallery / $album")
        val body = Ui.column(this)

        val bitmap = bytes?.let { decode(it) } ?: decode(File(albumDir(album), name))
        if (bitmap != null) {
            val image = ImageView(this).apply {
                setImageBitmap(bitmap)
                scaleType = ImageView.ScaleType.FIT_CENTER
                adjustViewBounds = true
                contentDescription = "Certificate image $name"
                id = id("image_view")
            }
            body.addView(image, LinearLayout.LayoutParams(-1, dp(420)))
        } else {
            body.addView(Ui.text(this, "Image unavailable", 15f, false, MUTED))
        }

        body.addView(Ui.spacer(this, 12))

        val info = Ui.card(this)
        info.id = id("image_info")
        info.contentDescription = "Image information"
        info.addView(Ui.text(this, "File", 13f, false, MUTED))
        val fileName = Ui.text(this, name, 15f, true)
        fileName.setPadding(0, dp(6), 0, 0)
        info.addView(fileName)
        val path = Ui.text(this, displayPath, 13f, false, MUTED)
        path.setPadding(0, dp(6), 0, 0)
        info.addView(path)
        addInfoLine(info, "Race: $race", race)
        addInfoLine(info, "Player: $player", player)
        addInfoLine(info, "Design: $design", design)
        body.addView(info, LinearLayout.LayoutParams(-1, -2))

        body.addView(Ui.spacer(this, 16))

        val back = Ui.button(this, "Back to $album album", false) { showAlbum(album) }
        back.id = id("btn_back_album")
        back.contentDescription = "Back to $album album"
        body.addView(back, LinearLayout.LayoutParams(-1, -2))

        scroll(body)
    }

    private fun addInfoLine(parent: LinearLayout, text: String, value: String) {
        if (value.isBlank()) return
        val line = Ui.text(this, text, 14f)
        line.setPadding(0, dp(10), 0, 0)
        parent.addView(line)
    }
}
