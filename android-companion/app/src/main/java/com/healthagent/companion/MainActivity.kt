package com.healthagent.companion

import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.setPadding
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.BloodPressureRecord
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.OxygenSaturationRecord
import androidx.health.connect.client.records.WeightRecord
import androidx.lifecycle.lifecycleScope
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import kotlinx.coroutines.launch
import java.util.concurrent.TimeUnit

class MainActivity : ComponentActivity() {
    private lateinit var statusView: TextView
    private lateinit var webhookInput: EditText
    private lateinit var saveButton: Button
    private lateinit var grantPermissionsButton: Button
    private lateinit var config: AppConfig
    private val permissions = setOf(
        HealthPermission.getReadPermission(HeartRateRecord::class),
        HealthPermission.getReadPermission(OxygenSaturationRecord::class),
        HealthPermission.getReadPermission(WeightRecord::class),
        HealthPermission.getReadPermission(BloodPressureRecord::class),
    )

    private val requestPermissions =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) {
            setupHourlyWork()
            statusView.text = "Permissions granted. Hourly sync scheduled."
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        config = AppConfig(this)

        webhookInput = EditText(this).apply {
            hint = "Paste Discord webhook URL"
            setText(config.getDiscordWebhookUrl())
        }
        saveButton = Button(this).apply {
            text = "Save Webhook"
            setOnClickListener {
                config.setDiscordWebhookUrl(webhookInput.text?.toString() ?: "")
                statusView.text = "Webhook saved. Checking permissions..."
                lifecycleScope.launch { checkHealthConnectAndRequestPermissions() }
            }
        }
        grantPermissionsButton = Button(this).apply {
            text = "Grant Health Connect Permissions"
            setOnClickListener {
                lifecycleScope.launch { checkHealthConnectAndRequestPermissions(forceRequest = true) }
            }
        }
        statusView = TextView(this).apply {
            text = "Checking Health Connect permissions..."
            textSize = 16f
            setPadding(32)
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32)
            addView(webhookInput)
            addView(saveButton)
            addView(grantPermissionsButton)
            addView(statusView)
        }
        setContentView(root)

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
            statusView.text = "Set Discord webhook URL first, then tap Save Webhook."
            return
        }

        val client = HealthConnectClient.getOrCreate(this@MainActivity)
        val granted = client.permissionController.getGrantedPermissions()
        if (granted.containsAll(permissions)) {
            setupHourlyWork()
            statusView.text = "Permissions already granted. Hourly sync scheduled."
        } else if (forceRequest || granted.isNotEmpty() || config.getDiscordWebhookUrl().isNotBlank()) {
            statusView.text = "Opening Health Connect permission screen..."
            requestPermissions.launch(permissions)
        }
    }

    private fun setupHourlyWork() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request = PeriodicWorkRequestBuilder<HealthSyncWorker>(1, TimeUnit.HOURS)
            .setConstraints(constraints)
            .build()

        WorkManager.getInstance(this).enqueueUniquePeriodicWork(
            "health-connect-hourly-discord-sync",
            ExistingPeriodicWorkPolicy.UPDATE,
            request
        )
    }
}
