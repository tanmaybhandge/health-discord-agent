package com.healthagent.companion

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

@Serializable
data class BackendBatchPayload(
    val records: List<BackendVitalRecord>,
)

@Serializable
data class BackendVitalRecord(
    @SerialName("external_id") val externalId: String,
    @SerialName("recorded_at") val recordedAt: String,
    val pulse: Long? = null,
    @SerialName("systolic_bp") val systolicBp: Long? = null,
    @SerialName("diastolic_bp") val diastolicBp: Long? = null,
    @SerialName("weight_kg") val weightKg: Double? = null,
    val spo2: Int? = null,
    val steps: Long? = null,
    val source: String = "health_connect",
    val device: String = "Galaxy Watch4 Classic LTE",
)

class BackendUploader {
    private val client = OkHttpClient()

    fun uploadBatch(baseUrl: String, apiKey: String, records: List<VitalRecord>): Boolean {
        if (baseUrl.isBlank() || apiKey.isBlank()) return false

        val payload = BackendBatchPayload(
            records = records.map {
                BackendVitalRecord(
                    externalId = it.externalId,
                    recordedAt = it.recordedAt,
                    pulse = it.pulse,
                    systolicBp = it.systolicBp,
                    diastolicBp = it.diastolicBp,
                    weightKg = it.weightKg,
                    spo2 = it.spo2Percent?.toInt(),
                    steps = it.steps,
                )
            }
        )

        val body = Json.encodeToString(payload).toRequestBody("application/json".toMediaType())
        val req = Request.Builder()
            .url("$baseUrl/integrations/health-connect/vitals/batch")
            .addHeader("X-API-Key", apiKey)
            .post(body)
            .build()

        client.newCall(req).execute().use { res ->
            return res.isSuccessful
        }
    }
}
