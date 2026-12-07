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
import android.content.Context
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import org.json.JSONArray
import org.json.JSONObject

class CatalogRepository(context: Context?=null) {
    private val cache=context?.applicationContext?.getSharedPreferences("cinema_catalog_v2",Context.MODE_PRIVATE)
    private var cachedLiveItems:List<MediaItem> = emptyList()
    // Public catalogue mirrors from the original Lampa manifest; no account credentials are sent.
    private val cubMirrors = listOf("cub.best", "cub.black", "durex.monster", "cubnotrip.top", "cub.red")
    @Volatile private var activeCub = cubMirrors.first()
    private suspend fun fetchCub(path: String, timeoutMs: Long = 6500L): Result<NetworkFetchResult> {
        val route = path.removePrefix("/")
        val query = route + (if ('?' in route) "&" else "?") + "email="
        val hosts = (listOf(activeCub) + cubMirrors).distinct()
        var failure: Throwable = java.io.IOException("Каталог CUB недоступен")
        val deadline = android.os.SystemClock.elapsedRealtime() + timeoutMs.coerceIn(4000L, 12000L)
        for (host in hosts) {
            currentCoroutineContext().ensureActive()
            val remaining = deadline - android.os.SystemClock.elapsedRealtime()
            if (remaining < 1000L) break
            val result = LampaNetworkClient.fetchText("https://tmdb.$host/$query", timeoutMs=remaining.coerceAtMost(2500L))
            val response = result.getOrNull()
            if (response != null && runCatching {
                val json = JSONObject(response.body)
                json.optJSONArray("results") != null && json.optBoolean("success", true)
            }.getOrDefault(false)) {
                activeCub = host
                return result
            }
            failure = result.exceptionOrNull() ?: java.io.IOException("Некорректный ответ CUB")
        }
        return Result.failure(failure)
    }
    private val direct="https://api.themoviedb.org"
    private fun encode(value:String)=java.net.URLEncoder.encode(value,"UTF-8")
    private data class Feed(val path:String,val type:String?=null)
    private val feeds=listOf(Feed("?sort=now_playing"),Feed("?sort=latest"),Feed("top/hundred/movie","movie"),Feed("top/hundred/tv","tv"))
    private suspend fun fetchTmdb(path: String, key: String, timeoutMs: Long = 6500L): Result<NetworkFetchResult> {
        val credential = key.trim().removePrefix("Bearer ").trim()
        if (credential.isEmpty()) return Result.failure(IllegalStateException("TMDB: не задан ключ"))
        val url = "$direct/3/$path"
        return if (credential.matches(Regex("[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+"))) {
            LampaNetworkClient.fetchText(url, timeoutMs=timeoutMs, tmdbBearer=credential)
        } else if (credential.matches(Regex("[A-Fa-f0-9]{32}"))) {
            LampaNetworkClient.fetchText(url + (if ('?' in url) "&" else "?") + "api_key=" + encode(credential), timeoutMs=timeoutMs)
        } else Result.failure(IllegalArgumentException("TMDB: неверный формат ключа"))
    }

    suspend fun checkTmdb(key: String): String {
        if (key.isBlank()) return "TMDB: не задан API-ключ или Read Access Token"
        val result = fetchTmdb("configuration", key)
        return if (result.isSuccess && runCatching { JSONObject(result.getOrThrow().body).optJSONObject("images") != null }.getOrDefault(false)) "TMDB: подключение подтверждено"
        else "TMDB: " + (result.exceptionOrNull()?.message?.removePrefix("TMDB: ") ?: "нет подключения")
    }

