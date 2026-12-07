package com.example.data

import com.example.model.CastMember
import com.example.model.CinemaHostPolicy
import com.example.model.ContentRail
import com.example.model.Episode
import com.example.model.GenreFilter
import com.example.model.MediaItem
import com.example.model.MediaType
import com.example.model.PlaybackProgress
import com.example.model.RailStyle
import com.example.model.Season
import com.example.model.StreamSource
import org.json.JSONArray
import org.json.JSONObject

class CatalogRepository {

    private var cachedLiveItems: List<MediaItem> = emptyList()

    // Only actual remote metadata; never attach a demo video to a real film.
    suspend fun loadCatalog(preferredTmdbMirror: String, preferredImageMirror: String): List<MediaItem> {
        val endpoints = listOf(preferredTmdbMirror, "https://tmdb.cub.red").distinct().filter { it in approvedMirrors }
        for (host in endpoints) {
            val response = LampaNetworkClient.fetchText("${host.trimEnd('/')}/3/trending/all/week?language=ru-RU", timeoutMs = 6500L).getOrNull() ?: continue
            val items = parseTmdbTrending(response.body, preferredImageMirror)
            if (items.isNotEmpty()) { cachedLiveItems = items; return items }
        }
        return cachedLiveItems
    }

    private val approvedMirrors = setOf("https://apitmdb.cub.red", "https://tmdb.cub.red")

    suspend fun search(query: String, mirror: String, imageMirror: String): List<MediaItem> {
        if (query.trim().length < 2) return emptyList()
        val encoded = java.net.URLEncoder.encode(query.trim().take(150), "UTF-8")
        for (host in listOf(mirror, "https://tmdb.cub.red").distinct().filter { it in approvedMirrors }) {
            val response = LampaNetworkClient.fetchText("$host/3/search/multi?language=ru-RU&query=$encoded&include_adult=false", timeoutMs=6500L).getOrNull() ?: continue
            return parseTmdbTrending(response.body, imageMirror)
        }
        return emptyList()
    }

    suspend fun details(item: MediaItem, mirror: String, imageMirror: String): MediaItem {
        val id = item.id.substringAfterLast('_').toIntOrNull()?.takeIf { it > 0 } ?: return item
        val type = if (item.mediaType == MediaType.MOVIE) "movie" else "tv"
        for (host in listOf(mirror, "https://tmdb.cub.red").distinct().filter { it in approvedMirrors }) {
            val response = LampaNetworkClient.fetchText("$host/3/$type/$id?language=ru-RU&append_to_response=videos", timeoutMs=6500L).getOrNull() ?: continue
            val obj = runCatching { JSONObject(response.body) }.getOrNull() ?: continue
            if (obj.optInt("id") != id) continue
            val genres = obj.optJSONArray("genres")?.let { array -> (0 until array.length()).mapNotNull { array.optJSONObject(it)?.optString("name")?.takeIf(String::isNotBlank) } }.orEmpty()
            val videos = obj.optJSONObject("videos")?.optJSONArray("results") ?: JSONArray()
            val trailer = (0 until videos.length()).mapNotNull { videos.optJSONObject(it) }.filter { it.optString("site") == "YouTube" && it.optString("type") == "Trailer" && it.optString("key").matches(Regex("[A-Za-z0-9_-]{11}")) }.sortedByDescending { it.optBoolean("official") }.firstOrNull()
            val seasons = if(type == "tv") obj.optJSONArray("seasons")?.let { array -> (0 until minOf(array.length(), 60)).mapNotNull { i ->
                val season = array.optJSONObject(i) ?: return@mapNotNull null
                val number = season.optInt("season_number", -1).takeIf { it >= 0 } ?: return@mapNotNull null
                Season(number, season.optString("name").ifBlank { "Сезон $number" }, emptyList())
            }.distinctBy { it.seasonNumber }.sortedBy { it.seasonNumber } }.orEmpty() else emptyList()
            return item.copy(tagline = obj.optString("tagline").takeUnless { it == "null" }.orEmpty(), overview = obj.optString("overview").ifBlank { item.overview }, runtimeMinutes = obj.optInt("runtime", 0).coerceAtLeast(0), genres = genres.ifEmpty { item.genres }, seasons = seasons, trailerUrl = trailer?.let { "https://www.youtube.com/watch?v=" + it.optString("key") }.orEmpty())
        }
        return item
    }

