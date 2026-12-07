package com.example.data

import android.text.Html
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.URI
import java.net.URLDecoder
import java.util.Locale

/** Resolves only media explicitly advertised by a public provider for playback.
 * Never runs scripts, sends account credentials, or bypasses provider restrictions.
 * A provider page is not a playable media URI.
 */
data class NativeTrailerStream(val url: String, val provider: String, val height: Int)

object NativeTrailerResolver {
    private val quality = mapOf("mobile" to 144, "lowest" to 240, "low" to 360, "sd" to 480,
        "hd" to 720, "full" to 1080, "fullhd" to 1080, "quad" to 1440, "ultra" to 2160)

    private fun hostMatches(host: String, root: String): Boolean = host == root || host.endsWith(".$root")
    internal fun validMedia(url: String, provider: String): Boolean {
        if (!CapsuleOnline.isHttpsStream(url)) return false
        val uri = runCatching { URI(url) }.getOrNull() ?: return false
        val host = uri.host?.lowercase(Locale.ROOT) ?: return false
        val path = uri.path.orEmpty()
        if (path.isBlank() || path == "/" || path.contains("..")) return false
        if (path.matches(Regex("/(?:video(?:embed)?|video/watch)/[^/]+/?", RegexOption.IGNORE_CASE))) return false
        if (path.endsWith(".mpd", true) || path.endsWith(".html", true) || path.endsWith(".js", true)) return false
        return when (provider) {
            "OK.ru" -> hostMatches(host, "mycdn.me") || hostMatches(host, "okcdn.ru")
            "Дзен" -> hostMatches(host, "yandex.net") || hostMatches(host, "strm.yandex.ru") ||
                hostMatches(host, "dzeninfra.ru")
            else -> false
        }
    }
    private fun json(raw: String): JSONObject? = runCatching { JSONObject(raw) }.getOrNull()
    private fun decoded(raw: String): String = Html.fromHtml(raw, Html.FROM_HTML_MODE_LEGACY).toString()
    private fun obj(value: Any?): JSONObject? = when(value) {
        is JSONObject -> value
        is String -> json(value)
        else -> null
    }
    private fun height(label: String): Int = quality[label.lowercase(Locale.ROOT)] ?:
        Regex("(?:144|240|360|480|720|1080|1440|2160)").find(label)?.value?.toIntOrNull() ?: 0

    private fun pick(provider: String, direct: List<Pair<String, Int>>, hls: String = ""): NativeTrailerStream? {
        val streams = direct.filter { validMedia(it.first, provider) }.distinctBy { it.first }
        val chosen = streams.filter { it.second in 1..1080 }.maxByOrNull { it.second }
            ?: streams.firstOrNull { it.second == 0 }
            ?: streams.minByOrNull { it.second }
        return chosen?.let { NativeTrailerStream(it.first,provider,it.second) }
            ?: hls.takeIf { validMedia(it,provider) }?.let { NativeTrailerStream(it,provider,0) }
    }

    internal fun parseOkMetadata(metadata: JSONObject): NativeTrailerStream? {
        if (metadata.optBoolean("blocked") || metadata.optBoolean("isExternalPlayer") ||
            metadata.optBoolean("drm") || metadata.optBoolean("isPrivate")) return null
        val videos = metadata.optJSONArray("videos") ?: JSONArray()
        val direct = (0 until minOf(videos.length(), 32)).mapNotNull { i ->
            val row = videos.optJSONObject(i) ?: return@mapNotNull null
            row.optString("url") to height(row.optString("name"))
        }
        return pick("OK.ru", direct, metadata.optString("hlsManifestUrl").ifBlank { metadata.optString("ondemandHls") })
    }

