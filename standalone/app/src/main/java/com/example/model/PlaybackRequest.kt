package com.example.model

import java.net.URI

enum class PlaybackOrigin { FILM, EPISODE, TRAILER, LOCAL_FILE }

/** A single request contract for all playback entry points. Web pages are never playback requests. */
data class PlaybackRequest(
    val mediaId: String,
    val title: String,
    val subtitle: String,
    val url: String,
    val voice: String,
    val quality: String,
    val origin: PlaybackOrigin,
    val season: Int = 1,
    val episode: Int = 1,
    val resumePositionMs: Long = 0
) {
    val persistProgress: Boolean get() = origin == PlaybackOrigin.FILM || origin == PlaybackOrigin.EPISODE

    fun isValid(): Boolean {
        if (mediaId.isBlank() || title.isBlank() || url.length !in 1..8192 ||
            url.any { it.isISOControl() } || resumePositionMs < 0 || season < 0 || episode < 1) return false
        val uri = runCatching { URI(url) }.getOrNull() ?: return false
        if (origin == PlaybackOrigin.LOCAL_FILE) return uri.scheme == "content" && !uri.authority.isNullOrBlank()
        val host = uri.host?.lowercase(java.util.Locale.ROOT).orEmpty()
        if (uri.scheme != "https" || host.isBlank() || uri.userInfo != null || uri.fragment != null ||
            uri.port !in setOf(-1,443) || host == "localhost" || host.endsWith(".local") ||
            host.endsWith(".localhost") || host.contains(':') || host.matches(Regex("[0-9.]+"))) return false
        val path = uri.path.orEmpty()
        if (path.isBlank() || path == "/" || path.endsWith(".html",true) || path.endsWith(".js",true)) return false
        if (origin == PlaybackOrigin.TRAILER && (host == "youtube.com" || host.endsWith(".youtube.com") ||
            host == "youtu.be" || host == "ok.ru" || host == "dzen.ru")) return false
        return true
    }
}