    suspend fun season(item: MediaItem, number: Int, mirror: String, imageMirror: String): List<Episode> {
        if (item.mediaType == MediaType.MOVIE || number < 0 || item.seasons.none { it.seasonNumber == number }) return emptyList()
        val id = item.id.substringAfterLast('_').toIntOrNull()?.takeIf { it > 0 } ?: return emptyList()
        for (host in listOf(mirror, "https://tmdb.cub.red").distinct().filter { it in approvedMirrors }) {
            val response = LampaNetworkClient.fetchText("$host/3/tv/$id/season/$number?language=ru-RU", timeoutMs = 6500L).getOrNull() ?: continue
            val obj = runCatching { JSONObject(response.body) }.getOrNull() ?: continue
            if (obj.optInt("season_number", -1) != number) continue
            val array = obj.optJSONArray("episodes") ?: continue
            return (0 until minOf(array.length(), 500)).mapNotNull { index ->
                val ep = array.optJSONObject(index) ?: return@mapNotNull null
                val episodeNumber = ep.optInt("episode_number", 0).takeIf { it > 0 } ?: return@mapNotNull null
                Episode("${item.id}_${number}_$episodeNumber", number, episodeNumber, ep.optString("name").ifBlank { "Серия $episodeNumber" }, ep.optString("overview"), ep.optInt("runtime", 0).coerceAtLeast(0), metadataArt(ep.optString("still_path"), imageMirror), "")
            }.distinctBy { it.id }.sortedBy { it.episodeNumber }
        }
        return emptyList()
    }

    fun buildRails(
        catalog: List<MediaItem>,
        filter: GenreFilter,
        history: List<PlaybackProgress>
    ): List<ContentRail> {
        val filtered = filterCatalog(catalog, filter)
        val catalogById = catalog.associateBy { it.id }

        val continueItems = history.filter { it.positionMs > 0L && it.fraction < .95f }.mapNotNull { prog ->
            catalogById[prog.mediaId]
        }

        val topTen = filtered
            .sortedByDescending { it.rating }
            .take(10)
            .mapIndexed { idx, item -> item.copy(isTopTenRank = idx + 1) }

        val movies = filtered.filter { it.mediaType == MediaType.MOVIE }
        val series = filtered.filter { it.mediaType == MediaType.SERIES }
        val animeAndSciFi = filtered.filter {
            it.mediaType == MediaType.ANIME || it.genres.any { g -> g.contains("Фантаст", true) }
        }

        return buildList {
            if (continueItems.isNotEmpty() && filter == GenreFilter.ALL) {
                add(
                    ContentRail(
                        id = "continue",
                        title = "Продолжить просмотр",
                        subtitle = "",
                        style = RailStyle.CONTINUE_WATCHING,
                        items = continueItems
                    )
                )
            }
            if (topTen.isNotEmpty()) {
                add(
                    ContentRail(
                        id = "top_ten",
                        title = "Популярное",
                        subtitle = "По оценкам TMDB",
                        style = RailStyle.TOP_TEN,
                        items = topTen
                    )
                )
            }
            if (movies.isNotEmpty()) {
                add(
                    ContentRail(
                        id = "featured_movies",
                        title = "Фильмы",
                        subtitle = "",
                        style = RailStyle.WIDE_BACKDROP,
                        items = movies
                    )
                )
            }
            if (series.isNotEmpty()) {
                add(
                    ContentRail(
                        id = "top_series",
                        title = "Лучшие сериалы",
                        subtitle = "",
                        style = RailStyle.POSTER,
                        items = series
                    )
                )
            }
            if (animeAndSciFi.isNotEmpty()) {
                add(
                    ContentRail(
                        id = "scifi_anime",
                        title = "Фантастика и анимация",
                        subtitle = "Визуальные миры и мистика",
                        style = RailStyle.POSTER,
                        items = animeAndSciFi
                    )
                )
            }
        }
    }