    private suspend fun resolveOk(id: String): NativeTrailerStream? {
        val page = LampaNetworkClient.fetchText("https://ok.ru/videoembed/$id", timeoutMs=6500L).getOrNull()?.body ?: return null
        val pattern = Regex("""data-options\s*=\s*(["'])(.*?)\1""", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
        for (match in pattern.findAll(page).take(12)) {
            val attr = match.groupValues[2]
            if (attr.length > 500_000) continue
            val raw = decoded(attr)
            if (!raw.contains(id)) continue
            val player = json(raw) ?: continue
            if (player.optBoolean("isExternalPlayer") || player.optBoolean("blocked")) continue
            val flash = player.optJSONObject("flashvars") ?: continue
            val inline = obj(flash.opt("metadata"))
            if (inline != null) return parseOkMetadata(inline)
            val advertised = flash.optString("metadataUrl")
            if (advertised.isBlank() || advertised.length > 4096) continue
            val url = runCatching { URI("https://ok.ru/").resolve(URLDecoder.decode(advertised,"UTF-8")).toString() }.getOrNull() ?: continue
            val uri = runCatching { URI(url) }.getOrNull() ?: continue
            if (uri.scheme != "https" || uri.host !in setOf("ok.ru","www.ok.ru") || uri.userInfo != null || uri.fragment != null) continue
            val location = flash.optString("location").take(2048)
            val response = LampaNetworkClient.fetchText(url, timeoutMs=6500L, publicOkLocation=location).getOrNull()?.body ?: continue
            return json(response)?.let(::parseOkMetadata)
        }
        return null
    }

    private fun objectAt(raw: String, start: Int): String? {
        if (start !in raw.indices || raw[start] != '{') return null
        var depth = 0
        var quoted = false
        var escaped = false
        for (i in start until raw.length) {
            val c = raw[i]
            if (quoted) {
                if (escaped) escaped = false else if (c == '\\') escaped = true else if (c == '"') quoted = false
            } else when (c) {
                '"' -> quoted = true
                '{' -> depth++
                '}' -> { depth--; if (depth == 0) return raw.substring(start, i + 1) }
            }
        }
        return null
    }

    internal fun parseDzenVideo(video: JSONObject): NativeTrailerStream? {
        if (video.optBoolean("blocked") || video.optBoolean("drm") || video.optBoolean("isPrivate")) return null
        val array = video.optJSONArray("oneVideoStreams") ?: JSONArray()
        val direct = mutableListOf<Pair<String, Int>>()
        val hls = mutableListOf<String>()
        fun add(url: String, height: Int) {
            if (!validMedia(url, "Дзен")) return
            if (url.contains(".m3u8", true) || Regex("[?&]ct=8(?:&|$)").containsMatchIn(url)) hls += url
            else if (!Regex("[?&]ct=6(?:&|$)").containsMatchIn(url)) direct += url to height
        }
        for (i in 0 until minOf(array.length(), 32)) {
            val row = array.optJSONObject(i) ?: continue
            add(row.optString("url"),height(row.optString("type")))
        }
        val streams = video.optJSONArray("streams") ?: JSONArray()
        for (i in 0 until minOf(streams.length(),32)) add(streams.optString(i),0)
        return pick("Дзен",direct,hls.firstOrNull().orEmpty())
    }
    private suspend fun resolveDzen(id: String): NativeTrailerStream? {
        val raw = LampaNetworkClient.fetchText("https://dzen.ru/video/watch/$id",timeoutMs=6500L).getOrNull()?.body ?: return null
        val metadata = raw.indexOf("\"videoMetaResponse\"")
        if (metadata < 0) return null
        val marker = raw.lastIndexOf("var _params",metadata)
        if (marker < 0) return null
        val root = objectAt(raw,raw.indexOf('{',marker))?.let(::json) ?: return null
        val video = root.optJSONObject("ssrData")?.optJSONObject("videoMetaResponse")?.optJSONObject("video") ?: return null
        return parseDzenVideo(video)
    }

    suspend fun resolve(candidate: TrailerCandidate): NativeTrailerStream? = withContext(Dispatchers.Default) {
        // Accept only canonical provider pages produced by the search adapter.
        val ok = Regex("https://ok\\.ru/video/(-?\\d{1,20})").matchEntire(candidate.url)
        val dzen = Regex("https://dzen\\.ru/video/watch/([A-Za-z0-9_-]{1,100})").matchEntire(candidate.url)
        when {
            candidate.provider == "OK.ru" && ok != null -> resolveOk(ok.groupValues[1])
            candidate.provider == "Дзен" && dzen != null -> resolveDzen(dzen.groupValues[1])
            else -> null
        }
    }
}
