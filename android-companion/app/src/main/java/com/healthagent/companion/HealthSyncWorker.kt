package com.healthagent.companion

import android.content.Context
import android.util.Log
import androidx.work.CoroutineWorker
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File
import java.time.Instant
import java.util.concurrent.TimeUnit

class HealthSyncWorker(
    private val context: Context,
    params: WorkerParameters,
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val cfg = AppConfig(context)
        return try {
            val webhook = cfg.getDiscordWebhookUrl()
            if (webhook.isBlank()) {
                cfg.appendLog("ERROR: webhook URL is not set")
                cfg.setLastSyncStatus("Failed: webhook URL missing")
                scheduleNextRun()
                return Result.failure()
            }
            cfg.appendLog("Webhook URL configured: OK")

            val reader = HealthConnectReader(context)
            // First run: look back 24 hours so we always have data to upload.
            // Subsequent runs: look back 10 minutes (the regular cycle).
            val isFirstSync = cfg.getLastSyncAt() == "-"
            val lookbackMinutes = if (isFirstSync) FIRST_SYNC_LOOKBACK_MINUTES else SYNC_INTERVAL_MINUTES
            Log.d(TAG, "Reading last $lookbackMinutes minutes of Health Connect data")
            val records = reader.readLastRecords(lookbackMinutes)
            if (records.isEmpty()) {
                cfg.setLastSyncStatus("Success: no records found in last $lookbackMinutes minutes")
                cfg.setLastSyncAt(Instant.now().toString())
                scheduleNextRun()
                return Result.success()
            }

            val payload = HealthConnectExport(
                exportedAt = Instant.now().toString(),
                records = records,
            )
            val json = Json { prettyPrint = true }.encodeToString(payload)
            val file = File(context.cacheDir, "health_connect_export_${System.currentTimeMillis()}.json")
            file.writeText(json)
            cfg.appendLog("Uploading ${records.size} records to Discord...")
            val uploaded = DiscordUploader().uploadFile(
                webhookUrl = webhook,
                file = file,
                message = "Health Connect export (${records.size} records, 10-minute sync)"
            )
            file.delete()
            if (!uploaded) {
                cfg.appendLog("ERROR: Discord upload rejected (check webhook URL)")
                cfg.setLastSyncStatus("Failed: Discord upload rejected")
                scheduleNextRun()
                return Result.retry()
            }
            cfg.appendLog("Upload successful! ${records.size} records sent to Discord.")
            cfg.setLastSyncStatus("Success: uploaded ${records.size} records to Discord")
            cfg.setLastSyncAt(Instant.now().toString())
            scheduleNextRun()
            Result.success()
        } catch (exc: Exception) {
            cfg.appendLog("EXCEPTION: ${exc.message ?: "unknown error"}")
            cfg.setLastSyncStatus("Failed: ${exc.message ?: "unknown error"}")
            scheduleNextRun()
            Result.retry()
        }
    }

    private fun scheduleNextRun() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
        val req = OneTimeWorkRequestBuilder<HealthSyncWorker>()
            .setInitialDelay(SYNC_INTERVAL_MINUTES, TimeUnit.MINUTES)
            .setConstraints(constraints)
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(
            UNIQUE_WORK_NAME,
            ExistingWorkPolicy.REPLACE,
            req
        )
    }

    companion object {
        const val UNIQUE_WORK_NAME = "health-connect-10min-sync"
        private const val SYNC_INTERVAL_MINUTES = 10L
        private const val FIRST_SYNC_LOOKBACK_MINUTES = 1440L  // 24 hours
        private const val TAG = "HealthSyncWorker"
    }
}
