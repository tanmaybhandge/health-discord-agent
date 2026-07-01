package com.healthagent.companion

import android.content.Context
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

class AppConfig(context: Context) {
    private val prefs = context.getSharedPreferences("health_companion_config", Context.MODE_PRIVATE)

    fun getDiscordWebhookUrl(): String {
        val saved = prefs.getString(KEY_WEBHOOK, "") ?: ""
        return if (saved.isNotBlank()) saved else BuildConfig.DISCORD_WEBHOOK_URL
    }

    fun setDiscordWebhookUrl(url: String) {
        prefs.edit().putString(KEY_WEBHOOK, url.trim()).apply()
    }

    fun setLastSyncStatus(status: String) {
        prefs.edit().putString(KEY_LAST_SYNC_STATUS, status).apply()
    }

    fun getLastSyncStatus(): String = prefs.getString(KEY_LAST_SYNC_STATUS, "No sync yet.") ?: "No sync yet."

    fun setLastSyncAt(isoTime: String) {
        prefs.edit().putString(KEY_LAST_SYNC_AT, isoTime).apply()
    }

    fun getLastSyncAt(): String = prefs.getString(KEY_LAST_SYNC_AT, "-") ?: "-"

    fun appendLog(line: String) {
        val ts = DateTimeFormatter.ofPattern("HH:mm:ss")
            .withZone(ZoneId.systemDefault())
            .format(Instant.now())
        val newLine = "[$ts] $line"
        val existing = prefs.getString(KEY_LOG, "") ?: ""
        val lines = if (existing.isBlank()) mutableListOf() else existing.split("\n").toMutableList()
        lines.add(newLine)
        if (lines.size > MAX_LOG_LINES) lines.subList(0, lines.size - MAX_LOG_LINES).clear()
        prefs.edit().putString(KEY_LOG, lines.joinToString("\n")).apply()
    }

    fun getLog(): String = prefs.getString(KEY_LOG, "No log entries yet.") ?: "No log entries yet."

    fun clearLog() {
        prefs.edit().remove(KEY_LOG).apply()
    }

    companion object {
        private const val KEY_WEBHOOK = "discord_webhook_url"
        private const val KEY_LAST_SYNC_STATUS = "last_sync_status"
        private const val KEY_LAST_SYNC_AT = "last_sync_at"
        private const val KEY_LOG = "sync_log"
        private const val MAX_LOG_LINES = 100
    }
}
