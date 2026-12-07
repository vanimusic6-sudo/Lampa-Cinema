package com.example.model

import java.net.URI
import java.util.Locale

/**
 * Strict, unified URL and host security policy replacing legacy CinemaHostPolicy.java.
 * - Rejects credentials in URLs, traversal sequences, control chars, and oversized payloads.
 * - Enforces HTTPS for public hosts.
 * - Permits HTTP strictly for loopback (127.0.0.1 / localhost / 10.0.2.2) or explicitly allowed RFC1918 LAN hosts (TorServer).
 */
object CinemaHostPolicy {

    private const val MAX_URL_LENGTH = 2048

    val tmdbMirrors = listOf(
        "https://apitmdb.cub.red",
        "https://tmdb.cub.red",
        "https://api.themoviedb.org"
    )

    val imageMirrors = listOf(
        "https://imagetmdb.com",
        "https://image.tmdb.org"
    )

    val pluginMirrors = listOf(
        "cub.red",
        "cub.watch",
        "lampa.mx",
        "bylampa.online",
        "github.io",
        "jsdelivr.net",
        "raw.githubusercontent.com"
    )

    fun isValidPluginOrStreamUrl(
        rawUrl: String,
        allowLanHttp: Boolean = false
    ): Boolean {
        val trimmed = rawUrl.trim()
        if (trimmed.isEmpty() || trimmed.length > MAX_URL_LENGTH) return false
        if (trimmed.any { it.code < 0x20 || it.code == 0x7f }) return false

        val lower = trimmed.lowercase(Locale.ROOT)
        if (lower.startsWith("javascript:") || lower.startsWith("data:") || lower.startsWith("vbscript:")) {
            return false
        }
        if (lower.contains("..") || lower.contains("%2e%2e") || lower.contains("\\")) {
            return false
        }

        val uri = runCatching { URI(trimmed) }.getOrNull() ?: return false
        val scheme = uri.scheme?.lowercase(Locale.ROOT) ?: return false
        val host = uri.host?.lowercase(Locale.ROOT) ?: return false

        if (!uri.userInfo.isNullOrEmpty()) return false
        if (host.isBlank()) return false

        return when (scheme) {
            "https" -> true
            "http" -> isLoopbackHost(host) || (allowLanHttp && isPrivateLanHost(host))
            "content" -> true // Android SAF document URIs selected explicitly by user
            else -> false
        }
    }

    fun isLoopbackHost(host: String): Boolean {
        val clean = host.lowercase(Locale.ROOT).trim()
        return clean == "localhost" || clean == "127.0.0.1" || clean == "10.0.2.2" || clean == "::1"
    }

    fun isPrivateLanHost(host: String): Boolean {
        val clean = host.lowercase(Locale.ROOT).trim()
        if (clean.endsWith(".local")) return true
        val parts = clean.split('.')
        if (parts.size != 4) return false
        val a = parts[0].toIntOrNull() ?: return false
        val b = parts[1].toIntOrNull() ?: return false
        val c = parts[2].toIntOrNull() ?: return false
        val d = parts[3].toIntOrNull() ?: return false
        if (a !in 0..255 || b !in 0..255 || c !in 0..255 || d !in 0..255) return false

        return a == 10 ||
            (a == 172 && b in 16..31) ||
            (a == 192 && b == 168)
    }

    fun rewriteImageUrl(rawUrl: String, preferredHost: String = "https://imagetmdb.com"): String {
        val trimmed = rawUrl.trim()
        if (trimmed.isEmpty()) return ""
        if (trimmed.startsWith("/")) {
            return "${preferredHost.trimEnd('/')}/t/p/w780$trimmed"
        }
        return if (trimmed.contains("image.tmdb.org") && preferredHost.contains("imagetmdb.com")) {
            trimmed.replace("https://image.tmdb.org", "https://imagetmdb.com")
        } else {
            trimmed
        }
    }

    fun candidatePluginUrls(originalUrl: String): List<String> {
        val trimmed = originalUrl.trim()
        if (trimmed.isEmpty()) return emptyList()
        val candidates = linkedSetOf(trimmed)
        if (trimmed.contains("lampa.mx")) {
            candidates.add(trimmed.replace("lampa.mx", "cub.red"))
        }
        if (trimmed.contains("cub.watch")) {
            candidates.add(trimmed.replace("cub.watch", "cub.red"))
        }
        return candidates.toList()
    }
}