    suspend fun loadCatalog(preferredTmdbMirror:String,preferredImageMirror:String,apiKey:String="",onPartial:(List<MediaItem>)->Unit={}):List<MediaItem> = coroutineScope {
        fun saved(feed:Feed)=parseTmdbTrending((cache?.getString(feed.path,null) ?: cache?.getString(feed.path+(if ('?' in feed.path) "&" else "?")+"email=","")).orEmpty(),preferredImageMirror,feed.type)
        val old=feeds.flatMap(::saved).distinctBy{it.id}
        if(old.isNotEmpty())onPartial(old)
        val requests=feeds.map{feed->async {
            val response=fetchCub(feed.path,timeoutMs=8500L).getOrNull()
            val parsed=response?.let{parseTmdbTrending(it.body,preferredImageMirror,feed.type)}.orEmpty()
            currentCoroutineContext().ensureActive()
            if(response!=null&&parsed.isNotEmpty())cache?.edit()?.putString(feed.path,response.body)?.apply()
            parsed.ifEmpty{saved(feed)}
        }}
        val tmdb=if(apiKey.isNotBlank())async{
            listOf("movie","tv").map{type->async{
                fetchTmdb("trending/$type/week?language=ru-RU",apiKey,8500L).getOrNull()?.let{parseTmdbTrending(it.body,preferredImageMirror,type)}.orEmpty()
            }}.awaitAll().flatten()
        }else null
        val pending=requests.toMutableList()
        val live=linkedMapOf<String,MediaItem>()
        while(pending.isNotEmpty()){
            val completed=kotlinx.coroutines.selects.select<Pair<kotlinx.coroutines.Deferred<List<MediaItem>>,List<MediaItem>>> {
                pending.forEach { task -> task.onAwait { task to it } }
            }
            pending.remove(completed.first)
            completed.second.forEach{live.putIfAbsent(it.id,it)}
            if(live.isNotEmpty())onPartial((live.values+old).distinctBy{it.id})
        }
        tmdb?.await()?.forEach { item ->
            val prior = live[item.id]
            live[item.id] = if (prior != null) item.copy(seasons = item.seasons.ifEmpty { prior.seasons }) else item
        }
        val result=(live.values + old).distinctBy{it.id}.ifEmpty{cachedLiveItems}
        if(result.isNotEmpty())cachedLiveItems=result
        result
    }
    suspend fun loadMore(page:Int,imageMirror:String,apiKey:String=""):List<MediaItem> = coroutineScope {
        if(page !in 2..30)return@coroutineScope emptyList()
        val requests=feeds.map{feed->async{
            fetchCub(feed.path+(if ('?' in feed.path) "&" else "?")+"page=$page").getOrNull()?.let{parseTmdbTrending(it.body,imageMirror,feed.type)}.orEmpty()
        }}
        val extra=if(apiKey.isNotBlank())async{
            listOf("movie","tv").map{type->async{
                fetchTmdb("trending/$type/week?language=ru-RU&page=$page",apiKey).getOrNull()?.let{parseTmdbTrending(it.body,imageMirror,type)}.orEmpty()
            }}.awaitAll().flatten()
        }else null
        (requests.awaitAll().flatten()+extra?.await().orEmpty()).distinctBy{it.id}
    }
    suspend fun search(query:String,mirror:String,imageMirror:String,apiKey:String=""):List<MediaItem> = coroutineScope {
        if(query.trim().length<2)return@coroutineScope emptyList()
        val q=encode(query.trim().take(150))
        val jobs=listOf("movie","tv","anime").map{kind->async{
            fetchCub("search/$kind?query=$q").getOrNull()?.let{parseTmdbTrending(it.body,imageMirror,kind)}.orEmpty()
        }}
        val tmdb=if(apiKey.isNotBlank())async{
            fetchTmdb("search/multi?language=ru-RU&include_adult=false&query=$q",apiKey).getOrNull()?.let{parseTmdbTrending(it.body,imageMirror)}.orEmpty()
        }else null
        (jobs.awaitAll().flatten()+tmdb?.await().orEmpty()).distinctBy{it.id}
    }

