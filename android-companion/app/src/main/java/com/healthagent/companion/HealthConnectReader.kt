package com.healthagent.companion

import android.content.Context
import android.util.Log
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.records.BloodPressureRecord
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.OxygenSaturationRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.records.WeightRecord
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import java.time.Instant
import java.time.temporal.ChronoUnit

class HealthConnectReader(private val context: Context) {
    private val client = HealthConnectClient.getOrCreate(context)
    private val cfg = AppConfig(context)

    suspend fun readLastRecords(minutes: Long): List<VitalRecord> {
        val end = Instant.now()
        val start = end.minus(minutes, ChronoUnit.MINUTES)
        val records = mutableListOf<VitalRecord>()

        cfg.appendLog("--- Sync started (lookback: ${minutes}m) ---")

        // Each block reads independently — a denied permission on one type
        // won't crash the whole sync; it is skipped and logged.

        try {
            cfg.appendLog("Reading HeartRate...")
            val hr = client.readRecords(
                ReadRecordsRequest(
                    recordType = HeartRateRecord::class,
                    timeRangeFilter = TimeRangeFilter.between(start, end),
                )
            )
            var count = 0
            hr.records.forEach { record ->
                record.samples.forEachIndexed { index, sample ->
                    records.add(
                        VitalRecord(
                            externalId = "hr-${record.metadata.id ?: record.startTime}-$index",
                            recordedAt = sample.time.toString(),
                            pulse = sample.beatsPerMinute.toLong(),
                        )
                    )
                    count++
                }
            }
            cfg.appendLog("HeartRate: $count samples found")
        } catch (e: Exception) {
            Log.w(TAG, "HeartRate read skipped: ${e.message}")
            cfg.appendLog("HeartRate: SKIPPED - ${e.message}")
        }

        try {
            cfg.appendLog("Reading SpO2...")
            val spo2 = client.readRecords(
                ReadRecordsRequest(
                    recordType = OxygenSaturationRecord::class,
                    timeRangeFilter = TimeRangeFilter.between(start, end),
                )
            )
            spo2.records.forEach { record ->
                records.add(
                    VitalRecord(
                        externalId = "spo2-${record.metadata.id ?: record.time}",
                        recordedAt = record.time.toString(),
                        spo2Percent = record.percentage.value * 100.0,
                    )
                )
            }
            cfg.appendLog("SpO2: ${spo2.records.size} records found")
        } catch (e: Exception) {
            Log.w(TAG, "OxygenSaturation read skipped: ${e.message}")
            cfg.appendLog("SpO2: SKIPPED - ${e.message}")
        }

        try {
            cfg.appendLog("Reading Weight...")
            val weight = client.readRecords(
                ReadRecordsRequest(
                    recordType = WeightRecord::class,
                    timeRangeFilter = TimeRangeFilter.between(start, end),
                )
            )
            weight.records.forEach { record ->
                records.add(
                    VitalRecord(
                        externalId = "wt-${record.metadata.id ?: record.time}",
                        recordedAt = record.time.toString(),
                        weightKg = record.weight.inKilograms,
                    )
                )
            }
            cfg.appendLog("Weight: ${weight.records.size} records found")
        } catch (e: Exception) {
            Log.w(TAG, "Weight read skipped: ${e.message}")
            cfg.appendLog("Weight: SKIPPED - ${e.message}")
        }

        try {
            cfg.appendLog("Reading BloodPressure...")
            val bp = client.readRecords(
                ReadRecordsRequest(
                    recordType = BloodPressureRecord::class,
                    timeRangeFilter = TimeRangeFilter.between(start, end),
                )
            )
            bp.records.forEach { record ->
                records.add(
                    VitalRecord(
                        externalId = "bp-${record.metadata.id ?: record.time}",
                        recordedAt = record.time.toString(),
                        systolicBp = record.systolic.inMillimetersOfMercury.toLong(),
                        diastolicBp = record.diastolic.inMillimetersOfMercury.toLong(),
                    )
                )
            }
            cfg.appendLog("BloodPressure: ${bp.records.size} records found")
        } catch (e: Exception) {
            Log.w(TAG, "BloodPressure read skipped: ${e.message}")
            cfg.appendLog("BloodPressure: SKIPPED - ${e.message}")
        }

        try {
            cfg.appendLog("Reading Steps...")
            val steps = client.readRecords(
                ReadRecordsRequest(
                    recordType = StepsRecord::class,
                    timeRangeFilter = TimeRangeFilter.between(start, end),
                )
            )
            steps.records.forEach { record ->
                records.add(
                    VitalRecord(
                        externalId = "steps-${record.metadata.id}-${record.startTime}",
                        recordedAt = record.endTime.toString(),
                        steps = record.count,
                    )
                )
            }
            cfg.appendLog("Steps: ${steps.records.size} records found")
        } catch (e: Exception) {
            Log.w(TAG, "Steps read skipped: ${e.message}")
            cfg.appendLog("Steps: SKIPPED - ${e.message}")
        }

        cfg.appendLog("Total records collected: ${records.size}")
        return records.sortedBy { it.recordedAt }
    }

    companion object {
        private const val TAG = "HealthConnectReader"
    }
}
