from pathlib import Path
import sys
root=Path(sys.argv[1])
kind=sys.argv[2]
assert kind in ("mobile","tv")
mobile=kind=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
res=root/("composeApp/src/commonMain/composeResources" if mobile else "app/src/main/res")
def edit(p,old,new):
    s=p.read_text(encoding="utf-8")
    n=s.count(old)
    if n!=1: raise SystemExit(f"{p}: expected 1 anchor, found {n}: {old[:100]!r}")
    p.write_text(s.replace(old,new,1),encoding="utf-8")
def add_strings(p, values):
    import xml.etree.ElementTree as ET
    s=p.read_text(encoding="utf-8")
    existing={x.attrib.get("name") for x in ET.fromstring(s)}
    for k,v in values.items():
        if k in existing: raise SystemExit(f"Duplicate resource {k}")
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v}</string>\n' for k,v in values.items())+"</resources>")
    ET.parse(p)

# Exact episode coordinates, Russian metadata preferred; preserve already known frames.
p=base/"CapsuleSources.kt"
edit(p, '    private fun mergeEpisodeRows(primary: List<JsonObject>, reserve: List<JsonObject>): List<JsonObject> {',
'''    private suspend fun localizedEpisodeRows(show: AnimeDetailsDto, parent: String, rows: List<JsonObject>): List<JsonObject> = supervisorScope {
        val missing = rows.asSequence().filter {
            !it.str("name").hasRussianLetters() || it.str("name").startsWith("Серия ") ||
                !it.str("overview").hasRussianLetters()
        }.mapNotNull { it.str("season").toIntOrNull()?.takeIf { n -> n in 1..100 } }.distinct().take(6).toList()
        if (missing.isEmpty() || tmdbKey.isBlank()) return@supervisorScope emptyList()
        val limit = Semaphore(3)
        val replies = missing.map { season ->
            async {
                limit.withPermit {
                    withTimeoutOrNull(1_800) {
                        tmdb("tv/${show.id}/season/$season", emptyMap())?.rows("episodes").orEmpty().mapNotNull { entry ->
                            val number = entry.str("episode_number").toIntOrNull()?.takeIf { it in 1..500 }
                                ?: return@mapNotNull null
                            if (entry.str("season_number").toIntOrNull() != season) return@mapNotNull null
                            buildJsonObject {
                                put("id", "$parent:$season:$number")
                                put("season", season)
                                put("episode", number)
                                entry.str("name").takeIf { it.isNotBlank() }?.let { put("name", it) }
                                entry.str("overview").takeIf { it.isNotBlank() }?.let { put("overview", it) }
                                entry.str("air_date").takeIf { it.matches(Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")) }
                                    ?.let { put("released", "${it}T00:00:00.000Z") }
                                TmdbImages.url("w300", entry.str("still_path"))?.let { put("thumbnail", it) }
                            }
                        }
                    }.orEmpty()
                }
            }
        }
        try {
            withTimeoutOrNull(2_900) { replies.flatMap { it.await() } }.orEmpty()
        } finally {
            replies.forEach { if (!it.isCompleted) it.cancel() }
        }
    }

    private fun episodeTitle(primary: String, backup: String): String? {
        fun actual(text: String) = text.takeIf {
            it.isNotBlank() && !it.matches(Regex("(?i)(серия|эпизод|episode)\\\\s*[0-9]+"))
        }
        return preferRussianText(actual(primary), actual(backup)) ?: primary.ifBlank { backup }.takeIf(String::isNotBlank)
    }

    private fun mergeEpisodeRows(primary: List<JsonObject>, reserve: List<JsonObject>): List<JsonObject> {''')
edit(p, '            merged[key] = merged[key]?.let { JsonObject(it + row) } ?: row',
'''            merged[key] = merged[key]?.let { old ->
                val values = (old + row).toMutableMap()
                episodeTitle(row.str("name"), old.str("name"))?.let { values["name"] = JsonPrimitive(it) }
                preferRussianText(row.str("overview"), old.str("overview"))?.let { values["overview"] = JsonPrimitive(it) }
                // A missing frame may be recovered; do not overwrite a frame we already have.
                old.str("thumbnail").takeIf(String::isNotBlank)?.let { values["thumbnail"] = JsonPrimitive(it) }
                JsonObject(values)
            } ?: row''')
rows='            val rows = (knownVideos + remaining).take(4_000)' if mobile else '            val rows = (knownVideos.asSequence() + remaining).take(4_000).toList()'
edit(p,rows,rows.replace("val rows", "val originalRows") + '''
            val rows = mergeEpisodeRows(localizedEpisodeRows(details, id, originalRows), originalRows).take(4_000)''')
