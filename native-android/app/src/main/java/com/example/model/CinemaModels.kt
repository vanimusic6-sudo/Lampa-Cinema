package com.example.model

enum class MediaType {
    MOVIE,
    SERIES,
    ANIME
}

enum class RailStyle {
    POSTER,
    TOP_TEN,
    CONTINUE_WATCHING,
    WIDE_BACKDROP
}

enum class GenreFilter(val label: String) {
    ALL("Все"),
    TRENDING("В тренде"),
    MOVIES("Фильмы"),
    SERIES("Сериалы"),
    ANIME("Аниме"),
    SCI_FI("Фантастика"),
    THRILLER("Триллеры"),
    DRAMA("Драмы")
}

data class Episode(
    val id: String,
    val seasonNumber: Int,
    val episodeNumber: Int,
    val title: String,
    val overview: String,
    val durationMinutes: Int,
    val stillUrl: String,
    val streamUrl: String
)

data class Season(
    val seasonNumber: Int,
    val title: String,
    val episodes: List<Episode>
)

data class CastMember(
    val id: String,
    val name: String,
    val role: String,
    val avatarColorHex: Long
)

data class StreamSource(
    val id: String,
    val title: String,
    val voiceOver: String,
    val quality: String,
    val url: String,
    val providerPlugin: String,
    val isHls: Boolean = false
)

data class MediaItem(
    val id: String,
    val title: String,
    val originalTitle: String,
    val tagline: String,
    val overview: String,
    val year: Int,
    val rating: Double,
    val kpRating: Double,
    val runtimeMinutes: Int,
    val ageRating: String,
    val qualityBadge: String,
    val mediaType: MediaType,
    val genres: List<String>,
    val posterUrl: String,
    val backdropUrl: String,
    val accentColorHex: Long,
    val isTopTenRank: Int? = null,
    val seasons: List<Season> = emptyList(),
    val cast: List<CastMember> = emptyList(),
    val sources: List<StreamSource> = emptyList(),
    val trailerUrl: String = "",
    val engineMeta: String = ""
)

data class ContentRail(
    val id: String,
    val title: String,
    val subtitle: String = "",
    val style: RailStyle = RailStyle.POSTER,
    val items: List<MediaItem>
)

data class PlaybackProgress(
    val mediaId: String,
    val positionMs: Long,
    val durationMs: Long,
    val seasonNumber: Int = 1,
    val episodeNumber: Int = 1,
    val updatedAtMs: Long = System.currentTimeMillis(),
    val engineFraction: Float? = null,
    val engineLabel: String = ""
) {
    val fraction: Float
        get() = engineFraction?.coerceIn(0f,1f) ?: if (durationMs > 0L) (positionMs.toFloat() / durationMs.toFloat()).coerceIn(0f, 1f) else 0f
}

data class MirrorStatus(
    val host: String,
    val label: String,
    val latencyMs: Long,
    val isHealthy: Boolean
)
