package com.example.data

import com.example.model.CinemaHostPolicy
import com.example.model.MirrorStatus
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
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
        allowLanHttp: Boolean = false,
        tmdbBearer: String? = null
    ): Result<NetworkFetchResult> {
        if (!CinemaHostPolicy.isValidPluginOrStreamUrl(url, allowLanHttp = allowLanHttp)) {
            return Result.failure(SecurityException("Заблокирован небезопасный URL"))
        }
        val timeout = timeoutMs.coerceIn(1000L, 20_000L)
        val scopedClient = client.newBuilder()
            .connectTimeout(timeout, TimeUnit.MILLISECONDS)
            .readTimeout(timeout, TimeUnit.MILLISECONDS)
            .callTimeout(timeout, TimeUnit.MILLISECONDS)
            .build()
        val request = try {
            Request.Builder().url(url)
                .header("User-Agent", "LampaCinema/2.0 (Android; TV-Mobile)")
                .header("Accept", "application/json, text/javascript, application/javascript, */*;q=0.8")
                .apply {
                    if (tmdbBearer != null) {
                        val target = java.net.URI(url)
                        require(target.scheme == "https" && target.host == "api.themoviedb.org" && target.port in setOf(-1,443))
                        header("Authorization", "Bearer $tmdbBearer")
                    }
                }
                .build()
        } catch (_: IllegalArgumentException) {
            return Result.failure(IOException("Недопустимый сетевой адрес"))
        }
        val startNs = System.nanoTime()
        return kotlinx.coroutines.suspendCancellableCoroutine { continuation ->
            val call = scopedClient.newCall(request)
            continuation.invokeOnCancellation { call.cancel() }
            call.enqueue(object : okhttp3.Callback {
                override fun onFailure(call: okhttp3.Call, e: IOException) {
                    continuation.resumeWith(Result.success(Result.failure(IOException("Сетевой запрос не выполнен"))))
                }
                override fun onResponse(call: okhttp3.Call, response: okhttp3.Response) {
                    val result = try {
                        response.use {
                            if (!it.isSuccessful) throw IOException("HTTP ${it.code}")
                            val body = it.body ?: throw IOException("Пустой ответ")
                            if (body.contentLength() > MAX_BODY_BYTES) throw IOException("Ответ слишком большой")
                            val source = body.source()
                            if (source.request(MAX_BODY_BYTES + 1L)) throw IOException("Ответ слишком большой")
                            val elapsed = ((System.nanoTime() - startNs) / 1_000_000L).coerceAtLeast(1L)
                            Result.success(NetworkFetchResult(url, source.readUtf8(), elapsed))
                        }
                    } catch (e: IOException) {
                        Result.failure(e)
                    } catch (_: RuntimeException) {
                        Result.failure(IOException("Некорректный ответ сервера"))
                    }
                    continuation.resumeWith(Result.success(result))
                }
            })
        }
    }

    private const val MAX_BODY_BYTES = 2_000_000L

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
        val targets = listOf("https://tmdb.cub.red/?sort=now_playing&email=" to "Каталог CUB", "https://skaz.tv/onlines.js" to "Сервис Skaz")
        targets.map { (host, label) ->
            async(Dispatchers.IO) {
                val startNs = System.nanoTime()
                val ok = runCatching {
                    val req = Request.Builder().url(host).get().build()
                    client.newCall(req).execute().use { it.isSuccessful }
                }.getOrDefault(false)
                val latency = if (ok) ((System.nanoTime() - startNs) / 1_000_000L).coerceAtLeast(1L) else -1L
                MirrorStatus(host = host, label = label, latencyMs = latency, isHealthy = ok)
            }
        }.awaitAll()
    }
}
