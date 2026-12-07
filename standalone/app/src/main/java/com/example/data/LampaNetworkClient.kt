package com.example.data

import com.example.model.CinemaHostPolicy
import com.example.model.MirrorStatus
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.withContext
import okhttp3.ConnectionPool
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.util.concurrent.TimeUnit

data class NetworkFetchResult(
    val url: String,
    val body: String,
    val latencyMs: Long
)

object LampaNetworkClient {

    private val client: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectionPool(ConnectionPool(8, 5, TimeUnit.MINUTES))
            .connectTimeout(8, TimeUnit.SECONDS)
            .readTimeout(8, TimeUnit.SECONDS)
            .writeTimeout(8, TimeUnit.SECONDS)
            .followRedirects(false)
            .followSslRedirects(false)
            .retryOnConnectionFailure(true)
            .callTimeout(15, TimeUnit.SECONDS)
            .build()
    }

    suspend fun fetchText(
        url: String,
        timeoutMs: Long = 8000L,
        allowLanHttp: Boolean = false
    ): Result<NetworkFetchResult> = withContext(Dispatchers.IO) {
        if (!CinemaHostPolicy.isValidPluginOrStreamUrl(url, allowLanHttp = allowLanHttp)) {
            return@withContext Result.failure(SecurityException("Заблокирован небезопасный URL"))
        }

        val scopedClient = if (timeoutMs == 8000L) {
            client
        } else {
            client.newBuilder()
                .connectTimeout(timeoutMs, TimeUnit.MILLISECONDS)
                .readTimeout(timeoutMs, TimeUnit.MILLISECONDS)
                .build()
        }

        val request = Request.Builder()
            .url(url)
            .header("User-Agent", "LampaCinema/2.0 (Android; TV-Mobile)")
            .header("Accept", "application/json, text/javascript, application/javascript, */*;q=0.8")
            .build()

        val startNs = System.nanoTime()
        runCatching {
            scopedClient.newCall(request).execute().use { response ->
                val elapsedMs = ((System.nanoTime() - startNs) / 1_000_000L).coerceAtLeast(1L)
                if (!response.isSuccessful) {
                    throw IOException("HTTP ${response.code} (${response.message})")
                }
                val body = response.body ?: throw IOException("Пустой ответ")
                if (body.contentLength() > 2_000_000L) throw IOException("Ответ слишком большой")
                val bytes = body.byteStream().use { input ->
                    val out = java.io.ByteArrayOutputStream()
                    val chunk = ByteArray(8192)
                    while (true) {
                        val n = input.read(chunk)
                        if (n < 0) break
                        if (out.size() + n > 2_000_000) throw IOException("Ответ слишком большой")
                        out.write(chunk, 0, n)
                    }
                    out.toByteArray()
                }
                val text = bytes.toString(Charsets.UTF_8)
                NetworkFetchResult(url = url, body = text, latencyMs = elapsedMs)
            }
        }
    }

    suspend fun fetchWithMirrorFailover(
        candidateUrls: List<String>,
        timeoutMs: Long = 8000L,
        allowLanHttp: Boolean = false
    ): Result<NetworkFetchResult> {
        var lastError: Throwable = IOException("Нет доступных зеркал")
        for (url in candidateUrls) {
            val result = fetchText(url, timeoutMs = timeoutMs, allowLanHttp = allowLanHttp)
            if (result.isSuccess) return result
            lastError = result.exceptionOrNull() ?: lastError
        }
        return Result.failure(lastError)
    }

    suspend fun benchmarkMirrors(): List<MirrorStatus> = coroutineScope {
        val targets = listOf(
            "https://apitmdb.cub.red" to "CUB TMDB Proxy",
            "https://tmdb.cub.red" to "CUB TMDB Alt",
            "https://imagetmdb.com" to "ImageTMDB CDN",
            "https://api.themoviedb.org" to "TMDB Official"
        )
        targets.map { (host, label) ->
            async(Dispatchers.IO) {
                val startNs = System.nanoTime()
                val ok = runCatching {
                    val req = Request.Builder().url(host).head().build()
                    client.newCall(req).execute().use { it.code < 500 }
                }.getOrDefault(false)
                val latency = if (ok) ((System.nanoTime() - startNs) / 1_000_000L).coerceAtLeast(1L) else -1L
                MirrorStatus(host = host, label = label, latencyMs = latency, isHealthy = ok)
            }
        }.awaitAll()
    }
}