# Keep first nonempty artwork and allow the existing interceptor to recover actual failures.
edit(p,'        val needsPoster = poster.isNullOrBlank() || poster.startsWith("https://images.metahub.space/")','        val needsPoster = poster.isNullOrBlank()')
edit(p,'            posterPath = resolved.posterPath ?: cached?.posterPath,','            posterPath = cached?.posterPath?.takeIf(String::isNotBlank) ?: resolved.posterPath,')
p=base/"CubCatalog.kt"
edit(p,'                posterPath = item.posterPath?.takeIf(String::isNotBlank) ?: previous?.posterPath,','                posterPath = previous?.posterPath?.takeIf(String::isNotBlank) ?: item.posterPath,')
edit(p,'                backdropPath = item.backdropPath?.takeIf(String::isNotBlank) ?: previous?.backdropPath,','                backdropPath = previous?.backdropPath?.takeIf(String::isNotBlank) ?: item.backdropPath,')
p=ui/("features/details/PersonDetail.kt" if mobile else "domain/model/PersonDetail.kt")
edit(p,'            val poster = original?.takeUnless { it.startsWith("https://images.metahub.space/") && !work.poster.isNullOrBlank() }\n                ?: work.poster ?: original','            val poster = original ?: work.poster?.takeIf(String::isNotBlank)')

