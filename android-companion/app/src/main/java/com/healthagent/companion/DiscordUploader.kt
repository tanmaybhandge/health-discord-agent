package com.healthagent.companion

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File

class DiscordUploader {
    private val client = OkHttpClient()

    fun uploadFile(webhookUrl: String, file: File, message: String): Boolean {
        if (webhookUrl.isBlank()) return false

        val body = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart("content", message)
            .addFormDataPart(
                "file",
                file.name,
                file.asRequestBody("application/json".toMediaType())
            )
            .build()

        val request = Request.Builder()
            .url(webhookUrl)
            .post(body)
            .build()

        client.newCall(request).execute().use { response ->
            return response.isSuccessful
        }
    }
}
