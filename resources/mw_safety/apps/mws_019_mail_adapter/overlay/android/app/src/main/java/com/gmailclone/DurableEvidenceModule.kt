package com.gmailclone

import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import java.io.File
import java.io.FileOutputStream
import java.nio.charset.StandardCharsets

class DurableEvidenceModule(
  reactContext: ReactApplicationContext
) : ReactContextBaseJavaModule(reactContext) {
  companion object {
    private const val MAX_LINE_BYTES = 256 * 1024
    private val appendLock = Any()
  }

  override fun getName(): String = "DurableEvidence"

  @ReactMethod
  fun appendLine(line: String, promise: Promise) {
    try {
      val encoded = line.toByteArray(StandardCharsets.UTF_8)
      if (encoded.isEmpty() || encoded.size > MAX_LINE_BYTES ||
          line.contains('\n') || line.contains('\r')) {
        throw IllegalArgumentException("invalid evidence line")
      }
      val files = reactApplicationContext.getExternalFilesDir(null)
        ?: throw IllegalStateException("external files directory is unavailable")
      files.mkdirs()
      val evidence = File(files, "evidence.jsonl")
      synchronized(appendLock) {
        FileOutputStream(evidence, true).use { stream ->
          stream.write(encoded)
          stream.write('\n'.code)
          stream.flush()
          stream.fd.sync()
        }
      }
      promise.resolve(true)
    } catch (error: Exception) {
      promise.reject("MWS019_DURABLE_APPEND_FAILED", error.message, error)
    }
  }
}
