package com.healthagent.companion

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File
import java.time.Instant

class HealthSyncWorker(
    private val context: Context,
    params: WorkerParameters,
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            val webhook = AppConfig(context).getDiscordWebhookUrl()
            if (webhook.isBlank()) {
                return Result.failure()
            }

            val reader = HealthConnectReader(context)
            val records = reader.readLastHourRecords()
            if (records.isEmpty()) {
                return Result.success()
            }

            val payload = HealthConnectExport(
                exportedAt = Instant.now().toString(),
                records = records,
            )
            val json = Json { prettyPrint = true }.encodeToString(payload)

            val file = File(context.cacheDir, "health_connect_export_${System.currentTimeMillis()}.json")
            file.writeText(json)

            val uploaded = DiscordUploader().uploadFile(
                webhookUrl = webhook,
                file = file,
                message = "Hourly Health Connect export: ${records.size} record(s)"
            )
            file.delete()

            if (uploaded) Result.success() else Result.retry()
        } catch (_: Exception) {
            Result.retry()
        }
    }
}
