package com.example.data

import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.selects.select
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.io.IOException

/** Public routes from the original Lampa manifest. No personal account credentials are forwarded. */
internal object CubPublicClient {
    private val mirrors = listOf("cub.red", "cub.best", "cub.black", "durex.monster", "cubnotrip.top")
    @Volatile private var active = mirrors.first()
    private val slots = kotlinx.coroutines.sync.Semaphore(4)

    suspend fun catalogue(path: String, timeoutMs: Long = 6500L): Result<NetworkFetchResult> {
        val route = path.removePrefix("/")
        val query = route + (if ('?' in route) "&" else "?") + "email="
        return fetch(timeoutMs, { host -> "https://tmdb.$host/$query" }) { json ->
            json.optJSONArray("results") != null && json.optBoolean("success", true)
        }
    }

    suspend fun comments(kind: String, id: Int, page: Int): Result<NetworkFetchResult> {
        require(kind in setOf("movie", "tv") && id > 0 && page > 0)
        return fetch(6500L, { host -> "https://$host/api/discuss/get/${kind}_$id/$page/ru" }) { json ->
            json.optJSONArray("results") != null && json.optBoolean("success", true)
        }
    }

    private suspend fun fetch(timeoutMs: Long, url: (String) -> String, valid: (JSONObject) -> Boolean): Result<NetworkFetchResult> = coroutineScope {
        suspend fun attempt(host: String): Pair<String, NetworkFetchResult>? {
            val response = withTimeoutOrNull(timeoutMs.coerceIn(2000L, 8000L)) {
                slots.withPermit { LampaNetworkClient.fetchText(url(host), timeoutMs=timeoutMs.coerceIn(2000L, 4000L)).getOrNull() }
            } ?: return null
            currentCoroutineContext().ensureActive()
            return if (runCatching { valid(JSONObject(response.body)) }.getOrDefault(false)) host to response else null
        }
        val preferred = active
        val first = attempt(preferred)
        if (first != null) return@coroutineScope Result.success(first.second)
        // Race the remaining allowlisted mirrors only after the current mirror fails.
        val pending = mirrors.filter { it != preferred }.map { host -> async { attempt(host) } }.toMutableList()
        try {
            while (pending.isNotEmpty()) {
                val (task, found) = select<Pair<kotlinx.coroutines.Deferred<Pair<String, NetworkFetchResult>?>, Pair<String, NetworkFetchResult>?>> {
                    pending.forEach { task -> task.onAwait { task to it } }
                }
                pending.remove(task)
                if (found != null) {
                    active = found.first
                    return@coroutineScope Result.success(found.second)
                }
            }
            Result.failure(IOException("Нет доступного публичного зеркала CUB"))
        } finally {
            pending.forEach { it.cancel() }
        }
    }
}
