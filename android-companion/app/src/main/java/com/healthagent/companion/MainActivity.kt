package com.healthagent.companion

import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.core.content.FileProvider
import androidx.core.view.setPadding
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.BloodPressureRecord
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.OxygenSaturationRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.records.WeightRecord
import androidx.lifecycle.lifecycleScope
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import kotlinx.coroutines.launch
import java.io.File

class MainActivity : ComponentActivity() {
    private lateinit var statusView: TextView
    private lateinit var lastSyncView: TextView
    private lateinit var webhookInput: EditText
    private lateinit var saveButton: Button
    private lateinit var syncNowButton: Button
    private lateinit var grantPermissionsButton: Button
    private lateinit var shareLogButton: Button
    private lateinit var config: AppConfig
    private val permissions = setOf(
        HealthPermission.getReadPermission(HeartRateRecord::class),
        HealthPermission.getReadPermission(OxygenSaturationRecord::class),
        HealthPermission.getReadPermission(WeightRecord::class),
        HealthPermission.getReadPermission(BloodPressureRecord::class),
        HealthPermission.getReadPermission(StepsRecord::class),
    )

    private val requestPermissions =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { grantedSet ->
            val grantedCount = grantedSet.size
            val totalCount = permissions.size
            if (grantedCount == 0) {
                statusView.text = "No permissions granted ($grantedCount/$totalCount). " +
                    "Open Health Connect app > App permissions > Health Companion and enable each permission manually."
            } else if (grantedCount < totalCount) {
                statusView.text = "Partial permissions granted ($grantedCount/$totalCount). " +
                    "Open Health Connect > App permissions > Health Companion to enable remaining."
                scheduleSyncInTenMinutes()
            } else {
                statusView.text = "All $totalCount permissions granted. 10-minute sync scheduled."
                scheduleSyncInTenMinutes()
            }
            refreshSyncInfo()
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        config = AppConfig(this)

        webhookInput = EditText(this).apply {
            hint = "Discord webhook URL"
            setText(config.getDiscordWebhookUrl())
        }
        saveButton = Button(this).apply {
            text = "Save Settings"
            setOnClickListener {
                config.setDiscordWebhookUrl(webhookInput.text?.toString() ?: "")
                statusView.text = "Settings saved. Checking permissions..."
                lifecycleScope.launch { checkHealthConnectAndRequestPermissions() }
            }
        }
        syncNowButton = Button(this).apply {
            text = "Sync Now"
            setOnClickListener {
                scheduleSyncInTenMinutes(initialDelayMinutes = 0)
                statusView.text = "Manual sync triggered. Check Discord in 1-2 minutes."
            }
        }
        grantPermissionsButton = Button(this).apply {
            text = "Grant Health Connect Permissions"
            setOnClickListener {
                lifecycleScope.launch { checkHealthConnectAndRequestPermissions(forceRequest = true) }
            }
        }
        shareLogButton = Button(this).apply {
            text = "Share Log"
            setOnClickListener { shareLog() }
        }
        lastSyncView = TextView(this).apply {
            textSize = 14f
            setPadding(8)
        }
        statusView = TextView(this).apply {
            text = "Checking Health Connect permissions..."
            textSize = 16f
            setPadding(32)
        }

        val innerLayout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32)
            addView(webhookInput)
            addView(saveButton)
            addView(syncNowButton)
            addView(grantPermissionsButton)
            addView(shareLogButton)
            addView(statusView)
            addView(lastSyncView)
        }
        val scrollView = ScrollView(this).apply {
            addView(innerLayout)
        }
        setContentView(scrollView)
        refreshSyncInfo()

        lifecycleScope.launch {
            checkHealthConnectAndRequestPermissions()
        }
    }

    private suspend fun checkHealthConnectAndRequestPermissions(forceRequest: Boolean = false) {
        val sdkStatus = HealthConnectClient.getSdkStatus(this@MainActivity, "com.google.android.apps.healthdata")
        if (sdkStatus != HealthConnectClient.SDK_AVAILABLE) {
            statusView.text = "Health Connect unavailable (status=$sdkStatus). Install/update Health Connect and retry."
            return
        }

        if (config.getDiscordWebhookUrl().isBlank()) {
            statusView.text = "Set Discord webhook URL first, then tap Save Settings."
            return
        }

        val client = HealthConnectClient.getOrCreate(this@MainActivity)
        val granted = client.permissionController.getGrantedPermissions()
        if (granted.containsAll(permissions)) {
            scheduleSyncInTenMinutes()
            statusView.text = "Permissions already granted. 10-minute sync scheduled."
            refreshSyncInfo()
        } else if (forceRequest || granted.isNotEmpty() || config.getDiscordWebhookUrl().isNotBlank()) {
            statusView.text = "Opening Health Connect permission screen..."
            requestPermissions.launch(permissions)
        }
    }

    private fun scheduleSyncInTenMinutes(initialDelayMinutes: Long = 10) {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request = OneTimeWorkRequestBuilder<HealthSyncWorker>()
            .setInitialDelay(initialDelayMinutes, java.util.concurrent.TimeUnit.MINUTES)
            .setConstraints(constraints)
            .build()

        WorkManager.getInstance(this).enqueueUniqueWork(
            HealthSyncWorker.UNIQUE_WORK_NAME,
            ExistingWorkPolicy.REPLACE,
            request
        )
    }

    private fun refreshSyncInfo() {
        lastSyncView.text =
            "Last sync status: ${config.getLastSyncStatus()}\n" +
            "Last sync time:   ${config.getLastSyncAt()}\n\n" +
            "--- Recent log ---\n${config.getLog()}"
    }

    private fun shareLog() {
        val logContent = config.getLog()
        val logFile = File(cacheDir, "health_companion_log.txt")
        logFile.writeText(logContent)
        val uri = FileProvider.getUriForFile(
            this,
            "${packageName}.fileprovider",
            logFile,
        )
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_STREAM, uri)
            putExtra(Intent.EXTRA_SUBJECT, "Health Companion Sync Log")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        startActivity(Intent.createChooser(intent, "Share log via..."))
    }
}