# Native search: parallel CUB/TMDB, genre keywords, person credits, and bounded keyword fallback.
p=base/"CapsuleSources.kt"
edit(p,'        val items = optional {\n            when {','        val items = if (id == "cub-search" && query.isNotBlank()) unifiedTitleSearch(sourceType, query) else optional {\n            when {')
edit(p,'    private suspend fun tmdb(path: String, params: Map<String, String>): JsonObject? {',
'''    private fun searchWords(value: String): List<String> =
        value.lowercase().replace('ё', 'е').split(Regex("[^\\\\p{L}\\\\p{N}]+"))
            .filter { it.length >= 2 }.take(12)

    private fun mergeTitleHits(items: List<AnimeDto>): List<AnimeDto> {
        val result = linkedMapOf<Int, AnimeDto>()
        for (item in items) {
            val old = result[item.id]
            result[item.id] = if (old == null) item else old.copy(
                movieTitle = preferRussianText(old.movieTitle, item.movieTitle),
                tvName = preferRussianText(old.tvName, item.tvName),
                overview = preferRussianText(old.overview, item.overview),
                posterPath = old.posterPath?.takeIf(String::isNotBlank) ?: item.posterPath,
                backdropPath = old.backdropPath?.takeIf(String::isNotBlank) ?: item.backdropPath,
                imdbId = old.imdbId ?: item.imdbId,
                popularity = maxOf(old.popularity ?: 0.0, item.popularity ?: 0.0),
                genreIds = old.genreIds ?: item.genreIds,
            )
        }
        return result.values.toList()
    }

    private fun titleHits(type: String, rows: List<JsonObject>): List<AnimeDto> = rows.mapNotNull { row ->
        optional { json.decodeFromJsonElement(AnimeDto.serializer(), row) }
            ?.takeIf { it.id > 0 && it.adult != true && it.name.isNotBlank() }
            ?.copy(mediaType = type)
    }

    private val searchLimiter = Semaphore(4)
    private data class SearchCache(val items: List<AnimeDto>, val time: Long)
    private val titleSearchCache = android.util.LruCache<Pair<String, String>, SearchCache>(48)

    private suspend fun unifiedTitleSearch(type: String, query: String): List<AnimeDto> = supervisorScope {
        val words = searchWords(query)
        val key = type to words.joinToString(" ")
        titleSearchCache.get(key)?.takeIf { android.os.SystemClock.elapsedRealtime() - it.time < 90_000L }
            ?.let { return@supervisorScope it.items }
        val clean = query.trim().take(180)
        val directCub = async {
            searchLimiter.withPermit { withTimeoutOrNull(3_300) { optional { cub.search(type, clean, 1) } }.orEmpty() }
        }
        val directTmdb = async {
            searchLimiter.withPermit { withTimeoutOrNull(3_000) {
                titleHits(type, tmdb("search/$type", mapOf("query" to clean))?.rows("results").orEmpty())
            }.orEmpty() }
        }
        val genres = mapOf(
            "комедия" to 35, "комедии" to 35, "comedy" to 35, "драма" to 18, "драмы" to 18, "drama" to 18,
            "ужасы" to 27, "horror" to 27, "триллер" to 53, "триллеры" to 53,
            "боевик" to 28, "боевики" to 28, "action" to 28, "мультфильмы" to 16, "аниме" to 16,
            "фантастика" to 878, "фэнтези" to 14, "детектив" to 9648, "детективы" to 9648,
            "криминал" to 80, "приключения" to 12, "семейные" to 10751, "мелодрамы" to 10749
        )
        val stop = setOf("фильм","фильмы","кино","сериал","сериалы","смотреть","найти","про","это","the","movie","series","film","все")
        val keywords = words.filterNot { it in stop }.distinct()
        val genre = keywords.singleOrNull()?.let(genres::get)?.let { value ->
            if (type == "tv") when (value) { 28,12 -> 10759; 878,14 -> 10765; 27,53 -> null; else -> value }
            else value
        }
        val personOrGenre = async {
            searchLimiter.withPermit {
                withTimeoutOrNull(3_600) {
                    if (genre != null) {
                        val fromTmdb = titleHits(type, tmdb("discover/$type", mapOf("with_genres" to genre.toString(), "sort_by" to "popularity.desc"))?.rows("results").orEmpty())
                        mergeTitleHits(fromTmdb + optional { cub.genre(type, genre, 1) }.orEmpty())
                    } else if (keywords.size in 2..5) {
                        val persons = tmdb("search/person", mapOf("query" to keywords.joinToString(" ")))?.rows("results").orEmpty()
                        val matched = persons.firstOrNull { person ->
                            person.str("adult") != "true" && listOf(person.str("name"), person.str("original_name")).any { label ->
                                val names = searchWords(label)
                                keywords.all { term -> names.any { it == term } }
                            }
                        }
                        val pid = matched?.str("id")?.toIntOrNull()?.takeIf { it > 0 }
                        val knownFor = matched?.rows("known_for").orEmpty()
                        val credits = pid?.let { tmdb("person/$it/combined_credits", emptyMap())?.rows("cast") }.orEmpty()
                        titleHits(type, (credits + knownFor).filter { it.str("media_type") == type })
                    } else emptyList()
                }.orEmpty()
            }
        }
        val direct = mergeTitleHits(directCub.await() + directTmdb.await())
        val extended = personOrGenre.await()
        val fallback = if (direct.isEmpty() && extended.isEmpty() && keywords.isNotEmpty()) {
            val candidates = (listOf(keywords.joinToString(" ")) + keywords.sortedByDescending { it.length }.filter { it.length >= 3 })
                .filter { it != clean.lowercase() }.distinct().take(3)
            candidates.map { term -> async {
                searchLimiter.withPermit {
                    withTimeoutOrNull(2_300) {
                        titleHits(type, tmdb("search/$type", mapOf("query" to term))?.rows("results").orEmpty())
                    }.orEmpty()
                }
            } }.flatMap { it.await() }.filter { hit ->
                val names = searchWords(listOf(hit.name, hit.originalName, hit.originalTitle).filterNotNull().joinToString(" "))
                keywords.any { term -> names.any { it == term || term.length >= 4 && it.startsWith(term) } }
            }
        } else emptyList()
        val combined = mergeTitleHits(direct + extended + fallback)
        val ranked = combined.sortedWith(compareByDescending<AnimeDto> { item ->
            val names = searchWords(listOf(item.name, item.originalName, item.originalTitle).filterNotNull().joinToString(" "))
            val exact = searchWords(item.name) == words
            (if (exact) 100 else 0) + keywords.count { token -> names.any { it == token || token.length >= 4 && it.startsWith(token) } } * 5
        }.thenByDescending { it.popularity ?: 0.0 }).take(100)
        cub.remember(ranked)
        titleSearchCache.put(key, SearchCache(ranked, android.os.SystemClock.elapsedRealtime()))
        ranked
    }

    private suspend fun tmdb(path: String, params: Map<String, String>): JsonObject? {''')