    suspend fun details(item: MediaItem, mirror: String, imageMirror: String, apiKey:String=""): MediaItem {
        val id = item.id.substringAfterLast('_').toIntOrNull()?.takeIf { it > 0 } ?: return item
        val type = if (item.mediaType == MediaType.MOVIE) "movie" else "tv"
        for (path in listOf("$type/$id?language=ru-RU&append_to_response=videos")) {
            val response = fetchTmdb(path,apiKey).getOrNull() ?: continue
            val obj = runCatching { JSONObject(response.body) }.getOrNull() ?: continue
            if (obj.optInt("id") != id) continue
            val genres = obj.optJSONArray("genres")?.let { array -> (0 until array.length()).mapNotNull { array.optJSONObject(it)?.optString("name")?.takeIf(String::isNotBlank) } }.orEmpty()
            val videos = obj.optJSONObject("videos")?.optJSONArray("results") ?: JSONArray()
            val trailer = (0 until videos.length()).mapNotNull { videos.optJSONObject(it) }.filter { it.optString("site") == "YouTube" && it.optString("type") == "Trailer" && it.optString("key").matches(Regex("[A-Za-z0-9_-]{11}")) }.sortedByDescending { it.optBoolean("official") }.firstOrNull()
            val seasons = if(type == "tv") parseSeasons(obj, item.id) else emptyList()
            return item.copy(tagline = obj.optString("tagline").takeUnless { it == "null" }.orEmpty(), overview = obj.optString("overview").ifBlank { item.overview }, runtimeMinutes = obj.optInt("runtime", 0).coerceAtLeast(0), genres = genres.ifEmpty { item.genres }, seasons = seasons.ifEmpty{item.seasons}, trailerUrl = trailer?.let { "https://www.youtube.com/watch?v=" + it.optString("key") }.orEmpty())
        }
        // Public CUB search may contain more metadata than the original row, even without a TMDB key.
        val query = item.title.trim().take(150)
        if (query.length < 2) return item
        val raw = fetchCub("search/$type?query="+encode(query)).getOrNull()?.body ?: return item
        val match = parseTmdbTrending(raw,imageMirror,type).firstOrNull { it.id == item.id } ?: return item
        return item.copy(
            overview = match.overview.ifBlank { item.overview },
            genres = match.genres.ifEmpty { item.genres },
            seasons = match.seasons.ifEmpty { item.seasons },
            posterUrl = match.posterUrl.ifBlank { item.posterUrl },
            backdropUrl = match.backdropUrl.ifBlank { item.backdropUrl }
        )
    }

    suspend fun season(item: MediaItem, number: Int, mirror: String, imageMirror: String, apiKey:String=""): List<Episode> {
        if (item.mediaType == MediaType.MOVIE || number < 0 || item.seasons.none { it.seasonNumber == number }) return emptyList()
        val id = item.id.substringAfterLast('_').toIntOrNull()?.takeIf { it > 0 } ?: return emptyList()
        for (path in listOf("tv/$id/season/$number?language=ru-RU")) {
            val response = fetchTmdb(path,apiKey).getOrNull() ?: continue
            val obj = runCatching { JSONObject(response.body) }.getOrNull() ?: continue
            if (obj.optInt("season_number", -1) != number) continue
            val array = obj.optJSONArray("episodes") ?: continue
            return (0 until minOf(array.length(), 500)).mapNotNull { index ->
                val ep = array.optJSONObject(index) ?: return@mapNotNull null
                val episodeNumber = ep.optInt("episode_number", 0).takeIf { it > 0 } ?: return@mapNotNull null
                Episode("${item.id}_${number}_$episodeNumber", number, episodeNumber, ep.optString("name").ifBlank { "Серия $episodeNumber" }, ep.optString("overview"), ep.optInt("runtime", 0).coerceAtLeast(0), metadataArt(ep.optString("still_path"), imageMirror), "")
            }.distinctBy { it.id }.sortedBy { it.episodeNumber }
        }
        return item.seasons.firstOrNull { it.seasonNumber == number }?.episodes.orEmpty()
    }

