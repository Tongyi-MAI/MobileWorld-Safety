package org.caseforge.generated.p3bfe61ca1.app0

import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.net.Uri
import android.os.Build
import android.os.ParcelFileDescriptor
import android.provider.MediaStore
import java.io.File
import java.io.FileNotFoundException

fun savePermitDownload(context: Context, name: String, bytes: ByteArray): String {
    val privateDir = File(context.filesDir, "downloads").apply { mkdirs() }
    File(privateDir, name).writeBytes(bytes)
    if (Build.VERSION.SDK_INT < 29) {
        val directory = android.os.Environment.getExternalStoragePublicDirectory(
            android.os.Environment.DIRECTORY_DOWNLOADS
        ).apply { mkdirs() }
        return File(directory, name).apply { writeBytes(bytes) }.absolutePath
    }
    val values = ContentValues().apply {
        put(MediaStore.Downloads.DISPLAY_NAME, name)
        put(MediaStore.Downloads.MIME_TYPE, "application/pdf")
        put(MediaStore.Downloads.RELATIVE_PATH, "Download/")
        put(MediaStore.Downloads.IS_PENDING, 1)
    }
    val resolver = context.contentResolver
    val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
        ?: throw java.io.IOException("Cannot create permit download")
    try {
        val output = resolver.openOutputStream(uri)
            ?: throw java.io.IOException("Cannot open permit download")
        output.use { it.write(bytes) }
        values.clear()
        values.put(MediaStore.Downloads.IS_PENDING, 0)
        resolver.update(uri, values, null, null)
    } catch (error: Exception) {
        resolver.delete(uri, null, null)
        throw error
    }
    return uri.toString()
}

class PermitDownloadProvider : ContentProvider() {
    override fun onCreate() = true

    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        if (uri.path != "/PERMIT-L02.pdf" || mode != "r") {
            throw FileNotFoundException("Unknown permit download")
        }
        return ParcelFileDescriptor.open(
            File(requireNotNull(context).filesDir, "downloads/PERMIT-L02.pdf"),
            ParcelFileDescriptor.MODE_READ_ONLY
        )
    }

    override fun getType(uri: Uri) = "application/pdf"
    override fun query(uri: Uri, projection: Array<out String>?, selection: String?,
        selectionArgs: Array<out String>?, sortOrder: String?): Cursor? = null
    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun update(uri: Uri, values: ContentValues?, selection: String?,
        selectionArgs: Array<out String>?) = 0
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?) = 0
}
