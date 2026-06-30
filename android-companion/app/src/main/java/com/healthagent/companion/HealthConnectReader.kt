package com.healthagent.companion

import android.content.Context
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

    suspend fun readLastHourRecords(): List<VitalRecord> {
        val end = Instant.now()
        val start = end.minus(1, ChronoUnit.HOURS)
        val records = mutableListOf<VitalRecord>()

        val hr = client.readRecords(
            ReadRecordsRequest(
                recordType = HeartRateRecord::class,
                timeRangeFilter = TimeRangeFilter.between(start, end),
            )
        )
        hr.records.forEach { record ->
            record.samples.forEachIndexed { index, sample ->
                records.add(
                    VitalRecord(
                        externalId = "hr-${record.metadata.id ?: record.startTime}-$index",
                        recordedAt = sample.time.toString(),
                        pulse = sample.beatsPerMinute.toLong(),
                    )
                )
            }
        }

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

        return records.sortedBy { it.recordedAt }
    }
}