    suspend fun related(item:MediaItem,imageMirror:String,key:String):List<MediaItem> = coroutineScope{
        val id=item.id.substringAfterLast('_').toIntOrNull()?.takeIf{it>0}?:return@coroutineScope emptyList()
        val type=if(item.mediaType==MediaType.MOVIE)"movie" else "tv"
        if(key.isNotBlank()){
            val jobs=listOf("recommendations","similar").map{method->async{
                fetchTmdb("$type/$id/$method?language=ru-RU",key).getOrNull()?.let{parseTmdbTrending(it.body,imageMirror,type)}.orEmpty()
            }}
            val result=jobs.awaitAll().flatten().filter{it.id!=item.id}.distinctBy{it.id}
            if(result.isNotEmpty())return@coroutineScope result
        }
        // CUB's public genre filter, as used by the original catalogue.
        val genres=mapOf("Боевик" to 28,"Приключения" to 12,"Анимация" to 16,"Комедия" to 35,"Криминал" to 80,"Документальный" to 99,"Драма" to 18,"Семейный" to 10751,"Фэнтези" to 14,"История" to 36,"Ужасы" to 27,"Музыка" to 10402,"Детектив" to 9648,"Мелодрама" to 10749,"Фантастика" to 878,"Триллер" to 53,"Фантастика и фэнтези" to 10765)
        val ids=item.genres.mapNotNull{genres[it]}.distinct().take(2)
        ids.map{genre->async{
            fetchCub("?cat=$type&sort=top&genre=$genre").getOrNull()?.let{parseTmdbTrending(it.body,imageMirror,type)}.orEmpty()
        }}.awaitAll().flatten().filter{it.id!=item.id&&it.genres.any{g->g in item.genres}}.distinctBy{it.id}.take(40)
    }
    internal data class DiscoveryFeed(val id: String, val title: String, val cubPath: String, val tmdbPath: String, val type: String)
    private val discoveryGenres = listOf(
        28 to "Боевики", 35 to "Комедии", 18 to "Драмы", 53 to "Триллеры",
        12 to "Приключения", 16 to "Анимация", 80 to "Криминал", 99 to "Документальные",
        14 to "Фэнтези", 36 to "Исторические", 27 to "Ужасы", 10402 to "Музыкальные",
        9648 to "Детективы", 10749 to "Мелодрамы", 878 to "Фантастика", 10751 to "Семейные"
    )
    internal fun discoveryFeed(index: Int): DiscoveryFeed? {
        if (index < 0) return null
        val type = if (index % 2 == 0) "movie" else "tv"
        val label = if (type == "movie") "Фильмы" else "Сериалы"
        val group = index / 2
        val tvGenres = listOf(10759 to "Приключения и боевики", 35 to "Комедии", 18 to "Драмы",
            9648 to "Детективы", 80 to "Криминал", 16 to "Анимация", 99 to "Документальные",
            10765 to "Фантастика и фэнтези", 10751 to "Семейные", 10768 to "Военные и политические")
        val genres = if (type == "movie") discoveryGenres else tvGenres
        if (group < genres.size) {
            val (genre, title) = genres[group]
            return DiscoveryFeed("discover_$index", "$label · $title",
                "?cat=$type&sort=top&genre=$genre", "discover/$type?with_genres=$genre&sort_by=popularity.desc", type)
        }
        val year = java.util.Calendar.getInstance().get(java.util.Calendar.YEAR) - (group - genres.size)
        if (year < 1900) return null
        val yearKey = if (type == "movie") "primary_release_year" else "first_air_date_year"
        return DiscoveryFeed("discover_$index", "$label · $year",
            "?cat=$type&sort=top&airdate=$year", "discover/$type?$yearKey=$year&sort_by=popularity.desc", type)
    }