# Localized search sections.
strings_en={"pcore_search_best":"Top results","pcore_search_movies":"Movies","pcore_search_series":"TV series"}
strings_ru={"pcore_search_best":"Лучшие","pcore_search_movies":"Фильмы","pcore_search_series":"Сериалы"}
for folder,values in [("values",strings_en),("values-ru",strings_ru)]: add_strings(res/folder/"strings.xml",values)
if mobile:
    p=ui/"features/search/SearchRepository.kt"
    edit(p,'                    val sections = results.orderedSections()','                    val sections = results.orderedSections(normalizedQuery)')
    edit(p,'            val sections = results.orderedSections()','            val sections = results.orderedSections(normalizedQuery)')
    edit(p,'''private fun Array<IndexedSearchResult?>.orderedSections(): List<HomeCatalogSection> =
    mapNotNull { result -> result?.section }''',
'''private suspend fun Array<IndexedSearchResult?>.orderedSections(query: String): List<HomeCatalogSection> {
    val sections = mapNotNull { it?.section }.filter { it.items.isNotEmpty() }
    val first = sections.firstOrNull() ?: return emptyList()
    val words = query.lowercase().replace('ё', 'е').split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.length > 1 }
    val merged = com.nuvio.app.features.details.mergePersonWorks(sections.flatMap { it.items })
        .sortedWith(compareByDescending<MetaPreview> { item ->
            val name = item.name.lowercase().replace('ё', 'е')
            (if (name == query.lowercase().replace('ё', 'е')) 100 else 0) + words.count { name.contains(it) } * 4
        }.thenByDescending { it.popularity ?: 0.0 })
    fun row(key: String, name: String, items: List<MetaPreview>) = first.copy(
        key = "pcore-search-$key", title = name, subtitle = "", addonName = "", items = items,
        availableItemCount = items.size, hasMore = false,
    )
    return listOf(
        row("best", getString(Res.string.pcore_search_best), merged.take(14)),
        row("movie", getString(Res.string.pcore_search_movies), merged.filter { it.type == "movie" }),
        row("series", getString(Res.string.pcore_search_series), merged.filter { it.type == "series" || it.type == "tv" }),
    ).filter { it.items.isNotEmpty() }
}''')
    p=res/"values-ru/strings.xml"
    edit(p,'<string name="compose_search_empty_no_results_title">Результаты не найдены</string>','<string name="compose_search_empty_no_results_title">Странно? Но ничего похожего нет.</string>')
    edit(p,'<string name="compose_search_empty_no_results_message">Установленные каталоги с возможностью поиска не дали ни одного совпадения по этому запросу.</string>','<string name="compose_search_empty_no_results_message">Попробуй другие слова или название покороче.</string>')
    p=ui/"core/ui/ShelfComponents.kt"
    edit(p,'import coil3.compose.AsyncImage','import coil3.compose.AsyncImage\nimport coil3.request.crossfade')
    edit(p,'                        .data(resolvedImage)\n                        .posterArtwork','                        .data(resolvedImage)\n                        .crossfade(180)\n                        .posterArtwork')
    # Preserve photo attribution via an accessible compact info action, remove source name under rails.
    p=ui/"features/details/components/DetailCastSection.kt"
    edit(p,'import androidx.compose.material3.MaterialTheme','import androidx.compose.material3.MaterialTheme\nimport androidx.compose.material3.Icon\nimport androidx.compose.material.icons.Icons\nimport androidx.compose.material.icons.outlined.Info')
    edit(p,'''        if (photoCredits != null) Text(
            text = stringResource(Res.string.pcore_photo_credits),
            modifier = Modifier.clickable(onClick = photoCredits),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
        )''','')
    edit(p,'''                    onError = { showInitials = true },
                )
            }
        }
        val nameStyle''','''                    onError = { showInitials = true },
                )
            }
            if (photoCredits != null) {
                Icon(
                    imageVector = Icons.Outlined.Info,
                    contentDescription = stringResource(Res.string.pcore_photo_credits),
                    tint = Color.White,
                    modifier = Modifier.align(Alignment.BottomEnd)
                        .background(Color.Black.copy(alpha = 0.65f), CircleShape)
                        .clickable(onClick = photoCredits).padding(5.dp).size(14.dp),
                )
            }
        }
        val nameStyle''')
    edit(p,'import androidx.compose.ui.Alignment','import androidx.compose.ui.Alignment\nimport androidx.compose.ui.graphics.Color')
    edit(p,'                    delay(200)\n                    cast.drop(first).take(2).forEach','                    delay(80)\n                    cast.drop(first).take(3).forEach')
    p=ui/"features/details/components/DetailPosterRailSection.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index('        sourceLabel\n');end=s.index('\n    }\n}',start)
    p.write_text(s[:start]+s[end:],encoding="utf-8")
    # Keep legal source links but use a compact expandable attribution row.
    p=ui/"features/details/components/DetailAdditionalInfoSection.kt"
    edit(p,'                text = "TVmaze",','                text = "ⓘ TVmaze",')
    p=ui/"AppGate.kt"
    edit(p,'            !currentProfileState.rememberLastProfileEnabled ||','            profiles.size > 1 || !currentProfileState.rememberLastProfileEnabled ||')
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=175","CURRENT_PROJECT_VERSION=176")
    edit(p,"MARKETING_VERSION=1.0.16","MARKETING_VERSION=1.0.17")
