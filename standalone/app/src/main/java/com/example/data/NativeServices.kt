package com.example.data

import com.example.model.MediaItem
import com.example.model.Episode
import com.example.model.StreamSource
import com.example.model.MediaType

/** Native service boundary. Provider responses must be authorized and belong to the requested title. */
object CapsuleOnline {
    private val movieProviders = listOf("alloha", "hdrezka", "mirkinoz", "filmix")
    private val seriesProviders = listOf("alloha", "hdrezka", "vibix", "filmix")
    private fun normalized(s: String) = s.lowercase(java.util.Locale.ROOT).replace('ё','е').trim()
    private fun provider(s: String): String? {
        val text = normalized(s).replace(Regex("[\\s_.-]"), "")
        return when (text) {
            "alloha", "allohatv" -> "alloha"
            "hdrezka", "hdrezkatv", "rezkaprem", "rezkapremium" -> "hdrezka"
            "mirkino", "mirkinoz", "миркиноз", "миркино", "mirkino4k" -> "mirkinoz"
            "vibix", "vibixtv" -> "vibix"
            "filmix", "filmixtv", "fxapi" -> "filmix"
            else -> null
        }
    }
    private fun voiceRank(s: String, kidsMode: Boolean): Int? {
        val text = normalized(s)
        if (text.isBlank() || Regex("реклам|казино|casino|betting|ставки").containsMatchIn(text)) return null
        if (kidsMode && Regex("18\\s*\\+|кубик|kubik|гоблин|goblin").containsMatchIn(text)) return null
        return when {
            Regex("red[ ._-]*head[ ._-]*sound|\\brhs\\b|рхс").containsMatchIn(text) -> 0
            Regex("(?:rezka|резка).{0,20}18\\s*\\+").containsMatchIn(text) -> 6
            Regex("дубл|пифагор|невафильм|кинотеатральн").containsMatchIn(text) -> 1
            Regex("lost[ ._-]*film|лост[ ._-]*фильм").containsMatchIn(text) -> 2
            Regex("rezka|резка").containsMatchIn(text) -> 3
            Regex("tv[ ._-]*shows?|твшоу|тв шоу").containsMatchIn(text) -> 4
            Regex("кубик|kubik").containsMatchIn(text) -> 5
            else -> 7
        }
    }
    private fun qualityRank(s: String): Int = when {
        Regex("2160|4k|uhd", RegexOption.IGNORE_CASE).containsMatchIn(s) -> 2160
        Regex("1440|2k", RegexOption.IGNORE_CASE).containsMatchIn(s) -> 1440
        Regex("1080|fhd", RegexOption.IGNORE_CASE).containsMatchIn(s) -> 1080
        Regex("720", RegexOption.IGNORE_CASE).containsMatchIn(s) -> 720
        Regex("480", RegexOption.IGNORE_CASE).containsMatchIn(s) -> 480
        else -> 0
    }
    /** Ranking works on verified results belonging to the selected title. It never manufactures a stream. */
    fun choose(item: MediaItem, kidsMode: Boolean = false, maxHeight: Int = 2160): StreamSource? {
        val allowed = if (item.mediaType == MediaType.MOVIE) movieProviders else seriesProviders
        data class Ranked(val source: StreamSource, val voice: Int, val provider: Int, val quality: Int)
        return item.sources.mapNotNull { source ->
            val family = provider(source.providerPlugin) ?: return@mapNotNull null
            val familyRank = allowed.indexOf(family).takeIf { it >= 0 } ?: return@mapNotNull null
            val rank = voiceRank(source.voiceOver, kidsMode) ?: return@mapNotNull null
            val height = qualityRank(source.quality)
            if (!isHttpsStream(source.url) || height > maxHeight) null else Ranked(source, rank, familyRank, height)
        }.sortedWith(compareBy<Ranked> { it.voice }.thenByDescending { it.quality }.thenBy { it.provider }.thenBy { it.source.id }).firstOrNull()?.source
    }
    fun stream(item: MediaItem, source: StreamSource?, episode: Episode?): String? {
        if (episode != null && item.seasons.none { season -> season.episodes.any { it == episode } }) return null
        if (source != null && source !in item.sources) return null
        val url = if (episode != null) episode.streamUrl else (source ?: choose(item))?.url
        return url?.takeIf { isHttpsStream(it) }
    }
    fun isHttpsStream(value: String): Boolean = runCatching {
        val uri = java.net.URI(value)
        val host = uri.host?.lowercase(java.util.Locale.ROOT).orEmpty()
        uri.scheme.equals("https", true) && host.isNotBlank() && uri.userInfo == null && uri.fragment == null && uri.port in setOf(-1,443) && value.length <= 8192 && !host.endsWith(".local") && !host.endsWith(".localhost") && host != "localhost" && !host.contains(':') && !host.matches(Regex("[0-9.]+"))
    }.getOrDefault(false)
}

object CapsuleTrailer {
    fun officialUrl(item: MediaItem): String? = item.trailerUrl.takeIf { it.matches(Regex("https://www\\.youtube\\.com/watch\\?v=[A-Za-z0-9_-]{11}")) }
}

object SkazAccount {
    const val ACCOUNT_URL = "https://skaz.tv/lk/"
    const val DEVICE_BOT_URL = "https://t.me/skaztv_bot"
    // An external login is not proof of an authorized device session. No tokens are inferred or collected.
}