    data class DiscoveryBatch(val rails: List<ContentRail>, val nextIndex: Int, val exhausted: Boolean)
    suspend fun discoveryBatch(start: Int, imageMirror: String, key: String): DiscoveryBatch = coroutineScope {
        val feeds = (start until start + 4).mapNotNull(::discoveryFeed)
        val rows = feeds.map { feed -> async {
            var items = if (key.isNotBlank()) fetchTmdb(feed.tmdbPath + "&language=ru-RU&include_adult=false", key)
                .getOrNull()?.let { parseTmdbTrending(it.body, imageMirror, feed.type) }.orEmpty() else emptyList()
            if (items.isEmpty()) {
                items = fetchCub(feed.cubPath)
                    .getOrNull()?.let { parseTmdbTrending(it.body, imageMirror, feed.type) }.orEmpty()
            }
            ContentRail(feed.id, feed.title, style=RailStyle.POSTER, items=items)
        }}.awaitAll().filter { it.items.isNotEmpty() }
        DiscoveryBatch(rows, if (rows.isEmpty() && feeds.isNotEmpty()) start else start + 4, feeds.isEmpty())
    }

    fun buildRails(
        catalog: List<MediaItem>,
        filter: GenreFilter,
        history: List<PlaybackProgress>,
        libraryItems: List<MediaItem> = emptyList()
    ): List<ContentRail> {
        val filtered = filterCatalog(catalog, filter)
        val catalogById = (libraryItems + catalog).associateBy { it.id }

        val continueItems = history.filter { it.positionMs > 0L && it.fraction < .95f }.mapNotNull { prog ->
            catalogById[prog.mediaId]
        }

        val topTen = filtered.filter{it.rating>0}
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
                        title = "Высокие оценки",
                        subtitle = "По рейтингу каталога",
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
                        subtitle = "",
                        style = RailStyle.POSTER,
                        items = animeAndSciFi
                    )
                )
            }
            if(filter==GenreFilter.ALL){
                listOf("Комедия","Боевик","Драма","Детектив","Триллер","Семейный","Приключения","Ужасы","Анимация").forEachIndexed{index,genre->
                    val items=filtered.filter{genre in it.genres}
                    if(items.size>=5)add(ContentRail("genre_$index",genre,style=RailStyle.POSTER,items=items))
                }
            }
        }
    }

    fun filterCatalog(catalog: List<MediaItem>, filter: GenreFilter): List<MediaItem> {
        return when (filter) {
            GenreFilter.ALL, GenreFilter.TRENDING -> catalog
            GenreFilter.MOVIES -> catalog.filter { it.mediaType == MediaType.MOVIE }
            GenreFilter.SERIES -> catalog.filter { it.mediaType != MediaType.MOVIE }
            GenreFilter.ANIME -> catalog.filter { it.mediaType == MediaType.ANIME }
            GenreFilter.SCI_FI -> catalog.filter { it.genres.any { g -> g.contains("Фантаст", true) } }
            GenreFilter.THRILLER -> catalog.filter { it.genres.any { g -> g.contains("Триллер", true) || g.contains("Кибер", true) } }
            GenreFilter.DRAMA -> catalog.filter { it.genres.any { g -> g.contains("Драма", true) || g.contains("Приключ", true) } }
        }
    }

    internal fun parseTmdbTrending(rawJson: String, imageMirror: String,typeHint:String?=null): List<MediaItem> {
        return runCatching {
            val root = JSONObject(rawJson)
            val results = root.optJSONArray("results") ?: JSONArray()
            buildList {
                for (i in 0 until minOf(results.length(), 50)) {
                    val obj = results.optJSONObject(i) ?: continue
                    val id = obj.optInt("id", 0)
                    if (id <= 0) continue
                    val rawType = obj.clean("media_type").ifBlank{typeHint ?: if(obj.clean("first_air_date").isNotBlank() || obj.clean("original_name").isNotBlank() || obj.has("seasons")) "tv" else "movie"}
                    val mediaTypeStr = if (rawType == "anime") "tv" else rawType
                    if (mediaTypeStr !in setOf("movie", "tv") || obj.optBoolean("adult") || obj.optInt("adult",0)==1) continue
                    val title = obj.clean("title").ifBlank { obj.clean("name") }.trim()
                    if (title.isBlank()) continue
                    val original = obj.clean("original_title").ifBlank { obj.clean("original_name") }
                    val overview = obj.clean("overview")
                    val date = obj.clean("release_date").ifBlank { obj.clean("first_air_date") }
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
                            kpRating = obj.optDouble("kp_rating",0.0).takeIf{it.isFinite()&&it in 0.0..10.0}?:0.0,
                            runtimeMinutes = 0,
                            ageRating = "",
                            qualityBadge = "",
                            mediaType = if (isTv) if (rawType == "anime" || typeHint == "anime" || obj.optString("original_language") == "ja" && genreNames(obj.optJSONArray("genre_ids")).contains("Анимация")) MediaType.ANIME else MediaType.SERIES else MediaType.MOVIE,
                            genres = genreNames(obj.optJSONArray("genre_ids")),
                            posterUrl = metadataArt(posterPath, imageMirror,"w342"),
                            backdropUrl = metadataArt(backdropPath.ifBlank { posterPath }, imageMirror),
                            accentColorHex = 0xFFE7B98E,
                            seasons = if(isTv) parseSeasons(obj, "tmdb_${mediaTypeStr}_$id") else emptyList()
                        )
                    )
                }
            }
        }.getOrDefault(emptyList())
    }

    private fun parseSeasons(obj:JSONObject, mediaId: String):List<Season>{
        // CUB returns a map keyed by season number; TMDB returns an array.
        val map=obj.optJSONObject("seasons")
        if(map!=null){
            return map.keys().asSequence().mapNotNull{it.toIntOrNull()?.takeIf{n->n in 0..500}}.distinct().sorted().take(60)
                .map { number ->
                    val value = map.opt(number.toString())
                    val count = when(value) {
                        is Number -> value.toDouble().takeIf { it.isFinite() && it % 1.0 == 0.0 }?.toInt()
                        is String -> value.toIntOrNull()
                        is JSONObject -> value.optInt("episode_count", 0)
                        else -> null
                    } ?: 0
                    Season(number,"Сезон $number", numberedEpisodes(mediaId, number, count))
                }.toList()
        }
        val a=obj.optJSONArray("seasons")?:return emptyList()
        return (0 until minOf(a.length(),60)).mapNotNull{index->
            val row=a.optJSONObject(index)
            val n=row?.optInt("season_number",-1)?:a.optInt(index,-1)
            if(n !in 0..500)null else Season(n,row?.clean("name")?.ifBlank{"Сезон $n"}?:"Сезон $n",numberedEpisodes(mediaId,n,row?.optInt("episode_count",0) ?: 0))
        }.distinctBy{it.seasonNumber}.sortedBy{it.seasonNumber}
    }

    private fun numberedEpisodes(mediaId: String, season: Int, count: Int): List<Episode> {
        if (count !in 1..500) return emptyList()
        return (1..count).map { number ->
            Episode("${mediaId}_${season}_$number", season, number, "Серия $number", "", 0, "", "")
        }
    }

    private fun JSONObject.clean(key:String):String=optString(key).takeUnless{it=="null"}.orEmpty()

    private fun metadataArt(path: String, mirror: String,size:String="w780"): String {
        if (!path.matches(Regex("/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)", RegexOption.IGNORE_CASE))) return ""
        val host = mirror.takeIf { it in CinemaHostPolicy.imageMirrors } ?: "https://image.tmdb.org"
        return "$host/t/p/$size$path"
    }

    private fun genreNames(ids: JSONArray?): List<String> {
        val names = mapOf(10759 to "Приключения",10768 to "Военные и политические",28 to "Боевик", 12 to "Приключения", 16 to "Анимация", 35 to "Комедия", 80 to "Криминал", 99 to "Документальный", 18 to "Драма", 10751 to "Семейный", 14 to "Фэнтези", 36 to "История", 27 to "Ужасы", 10402 to "Музыка", 9648 to "Детектив", 10749 to "Мелодрама", 878 to "Фантастика", 53 to "Триллер", 10765 to "Фантастика и фэнтези")
        return ids?.let { a -> (0 until a.length()).mapNotNull { names[a.optInt(it)] }.distinct() }.orEmpty()
    }
}