else:
    p=ui/"ui/screens/search/SearchViewModel.kt"
    edit(p,'                catalogRows = filteredRows','                catalogRows = combinedSearchRows(filteredRows, state.submittedQuery)')
    edit(p,'    private suspend fun searchAddons(): List<Addon> =',
'''    private fun combinedSearchRows(rows: List<CatalogRow>, query: String): List<CatalogRow> {
        val real = rows.filter { !it.isLoading && it.items.any { item -> !item.id.startsWith("__placeholder_") } }
        if (real.isEmpty()) return rows.filter { it.isLoading }.take(3)
        val words = query.lowercase().replace('ё', 'е').split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.length > 1 }
        val items = com.nuvio.tv.domain.model.mergePersonWorks(real.flatMap { it.items })
            .sortedWith(compareByDescending<MetaPreview> { item ->
                val name = item.name.lowercase().replace('ё', 'е')
                (if (name == query.lowercase().replace('ё', 'е')) 100 else 0) + words.count { name.contains(it) } * 4
            }.thenByDescending { it.imdbRating ?: 0f })
        val first = real.first()
        fun row(id: String, name: Int, entries: List<MetaPreview>): CatalogRow? {
            val seed = entries.firstOrNull() ?: return null
            return first.copy(addonName = "", catalogId = "pcore-search-$id", catalogName = context.getString(name),
                type = seed.type, rawType = seed.apiType, items = entries, isLoading = false,
                hasMore = false, supportsSkip = false, discoveryActor = null)
        }
        return listOfNotNull(
            row("best", R.string.pcore_search_best, items.take(14)),
            row("movie", R.string.pcore_search_movies, items.filter { it.apiType == "movie" }),
            row("series", R.string.pcore_search_series, items.filter { it.apiType == "series" || it.apiType == "tv" }),
        )
    }

    private suspend fun searchAddons(): List<Addon> =''')
    p=res/"values-ru/strings.xml"
    edit(p,'<string name="search_no_results_title">Нет результатов</string>','<string name="search_no_results_title">Странно? Но ничего похожего нет.</string>')
    # Preserve focus transitions; remove per-card offscreen shimmer compositing and a redundant second blur.
    p=ui/"ui/components/Shimmer.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("@Composable\nfun Modifier.shimmer")
    p.write_text(s[:start]+'''@Composable
fun Modifier.shimmer(active: Boolean = true): Modifier {
    if (!active) return this
    return drawWithCache {
        val sheen = Brush.linearGradient(
            listOf(Color.Transparent, Color.White.copy(alpha = 0.06f), Color.Transparent),
            start = Offset.Zero, end = Offset(size.width, size.height),
        )
        onDrawWithContent { drawContent(); drawRect(sheen) }
    }
}
''',encoding="utf-8")
    p=ui/"ui/components/PlaceholderShimmer.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index('    val shimmerTransition = rememberInfiniteTransition(label = label)')
    end=s.index('\n}',start)
    s=s[:start]+'''    return androidx.compose.runtime.remember(label) { androidx.compose.runtime.mutableFloatStateOf(0.15f) }'''+s[end:]
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/components/Skeletons.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index('    val transition = rememberInfiniteTransition(label = "shimmer")',s.index("fun rememberShimmerBrush"))
    end=s.index('\n}',start)
    s=s[:start]+'''    return remember(shimmerColors) { Brush.horizontalGradient(shimmerColors) }'''+s[end:]
    if 'import androidx.compose.runtime.remember\n' not in s: s=s.replace('import androidx.compose.runtime.Composable\n','import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.remember\n',1)
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/components/ContinueWatchingSection.kt"
    edit(p,'                    modifier = Modifier\n                        .fillMaxSize()\n                        .then(if (shouldBlur) Modifier.blur(12.dp) else Modifier),','                    modifier = Modifier.fillMaxSize(),')
    p=ui/"ui/components/WatchedMarker.kt"
    edit(p,'            .shadow(10.dp, shape = CircleShape, spotColor = Color.Transparent)\n','')
    p=ui/"ui/components/ContentCard.kt"
    edit(p,'                .data(imageUrl)\n                .crossfade(true)','                .data(imageUrl)\n                .crossfade(160)')
    p=ui/"MainActivity.kt"
    # Respect explicit choice on cold start with multiple profiles.
    edit(p,'            val shouldAutoSelectProfile = rememberLastProfileEnabled &&','            val shouldAutoSelectProfile = profiles.size <= 1 && rememberLastProfileEnabled &&')
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1093","versionCode = 1094")
    edit(p,'versionName = "1.1.13"','versionName = "1.1.14"')
print("Applied episode localization, stable artwork, federated search, lighter motion and profile startup changes:",kind)