    fun filterCatalog(catalog: List<MediaItem>, filter: GenreFilter): List<MediaItem> {
        return when (filter) {
            GenreFilter.ALL, GenreFilter.TRENDING -> catalog
            GenreFilter.MOVIES -> catalog.filter { it.mediaType == MediaType.MOVIE }
            GenreFilter.SERIES -> catalog.filter { it.mediaType == MediaType.SERIES }
            GenreFilter.ANIME -> catalog.filter { it.mediaType == MediaType.ANIME }
            GenreFilter.SCI_FI -> catalog.filter { it.genres.any { g -> g.contains("Фантаст", true) } }
            GenreFilter.THRILLER -> catalog.filter { it.genres.any { g -> g.contains("Триллер", true) || g.contains("Кибер", true) } }
            GenreFilter.DRAMA -> catalog.filter { it.genres.any { g -> g.contains("Драма", true) || g.contains("Приключ", true) } }
        }
    }

    private fun parseTmdbTrending(rawJson: String, imageMirror: String): List<MediaItem> {
        return runCatching {
            val root = JSONObject(rawJson)
            val results = root.optJSONArray("results") ?: JSONArray()
            buildList {
                for (i in 0 until minOf(results.length(), 18)) {
                    val obj = results.optJSONObject(i) ?: continue
                    val id = obj.optInt("id", 0)
                    if (id <= 0) continue
                    val mediaTypeStr = obj.optString("media_type")
                    if (mediaTypeStr !in setOf("movie", "tv") || obj.optBoolean("adult")) continue
                    val title = obj.optString("title").ifBlank { obj.optString("name") }.trim()
                    if (title.isBlank()) continue
                    val original = obj.optString("original_title").ifBlank { obj.optString("original_name") }
                    val overview = obj.optString("overview")
                    val date = obj.optString("release_date").ifBlank { obj.optString("first_air_date") }
                    val year = date.take(4).toIntOrNull() ?: 0
                    val vote = obj.optDouble("vote_average", 0.0).takeIf { it.isFinite() && it in 0.0..10.0 } ?: 0.0
                    val posterPath = obj.optString("poster_path").takeUnless { it == "null" }.orEmpty()
                    val backdropPath = obj.optString("backdrop_path").takeUnless { it == "null" }.orEmpty()
                    val isTv = mediaTypeStr == "tv"

                    add(
                        MediaItem(
                            id = "tmdb_${mediaTypeStr}_$id",
                            title = title,
                            originalTitle = original,
                            tagline = "",
                            overview = overview,
                            year = year,
                            rating = vote,
                            kpRating = 0.0,
                            runtimeMinutes = 0,
                            ageRating = "",
                            qualityBadge = "",
                            mediaType = if (isTv) if (obj.optString("original_language") == "ja" && genreNames(obj.optJSONArray("genre_ids")).contains("Анимация")) MediaType.ANIME else MediaType.SERIES else MediaType.MOVIE,
                            genres = genreNames(obj.optJSONArray("genre_ids")),
                            posterUrl = metadataArt(posterPath, imageMirror),
                            backdropUrl = metadataArt(backdropPath.ifBlank { posterPath }, imageMirror),
                            accentColorHex = 0xFFE7B98E
                        )
                    )
                }
            }
        }.getOrDefault(emptyList())
    }

    private fun metadataArt(path: String, mirror: String): String {
        if (!path.matches(Regex("/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)", RegexOption.IGNORE_CASE))) return ""
        val host = mirror.takeIf { it in CinemaHostPolicy.imageMirrors } ?: "https://image.tmdb.org"
        return "$host/t/p/w780$path"
    }

    private fun genreNames(ids: JSONArray?): List<String> {
        val names = mapOf(28 to "Боевик", 12 to "Приключения", 16 to "Анимация", 35 to "Комедия", 80 to "Криминал", 99 to "Документальный", 18 to "Драма", 10751 to "Семейный", 14 to "Фэнтези", 36 to "История", 27 to "Ужасы", 10402 to "Музыка", 9648 to "Детектив", 10749 to "Мелодрама", 878 to "Фантастика", 53 to "Триллер", 10765 to "Фантастика и фэнтези")
        return ids?.let { a -> (0 until a.length()).mapNotNull { names[a.optInt(it)] }.distinct() }.orEmpty()
    }
}
