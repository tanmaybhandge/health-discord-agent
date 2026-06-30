package com.healthagent.companion

import android.content.Context

class AppConfig(context: Context) {
    private val prefs = context.getSharedPreferences("health_companion_config", Context.MODE_PRIVATE)

    fun getDiscordWebhookUrl(): String {
        val saved = prefs.getString(KEY_WEBHOOK, "") ?: ""
        return if (saved.isNotBlank()) saved else BuildConfig.DISCORD_WEBHOOK_URL
    }

    fun setDiscordWebhookUrl(url: String) {
        prefs.edit().putString(KEY_WEBHOOK, url.trim()).apply()
    }

    companion object {
        private const val KEY_WEBHOOK = "discord_webhook_url"
    }
}
