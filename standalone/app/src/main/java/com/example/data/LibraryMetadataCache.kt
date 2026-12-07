package com.example.data

import android.content.Context
import com.example.model.MediaItem
import com.example.model.MediaType
import com.example.model.Season
import org.json.JSONArray
import org.json.JSONObject

/** Bounded local metadata snapshot for offline history and bookmarks.
 * Never stores media URLs, provider credentials or executable content.
 */
internal class LibraryMetadataCache(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("cinema_library_metadata_v1", Context.MODE_PRIVATE)

    private fun art(value: String): String {
        val uri = runCatching { java.net.URI(value) }.getOrNull() ?: return ""
        return value.takeIf {
            uri.scheme == "https" && uri.host in setOf("image.tmdb.org", "imagetmdb.com") &&
                uri.userInfo == null && uri.query == null && uri.fragment == null &&
                uri.port in setOf(-1, 443) &&
                uri.path.matches(Regex("/t/p/(w[0-9]+|original)/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)", RegexOption.IGNORE_CASE))
        }.orEmpty()
    }

    @Synchronized
    fun save(item: MediaItem) {
        if (!item.id.matches(Regex("tmdb_(movie|tv)_[1-9][0-9]{0,9}"))) return
        val row = JSONObject()
            .put("id", item.id)
            .put("title", item.title.take(300))
            .put("original", item.originalTitle.take(300))
            .put("overview", item.overview.take(4000))
            .put("year", item.year)
            .put("rating", item.rating.takeIf { it.isFinite() } ?: 0.0)
            .put("type", item.mediaType.name)
            .put("poster", art(item.posterUrl))
            .put("backdrop", art(item.backdropUrl))
            .put("genres", JSONArray(item.genres.take(25).map { it.take(100) }))
            .put("seasons", JSONArray(item.seasons.map { it.seasonNumber }.distinct().take(60)))
            .put("updated", System.currentTimeMillis())
        val older = rows().filter { it.optString("id") != item.id }
            .sortedByDescending { it.optLong("updated") }
        val snapshot = JSONArray(listOf(row) + older.take(MAX_ITEMS - 1))
        prefs.edit().putString("items", snapshot.toString()).apply()
    }

    @Synchronized
    fun read(): List<MediaItem> = rows().mapNotNull { row ->
        runCatching {
            val id = row.getString("id")
            require(id.matches(Regex("tmdb_(movie|tv)_[1-9][0-9]{0,9}")))
            val genres = row.optJSONArray("genres") ?: JSONArray()
            val seasons = row.optJSONArray("seasons") ?: JSONArray()
            MediaItem(
                id = id, title = row.getString("title"), originalTitle = row.optString("original"),
                tagline = "", overview = row.optString("overview"), year = row.optInt("year"),
                rating = row.optDouble("rating", 0.0).takeIf { it.isFinite() && it in 0.0..10.0 } ?: 0.0,
                kpRating = 0.0, runtimeMinutes = 0, ageRating = "", qualityBadge = "",
                mediaType = MediaType.valueOf(row.getString("type")),
                genres = (0 until minOf(genres.length(), 25)).map { genres.optString(it) },
                posterUrl = art(row.optString("poster")), backdropUrl = art(row.optString("backdrop")),
                accentColorHex = 0xFFE7B98E,
                seasons = (0 until minOf(seasons.length(), 60)).mapNotNull {
                    seasons.optInt(it, -1).takeIf { n -> n in 0..500 }?.let { n -> Season(n, "Сезон $n", emptyList()) }
                }.distinctBy { it.seasonNumber }.sortedBy { it.seasonNumber }
            )
        }.getOrNull()
    }

    private fun rows(): List<JSONObject> {
        val raw = prefs.getString("items", null) ?: return emptyList()
        if (raw.length > 4_000_000) return emptyList()
        val array = runCatching { JSONArray(raw) }.getOrNull() ?: return emptyList()
        return (0 until minOf(array.length(), MAX_ITEMS)).mapNotNull { array.optJSONObject(it) }
    }

    private companion object { const val MAX_ITEMS = 300 }
}
