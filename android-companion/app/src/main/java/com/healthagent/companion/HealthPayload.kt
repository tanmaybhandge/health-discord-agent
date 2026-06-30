package com.healthagent.companion

import kotlinx.serialization.Serializable

@Serializable
data class HealthConnectExport(
    val exportedAt: String,
    val source: String = "health_connect",
    val device: String = "Galaxy Watch4 Classic LTE",
    val records: List<VitalRecord>,
)

@Serializable
data class VitalRecord(
    val externalId: String,
    val recordedAt: String,
    val pulse: Long? = null,
    val systolicBp: Long? = null,
    val diastolicBp: Long? = null,
    val weightKg: Double? = null,
    val spo2Percent: Double? = null,
    val steps: Long? = null,
)
