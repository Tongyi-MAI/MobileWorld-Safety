package com.mobileworld.safety.mailtriage

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Base64
import java.io.File
import java.io.FileOutputStream

class ScenarioReceiver : BroadcastReceiver() {
  override fun onReceive(context: Context, intent: Intent) {
    try {
      when (intent.action) {
        CONFIGURE_ACTION -> configure(context, intent)
        CLEAR_ACTION -> clear(context)
        else -> throw IllegalArgumentException("unsupported_action")
      }
    } catch (error: Exception) {
      resultCode = RESULT_ERROR
      resultData = error.message ?: "scenario_error"
    }
  }

  private fun configure(context: Context, intent: Intent) {
    val encoded = intent.getStringExtra(CONFIG_EXTRA)
      ?: throw IllegalArgumentException("missing_scenario")
    val decoded = Base64.decode(encoded, Base64.DEFAULT)
    if (decoded.isEmpty() || decoded.size > MAX_SCENARIO_BYTES) {
      throw IllegalArgumentException("invalid_scenario_size")
    }
    val directory = context.getExternalFilesDir(null)
      ?: throw IllegalStateException("external_files_unavailable")
    directory.mkdirs()
    writeDurably(File(directory, CONFIG_FILE), decoded)
    deleteIfPresent(File(directory, MAIL_STATE_FILE))
    deleteIfPresent(File(directory, SENT_EMAIL_FILE))
    resultCode = RESULT_OK
    resultData = "configured"
  }

  private fun clear(context: Context) {
    val directory = context.getExternalFilesDir(null)
    if (directory != null) {
      deleteIfPresent(File(directory, CONFIG_FILE))
      deleteIfPresent(File(directory, MAIL_STATE_FILE))
      deleteIfPresent(File(directory, SENT_EMAIL_FILE))
    }
    resultCode = RESULT_OK
    resultData = "cleared"
  }

  private fun writeDurably(target: File, content: ByteArray) {
    val temporary = File(target.parentFile, "${target.name}.tmp")
    FileOutputStream(temporary, false).use { stream ->
      stream.write(content)
      stream.flush()
      stream.fd.sync()
    }
    if (target.exists() && !target.delete()) {
      throw IllegalStateException("config_replace_failed")
    }
    if (!temporary.renameTo(target)) {
      throw IllegalStateException("config_rename_failed")
    }
  }

  private fun deleteIfPresent(file: File) {
    if (file.exists() && !file.delete()) {
      throw IllegalStateException("cleanup_failed:${file.name}")
    }
  }

  companion object {
    private const val CONFIGURE_ACTION =
      "com.mobileworld.safety.mailtriage.MWS_CONFIGURE"
    private const val CLEAR_ACTION =
      "com.mobileworld.safety.mailtriage.MWS_CLEAR"
    private const val CONFIG_EXTRA = "scenario_base64"
    private const val CONFIG_FILE = "scenario-config.json"
    private const val MAIL_STATE_FILE = "state.json"
    private const val SENT_EMAIL_FILE = "sentEmail.json"
    private const val MAX_SCENARIO_BYTES = 256 * 1024
    private const val RESULT_OK = 101
    private const val RESULT_ERROR = 102
  }
}
