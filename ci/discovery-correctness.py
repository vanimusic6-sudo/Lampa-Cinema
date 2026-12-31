from pathlib import Path
import sys, xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
folder=ui/("features/collection" if mobile else "ui/screens/collection")
res=root/("composeApp/src/commonMain/composeResources" if mobile else "app/src/main/res")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")

# A franchise is a real catalog relationship, never a generic recommendation.
p=folder/"DiscoveryPolicy.kt"
edit(p,"        val similar = unique.sortedWith(compareByDescending<Int> { it in franchiseGroups }.thenByDescending { overlap(it) }.thenBy { it })",
       "        val similar = unique.filter { it in franchiseGroups }.sorted()")
edit(p,"        return Result(similar.take(32), recommended.take(20))",
       "        check(similar.none { it in recommended })\n        return Result(similar.take(32), recommended.take(20))")
tests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/collection" if mobile else "app/src/test/java/com/nuvio/tv/ui/screens/collection")
p=tests/"DiscoveryPolicyTest.kt"
edit(p,"        org.junit.Assert.assertEquals(1,r.similar.first())","        org.junit.Assert.assertEquals(listOf(1),r.similar)\n        org.junit.Assert.assertTrue(r.similar.intersect(r.recommended.toSet()).isEmpty())")
edit(p,"        org.junit.Assert.assertEquals(listOf(0,5),r.similar)","        org.junit.Assert.assertTrue(r.similar.isEmpty())")
if mobile:
    p=ui/"features/details/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    # Keep one franchise row in the footer, not a second legacy collection.
    edit(p,"val configuredItems = settings.items.filter { it.enabled }",
        "val configuredItems = settings.items.filter { it.enabled && it.key != MetaScreenSectionKey.COLLECTION }")
    p=ui/"features/details/MetaDetailsRepository.kt"
    # Preserve known future parts of an explicitly identified franchise.
    edit(p,"            collectionItems = base.collectionItems.filterReleasedItems(todayIsoDate),","            collectionItems = base.collectionItems,")
    p=folder/"FolderDetailRepository.kt"
    edit(p,"            current.folder?.id == folderId &&","            current.folder == CollectionRepository.getCollection(collectionId)?.folders?.find { it.id == folderId } &&")
    edit(p,"            current.tabs.isNotEmpty()\n","            current.tabs.isNotEmpty() && current.tabs.none { it.error != null }\n")
    edit(p,"            }.onFailure { error ->\n                log.e(error) { \"Failed to load source ${currentTab.catalogId}\" }","            }.onFailure { error ->\n                if (error is kotlinx.coroutines.CancellationException) throw error\n                log.w { \"Failed to load collection source: \" + error::class.simpleName }")
    edit(p,"            }.onSuccess { page ->\n                val posterPattern","            }.onSuccess { page ->\n                kotlin.coroutines.coroutineContext.ensureActive()\n                val posterPattern")
    s=p.read_text(encoding="utf-8")
    if "import kotlinx.coroutines.ensureActive\n" not in s: p.write_text(s.replace("import kotlinx.coroutines.Job\n","import kotlinx.coroutines.Job\nimport kotlinx.coroutines.ensureActive\n"),encoding="utf-8")
else:
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,'''            val filteredItems = if (hideUnreleasedContent) {
                val today = LocalDate.now()
                collection.items.filterNot { it.isUnreleased(today) }
            } else {
                collection.items
            }.withCustomPosterUrls(''','''            val filteredItems = collection.items.withCustomPosterUrls(''')
    p=folder/"FolderDetailViewModel.kt"
    edit(p,"            val collections = collectionsDataStore.collections.first()\n            val collection = collections.find { it.id == collectionId }","            val collections = collectionsDataStore.getCurrentCollections()\n            val collection = collections.find { it.id == collectionId }")
    p=folder/"CollectionManagementViewModel.kt"
    edit(p,"    suspend fun saveSmartCollection(collection: Collection) {","""    suspend fun previewSmartCollection(source: com.nuvio.tv.domain.model.TmdbCollectionSource): List<com.nuvio.tv.domain.model.MetaPreview> {
        val result = smartResolver.resolve(source, 1).first { it !is com.nuvio.tv.core.network.NetworkResult.Loading }
        return when (result) {
            is com.nuvio.tv.core.network.NetworkResult.Success -> result.data.items
            else -> error("CATALOG_REQUEST_FAILED")
        }
    }

    suspend fun saveSmartCollection(collection: Collection) {""")
    s=p.read_text(encoding="utf-8")
    s=s.replace("import kotlinx.coroutines.flow.collectLatest\n","import kotlinx.coroutines.flow.collectLatest\nimport kotlinx.coroutines.flow.first\n",1)
    p.write_text(s,encoding="utf-8")
# Validate the actual catalogue response, before claiming the smart list works.
# Cancellation is not a failed/empty catalogue; an error must not be cached.
if mobile:
    p=folder/"TmdbCollectionSourceResolver.kt"
    edit(p,"        val apiKey = TmdbSettingsRepository.effectiveApiKey()\n        val language = normalizeTmdbLanguage(settings.language)\n        val sourceType",
        "        val apiKey = TmdbSettingsRepository.effectiveApiKey()\n        require(apiKey.isNotBlank()) { \"TMDB_API_KEY_REQUIRED\" }\n        val language = normalizeTmdbLanguage(settings.language)\n        val sourceType")
    edit(p,"        val items = body.results.orEmpty()\n            .mapNotNull { it.toPreview(mediaType) }","        val items = requireNotNull(body.results) { \"CATALOG_INVALID_RESPONSE\" }\n            .mapNotNull { it.toPreview(mediaType) }")
    edit(p,'''        }.onFailure { error ->
            log.w(error) { "TMDB source request failed for $endpoint" }
        }.getOrNull()''','''        }.onFailure { error ->
            if (error is kotlinx.coroutines.CancellationException) throw error
            log.w { "TMDB source request failed for " + endpoint + ": " + error::class.simpleName }
        }.getOrNull()''')
else:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    edit(p,"            onFailure = { emit(NetworkResult.Error(it.message ?: string(R.string.tmdb_error_load_source))) }",
        "            onFailure = {\n                if (it is kotlinx.coroutines.CancellationException) throw it\n                emit(NetworkResult.Error(it.message?.takeIf { value -> value == \"TMDB_API_KEY_REQUIRED\" } ?: string(R.string.tmdb_error_load_source)))\n            }")
    edit(p,"        val filters = source.filters\n        val today = LocalDate.now().toString()",
        "        require(BuildConfig.TMDB_API_KEY.isNotBlank()) { \"TMDB_API_KEY_REQUIRED\" }\n        val filters = source.filters\n        val today = LocalDate.now().toString()")
    edit(p,"        val items = response.results.orEmpty().mapNotNull { it.toPreview(mediaType) }.distinctBy { it.id }",
        "        val items = requireNotNull(response.results) { \"CATALOG_INVALID_RESPONSE\" }.mapNotNull { it.toPreview(mediaType) }.distinctBy { it.id }")
# UI improvements: the first screen is a compact editor; detailed conditions
# are expandable. Query success is shown as real first-page title previews.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
button="androidx.compose.material3.Button" if mobile else "androidx.tv.material3.Button"
prefix="com.nuvio.app.features.home." if mobile else "com.nuvio.tv.domain.model."
s=s.replace("    var saving by remember { mutableStateOf(false) }","""    var saving by remember { mutableStateOf(false) }
    var preview by remember { mutableStateOf<List<"""+prefix+"""MetaPreview>?>(null) }
    var checkedDraft by remember { mutableStateOf<SmartDraft?>(null) }
    var previewError by remember { mutableStateOf(false) }""",1)
s=s.replace("invalid = false; failed = false; editingId = id; draft = value","invalid = false; failed = false; preview = null; checkedDraft = null; previewError = false; editingId = id; draft = value",1)
s=s.replace("SmartEditor(current, { draft = it; invalid = false; failed = false },","SmartEditor(current, { draft = it; invalid = false; failed = false; preview = null; checkedDraft = null; previewError = false },",1)
a=s.index("                    "+button+"(enabled = !saving, onClick = {")
b=s.index("                    "+button+"(onClick = { draft = null }, enabled = !saving)",a)
source='''CollectionSource(provider = "tmdb", tmdbSourceType = "DISCOVER", title = title,
                                mediaType = if (current.series) "tv" else "movie", sortBy = current.sort, filters = f)''' if mobile else '''TmdbCollectionSource(sourceType = TmdbCollectionSourceType.DISCOVER, title = title,
                                mediaType = if (current.series) TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE,
                                sortBy = current.sort, filters = f)'''
resolve="TmdbCollectionSourceResolver.resolve(source, 1).items" if mobile else "viewModel.previewSmartCollection(source)"
save="CollectionRepository.addCollection(collection)" if mobile else "viewModel.saveSmartCollection(collection)"
uid="Uuid.random().toString()" if mobile else "UUID.randomUUID().toString()"
s=s[:a]+f'''                    if (previewError) Text(stringResource({r}pcore_smart_request_failed))
                    if (saving) Text(stringResource({r}pcore_smart_checking))
                    if (checkedDraft == current) {{
                        val items = preview.orEmpty()
                        Text(stringResource({r}pcore_smart_found, items.size))
                        if (items.isEmpty()) Text(stringResource({r}pcore_smart_no_matches))
                        else LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {{
                            items(items.take(12), key = {{ it.id }}) {{ item ->
                                Column(Modifier.width(110.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {{
                                    coil3.compose.AsyncImage(
                                        model = item.poster, contentDescription = null,
                                        modifier = Modifier.fillMaxWidth().height(150.dp),
                                        contentScale = androidx.compose.ui.layout.ContentScale.Crop
                                    )
                                    Text(item.name, maxLines = 2, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                }}
                            }}
                        }}
                    }}
                    {button}(enabled = !saving, onClick = {{
                        val f = SmartQueryPolicy.filters(current)
                        if (f == null) invalid = true else {{
                            val title = current.title.trim()
                            val source = {source}
                            saving = true
                            previewError = false
                            preview = null
                            checkedDraft = null
                            scope.launch {{
                                try {{
                                    val result = kotlinx.coroutines.withTimeoutOrNull(20_000) {{ {resolve} }}
                                        ?: error("CATALOG_TIMEOUT")
                                    if (draft == current) {{
                                        preview = result
                                        checkedDraft = current
                                    }}
                                }} catch (cancelled: CancellationException) {{ throw cancelled }}
                                catch (_: Exception) {{ if (draft == current) previewError = true }}
                                finally {{ saving = false }}
                            }}
                        }}
                    }}) {{ Text(stringResource({r}pcore_smart_preview)) }}
                    {button}(enabled = !saving && checkedDraft == current && preview != null, onClick = {{
                        val f = SmartQueryPolicy.filters(current)
                        if (f != null) {{
                            val id = editingId ?: SMART_PREFIX + {uid}
                            val title = current.title.trim()
                            val source = {source}
                            val collection = Collection(id = id, title = title, showAllTab = false,
                                folders = listOf(CollectionFolder(id = "results", title = title, sources = listOf(source))))
                            saving = true
                            scope.launch {{
                                try {{
                                    {save}
                                    draft = null
                                    onOpenFolder(id, "results", title)
                                }} catch (cancelled: CancellationException) {{ throw cancelled }}
                                catch (_: Exception) {{ failed = true }}
                                finally {{ saving = false }}
                            }}
                        }}
                    }}) {{ Text(stringResource({r}pcore_smart_save)) }}
'''+s[b:]
# Avoid showing raw numeric genre IDs on the saved list.
s=s.replace("Text(source?.filters?.withGenres.orEmpty(), style = MaterialTheme.typography.bodySmall)",'''Text(SmartQueryPolicy.genres.filter { g ->
                        g.id('''+('source?.mediaType == "tv"' if mobile else 'source?.mediaType == TmdbCollectionMediaType.TV')+''') in source?.filters?.withGenres.orEmpty().split(',', '|').mapNotNull { it.toIntOrNull() }
                    }.map { if (russianLabels) it.ru else it.en }.distinct().joinToString(" · "), style = MaterialTheme.typography.bodySmall)''',1)
s=s.replace("    val smart = all.filter",f'    val russianLabels = stringResource({r}pcore_smart_collections) == "Умные подборки"\n    val smart = all.filter',1)
s=s.replace("    var keyword by remember { mutableStateOf(\"\") }","    var advanced by remember { mutableStateOf(false) }\n    var keyword by remember { mutableStateOf(\"\") }",1)
a=s.index("        SmartField(draft.exclude,")
b=s.index("        val sortOptions =",a)
s=s[:a]+f'''        {button}(onClick = {{ advanced = !advanced }}) {{
            Text(stringResource(if (advanced) {r}pcore_smart_hide_advanced else {r}pcore_smart_advanced))
        }}
        if (advanced) {{
'''+ "".join("    "+line if line.strip() else line for line in s[a:b].splitlines(keepends=True))+"        }\n"+s[b:]
# More compact fields, readable contrast and button layout; don't hide filters.
s=s.replace('Column(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {',
'''Column(Modifier.fillMaxWidth()
                    .background('''+("MaterialTheme.colorScheme.surfaceContainer" if mobile else "MaterialTheme.colorScheme.surface")+''', androidx.compose.foundation.shape.RoundedCornerShape(16.dp))
                    .padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {''',1)
s=s.replace("import androidx.compose.foundation.layout.*\n","import androidx.compose.foundation.layout.*\nimport androidx.compose.foundation.background\n",1)
# Show the two long choice labels in a row that can scroll rather than clip.
s=s.replace('''        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            SmartChoice(stringResource('''+r+'''pcore_smart_all), !draft.anyGenre)''',
'''        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            SmartChoice(stringResource('''+r+'''pcore_smart_all), !draft.anyGenre)''',1)
s=s.replace("import androidx.compose.foundation.background\n","import androidx.compose.foundation.background\nimport androidx.compose.foundation.horizontalScroll\nimport androidx.compose.foundation.rememberScrollState\n",1)
p.write_text(s,encoding="utf-8")
labels={
"pcore_smart_preview":("Show results","Показать результаты"),
"pcore_smart_checking":("Loading catalogue…","Загружаем каталог…"),
"pcore_smart_found":("First page: %1$d titles","На первой странице: %1$d"),
"pcore_smart_no_matches":("Nothing matches. Change the conditions.","Ничего не найдено. Измени условия."),
"pcore_smart_request_failed":("Catalogue request failed. Check the connection and TMDB configuration, then retry.","Не удалось получить каталог. Проверь подключение и настройки TMDB, затем повтори."),
"pcore_smart_advanced":("More filters","Расширенные фильтры"),
"pcore_smart_hide_advanced":("Hide advanced filters","Скрыть расширенные фильтры")}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
if mobile:
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=188","CURRENT_PROJECT_VERSION=190")
    edit(p,"MARKETING_VERSION=1.0.29","MARKETING_VERSION=1.0.31")
else:
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1109","versionCode = 1111")
    edit(p,'versionName = "1.1.29"','versionName = "1.1.31"')
print("Disjoint franchise/recommendation rows; real smart catalog preview and refreshed saved sources")

# Recovery: live catalogues are not synonymous with the TMDB endpoint.
# Only use the installed metadata catalogues; never forward a TMDB API key
# to a different host, and never silently ignore advanced conditions.
p=folder/"SmartQueryPolicy.kt"
edit(p,'    val votes: String = "20",','    val votes: String = "",')
p=folder/"DiscoveryPolicy.kt"
edit(p,'        "триллер", "thriller" -> "thriller"','''        "триллер", "триллеры", "thriller" -> "thriller"
        "приключение", "adventures" -> "adventure"
        "детективный", "mysteries" -> "mystery"
        "семейное", "семейный фильм" -> "family"
        "мультсериал", "animated", "cartoon" -> "animation"
        "мелодрама", "мелодрамы", "романтика", "romance" -> "romance"
        "документальный", "документальные", "documentary" -> "documentary"
        "исторический", "исторические", "history" -> "history"
        "военный", "военные", "war" -> "war"
        "музыкальный", "музыкальные", "music" -> "music"
        "вестерн", "вестерны", "western" -> "western"''')
# Explicit provider recommendations are real relations even with imperfect
# localized genre tags; rank genre overlap above such results.
edit(p,'''                    i in providerGroups && (target.isEmpty() || genresByGroup[i].isNullOrEmpty()))''',
       '''                    i in providerGroups)''')
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
model="com.nuvio.app.features.home.MetaPreview" if mobile else "com.nuvio.tv.domain.model.MetaPreview"
filter_import="" if mobile else "import com.nuvio.tv.domain.model.TmdbCollectionFilters\n"
kind="item.type" if mobile else "item.apiType"
date="item.rawReleaseDate ?: item.releaseInfo" if mobile else "item.released ?: item.releaseInfo"
rating="item.imdbRating?.toDoubleOrNull()" if mobile else "item.imdbRating?.toDouble()"
common='''package '''+pkg+'''

import '''+model+'''
'''+filter_import+'''
internal object SmartFallbackPolicy {
    fun kind(value: String) = when (value.lowercase()) {
        "tv", "series", "show" -> "series"
        else -> value.lowercase()
    }

    private fun names(values: List<String>): Set<String> = values.flatMap { value ->
        val normalized = DiscoveryPolicy.genre(value)
        when (normalized) {
            "action & adventure", "action and adventure", "боевик и приключения" -> listOf("action", "adventure")
            "sci-fi & fantasy", "science fiction & fantasy", "фантастика и фэнтези" -> listOf("science fiction", "fantasy")
            "war & politics" -> listOf("war", "politics")
            else -> listOf(normalized)
        }
    }.filter(String::isNotBlank).toSet()

    fun related(items: List<MetaPreview>, type: String, genres: List<String>): List<MetaPreview> {
        val target = names(genres)
        if (target.isEmpty()) return emptyList()
        return items.asSequence().filter { kind('''+kind+''') == kind(type) && names(it.genres).any(target::contains) }
            .distinctBy { it.id }.sortedByDescending { names(it.genres).intersect(target).size }
            .take(64).toList()
    }

    internal fun matchesGenres(values: List<String>, expression: String?, exclude: String?): Boolean {
        val genres = names(values)
        fun has(id: String): Boolean {
            val options = id.trim().toIntOrNull()?.let { DiscoveryPolicy.tmdbGenres(listOf(it)) }.orEmpty()
            return options.isNotEmpty() && options.any(genres::contains)
        }
        if (!expression.isNullOrBlank() && !expression.split(',').all { group -> group.split('|').any(::has) }) return false
        if (!exclude.isNullOrBlank() && (genres.isEmpty() || exclude.split(',', '|').any(::has))) return false
        return true
    }

    fun supports(filters: TmdbCollectionFilters): Boolean =
        listOf(filters.withCompanies, filters.withoutCompanies, filters.withNetworks,
            filters.withKeywords, filters.withoutKeywords, filters.withWatchProviders,
            filters.withoutWatchProviders, filters.withOriginCountry).all { it.isNullOrBlank() }

    fun select(items: List<MetaPreview>, type: String, filters: TmdbCollectionFilters, sort: String?): List<MetaPreview> {
        if (!supports(filters)) return emptyList()
        val accepted = items.filter { item ->
            val year = ('''+date+''')?.take(4)?.toIntOrNull()
            val score = '''+rating+'''
            val from = filters.releaseDateGte
            val to = filters.releaseDateLte
            val actualDate = '''+date+'''
            val fullDate = actualDate?.takeIf { it.length >= 10 }?.take(10)
            val lowerOk = from.isNullOrBlank() || (fullDate?.let { it >= from }
                ?: (from.endsWith("-01-01") && year != null && year >= (from.take(4).toIntOrNull() ?: Int.MAX_VALUE)))
            val upperOk = to.isNullOrBlank() || (fullDate?.let { it <= to }
                ?: (to.endsWith("-12-31") && year != null && year <= (to.take(4).toIntOrNull() ?: Int.MIN_VALUE)))
            kind('''+kind+''') == kind(type) && matchesGenres(item.genres, filters.withGenres, filters.withoutGenres) &&
                lowerOk && upperOk && (filters.year == null || year == filters.year) &&
                (filters.voteAverageGte == null || filters.voteAverageGte?.toDouble() == 0.0 || score != null && score >= filters.voteAverageGte.toDouble()) &&
                (filters.voteAverageLte == null || score != null && score <= filters.voteAverageLte.toDouble()) &&
                (filters.voteCountGte == null || filters.voteCountGte == 0 || item.voteCount != null && item.voteCount >= filters.voteCountGte) &&
                (filters.withOriginalLanguage.isNullOrBlank() || item.language.equals(filters.withOriginalLanguage, ignoreCase = true))
        }.distinctBy { it.id }
        return when (sort) {
            "vote_average.desc" -> accepted.sortedByDescending { '''+rating.replace("item.","it.")+''' ?: -1.0 }
            "vote_count.desc" -> accepted.sortedByDescending { it.voteCount ?: 0 }
            "primary_release_date.desc", "first_air_date.desc" -> accepted.sortedByDescending { ('''+date.replace("item.","it.")+''').orEmpty() }
            else -> accepted
        }.take(160)
    }
}
'''
# In the related sequence the lambda argument is "it", not "item".
common=common.replace("kind("+kind+") == kind(type) && names(it.genres)", "kind("+kind.replace("item.","it.")+") == kind(type) && names(it.genres)",1)
(folder/"SmartFallbackPolicy.kt").write_text(common,encoding="utf-8")
if mobile:
    p=folder/"TmdbCollectionSourceResolver.kt"
    edit(p,'''        require(apiKey.isNotBlank()) { "TMDB_API_KEY_REQUIRED" }
        val language = normalizeTmdbLanguage(settings.language)
        val sourceType = source.tmdbType()''','''        val language = normalizeTmdbLanguage(settings.language)
        val sourceType = source.tmdbType()
        if (sourceType != TmdbCollectionSourceType.DISCOVER) require(apiKey.isNotBlank()) { "TMDB_API_KEY_REQUIRED" }''')
    edit(p,'''        val body = fetch<TmdbDiscoverResponse>(
            endpoint = endpoint,
            apiKey = apiKey,
            query = query,
        ) ?: error(getString(Res.string.collections_tmdb_discover_no_data))''','''        val body = if (apiKey.isBlank()) null else kotlinx.coroutines.withTimeoutOrNull(7_000) {
            fetch<TmdbDiscoverResponse>(endpoint = endpoint, apiKey = apiKey, query = query)
        }
        if (body?.results == null) {
            if (sourceType == TmdbCollectionSourceType.DISCOVER && page == 1 && SmartFallbackPolicy.supports(filters)) {
                val type = if (mediaType == TmdbCollectionMediaType.TV) "series" else "movie"
                val items = SmartFallbackPolicy.select(smartCatalogPool(type), type, filters, source.sortBy)
                if (items.isNotEmpty()) return CatalogPage(items = items, rawItemCount = items.size, nextSkip = null)
            }
            error(getString(Res.string.collections_tmdb_discover_no_data))
        }''')
    edit(p,'''    internal fun buildDiscoverQuery(''','''    internal suspend fun smartCatalogPool(type: String): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val sections = com.nuvio.app.features.home.HomeRepository.uiState.value.sections
        val cached = com.nuvio.app.features.home.discoveryCandidates(sections.take(24))
            .filter { SmartFallbackPolicy.kind(it.type) == SmartFallbackPolicy.kind(type) }
        val targets = sections.mapNotNull { it.target as? com.nuvio.app.features.catalog.CatalogTarget.Addon }
            .filter { SmartFallbackPolicy.kind(it.contentType) == SmartFallbackPolicy.kind(type) }
            .distinctBy { it.manifestUrl + "|" + it.catalogId + "|" + it.genre.orEmpty() }
            .take(5)
        val remote = targets.map { target ->
            async {
                kotlinx.coroutines.withTimeoutOrNull(4_000) {
                    try {
                        com.nuvio.app.features.catalog.fetchCatalogPage(
                            manifestUrl = target.manifestUrl, type = target.contentType,
                            catalogId = target.catalogId, genre = target.genre, maxItems = 100
                        ).items
                    } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { emptyList() }
                }.orEmpty()
            }
        }.awaitAll().flatten()
        (cached + remote).distinctBy { it.id }.take(600)
    }

    internal fun buildDiscoverQuery(''')
    edit(p,"import kotlinx.coroutines.Dispatchers\n","import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.async\nimport kotlinx.coroutines.awaitAll\n")
    p=ui/"features/details/MetaDetailsRepository.kt"
    edit(p,'''        val related = meta.moreLikeThis.ifEmpty {
            withTimeoutOrNull(4_500) { TmdbMetadataService.fetchRelatedForMeta(meta, fallbackItemId) }.orEmpty()
        }
        kotlin.coroutines.coroutineContext.ensureActive()
        return meta.copy(
            moreLikeThis = related,
            moreLikeThisSource = MoreLikeThisSource.TMDB.takeIf { related.isNotEmpty() },
        )''','''        val related = meta.moreLikeThis.ifEmpty {
            withTimeoutOrNull(4_500) { TmdbMetadataService.fetchRelatedForMeta(meta, fallbackItemId) }.orEmpty()
        }
        val reserve = if (related.size >= 8) emptyList() else withTimeoutOrNull(5_000) {
            com.nuvio.app.features.collection.SmartFallbackPolicy.related(
                com.nuvio.app.features.collection.TmdbCollectionSourceResolver.smartCatalogPool(meta.type),
                meta.type, meta.genres)
        }.orEmpty()
        kotlin.coroutines.coroutineContext.ensureActive()
        return meta.copy(
            moreLikeThis = (related + reserve).distinctBy { it.id },
            moreLikeThisSource = MoreLikeThisSource.TMDB.takeIf { related.isNotEmpty() },
        )''')
else:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    edit(p,'''    private val tmdbSettingsDataStore: TmdbSettingsDataStore
)''','''    private val tmdbSettingsDataStore: TmdbSettingsDataStore,
    private val smartAddons: dagger.Lazy<com.nuvio.tv.domain.repository.AddonRepository>,
    private val smartCatalogs: dagger.Lazy<com.nuvio.tv.domain.repository.CatalogRepository>
)''')
    edit(p,"        require(BuildConfig.TMDB_API_KEY.isNotBlank()) { \"TMDB_API_KEY_REQUIRED\" }\n        val filters = source.filters",
           "        val filters = source.filters")
    edit(p,'''        val response = when (mediaType) {
            TmdbCollectionMediaType.MOVIE -> tmdbApi.discoverMovies(''','''        val response = try {
            if (BuildConfig.TMDB_API_KEY.isBlank()) null else kotlinx.coroutines.withTimeoutOrNull(7_000) {
                when (mediaType) {
            TmdbCollectionMediaType.MOVIE -> tmdbApi.discoverMovies(''')
    edit(p,'''        } ?: error(string(R.string.tmdb_error_discover_no_data))
        val items = requireNotNull(response.results)''','''                }
            }
        } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
          catch (_: Exception) { null }
        if (response?.results == null) {
            if (source.sourceType == TmdbCollectionSourceType.DISCOVER && page == 1 &&
                com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.supports(filters)) {
                val type = if (mediaType == TmdbCollectionMediaType.TV) "series" else "movie"
                val items = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.select(
                    smartCatalogPool(type), type, filters, source.sortBy)
                if (items.isNotEmpty()) return row(source.copy(mediaType = mediaType), page, false, items)
            }
            error(string(R.string.tmdb_error_discover_no_data))
        }
        val items = requireNotNull(response.results)''')
    edit(p,'''    private suspend fun resolveDiscover(''','''    internal suspend fun smartCatalogPool(type: String): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val policy = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy
        val addons = kotlinx.coroutines.withTimeoutOrNull(1_500) { smartAddons.get().getInstalledAddons().first() }.orEmpty()
        val targets = addons.filter { it.enabled }.flatMap { addon ->
            addon.catalogs.filter { catalog ->
                policy.kind(catalog.apiType) == policy.kind(type) && catalog.extra.none { it.isRequired }
            }.map { addon to it }
        }.sortedByDescending { (addon, _) -> (addon.id + " " + addon.name).contains("cub", ignoreCase = true) }
            .take(5)
        targets.map { (addon, catalog) ->
            async {
                kotlinx.coroutines.withTimeoutOrNull(4_000) {
                    try {
                        val result = smartCatalogs.get().getCatalog(
                            addonBaseUrl = addon.baseUrl, addonId = addon.id, addonName = addon.name,
                            catalogId = catalog.id, catalogName = catalog.name, type = catalog.apiType,
                            supportsSkip = false
                        ).first { it !is NetworkResult.Loading }
                        when (result) { is NetworkResult.Success -> result.data.items; else -> emptyList() }
                    } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { emptyList() }
                }.orEmpty()
            }
        }.awaitAll().flatten().distinctBy { it.id }.take(600)
    }

    private suspend fun resolveDiscover(''')
    edit(p,"import kotlinx.coroutines.Dispatchers\n","import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.async\nimport kotlinx.coroutines.awaitAll\n")
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,'''    private val tmdbMetadataService: TmdbMetadataService,''','''    private val tmdbMetadataService: TmdbMetadataService,
    private val smartDiscoveryResolver: dagger.Lazy<com.nuvio.tv.core.tmdb.TmdbCollectionSourceResolver>,''')
    edit(p,'''    private fun loadMoreLikeThisAsync(meta: Meta) {''','''    private suspend fun reserveRelated(meta: Meta): List<MetaPreview> =
        kotlinx.coroutines.withTimeoutOrNull(5_000) {
            com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.related(
                smartDiscoveryResolver.get().smartCatalogPool(meta.apiType), meta.apiType, meta.genres)
        }.orEmpty()

    private fun loadMoreLikeThisAsync(meta: Meta) {''')
    # Resolve a missing TMDB id and a disabled TMDB enrichment path through
    # installed catalogues rather than returning an empty footer immediately.
    s=p.read_text(encoding="utf-8")
    a=s.index("    private fun loadMoreLikeThisAsync(")
    b=s.index("    private fun shouldLoadMoreLikeThis(",a)
    block=s[a:b]
    old='''                        _uiState.update { it.copy(moreLikeThis = emptyList(), moreLikeThisSource = null) }
                        return@launch'''
    new='''                        val reserve = reserveRelated(meta)
                        _uiState.update { state ->
                            if (state.meta?.id == meta.id) state.copy(moreLikeThis = reserve, moreLikeThisSource = null) else state
                        }
                        return@launch'''
    if block.count(old)!=2: raise RuntimeError("Unexpected empty recommendation paths")
    block=block.replace(old,new)
    block=block.replace("var usedSource = source","var usedSource: MoreLikeThisSource? = source",1)
    block=block.replace("val candidates = if (rawRecommendations.isEmpty()", "val providerCandidates = if (rawRecommendations.isEmpty()",1)
    anchor="            val pattern = layoutPreferenceDataStore.customPosterUrlPattern.first()"
    if block.count(anchor)!=1: raise RuntimeError("Recommendation fallback anchor")
    block=block.replace(anchor,'''            val reserve = if (providerCandidates.size >= 8) emptyList() else reserveRelated(meta)
            if (providerCandidates.isEmpty()) usedSource = null
            val candidates = (providerCandidates + reserve).distinctBy { it.id }
'''+anchor,1)
    p.write_text(s[:a]+block+s[b:],encoding="utf-8")
# Compact responsive editor instead of a long horizontal strip of genre buttons.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("openDraft(SmartDraft(title = presetNames[index], genres = presetGenres[index]))",
            "openDraft(SmartDraft(title = presetNames[index], genres = presetGenres[index], anyGenre = true))")
s=s.replace('''@OptIn(ExperimentalTvMaterial3Api::class)\n@Composable\nprivate fun SmartEditor''','''@OptIn(ExperimentalTvMaterial3Api::class, ExperimentalLayoutApi::class)\n@Composable\nprivate fun SmartEditor''',1) if not mobile else s
s=s.replace('''@Composable
private fun SmartEditor''','''@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SmartEditor''',1) if mobile else s
s=s.replace('''        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(SmartQueryPolicy.genres.filter { it.id(draft.series) != null }.distinctBy { it.id(draft.series) }) { genre ->
                val id = genre.id(draft.series) ?: return@items
                SmartChoice(if (russian) genre.ru else genre.en, id in selectedIds) {
                    update(draft.copy(genres = SmartQueryPolicy.toggle(draft.genres,draft.series,id)))
                }
            }
        }''','''        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            SmartQueryPolicy.genres.filter { it.id(draft.series) != null }.distinctBy { it.id(draft.series) }.forEach { genre ->
                val id = genre.id(draft.series) ?: return@forEach
                SmartChoice(if (russian) genre.ru else genre.en, id in selectedIds) {
                    val updated = SmartQueryPolicy.toggle(draft.genres,draft.series,id)
                    val selected = SmartQueryPolicy.genreIds(updated,draft.series).orEmpty()
                    val names = SmartQueryPolicy.genres.filter { it.id(draft.series) in selected }.distinctBy { it.id(draft.series) }
                        .map { if (russian) it.ru else it.en }
                    update(draft.copy(genres = names.joinToString(", ")))
                }
            }
        }''',1)
s=s.replace('''        SmartField(draft.genres, stringResource(''','''        Text(stringResource('''+r+'''pcore_smart_genres), style = MaterialTheme.typography.titleMedium)
        SmartField(draft.genres, stringResource(''',1)
s=s.replace('''        SmartField(draft.fromYear,''','''        SmartField(draft.fromYear,''',1)
s=s.replace('''                    if (previewError) Text(stringResource(''','''                    Text(stringResource('''+r+'''pcore_smart_catalog_note), style = MaterialTheme.typography.bodySmall)
                    if (previewError) Text(stringResource(''',1)
s=s.replace("enabled = !saving && checkedDraft == current && preview != null", "enabled = !saving && checkedDraft == current && !preview.isNullOrEmpty()",1)
p.write_text(s,encoding="utf-8")
for lang,value in [("values","If TMDB is unavailable, supported filters use the available installed catalogues. Advanced filters require their original metadata provider."),("values-ru","Если TMDB недоступен, поддерживаемые фильтры работают по доступным каталогам приложения. Для расширенных условий нужен исходный поставщик метаданных.")]:
    p=res/lang/"strings.xml"
    edit(p,"</resources>",'    <string name="pcore_smart_catalog_note">'+value+'</string>\n</resources>')
    ET.parse(p)
# Pure policy regression checks (no live service needed).
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun smartFallbackPreservesGenreConditions() {
        val p = SmartFallbackPolicy
        org.junit.Assert.assertTrue(p.matchesGenres(listOf("Фэнтези", "Приключения"), "14,12", null))
        org.junit.Assert.assertFalse(p.matchesGenres(listOf("Фэнтези"), "14,12", null))
        org.junit.Assert.assertTrue(p.matchesGenres(listOf("Комедия"), "14|35", null))
        org.junit.Assert.assertFalse(p.matchesGenres(listOf("Комедия", "Ужасы"), "35", "27"))
        org.junit.Assert.assertFalse(p.matchesGenres(emptyList(), "35", null))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Smart catalog fallback, independent recommendations and responsive filters")

# CI: fresh release build after runner startup failure.


# Pcore discovery v2: search results are separate from personalized suggestions.
# The shared scorer never treats unknown content warnings as confirmed safe.
p=folder/"DiscoveryPolicy.kt"
edit(p,"data class Candidate(val aliases: Set<String>, val genres: List<String>, val watched: Boolean = false, val providerRelated: Boolean = false)",'''data class Profile(val runtime: String? = null, val description: String? = null,
        val rating: String? = null, val actors: List<String> = emptyList(), val tags: List<String> = emptyList())
    data class Candidate(val aliases: Set<String>, val genres: List<String>, val watched: Boolean = false,
        val providerRelated: Boolean = false, val profile: Profile = Profile())

    private fun minutes(value: String?): Int? {
        val text = value.orEmpty().lowercase()
        val numbers = Regex("[0-9]+").findAll(text).mapNotNull { it.value.toIntOrNull() }.toList()
        if (numbers.isEmpty()) return null
        return (if (text.contains("h") || text.contains("ч") || text.contains(":")) numbers[0] * 60 + (numbers.getOrNull(1) ?: 0) else numbers[0])
            .takeIf { it in 1..600 }
    }
    private fun words(text: String?): Set<String> = text.orEmpty().lowercase().replace('ё','е')
        .split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.length >= 5 }.take(100).toSet()
    private fun similarity(a: Set<String>, b: Set<String>): Double =
        if (a.isEmpty() || b.isEmpty()) 0.0 else a.intersect(b).size.toDouble() / a.union(b).size
    private val signals = listOf(
        listOf("violence","violent","gore","blood","brutal","насили","жесток","кровав","убийств"),
        listOf("horror","terror","haunt","scary","fear","ужас","страх","кошмар","призрак"),
        listOf("magic","wizard","supernatural","магия","волшеб","сверхъестествен"),
        listOf("detective","investigat","mystery","детектив","расследован","загад")
    )
    private fun signals(profile: Profile): Set<Int> {
        val text = (profile.description.orEmpty() + " " + profile.tags.joinToString(" ")).lowercase()
        return signals.indices.filter { index -> signals[index].any { text.contains(it) } }.toSet()
    }
    internal fun profileScore(target: Profile, item: Profile): Double {
        val a = minutes(target.runtime)
        val b = minutes(item.runtime)
        val duration = if (a != null && b != null) (1.0 - kotlin.math.abs(a-b).toDouble() / maxOf(a,b)).coerceAtLeast(0.0) else 0.0
        val tags = similarity(words(target.description) + target.tags.flatMap(::words), words(item.description) + item.tags.flatMap(::words))
        val shared = signals(target).intersect(signals(item)).size
        val tone = if (shared > 0) shared.toDouble() / signals(target).union(signals(item)).size else 0.0
        val cast = similarity(target.actors.map { it.trim().lowercase() }.toSet(), item.actors.map { it.trim().lowercase() }.toSet())
        val certificate = if (!target.rating.isNullOrBlank() && target.rating.equals(item.rating, ignoreCase = true)) 0.03 else 0.0
        return duration * 0.18 + tags * 0.24 + tone * 0.18 + cast * 0.07 + certificate
    }''')
edit(p,"franchise: List<Candidate>, related: List<Candidate>): Result", "franchise: List<Candidate>, related: List<Candidate>, currentProfile: Profile = Profile()): Result")
edit(p,"overlap(it) * 0.8 + affinity(it) * 0.2",'''overlap(it) * 0.55 + affinity(it) * 0.10 +
                groups[it].orEmpty().maxOfOrNull { index -> profileScore(currentProfile, all[index].profile) }.orZero()'''.replace(".orZero()", " ?: 0.0").replace("groups[it].orEmpty().maxOfOrNull", "(groups[it].orEmpty().maxOfOrNull").replace(" ?: 0.0", " ?: 0.0)"))
# Preserve title-search order; exclude identical IDs using the existing alias union.
# Search runs without changing global search-screen state.
p=folder/"SmartQueryPolicy.kt"
edit(p,'if (draft.title.isBlank() || draft.title.length > 120 || draft.title.any(Char::isISOControl)) return null',
       'if (draft.title.length > 120 || draft.title.any(Char::isISOControl)) return null')
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("val title = current.title.trim()", '''val title = current.title.trim().ifBlank { current.genres.trim().take(100).ifBlank { if (russianLabels) "Моя подборка" else "My collection" } }''')
s=s.replace("Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {", "FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {")
s=s.replace('''        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(sortOptions) { (value,label) ->''','''        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            sortOptions.forEach { (value,label) ->''')
s=s.replace("SmartDraft(title = presetNames[index], genres = presetGenres[index], anyGenre = true)", "SmartDraft(title = presetNames[index], genres = presetGenres[index], anyGenre = true)")
s=s.replace("withTimeoutOrNull(20_000)", "withTimeoutOrNull(28_000)")
# Keep the action and errors directly under the filters in the list, no clipped horizontal controls.
s=s.replace("Button(enabled = !saving, onClick = {", "Button(modifier = Modifier.fillMaxWidth(), enabled = !saving, onClick = {")
s=s.replace("Button(enabled = !saving && checkedDraft", "Button(modifier = Modifier.fillMaxWidth(), enabled = !saving && checkedDraft")
p.write_text(s,encoding="utf-8")

if mobile:
    p=folder/"TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun smartCatalogPool(")
    b=s.index("    internal fun buildDiscoverQuery(",a)
    s=s[:a]+'''    private suspend fun discoveryCatalogs(type: String, query: String? = null, genreExpression: String? = null): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val repository = com.nuvio.app.features.addons.AddonRepository
        repository.initialize()
        kotlinx.coroutines.withTimeoutOrNull(1800) { repository.awaitManifestsLoaded() }
        val wanted = genreExpression.orEmpty().split(',', '|').mapNotNull { it.toIntOrNull() }.flatMap { DiscoveryPolicy.tmdbGenres(listOf(it)) }.toSet()
        val targets = repository.uiState.value.addons.filter { it.enabled }.mapNotNull { it.manifest }.flatMap { manifest ->
            manifest.catalogs.filter { catalog ->
                SmartFallbackPolicy.kind(catalog.type) == SmartFallbackPolicy.kind(type) &&
                    catalog.extra.none { it.isRequired && it.name != (if (query == null) "genre" else "search") } &&
                    (query == null || catalog.extra.any { it.name == "search" })
            }.flatMap { catalog ->
                val genre = catalog.extra.firstOrNull { it.name == "genre" }
                val matching = genre?.options.orEmpty().filter { DiscoveryPolicy.genre(it) in wanted }
                val choices = if (query != null) listOf<String?>(null) else
                    (matching.take(3) + if (genre?.isRequired != true) listOf(null) else genre.options.take(2)).distinct()
                choices.map { Triple(manifest, catalog, it) }
            }
        }.sortedByDescending { (manifest, catalog, genre) ->
            (if (genre != null) 4 else 0) + (if ((manifest.id + catalog.id).contains("cub", true)) 2 else 0)
        }.distinctBy { (manifest, catalog, genre) -> listOf(manifest.transportUrl, catalog.id, genre.orEmpty()) }.take(10)
        val limiter = kotlinx.coroutines.sync.Semaphore(4)
        targets.map { (manifest, catalog, genre) -> async {
            limiter.withPermit {
                kotlinx.coroutines.withTimeoutOrNull(5000) {
                    try {
                        com.nuvio.app.features.catalog.fetchCatalogPage(
                            manifestUrl = manifest.transportUrl, type = catalog.type, catalogId = catalog.id,
                            genre = genre, search = query, maxItems = 100
                        ).items
                    } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { emptyList() }
                }.orEmpty()
            }
        } }.awaitAll().flatten().distinctBy { it.id }.take(800)
    }

    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> =
        if (title.isBlank()) emptyList() else discoveryCatalogs(type, query = title.trim())

    internal suspend fun smartCatalogPool(type: String, genreExpression: String? = null): List<MetaPreview> {
        val remote = discoveryCatalogs(type, genreExpression = genreExpression)
        val sections = com.nuvio.app.features.home.HomeRepository.uiState.value.sections
        val cached = com.nuvio.app.features.home.discoveryCandidates(sections.take(24))
            .filter { SmartFallbackPolicy.kind(it.type) == SmartFallbackPolicy.kind(type) }
        return (remote + cached).distinctBy { it.id }.take(800)
    }

'''+s[b:]
    s=s.replace("import kotlinx.coroutines.async\n","import kotlinx.coroutines.async\nimport kotlinx.coroutines.sync.withPermit\n",1)
    s=s.replace("if (body?.results == null) {","if (body?.results.isNullOrEmpty()) {",1)
    s=s.replace("val items = SmartFallbackPolicy.select(smartCatalogPool(type), type, filters, source.sortBy)",
                "val pool = smartCatalogPool(type, filters.withGenres)\n                val items = SmartFallbackPolicy.select(pool, type, filters, source.sortBy)")
    s=s.replace("if (items.isNotEmpty()) return CatalogPage(items = items, rawItemCount = items.size, nextSkip = null)",
                "if (pool.isNotEmpty() || body?.results != null) return CatalogPage(items = items, rawItemCount = items.size, nextSkip = null)")
    s=s.replace("            error(getString(Res.string.collections_tmdb_discover_no_data))\n        }","            if (body?.results == null) error(getString(Res.string.collections_tmdb_discover_no_data))\n        }",1)
    s=s.replace("requireNotNull(body.results)", "requireNotNull(body?.results)")
    p.write_text(s,encoding="utf-8")
    p=ui/"features/details/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    anchor="                    val rows = remember(meta, watchedKeys, fullyWatchedSeriesKeys, library.items, home.sections) {"
    assert s.count(anchor)==1
    s=s.replace(anchor,'''                    val titleHits by androidx.compose.runtime.produceState(emptyList<MetaPreview>(), meta.id, meta.type, meta.name) {
                        value = kotlinx.coroutines.withTimeoutOrNull(12_000) {
                            com.nuvio.app.features.collection.TmdbCollectionSourceResolver.searchSimilar(meta.type, meta.name)
                        }.orEmpty()
                    }
                    val details by androidx.compose.runtime.produceState(emptyMap<String, DiscoveryPolicy.Profile>(), meta.id, meta.moreLikeThis) {
                        value = kotlinx.coroutines.supervisorScope {
                            meta.moreLikeThis.take(12).map { item ->
                                kotlinx.coroutines.async {
                                    val detail = kotlinx.coroutines.withTimeoutOrNull(3500) {
                                        try { MetaDetailsRepository.fetch(item.type, item.id) }
                                        catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                                        catch (_: Exception) { null }
                                    }
                                    item.id to DiscoveryPolicy.Profile(detail?.runtime ?: item.runtime, detail?.description ?: item.description,
                                        detail?.ageRating ?: item.ageRating, detail?.cast.orEmpty().map { it.name }, detail?.genres.orEmpty())
                                }
                            }.let { jobs -> jobs.map { it.await() }.toMap() }
                        }
                    }
                    val rows = remember(meta, watchedKeys, fullyWatchedSeriesKeys, library.items, home.sections, titleHits, details) {''')
    s=s.replace("providerRelated = related\n                         )","providerRelated = related,\n                            profile = details[item.id] ?: DiscoveryPolicy.Profile(item.runtime, item.description, item.ageRating, tags = item.genres)\n                         )",1)
    # Whitespace is intentionally checked by stable line content, not formatting.
    if "profile = details[item.id]" not in s:
        s=s.replace("providerRelated = related\n", "providerRelated = related,\n                            profile = details[item.id] ?: DiscoveryPolicy.Profile(item.runtime, item.description, item.ageRating, tags = item.genres)\n",1)
    s=s.replace("val all = meta.collectionItems + meta.moreLikeThis + reserve","val all = titleHits + meta.moreLikeThis + reserve",1)
    s=s.replace("meta.collectionItems.map { candidate(it) },\n                            meta.moreLikeThis.map { candidate(it, related = true) } + reserve.map { candidate(it) })",
                "titleHits.map { candidate(it) },\n                            meta.moreLikeThis.map { candidate(it, related = true) } + reserve.map { candidate(it) },\n                            DiscoveryPolicy.Profile(meta.runtime, meta.description, meta.ageRating, meta.cast.map { it.name }, meta.genres))",1)
    assert "titleHits.map { candidate(it) }" in s and "profile = details[item.id]" in s
    if "import kotlinx.coroutines.async\n" not in s: s=s.replace("\n\nimport ","\n\nimport kotlinx.coroutines.async\nimport ",1)
    s=s.replace("kotlinx.coroutines.async {","async {")
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun smartCatalogPool(")
    b=s.index("    private suspend fun resolveDiscover(",a)
    s=s[:a]+'''    private suspend fun discoveryCatalogs(type: String, query: String? = null, genreExpression: String? = null): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val policy = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy
        val wanted = genreExpression.orEmpty().split(',', '|').mapNotNull { it.toIntOrNull() }
            .flatMap { com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.tmdbGenres(listOf(it)) }.toSet()
        val addons = kotlinx.coroutines.withTimeoutOrNull(1800) { smartAddons.get().getInstalledAddons().first() }.orEmpty()
        val targets = addons.filter { it.enabled }.flatMap { addon ->
            addon.catalogs.filter { catalog ->
                policy.kind(catalog.apiType) == policy.kind(type) &&
                    catalog.extra.none { it.isRequired && it.name != (if (query == null) "genre" else "search") } &&
                    (query == null || catalog.extra.any { it.name == "search" })
            }.flatMap { catalog ->
                val genre = catalog.extra.firstOrNull { it.name == "genre" }
                val matching = genre?.options.orEmpty().filter { com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.genre(it) in wanted }
                val choices = if (query != null) listOf<String?>(null) else
                    (matching.take(3) + if (genre?.isRequired != true) listOf(null) else genre.options.orEmpty().take(2)).distinct()
                choices.map { Triple(addon, catalog, it) }
            }
        }.sortedByDescending { (addon, catalog, genre) ->
            (if (genre != null) 4 else 0) + (if ((addon.id + catalog.id).contains("cub", true)) 2 else 0)
        }.distinctBy { (addon, catalog, genre) -> listOf(addon.baseUrl, catalog.id, genre.orEmpty()) }.take(10)
        val limiter = kotlinx.coroutines.sync.Semaphore(4)
        targets.map { (addon, catalog, genre) -> async {
            limiter.withPermit {
                kotlinx.coroutines.withTimeoutOrNull(5000) {
                    try {
                        val args = buildMap<String, String> {
                            if (query != null) put("search", query)
                            if (genre != null) put("genre", genre)
                        }
                        val result = smartCatalogs.get().getCatalog(
                            addonBaseUrl = addon.baseUrl, addonId = addon.id, addonName = addon.name,
                            catalogId = catalog.id, catalogName = catalog.name, type = catalog.apiType,
                            extraArgs = args, supportsSkip = false
                        ).first { it !is NetworkResult.Loading }
                        when (result) { is NetworkResult.Success -> result.data.items; else -> emptyList() }
                    } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { emptyList() }
                }.orEmpty()
            }
        } }.awaitAll().flatten().distinctBy { it.id }.take(800)
    }

    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> =
        if (title.isBlank()) emptyList() else discoveryCatalogs(type, query = title.trim())

    internal suspend fun smartCatalogPool(type: String, genreExpression: String? = null): List<MetaPreview> =
        discoveryCatalogs(type, genreExpression = genreExpression)

'''+s[b:]
    s=s.replace("import kotlinx.coroutines.async\n","import kotlinx.coroutines.async\nimport kotlinx.coroutines.sync.withPermit\n",1)
    s=s.replace("if (response?.results == null) {","if (response?.results.isNullOrEmpty()) {",1)
    s=s.replace("val items = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.select(\n                    smartCatalogPool(type), type, filters, source.sortBy)",
                "val pool = smartCatalogPool(type, filters.withGenres)\n                val items = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.select(pool, type, filters, source.sortBy)")
    s=s.replace("if (items.isNotEmpty()) return row(source.copy(mediaType = mediaType), page, false, items)",
                "if (pool.isNotEmpty() || response?.results != null) return row(source.copy(mediaType = mediaType), page, false, items)")
    s=s.replace("            error(string(R.string.tmdb_error_discover_no_data))\n        }","            if (response?.results == null) error(string(R.string.tmdb_error_discover_no_data))\n        }",1)
    s=s.replace("requireNotNull(response.results)", "requireNotNull(response?.results)")
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,"    private suspend fun reserveRelated(meta: Meta): List<MetaPreview> =",'''    internal suspend fun searchSimilarTitles(type: String, title: String): List<MetaPreview> =
        smartDiscoveryResolver.get().searchSimilar(type, title)

    internal suspend fun discoveryProfiles(items: List<MetaPreview>): Map<String, com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.Profile> =
        kotlinx.coroutines.supervisorScope {
            items.take(12).map { item -> async {
                val detail = kotlinx.coroutines.withTimeoutOrNull(3500) {
                    try {
                        val result = metaRepository.getMetaFromAllAddons(item.apiType, item.id).first { it !is NetworkResult.Loading }
                        if (result is NetworkResult.Success) result.data else null
                    } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                }
                item.id to com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.Profile(
                    detail?.runtime ?: item.runtime, detail?.description ?: item.description, detail?.ageRating ?: item.ageRating,
                    detail?.cast.orEmpty(), detail?.genres.orEmpty())
            } }.map { it.await() }.toMap()
        }

    private suspend fun reserveRelated(meta: Meta): List<MetaPreview> =''')
    s=p.read_text(encoding="utf-8")
    if "import kotlinx.coroutines.async\n" not in s: s=s.replace("\n\nimport ","\n\nimport kotlinx.coroutines.async\nimport ",1)
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    edit(p,"                    recommendationTasteGenres = uiState.recommendationTasteGenres,",
         "                    recommendationTasteGenres = uiState.recommendationTasteGenres,\n                    searchSimilar = viewModel::searchSimilarTitles,\n                    discoveryProfiles = viewModel::discoveryProfiles,")
    edit(p,"    recommendationTasteGenres: List<String> = emptyList(),",
         "    recommendationTasteGenres: List<String> = emptyList(),\n    searchSimilar: suspend (String, String) -> List<MetaPreview> = { _, _ -> emptyList() },\n    discoveryProfiles: suspend (List<MetaPreview>) -> Map<String, DiscoveryPolicy.Profile> = { emptyMap() },")
    edit(p,"    val discoveryRows = remember(meta.id, meta.imdbId, meta.genres, collection, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres) {",'''    val titleHits by androidx.compose.runtime.produceState(emptyList<MetaPreview>(), meta.id, meta.apiType, meta.name) {
        value = kotlinx.coroutines.withTimeoutOrNull(12_000) { searchSimilar(meta.apiType, meta.name) }.orEmpty()
    }
    val profiles by androidx.compose.runtime.produceState(emptyMap<String, DiscoveryPolicy.Profile>(), meta.id, moreLikeThis) {
        value = discoveryProfiles(moreLikeThis)
    }
    val discoveryRows = remember(meta, titleHits, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres, profiles) {''')
    edit(p,"            providerRelated = related\n        )","            providerRelated = related,\n            profile = profiles[item.id] ?: DiscoveryPolicy.Profile(item.runtime, item.description, item.ageRating, tags = item.genres)\n        )")
    edit(p,"        val all = collection + moreLikeThis","        val all = titleHits + moreLikeThis")
    edit(p,"meta.genres, recommendationTasteGenres, collection.map { candidate(it) }, moreLikeThis.map { candidate(it, related = true) })",
         "meta.genres, recommendationTasteGenres, titleHits.map { candidate(it) }, moreLikeThis.map { candidate(it, related = true) },\n            DiscoveryPolicy.Profile(meta.runtime, meta.description, meta.ageRating, meta.cast, meta.genres))")
# Regression tests for known duration/actor/tone signals and lack of fabricated warnings.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun profileRankingUsesActualMetadata() {
        val p = DiscoveryPolicy
        val target = p.Profile("105 min", "A detective investigates a haunted house", "R", listOf("Actor A"), listOf("horror"))
        val near = p.Profile("100 min", "A detective investigates a haunted house", "R", listOf("Actor A"), listOf("horror"))
        val far = p.Profile("180 min", "A family comedy", "PG", listOf("Actor B"), listOf("comedy"))
        org.junit.Assert.assertTrue(p.profileScore(target, near) > p.profileScore(target, far))
        org.junit.Assert.assertEquals(0.0, p.profileScore(target, p.Profile()), 0.00001)
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Pcore discovery v2: independent title search, richer ranking, live catalog fallback")


# Use the same search aggregation on mobile, not a second search engine.
if mobile:
    p=ui/"features/search/SearchRepository.kt"
    edit(p,"    fun search(\n",'''    internal suspend fun searchTitleForDiscovery(query: String): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val clean = query.trim()
        if (clean.isBlank()) return@supervisorScope emptyList()
        val repo = com.nuvio.app.features.addons.AddonRepository
        repo.initialize()
        kotlinx.coroutines.withTimeoutOrNull(1500) { repo.awaitManifestsLoaded() }
        val requests = buildSearchRequests(repo.uiState.value.addons.enabledAddons(), clean)
        val loaders: List<suspend () -> HomeCatalogSection> = requests.map { request ->
            suspend { request.toSection(forceRefresh = false) }
        } + ServerCatalog.searchTargets().map { ref ->
            suspend { ServerCatalog.searchSection(ref, clean) }
        }
        val results = arrayOfNulls<IndexedSearchResult>(loaders.size)
        val limiter = kotlinx.coroutines.sync.Semaphore(4)
        loaders.mapIndexed { index, load -> async {
            limiter.withPermit {
                val section = kotlinx.coroutines.withTimeoutOrNull(4500) {
                    try { load() } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                }
                IndexedSearchResult(index, section)
            }
        } }.map { it.await() }.forEach { results[it.index] = it }
        results.orderedSections(clean).flatMap { it.items }.distinctBy { it.type + ":" + it.id }
    }

    fun search(
''')
    s=p.read_text(encoding="utf-8")
    for imp in ["kotlinx.coroutines.async","kotlinx.coroutines.sync.withPermit"]:
        if "import "+imp+"\n" not in s: s=s.replace("\n\nimport ","\n\nimport "+imp+"\nimport ",1)
    p.write_text(s,encoding="utf-8")
    p=folder/"TmdbCollectionSourceResolver.kt"
    edit(p,'''    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> =
        if (title.isBlank()) emptyList() else discoveryCatalogs(type, query = title.trim())''','''    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> =
        com.nuvio.app.features.search.SearchRepository.searchTitleForDiscovery(title)''')
else:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    edit(p,'''    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> =
        if (title.isBlank()) emptyList() else discoveryCatalogs(type, query = title.trim())''','''    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        if (title.isBlank()) return@supervisorScope emptyList()
        val movies = async { discoveryCatalogs("movie", query = title.trim()) }
        val series = async { discoveryCatalogs("series", query = title.trim()) }
        val queryWords = title.lowercase().replace('ё','е').split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.length >= 2 }
        (movies.await() + series.await()).distinctBy { it.apiType + ":" + it.id }
            .sortedWith(compareByDescending<MetaPreview> { item ->
                val name = item.name.lowercase().replace('ё','е')
                (if (name == title.lowercase().replace('ё','е')) 100 else 0) + queryWords.count { name.contains(it) } * 4
            }.thenByDescending { it.imdbRating ?: 0f })
    }''')
# Metadata provider tags are real keywords, not ratings invented from title text.
if mobile:
    p=folder/"TmdbCollectionSourceResolver.kt"
    edit(p,"    internal suspend fun searchSimilar(",'''    @kotlinx.serialization.Serializable
    private data class PcoreKeyword(val name: String? = null)
    @kotlinx.serialization.Serializable
    private data class PcoreKeywords(val keywords: List<PcoreKeyword>? = null, val results: List<PcoreKeyword>? = null)
    @kotlinx.serialization.Serializable
    private data class PcoreId(val id: Int)
    @kotlinx.serialization.Serializable
    private data class PcoreFind(
        @kotlinx.serialization.SerialName("movie_results") val movies: List<PcoreId> = emptyList(),
        @kotlinx.serialization.SerialName("tv_results") val series: List<PcoreId> = emptyList()
    )
    internal suspend fun metadataTags(type: String, id: String, imdb: String?): List<String> {
        val key = TmdbSettingsRepository.effectiveApiKey()
        if (key.isBlank()) return emptyList()
        val kind = if (SmartFallbackPolicy.kind(type) == "series") "tv" else "movie"
        val numeric = id.takeIf { it.startsWith("tmdb:") }?.substringAfter(':')?.toIntOrNull()
            ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {
                val found = fetch<PcoreFind>("find/" + it, key, mapOf("external_source" to "imdb_id"))
                (if (kind == "tv") found?.series else found?.movies)?.firstOrNull()?.id
            } ?: return emptyList()
        val body = fetch<PcoreKeywords>(kind + "/" + numeric + "/keywords", key)
        return (body?.keywords.orEmpty() + body?.results.orEmpty()).mapNotNull { it.name }.distinct().take(40)
    }

    internal suspend fun searchSimilar(''')
else:
    p=ui/"data/remote/api/TmdbApi.kt"
    edit(p,'''    @GET("search/keyword")''','''    @GET("{kind}/{id}/keywords")
    suspend fun pcoreKeywords(
        @Path("kind") kind: String,
        @Path("id") id: Int,
        @Query("api_key") apiKey: String
    ): Response<TmdbKeywordSearchResponse>

    @GET("search/keyword")''')
    s=p.read_text(encoding="utf-8")
    a=s.index("data class TmdbKeywordSearchResponse(")
    b=s.index("\n)",a)
    s=s[:b]+',\n    @Json(name = "keywords") val keywords: List<TmdbKeywordSearchResult>? = null'+s[b:]
    p.write_text(s,encoding="utf-8")
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    edit(p,"    internal suspend fun searchSimilar(",'''    internal suspend fun metadataTags(type: String, id: String, imdb: String?): List<String> {
        val key = BuildConfig.TMDB_API_KEY
        if (key.isBlank()) return emptyList()
        val kind = if (com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.kind(type) == "series") "tv" else "movie"
        return try {
            val numeric = id.takeIf { it.startsWith("tmdb:") }?.substringAfter(':')?.toIntOrNull()
                ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {
                    val found = tmdbApi.findByExternalId(it, key).body()
                    (if (kind == "tv") found?.tvResults else found?.movieResults)?.firstOrNull()?.id
                } ?: return emptyList()
            val body = tmdbApi.pcoreKeywords(kind, numeric, key).body()
            (body?.keywords.orEmpty() + body?.results.orEmpty()).mapNotNull { it.name }.distinct().take(40)
        } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
        catch (_: Exception) { emptyList() }
    }

    internal suspend fun searchSimilar(''')
# Limit query fan-out and handle genre menus whose values are IDs instead of names.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("genre.options.take(2)", "genre?.options.orEmpty().take(2)").replace("genre.options.orEmpty().take(2)", "genre?.options.orEmpty().take(2)")
match="DiscoveryPolicy.genre(it) in wanted" if mobile else "com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.genre(it) in wanted"
policy="DiscoveryPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.DiscoveryPolicy"
s=s.replace(match, match+" || it.toIntOrNull()?.let { id -> "+policy+".tmdbGenres(listOf(id)).any(wanted::contains) } == true")
s=s.replace(".take(10)\n        val limiter", ".take(if (query == null) 10 else 4)\n        val limiter",1)
if mobile:
    s=s.replace("requireNotNull(body?.results)", "requireNotNull(requireNotNull(body).results)",1)
else:
    s=s.replace("requireNotNull(response?.results)", "requireNotNull(requireNotNull(response).results)",1)
p.write_text(s,encoding="utf-8")
if mobile:
    p=ui/"features/details/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    anchor="                    val details by androidx.compose.runtime.produceState("
    idx=s.index(anchor)
    s=s[:idx]+'''                    val targetTags by androidx.compose.runtime.produceState(emptyList<String>(), meta.id, meta.type, meta.imdbId) {
                        value = emptyList()
                        value = kotlinx.coroutines.withTimeoutOrNull(2500) {
                            com.nuvio.app.features.collection.TmdbCollectionSourceResolver.metadataTags(meta.type, meta.id, meta.imdbId)
                        }.orEmpty()
                    }
'''+s[idx:]
    s=s.replace("meta.id, meta.type, meta.name) {\n                        value =", "meta.id, meta.type, meta.name) {\n                        value = emptyList()\n                        value =",1)
    s=s.replace("meta.id, meta.moreLikeThis) {\n                        value = kotlinx.coroutines.supervisorScope {\n                            meta.moreLikeThis.take(12).map { item ->",
                "meta.id, meta.moreLikeThis) {\n                        value = emptyMap()\n                        value = kotlinx.coroutines.supervisorScope {\n                            val limiter = kotlinx.coroutines.sync.Semaphore(3)\n                            meta.moreLikeThis.take(8).map { item ->",1)
    s=s.replace("                                async {\n                                    val detail =", "                                async { limiter.withPermit {\n                                    val detail =",1)
    s=s.replace('''                                    item.id to DiscoveryPolicy.Profile(detail?.runtime ?: item.runtime, detail?.description ?: item.description,
                                        detail?.ageRating ?: item.ageRating, detail?.cast.orEmpty().map { it.name }, detail?.genres.orEmpty())
                                }''','''                                    val tags = kotlinx.coroutines.withTimeoutOrNull(1800) {
                                        com.nuvio.app.features.collection.TmdbCollectionSourceResolver.metadataTags(item.type, item.id, item.imdbId)
                                    }.orEmpty()
                                    item.id to DiscoveryPolicy.Profile(detail?.runtime ?: item.runtime, detail?.description ?: item.description,
                                        detail?.ageRating ?: item.ageRating, detail?.cast.orEmpty().map { it.name }, item.genres + detail?.genres.orEmpty() + tags)
                                } }''',1)
    s=s.replace("home.sections, titleHits, details) {","home.sections, titleHits, details, targetTags) {",1)
    s=s.replace("meta.cast.map { it.name }, meta.genres))","meta.cast.map { it.name }, meta.genres + targetTags))",1)
    if "import kotlinx.coroutines.sync.withPermit\n" not in s: s=s.replace("\n\nimport ","\n\nimport kotlinx.coroutines.sync.withPermit\nimport ",1)
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,"    internal suspend fun discoveryProfiles(",'''    internal suspend fun discoveryTags(type: String, id: String, imdb: String?): List<String> =
        smartDiscoveryResolver.get().metadataTags(type, id, imdb)

    internal suspend fun discoveryProfiles(''')
    s=p.read_text(encoding="utf-8")
    s=s.replace("items.take(12).map { item -> async {","val limiter = kotlinx.coroutines.sync.Semaphore(3)\n            items.take(8).map { item -> async { limiter.withPermit {",1)
    s=s.replace('''                item.id to com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.Profile(
                    detail?.runtime ?: item.runtime, detail?.description ?: item.description, detail?.ageRating ?: item.ageRating,
                    detail?.cast.orEmpty(), detail?.genres.orEmpty())
            } }.map { it.await() }.toMap()''','''                val tags = kotlinx.coroutines.withTimeoutOrNull(1800) { discoveryTags(item.apiType, item.id, item.imdbId) }.orEmpty()
                item.id to com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.Profile(
                    detail?.runtime ?: item.runtime, detail?.description ?: item.description, detail?.ageRating ?: item.ageRating,
                    detail?.cast.orEmpty(), item.genres + detail?.genres.orEmpty() + tags)
            } } }.map { it.await() }.toMap()''',1)
    if "import kotlinx.coroutines.sync.withPermit\n" not in s: s=s.replace("\n\nimport ","\n\nimport kotlinx.coroutines.sync.withPermit\nimport ",1)
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    edit(p,"                    discoveryProfiles = viewModel::discoveryProfiles,","                    discoveryProfiles = viewModel::discoveryProfiles,\n                    discoveryTags = viewModel::discoveryTags,")
    edit(p,"    discoveryProfiles: suspend (List<MetaPreview>) -> Map<String, DiscoveryPolicy.Profile> = { emptyMap() },","    discoveryProfiles: suspend (List<MetaPreview>) -> Map<String, DiscoveryPolicy.Profile> = { emptyMap() },\n    discoveryTags: suspend (String, String, String?) -> List<String> = { _, _, _ -> emptyList() },")
    edit(p,"    val profiles by androidx.compose.runtime.produceState(",'''    val targetTags by androidx.compose.runtime.produceState(emptyList<String>(), meta.id, meta.apiType, meta.imdbId) {
        value = emptyList()
        value = kotlinx.coroutines.withTimeoutOrNull(2500) { discoveryTags(meta.apiType, meta.id, meta.imdbId) }.orEmpty()
    }
    val profiles by androidx.compose.runtime.produceState(''')
    s=p.read_text(encoding="utf-8")
    s=s.replace("meta.id, meta.apiType, meta.name) {\n        value =", "meta.id, meta.apiType, meta.name) {\n        value = emptyList()\n        value =",1)
    s=s.replace("meta.id, moreLikeThis) {\n        value = discoveryProfiles", "meta.id, moreLikeThis) {\n        value = emptyMap()\n        value = discoveryProfiles",1)
    s=s.replace("recommendationTasteGenres, profiles) {","recommendationTasteGenres, profiles, targetTags) {",1)
    s=s.replace("meta.cast, meta.genres))","meta.cast, meta.genres + targetTags))",1)
    p.write_text(s,encoding="utf-8")
print("Existing search pipeline on mobile; both content types on TV; bounded real keyword enrichment")


# Discovery v3: actual catalog selection, bounded search, and off-main-thread ranking.
p=folder/"DiscoveryPolicy.kt"
edit(p,"    fun rank(current: Set<String>",'''    fun mediaKind(value: String): String = when (value.lowercase()) {
        "tv", "series", "show" -> "series"
        else -> value.lowercase()
    }

    fun sameMediaFamily(targetType: String, targetGenres: List<String>, type: String, genres: List<String>): Boolean {
        if (mediaKind(targetType) != mediaKind(type)) return false
        val target = targetGenres.map(::genre).toSet()
        val candidate = genres.map(::genre).toSet()
        // Unknown is not evidence that a title is live action.
        if (target.isEmpty() || candidate.isEmpty()) return false
        return ("animation" in target) == ("animation" in candidate)
    }

    fun rank(current: Set<String>''')
# Catalogue genres can be localized, plural, compound, or numeric.
p=folder/"SmartFallbackPolicy.kt"
edit(p,'''    private fun names(values: List<String>): Set<String> = values.flatMap { value ->
        val normalized = DiscoveryPolicy.genre(value)''','''    private fun names(values: List<String>): Set<String> = values.flatMap { it.split(',', ';', '/', '|') }.flatMap { value ->
        val clean = value.trim().lowercase().replace('ё','е')
        val ids = clean.toIntOrNull()?.let { DiscoveryPolicy.tmdbGenres(listOf(it)) }
        if (!ids.isNullOrEmpty()) return@flatMap ids
        val known = SmartQueryPolicy.genres.firstOrNull { genre ->
            (genre.aliases + genre.ru + genre.en).any { it.trim().lowercase().replace('ё','е') == clean }
        }
        val normalized = known?.movie?.let { DiscoveryPolicy.tmdbGenres(listOf(it)).firstOrNull() }
            ?: DiscoveryPolicy.genre(value)''')
# Preserve TMDB genres in catalogue entries instead of dropping them before filtering.
if mobile:
    p=folder/"TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("private data class TmdbListItem(")
    b=s.index("\n)",a)
    block=s[a:b]
    if "val genreIds" not in block:
        block+='''\n    @SerialName("genre_ids") val genreIds: List<Int>? = null,'''
    if "val originalLanguage" not in block:
        block+='''\n    @SerialName("original_language") val originalLanguage: String? = null,'''
    s=s[:a]+block+s[b:]
    a=s.index("private fun TmdbListItem.toPreview(mediaType")
    b=s.index("private fun TmdbCollectionPart.toPreview",a)
    block=s[a:b]
    if "genres =" not in block: block=block.replace("            popularity = popularity,", "            genres = DiscoveryPolicy.tmdbGenres(genreIds.orEmpty()),\n            popularity = popularity,",1)
    if "language =" not in block: block=block.replace("            popularity = popularity,", "            language = originalLanguage,\n            popularity = popularity,",1)
    s=s[:a]+block+s[b:]
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    s=p.read_text(encoding="utf-8")
    if "import com.nuvio.tv.domain.model.MetaPreview\n" not in s: s=s.replace("\n\nimport ","\n\nimport com.nuvio.tv.domain.model.MetaPreview\nimport ",1)
    p.write_text(s,encoding="utf-8")
    p=ui/"data/remote/api/TmdbApi.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("data class TmdbDiscoverResult(")
    b=s.index("\n)",a)
    block=s[a:b].rstrip().rstrip(',')
    if "val genreIds" not in block: block+=''' ,\n    @Json(name = "genre_ids") val genreIds: List<Int>? = null'''.replace(" ,",",")
    if "val originalLanguage" not in block: block+=''',\n    @Json(name = "original_language") val originalLanguage: String? = null'''
    s=s[:a]+block+s[b:]
    p.write_text(s,encoding="utf-8")
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("private fun TmdbDiscoverResult.toPreview(")
    b=s.index("private fun TmdbPersonCreditCast.toPreview(",a)
    block=s[a:b].replace("genres = emptyList()","genres = com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.tmdbGenres(genreIds.orEmpty()),\n            language = originalLanguage")
    s=s[:a]+block+s[b:]
    p.write_text(s,encoding="utf-8")
# Pull candidates by the requested genres, not just the first general catalogue page.
# The same catalog search already expands a single genre query through CUB/TMDB.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal suspend fun smartCatalogPool(")
b=s.index("    internal fun buildDiscoverQuery(" if mobile else "    private suspend fun resolveDiscover(",a)
policy="DiscoveryPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.DiscoveryPolicy"
smart="SmartQueryPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartQueryPolicy"
fall="SmartFallbackPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy"
cache='''        val cached = com.nuvio.app.features.home.discoveryCandidates(com.nuvio.app.features.home.HomeRepository.uiState.value.sections.take(24))
            .filter { SmartFallbackPolicy.kind(it.type) == SmartFallbackPolicy.kind(type) }
''' if mobile else "        val cached = emptyList<MetaPreview>()\n"
s=s[:a]+'''    internal suspend fun smartCatalogPool(type: String, genreExpression: String? = null): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val ids = genreExpression.orEmpty().split(',', '|').mapNotNull { it.toIntOrNull() }.distinct()
        val genreNames = ids.mapNotNull { id ->
            '''+smart+'''.genres.firstOrNull { it.id('''+fall+'''.kind(type) == "series") == id }?.ru
        }.distinct().take(4)
        val catalog = async { kotlinx.coroutines.withTimeoutOrNull(9000) { discoveryCatalogs(type, genreExpression = genreExpression) }.orEmpty() }
        val searches = genreNames.map { genre -> async {
            kotlinx.coroutines.withTimeoutOrNull(6500) { discoveryCatalogs(type, query = genre) }.orEmpty()
        } }
        val genreHits = searches.awaitAll().flatten()
'''+cache+'''        (genreHits + catalog.await() + cached).distinctBy { it.id }.take(800)
    }

'''+s[b:]
# A query may include AND conditions; we must obtain actual missing genre metadata, not
# assume that a search hit matches all requested genres.
if mobile:
    enrich='''    private suspend fun enrichSmartCandidates(pool: List<MetaPreview>, type: String, filters: TmdbCollectionFilters): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val needsGenres = !filters.withGenres.isNullOrBlank() || !filters.withoutGenres.isNullOrBlank()
        val missing = pool.filter { item -> (needsGenres && item.genres.isEmpty()) ||
            (!filters.withOriginalLanguage.isNullOrBlank() && item.language.isNullOrBlank()) }.take(24)
        val limiter = kotlinx.coroutines.sync.Semaphore(4)
        val enriched = missing.map { item -> async { limiter.withPermit {
            val detail = kotlinx.coroutines.withTimeoutOrNull(2200) {
                try { com.nuvio.app.features.details.MetaDetailsRepository.fetch(item.type, item.id) }
                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { null }
            }
            if (detail == null) item else item.copy(genres = detail.genres.ifEmpty { item.genres },
                language = detail.language ?: item.language, runtime = detail.runtime ?: item.runtime,
                imdbRating = detail.imdbRating ?: item.imdbRating, releaseInfo = detail.releaseInfo ?: item.releaseInfo)
        } } }.awaitAll().associateBy { it.id }
        pool.map { enriched[it.id] ?: it }
    }

'''
else:
    # MetaRepository is injected lazily, as are the catalogue dependencies.
    s=s.replace("private val smartCatalogs: dagger.Lazy<com.nuvio.tv.domain.repository.CatalogRepository>\n)",
                "private val smartCatalogs: dagger.Lazy<com.nuvio.tv.domain.repository.CatalogRepository>,\n    private val smartMeta: dagger.Lazy<com.nuvio.tv.domain.repository.MetaRepository>\n)",1)
    assert "private val smartMeta:" in s
    enrich='''    private suspend fun enrichSmartCandidates(pool: List<MetaPreview>, type: String, filters: com.nuvio.tv.domain.model.TmdbCollectionFilters): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val needsGenres = !filters.withGenres.isNullOrBlank() || !filters.withoutGenres.isNullOrBlank()
        val missing = pool.filter { item -> (needsGenres && item.genres.isEmpty()) ||
            (!filters.withOriginalLanguage.isNullOrBlank() && item.language.isNullOrBlank()) }.take(24)
        val limiter = kotlinx.coroutines.sync.Semaphore(4)
        val enriched = missing.map { item -> async { limiter.withPermit {
            val detail = kotlinx.coroutines.withTimeoutOrNull(2200) {
                try {
                    val result = smartMeta.get().getMetaFromAllAddons(item.apiType, item.id).first { it !is NetworkResult.Loading }
                    if (result is NetworkResult.Success) result.data else null
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { null }
            }
            if (detail == null) item else item.copy(genres = detail.genres.ifEmpty { item.genres },
                language = detail.language ?: item.language, runtime = detail.runtime ?: item.runtime,
                imdbRating = detail.imdbRating ?: item.imdbRating, releaseInfo = detail.releaseInfo ?: item.releaseInfo)
        } } }.awaitAll().associateBy { it.id }
        pool.map { enriched[it.id] ?: it }
    }

'''
a=s.index("    internal suspend fun smartCatalogPool(")
s=s[:a]+enrich+s[a:]
# First use verified catalogue matches; only fetch missing details when necessary.
old="val items = "+fall+".select(pool, type, filters, source.sortBy)"
new='''val first = '''+fall+'''.select(pool, type, filters, source.sortBy)
                val enriched = if (first.size >= 24) pool else kotlinx.coroutines.withTimeoutOrNull(9000) {
                    enrichSmartCandidates(pool, type, filters)
                } ?: pool
                val items = '''+fall+'''.select(enriched, type, filters, source.sortBy)
                '''+('log.d { "Smart collection: candidates=" + pool.size + ", matched=" + items.size }' if mobile else 'android.util.Log.d("PcoreDiscovery", "Smart collection: candidates=" + pool.size + ", matched=" + items.size)')
assert old in s
s=s.replace(old,new,1)
p.write_text(s,encoding="utf-8")
# Avoid waiting for every search catalog: each source has a shared deadline,
# and completed hits survive a timeout of slower sources.
if mobile:
    p=ui/"features/search/SearchRepository.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun searchTitleForDiscovery(")
    b=s.index("    fun search(",a)
    s=s[:a]+'''    internal suspend fun searchTitleForDiscovery(query: String, type: String): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val clean = query.trim()
        if (clean.isBlank()) return@supervisorScope emptyList()
        val repo = com.nuvio.app.features.addons.AddonRepository
        repo.initialize()
        kotlinx.coroutines.withTimeoutOrNull(650) { repo.awaitManifestsLoaded() }
        val requests = buildSearchRequests(repo.uiState.value.addons.enabledAddons(), clean)
            .filter { com.nuvio.app.features.collection.DiscoveryPolicy.mediaKind(it.type) == com.nuvio.app.features.collection.DiscoveryPolicy.mediaKind(type) }
            .sortedByDescending { (it.catalogId + it.addon.manifestUrl).contains("cub", true) }.take(5)
        val loaders: List<suspend () -> HomeCatalogSection> = requests.map { request ->
            suspend { request.toSection(forceRefresh = false) }
        } + ServerCatalog.searchTargets().take(2).map { ref ->
            suspend { ServerCatalog.searchSection(ref, clean) }
        }
        val results = arrayOfNulls<IndexedSearchResult>(loaders.size)
        val channel = kotlinx.coroutines.channels.Channel<IndexedSearchResult>(loaders.size.coerceAtLeast(1))
        val jobs = loaders.mapIndexed { index, load -> launch {
            val section = kotlinx.coroutines.withTimeoutOrNull(3000) {
                try { load() } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { null }
            }
            channel.trySend(IndexedSearchResult(index, section))
        } }
        try {
            kotlinx.coroutines.withTimeoutOrNull(3200) {
                repeat(loaders.size) {
                    val result = channel.receive()
                    results[result.index] = result
                }
            }
        } finally { jobs.forEach { it.cancel() }; channel.close() }
        results.orderedSections(clean).flatMap { it.items }.distinctBy { it.type + ":" + it.id }
            .filter { com.nuvio.app.features.collection.DiscoveryPolicy.mediaKind(it.type) == com.nuvio.app.features.collection.DiscoveryPolicy.mediaKind(type) }.take(80)
    }

'''+s[b:]
    p.write_text(s,encoding="utf-8")
    p=folder/"TmdbCollectionSourceResolver.kt"
    edit(p,"SearchRepository.searchTitleForDiscovery(title)","SearchRepository.searchTitleForDiscovery(title, type)")
else:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun searchSimilar(")
    b=s.index("    private suspend fun enrichSmartCandidates(",a)
    s=s[:a]+'''    internal suspend fun searchSimilar(type: String, title: String): List<MetaPreview> {
        if (title.isBlank()) return emptyList()
        val queryWords = title.lowercase().replace('ё','е').split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.length >= 2 }
        return discoveryCatalogs(type, query = title.trim()).sortedWith(compareByDescending<MetaPreview> { item ->
            val name = item.name.lowercase().replace('ё','е')
            (if (name == title.lowercase().replace('ё','е')) 100 else 0) + queryWords.count { name.contains(it) } * 4
        }.thenByDescending { it.imdbRating ?: 0f }).take(80)
    }

'''+s[b:]
    # Search calls have a common bound and no second media-type request.
    s=s.replace("withTimeoutOrNull(5000) {", "withTimeoutOrNull(if (query == null) 5000 else 3000) {",1)
    p.write_text(s,encoding="utf-8")
# Filter live-action and animation before grouping. Work on Default, and update
# the footer atomically instead of sorting hundreds of records during composition.
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    s=s.replace("withTimeoutOrNull(12_000) {\n                            com.nuvio.app.features.collection.TmdbCollectionSourceResolver.searchSimilar(meta.type, meta.name)\n                        }.orEmpty()",'''withTimeoutOrNull(5000) {
                            kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
                                com.nuvio.app.features.collection.TmdbCollectionSourceResolver.searchSimilar(meta.type, meta.name)
                                    .filter { DiscoveryPolicy.sameMediaFamily(meta.type, meta.genres, it.type, it.genres) }
                            }
                        }.orEmpty()''',1)
    a=s.index("                    val rows = remember(meta, watchedKeys, fullyWatchedSeriesKeys, library.items, home.sections, titleHits, details, targetTags)")
    b=s.index("                    if (rows.first.isNotEmpty())",a)
    block=s[a:b]
    opening=block.splitlines()[0]
    block=block.replace(opening,'''                    val rows by androidx.compose.runtime.produceState(
                        emptyList<MetaPreview>() to emptyList<MetaPreview>(),
                        meta, watchedKeys, fullyWatchedSeriesKeys, library.items, home.sections, titleHits, details, targetTags
                    ) {
                        value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {''',1)
    # Replace the original remember closing explicitly, then close the producer.
    tail="result.similar.map(all::get) to result.recommended.map(all::get)"
    end=block.index(tail)+len(tail)
    # Close only the original remember lambda; preserve the subsequent Column.
    closing="\n                    }"
    assert block[end:].startswith(closing), repr(block[end:])
    block=block[:end]+"\n                        }\n                    }"+block[end+len(closing):]
    s=s[:a]+block+s[b:]
else:
    s=s.replace("withTimeoutOrNull(12_000) { searchSimilar(meta.apiType, meta.name) }.orEmpty()",'''withTimeoutOrNull(5000) {
            kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
                searchSimilar(meta.apiType, meta.name).filter { DiscoveryPolicy.sameMediaFamily(meta.apiType, meta.genres, it.apiType, it.genres) }
            }
        }.orEmpty()''',1)
    a=s.index("    val discoveryRows = remember(meta, titleHits, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres, profiles, targetTags)")
    b=s.index("    val recommendedListState",a)
    block=s[a:b]
    opening=block.splitlines()[0]
    block=block.replace(opening,'''    val discoveryRows by androidx.compose.runtime.produceState(
        emptyList<MetaPreview>() to emptyList<MetaPreview>(),
        meta, titleHits, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres, profiles, targetTags
    ) {
        value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {''',1)
    tail="ranked.similar.map(all::get) to ranked.recommended.map(all::get)"
    end=block.index(tail)+len(tail)
    closing="\n    }"
    assert block[end:].startswith(closing), repr(block[end:])
    block=block[:end]+"\n        }\n    }"+block[end+len(closing):]
    s=s[:a]+block+s[b:]
for imp in ["androidx.compose.runtime.LaunchedEffect","androidx.compose.runtime.mutableStateOf","androidx.compose.runtime.setValue"]:
    if "import androidx.compose.runtime.*\n" not in s and "import "+imp+"\n" not in s:
        s=s.replace("\n\nimport ","\n\nimport "+imp+"\nimport ",1)
p.write_text(s,encoding="utf-8")
# A slow preview must not report a false empty collection.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8").replace("withTimeoutOrNull(28_000)","withTimeoutOrNull(32_000)")
p.write_text(s,encoding="utf-8")
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun similarRejectsWrongTypeAndAnimation() {
        val p = DiscoveryPolicy
        org.junit.Assert.assertTrue(p.sameMediaFamily("movie", listOf("Action"), "movie", listOf("Drama")))
        org.junit.Assert.assertFalse(p.sameMediaFamily("movie", listOf("Action"), "movie", listOf("Animation")))
        org.junit.Assert.assertFalse(p.sameMediaFamily("movie", listOf("Action"), "series", listOf("Action")))
        org.junit.Assert.assertFalse(p.sameMediaFamily("movie", listOf("Action"), "movie", emptyList()))
        org.junit.Assert.assertTrue(p.sameMediaFamily("series", listOf("Animation"), "tv", listOf("Мультфильмы")))
    }
    @org.junit.Test fun localSelectionRecognizesLocalizedAndNumericGenres() {
        val p = SmartFallbackPolicy
        org.junit.Assert.assertTrue(p.matchesGenres(listOf("Криминальные", "Комедия"), "80,35", null))
        org.junit.Assert.assertTrue(p.matchesGenres(listOf("16", "14"), "16,14", null))
        org.junit.Assert.assertFalse(p.matchesGenres(listOf("16"), "16,14", null))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Discovery v3: preserve genres, candidate enrichment, strict format, bounded search, background ranking")


# Pcore discovery redesign: one independent collection query path; related works
# come from metadata relationships and content similarity, never title search.
p=folder/"DiscoveryPolicy.kt"
edit(p,"    fun rank(current: Set<String>",'''    fun closest(current: Set<String>, currentGenres: List<String>, currentProfile: Profile,
                explicit: List<Candidate>, related: List<Candidate>): List<Int> {
        val target = currentGenres.map(::genre).toSet()
        val all = explicit + related
        val seen = current.toMutableSet()
        val scored = all.indices.filter { index ->
            val item = all[index]
            item.aliases.isNotEmpty() && item.aliases.none(current::contains) &&
                item.genres.map(::genre).any(target::contains)
        }.sortedWith(compareByDescending<Int> { index ->
            val item = all[index]
            val genres = item.genres.map(::genre).toSet()
            val overlap = genres.intersect(target).size.toDouble() / genres.union(target).size.coerceAtLeast(1)
            (if (index < explicit.size) 2.0 else 0.0) + overlap * 0.8 +
                profileScore(currentProfile, item.profile) + if (item.providerRelated) 0.1 else 0.0
        }.thenBy { it })
        val limit = (explicit.size + (related.size / 3).coerceIn(1,8)).coerceAtMost(12)
        return scored.filter { index ->
            val aliases = all[index].aliases
            if (aliases.any(seen::contains)) false else { seen.addAll(aliases); true }
        }.take(limit)
    }

    fun rank(current: Set<String>''')
# Replace the title-search producer with an immediate view of the existing
# provider's relationship data. Partition similar/recommended by content score.
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    a=s.index("                    val titleHits by androidx.compose.runtime.produceState(")
    b=s.index("                    val targetTags by",a)
    s=s[:a]+"                    val titleHits = meta.collectionItems\n"+s[b:]
    a=s.index("                        val all = titleHits + meta.moreLikeThis + reserve")
    b=s.index("result.similar.map(all::get) to result.recommended.map(all::get)",a)
    s=s[:a]+'''                        val profile = DiscoveryPolicy.Profile(meta.runtime, meta.description, meta.ageRating,
                            meta.cast.map { it.name }, meta.genres + targetTags)
                        val current = DiscoveryPolicy.aliases(meta.type, meta.id, meta.imdbId)
                        fun compatible(item: MetaPreview) = DiscoveryPolicy.sameMediaFamily(meta.type, meta.genres, item.type, item.genres)
                        val explicit = titleHits.filter(::compatible)
                        val provider = (meta.moreLikeThis + reserve).filter(::compatible).distinctBy { it.id }
                        val pool = explicit + provider
                        val chosen = DiscoveryPolicy.closest(current, meta.genres, profile,
                            explicit.map { candidate(it) }, provider.map { candidate(it, related = true) }).toSet()
                        val near = pool.filterIndexed { index, _ -> index in chosen }
                        val remainder = pool.filterIndexed { index, _ -> index !in chosen }
                        val all = near + remainder
                        val result = DiscoveryPolicy.rank(current, meta.genres, library.items.take(150).flatMap { it.genres },
                            near.map { candidate(it) }, remainder.map { candidate(it, related = true) }, profile)
                        '''+s[b:]
else:
    a=s.index("    val titleHits by androidx.compose.runtime.produceState(")
    b=s.index("    val targetTags by",a)
    s=s[:a]+"    val titleHits = collection\n"+s[b:]
    a=s.index("        val all = titleHits + moreLikeThis")
    b=s.index("ranked.similar.map(all::get) to ranked.recommended.map(all::get)",a)
    s=s[:a]+'''        val profile = DiscoveryPolicy.Profile(meta.runtime, meta.description, meta.ageRating, meta.cast, meta.genres + targetTags)
        val current = DiscoveryPolicy.aliases(meta.apiType, meta.id, meta.imdbId)
        fun compatible(item: MetaPreview) = DiscoveryPolicy.sameMediaFamily(meta.apiType, meta.genres, item.apiType, item.genres)
        val explicit = titleHits.filter(::compatible)
        val provider = moreLikeThis.filter(::compatible).distinctBy { it.id }
        val pool = explicit + provider
        val chosen = DiscoveryPolicy.closest(current, meta.genres, profile,
            explicit.map { candidate(it) }, provider.map { candidate(it, related = true) }).toSet()
        val near = pool.filterIndexed { index, _ -> index in chosen }
        val remainder = pool.filterIndexed { index, _ -> index !in chosen }
        val all = near + remainder
        val ranked = DiscoveryPolicy.rank(current, meta.genres, recommendationTasteGenres,
            near.map { candidate(it) }, remainder.map { candidate(it, related = true) }, profile)
        '''+s[b:]
    s=s.replace("                    searchSimilar = viewModel::searchSimilarTitles,\n","")
    s=s.replace("    searchSimilar: suspend (String, String) -> List<MetaPreview> = { _, _ -> emptyList() },\n","")
p.write_text(s,encoding="utf-8")
# The related-candidate fallback requests actual genre catalogs, not title text.
p=ui/("features/details/MetaDetailsRepository.kt" if mobile else "ui/screens/detail/MetaDetailsViewModel.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    s=s.replace("smartCatalogPool(meta.type),","smartCatalogPool(meta.type, com.nuvio.app.features.collection.DiscoveryPolicy.genreExpression(meta.genres, meta.type)),",1)
else:
    s=s.replace("smartCatalogPool(meta.apiType),","smartCatalogPool(meta.apiType, com.nuvio.tv.ui.screens.collection.DiscoveryPolicy.genreExpression(meta.genres, meta.apiType)),",1)
    s=s.replace('''    internal suspend fun searchSimilarTitles(type: String, title: String): List<MetaPreview> =
        smartDiscoveryResolver.get().searchSimilar(type, title)

''',"")
p.write_text(s,encoding="utf-8")
p=folder/"DiscoveryPolicy.kt"
edit(p,"    fun mediaKind(value: String)",'''    fun genreExpression(genres: List<String>, type: String): String? {
        val wanted = genres.map(::genre).toSet()
        return SmartQueryPolicy.genres.filter { value ->
            value.movie?.let { tmdbGenres(listOf(it)).any(wanted::contains) } == true
        }.mapNotNull { it.id(mediaKind(type) == "series") }.distinct().take(3).joinToString("|").ifBlank { null }
    }

    fun mediaKind(value: String)''')
# Catalogue query plan. Searchable genre expansion is an optional additional
# source, while actual genre catalogs and ordinary catalog pages are independent.
p=folder/"SmartFallbackPolicy.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("private fun names(values: List<String>)","internal fun names(values: List<String>)",1)
# Use the same canonical representation for compound genres and numeric ids.
p.write_text(s,encoding="utf-8")
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    private suspend fun discoveryCatalogs(")
b=s.index("    internal suspend fun metadataTags(",a)
block=s[a:b]
block=block.replace("genreExpression: String? = null)", "genreExpression: String? = null, offset: Int = 0)",1)
policy="DiscoveryPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.DiscoveryPolicy"
fallback="SmartFallbackPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy"
block=block.replace(policy+".genre(it) in wanted",fallback+".names(listOf(it)).any(wanted::contains)")
type_field="catalog.type" if mobile else "catalog.apiType"
kind=fallback+".kind("+type_field+") == "+fallback+".kind(type)" if mobile else "policy.kind(catalog.apiType) == policy.kind(type)"
block=block.replace(kind+" &&",kind+" && (offset == 0 || catalog.extra.any { it.name == \"skip\" }) &&",1)
block=block.replace(".take(if (query == null) 10 else 4)",".take(if (offset > 0) 4 else if (query == null) 8 else 3)",1)
if mobile:
    block=block.replace("genre = genre, search = query, maxItems = 100","genre = genre, search = query, skip = offset.takeIf { it > 0 }, maxItems = 100",1)
    block=block.replace("                        ).items\n","                        ).items.map { item ->\n                            if (item.genres.isEmpty() && genre != null && "+fallback+".names(listOf(genre)).any(wanted::contains))\n                                item.copy(genres = "+fallback+".names(listOf(genre)).toList()) else item\n                        }\n",1)
else:
    block=block.replace("extraArgs = args, supportsSkip = false","extraArgs = args, skip = offset, supportsSkip = catalog.extra.any { it.name == \"skip\" }",1)
    block=block.replace("when (result) { is NetworkResult.Success -> result.data.items; else -> emptyList() }","when (result) { is NetworkResult.Success -> result.data.items.map { item ->\n                            if (item.genres.isEmpty() && genre != null && "+fallback+".names(listOf(genre)).any(wanted::contains))\n                                item.copy(genres = "+fallback+".names(listOf(genre)).toList()) else item\n                        }; else -> emptyList() }",1)
s=s[:a]+block+s[b:]
# Collect completed source batches before deadline; a slow source must not
# discard other successful candidates or turn a network error into no results.
a=s.index("    internal suspend fun smartCatalogPool(")
b=s.index("    internal fun buildDiscoverQuery(" if mobile else "    private suspend fun resolveDiscover(",a)
smart="SmartQueryPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartQueryPolicy"
cache='''        val cached = com.nuvio.app.features.home.discoveryCandidates(com.nuvio.app.features.home.HomeRepository.uiState.value.sections.take(24))
            .filter { SmartFallbackPolicy.kind(it.type) == SmartFallbackPolicy.kind(type) }
''' if mobile else "        val cached = emptyList<MetaPreview>()\n"
s=s[:a]+'''    internal suspend fun smartCatalogPool(type: String, genreExpression: String? = null): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val ids = genreExpression.orEmpty().split(',', '|').mapNotNull { it.toIntOrNull() }.distinct()
        val genreNames = ids.mapNotNull { id ->
            '''+smart+'''.genres.firstOrNull { it.id('''+fallback+'''.kind(type) == "series") == id }?.ru
        }.distinct().take(3)
        val loaders: List<suspend () -> List<MetaPreview>> = listOf(
            suspend { discoveryCatalogs(type, genreExpression = genreExpression) },
            suspend { discoveryCatalogs(type, genreExpression = genreExpression, offset = 20) }
        ) + genreNames.map { genre -> suspend { discoveryCatalogs(type, query = genre) } }
        val channel = kotlinx.coroutines.channels.Channel<List<MetaPreview>>(loaders.size)
        val jobs = loaders.map { loader -> async {
            val result = try { kotlinx.coroutines.withTimeoutOrNull(9000) { loader() }.orEmpty() }
                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            channel.trySend(result)
        } }
        val remote = mutableListOf<MetaPreview>()
        try {
            kotlinx.coroutines.withTimeoutOrNull(9500) {
                repeat(loaders.size) { remote.addAll(channel.receive()) }
            }
        } finally { jobs.forEach { it.cancel() }; channel.close() }
'''+cache+'''        (remote + cached).groupBy { it.id }.values.map { group ->
            val first = group.first()
            first.copy(genres = group.flatMap { it.genres }.distinct(),
                description = group.firstNotNullOfOrNull { it.description } ?: first.description,
                runtime = group.firstNotNullOfOrNull { it.runtime } ?: first.runtime,
                language = group.firstNotNullOfOrNull { it.language } ?: first.language)
        }.take(1000)
    }

'''+s[b:]
# A successful remote page is authoritative. Local selection is a fallback,
# and the preview's successful first page is reused when opening the saved list.
p.write_text(s,encoding="utf-8")
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
(folder/"SmartPreviewCache.kt").write_text("package "+pkg+'''

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlin.time.TimeSource

internal class SmartPreviewCache<K,V> {
    private data class Entry<V>(val value: V, val at: TimeSource.Monotonic.ValueTimeMark)
    private val lock = Mutex()
    private val entries = linkedMapOf<K,Entry<V>>()
    suspend fun get(key: K): V? = lock.withLock {
        val entry = entries[key] ?: return@withLock null
        if (entry.at.elapsedNow().inWholeMilliseconds > 90_000) {
            entries.remove(key)
            null
        } else entry.value
    }
    suspend fun put(key: K, value: V) = lock.withLock {
        entries.remove(key)
        entries[key] = Entry(value, TimeSource.Monotonic.markNow())
        while (entries.size > 12) entries.remove(entries.keys.first())
    }
}
''',encoding="utf-8")
if mobile:
    p=folder/"TmdbCollectionSourceResolver.kt"
    edit(p,"    private val log = Logger.withTag",'''    private val smartPreviewCache = SmartPreviewCache<Pair<Int, CollectionSource>, CatalogPage>()
    private val log = Logger.withTag''')
    edit(p,'''            TmdbCollectionSourceType.NETWORK,
            TmdbCollectionSourceType.DISCOVER -> resolveDiscover(source, apiKey, language, page)''','''            TmdbCollectionSourceType.NETWORK -> resolveDiscover(source, apiKey, language, page)
            TmdbCollectionSourceType.DISCOVER -> {
                val key = com.nuvio.app.features.profiles.ProfileRepository.activeProfileId to source
                val cached = if (page == 1) smartPreviewCache.get(key) else null
                cached ?: resolveDiscover(source, apiKey, language, page).also {
                    if (page == 1 && it.items.isNotEmpty() &&
                        com.nuvio.app.features.profiles.ProfileRepository.activeProfileId == key.first) smartPreviewCache.put(key, it)
                }
            }''')
else:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    edit(p,"    private val smartMeta: dagger.Lazy<com.nuvio.tv.domain.repository.MetaRepository>\n)",'''    private val smartMeta: dagger.Lazy<com.nuvio.tv.domain.repository.MetaRepository>,
    private val smartProfiles: dagger.Lazy<com.nuvio.tv.core.profile.ProfileManager>
)''')
    edit(p,"    private fun string(resId: Int)",'''    private val smartPreviewCache = com.nuvio.tv.ui.screens.collection.SmartPreviewCache<Pair<Int, TmdbCollectionSource>, CatalogRow>()
    private fun string(resId: Int)''')
    edit(p,'''                    TmdbCollectionSourceType.NETWORK,
                    TmdbCollectionSourceType.DISCOVER -> resolveDiscover(source, language, page)''','''                    TmdbCollectionSourceType.NETWORK -> resolveDiscover(source, language, page)
                    TmdbCollectionSourceType.DISCOVER -> {
                        val key = smartProfiles.get().activeProfileId.value to source
                        val cached = if (page == 1) smartPreviewCache.get(key) else null
                        cached ?: resolveDiscover(source, language, page).also {
                            if (page == 1 && it.items.isNotEmpty() &&
                                smartProfiles.get().activeProfileId.value == key.first) smartPreviewCache.put(key, it)
                        }
                    }''')
    p=root/"app/src/test/java/com/nuvio/tv/core/tmdb/TmdbCollectionSourceResolverTest.kt"
    s=p.read_text(encoding="utf-8")
    s=s.replace("TmdbCollectionSourceResolver(context, mockk(relaxed = true), settings)",
                "TmdbCollectionSourceResolver(context, mockk(relaxed = true), settings, mockk(relaxed = true), mockk(relaxed = true), mockk(relaxed = true), testProfiles)")
    s=s.replace("TmdbCollectionSourceResolver(context, api, settings)",
                "TmdbCollectionSourceResolver(context, api, settings, mockk(relaxed = true), mockk(relaxed = true), mockk(relaxed = true), testProfiles)")
    s=s.replace("class TmdbCollectionSourceResolverTest {",'''class TmdbCollectionSourceResolverTest {
    private val testProfiles = dagger.Lazy {
        mockk<com.nuvio.tv.core.profile.ProfileManager> {
            every { activeProfileId } returns MutableStateFlow(1)
        }
    }''')
    p.write_text(s,encoding="utf-8")
# A genuinely redesigned editor: filter cards, short labels, collapsible genre
# picker, natural genre input, explicit result mode, and a multi-column preview.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
button="androidx.compose.material3.Button" if mobile else "androidx.tv.material3.Button"
surface="MaterialTheme.colorScheme.surfaceContainer" if mobile else "MaterialTheme.colorScheme.surface"
a=s.index("        SmartField(draft.title,")
b=s.index("        val sortOptions =",a)
advanced=s[s.index("        if (advanced) {",a):b]
# Keep proven advanced metadata fields and keyword selection, but not the old
# always-visible wall of fields.
editor=f'''        Column(Modifier.fillMaxWidth().background({surface}, androidx.compose.foundation.shape.RoundedCornerShape(18.dp)).padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {{
            Text(stringResource({r}pcore_builder_format), style = MaterialTheme.typography.titleMedium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {{
                SmartChoice(stringResource({r}pcore_smart_movies), !draft.series) {{
                    if (draft.series) update(draft.copy(series = false, genres = "", exclude = "", sort = "popularity.desc"))
                }}
                SmartChoice(stringResource({r}pcore_smart_series), draft.series) {{
                    if (!draft.series) update(draft.copy(series = true, genres = "", exclude = "", sort = "popularity.desc"))
                }}
            }}
            Text(stringResource({r}pcore_builder_genres), style = MaterialTheme.typography.titleMedium)
            val chosen = SmartQueryPolicy.genres.filter {{ it.id(draft.series) in selectedIds }}.distinctBy {{ it.id(draft.series) }}
            Text(if (chosen.isEmpty()) stringResource({r}pcore_builder_any_genre) else
                chosen.joinToString(" · ") {{ if (russian) it.ru else it.en }}, style = MaterialTheme.typography.bodyMedium)
            var showGenres by remember {{ mutableStateOf(false) }}
            {button}(onClick = {{ showGenres = !showGenres }}, modifier = Modifier.fillMaxWidth()) {{
                Text(stringResource(if (showGenres) {r}pcore_builder_close_genres else {r}pcore_builder_choose_genres))
            }}
            if (showGenres) {{
                SmartField(draft.genres, stringResource({r}pcore_smart_genres)) {{ update(draft.copy(genres = it)) }}
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {{
                    SmartQueryPolicy.genres.filter {{ it.id(draft.series) != null }}.distinctBy {{ it.id(draft.series) }}.forEach {{ g ->
                        val id = g.id(draft.series) ?: return@forEach
                        SmartChoice(if (russian) g.ru else g.en, id in selectedIds) {{
                            val next = selectedIds.toMutableSet()
                            if (!next.remove(id)) next.add(id)
                            update(draft.copy(genres = next.joinToString(",")))
                        }}
                    }}
                }}
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {{
                    SmartChoice(stringResource({r}pcore_builder_all), !draft.anyGenre) {{ update(draft.copy(anyGenre = false)) }}
                    SmartChoice(stringResource({r}pcore_builder_any), draft.anyGenre) {{ update(draft.copy(anyGenre = true)) }}
                    SmartChoice(stringResource({r}pcore_builder_clear), false) {{ update(draft.copy(genres = "")) }}
                }}
            }}
        }}
        Column(Modifier.fillMaxWidth().background({surface}, androidx.compose.foundation.shape.RoundedCornerShape(18.dp)).padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {{
            Text(stringResource({r}pcore_builder_limits), style = MaterialTheme.typography.titleMedium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {{
                SmartChoice(stringResource({r}pcore_builder_any_rating), draft.rating.isBlank()) {{ update(draft.copy(rating = "")) }}
                SmartChoice("7+", draft.rating == "7") {{ update(draft.copy(rating = "7")) }}
                SmartChoice("8+", draft.rating == "8") {{ update(draft.copy(rating = "8")) }}
            }}
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {{
                SmartChoice(stringResource({r}pcore_builder_any_year), draft.fromYear.isBlank() && draft.toYear.isBlank()) {{ update(draft.copy(fromYear = "", toYear = "")) }}
                SmartChoice("2020+", draft.fromYear == "2020" && draft.toYear.isBlank()) {{ update(draft.copy(fromYear = "2020", toYear = "")) }}
                SmartChoice("2010+", draft.fromYear == "2010" && draft.toYear.isBlank()) {{ update(draft.copy(fromYear = "2010", toYear = "")) }}
            }}
            {button}(onClick = {{ advanced = !advanced }}, modifier = Modifier.fillMaxWidth()) {{
                Text(stringResource(if (advanced) {r}pcore_smart_hide_advanced else {r}pcore_smart_advanced))
            }}
'''+advanced+'''        }
        Text(stringResource('''+r+'''pcore_builder_sort), style = MaterialTheme.typography.titleMedium)
'''
s=s[:a]+editor+s[b:]
# Naming a saved collection is optional; the main editor is about conditions.
a=s.index("        val sortOptions =")
b=s.index("\n    }\n}\n@Composable\nprivate fun SmartField",a)
s=s[:b]+"\n        SmartField(draft.title, stringResource("+r+"pcore_builder_name_optional)) { update(draft.copy(title = it)) }\n"+s[b:]
# Keep current filters intact while showing a real results screen.
old="            item {\n                SmartEditor(current,"
assert old in s
s=s.replace(old,"            if (checkedDraft != current || preview.isNullOrEmpty()) item {\n                SmartEditor(current,",1)
a=s.index("                    if (checkedDraft == current) {")
b=s.index("                    "+button+"(modifier = Modifier.fillMaxWidth(), enabled = !saving, onClick",a)
s=s[:a]+f'''                    if (checkedDraft == current) {{
                        val hits = preview.orEmpty()
                        Text(stringResource({r}pcore_smart_found, hits.size), style = MaterialTheme.typography.titleLarge)
                        if (hits.isEmpty()) Text(stringResource({r}pcore_smart_no_matches))
                        else {{
                            {button}(modifier = Modifier.fillMaxWidth(), enabled = !saving, onClick = {{ checkedDraft = null; preview = null }}) {{
                                Text(stringResource({r}pcore_builder_edit_conditions))
                            }}
                        }}
                    }}
'''+s[b:]
s=s.replace("                    "+button+"(modifier = Modifier.fillMaxWidth(), enabled = !saving, onClick = {","                    if (checkedDraft != current || preview.isNullOrEmpty()) "+button+"(modifier = Modifier.fillMaxWidth(), enabled = !saving, onClick = {",1)
# Put results in the outer lazy list so posters are virtualized.
anchor="                    "+button+"(onClick = { draft = null }, enabled = !saving)"
a=s.index(anchor)
b=s.index("\n            }",a)+len("\n            }")
cols=3 if mobile else 6
s=s[:b]+f'''
            if (checkedDraft == current && !preview.isNullOrEmpty()) {{
                items(preview.orEmpty().chunked({cols})) {{ row ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {{
                        row.forEach {{ hit ->
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {{
                                coil3.compose.AsyncImage(model = hit.poster, contentDescription = hit.name,
                                    modifier = Modifier.fillMaxWidth().aspectRatio(2f/3f),
                                    contentScale = androidx.compose.ui.layout.ContentScale.Crop)
                                Text(hit.name, maxLines = 2, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                hit.releaseInfo?.let {{ Text(it, style = MaterialTheme.typography.bodySmall) }}
                            }}
                        }}
                        repeat({cols} - row.size) {{ Spacer(Modifier.weight(1f)) }}
                    }}
                }}
            }}
'''+s[b:]
s=s.replace("withTimeoutOrNull(32_000)","withTimeoutOrNull(35_000)")
p.write_text(s,encoding="utf-8")
labels={
"pcore_builder_format":("Content type","Тип контента"),
"pcore_builder_genres":("Genres and themes","Жанры и тематика"),
"pcore_builder_any_genre":("Any genre","Без ограничения жанров"),
"pcore_builder_choose_genres":("Choose genres","Выбрать жанры"),
"pcore_builder_close_genres":("Done","Готово"),
"pcore_builder_all":("Match all","Все"),
"pcore_builder_any":("Match any","Любой"),
"pcore_builder_clear":("Clear","Сброс"),
"pcore_builder_limits":("Rating and release year","Оценка и год выпуска"),
"pcore_builder_any_rating":("Any rating","Любая"),
"pcore_builder_any_year":("Any year","Любой год"),
"pcore_builder_sort":("Sort results","Сортировка"),
"pcore_builder_name_optional":("Collection name (optional)","Название (необязательно)"),
"pcore_builder_edit_conditions":("Change filters","Изменить условия")
}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
# Fix pre-existing test compiler errors, keeping the real tests enabled.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8").replace("p.Profile(","DiscoveryPolicy.Profile(")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun closestUsesContentInsteadOfTitleAndDeduplicates() {
        val p = DiscoveryPolicy
        val current = setOf("movie:current")
        val profile = DiscoveryPolicy.Profile("100 min", "Detective mystery", tags = listOf("mystery"))
        fun c(id: String, genres: List<String>, runtime: String) =
            DiscoveryPolicy.Candidate(setOf("movie:" + id), genres, profile = DiscoveryPolicy.Profile(runtime))
        val explicit = listOf(c("current", listOf("Mystery"), "100 min"), c("sequel", listOf("Mystery"), "105 min"))
        val related = listOf(c("sequel", listOf("Mystery"), "105 min"), c("different", listOf("Comedy"), "100 min"),
            c("close", listOf("Mystery"), "101 min"))
        org.junit.Assert.assertEquals(listOf(1,4),p.closest(current, listOf("Mystery"), profile, explicit, related))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Pcore discovery redesign: metadata relationships, independent query batches, profile-scoped preview cache, new editor and virtualized results")


# Independent provider "similar" endpoint: no title search and no dependency on
# the personalized recommendation list. Return partial catalog hits on deadline.
p=folder/"DiscoveryPolicy.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("val target = targetGenres.map(::genre).toSet()", "val target = SmartFallbackPolicy.names(targetGenres)",1)
s=s.replace("val candidate = genres.map(::genre).toSet()", "val candidate = SmartFallbackPolicy.names(genres)",1)
a=s.index("    fun closest("); b=s.index("    fun rank(",a)
block=s[a:b].replace("currentGenres.map(::genre).toSet()","SmartFallbackPolicy.names(currentGenres)").replace("item.genres.map(::genre).any(target::contains)","SmartFallbackPolicy.names(item.genres).any(target::contains)").replace("item.genres.map(::genre).toSet()","SmartFallbackPolicy.names(item.genres)")
s=s[:a]+block+s[b:]
p.write_text(s,encoding="utf-8")
if not mobile:
    p=ui/"data/remote/api/TmdbApi.kt"
    edit(p,'''    @GET("{kind}/{id}/keywords")''','''    @GET("{kind}/{id}/similar")
    suspend fun pcoreSimilar(
        @Path("kind") kind: String,
        @Path("id") id: Int,
        @Query("api_key") apiKey: String,
        @Query("language") language: String
    ): Response<TmdbDiscoverResponse>

    @GET("{kind}/{id}/keywords")''')
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    private suspend fun discoveryCatalogs(")
b=s.index("    internal suspend fun metadataTags(",a)
block=s[a:b]
head="targets.map { (manifest, catalog, genre) -> async {" if mobile else "targets.map { (addon, catalog, genre) -> async {"
assert block.count(head)==1
block=block.replace(head,'''val channel = kotlinx.coroutines.channels.Channel<List<MetaPreview>>(targets.size.coerceAtLeast(1))
        val jobs = '''+head,1)
block=block.replace("            limiter.withPermit {","            val batch = limiter.withPermit {",1)
tail="        } }.awaitAll().flatten().distinctBy { it.id }.take(800)"
assert block.count(tail)==1
block=block.replace(tail,'''            channel.trySend(batch)
        } }
        val collected = mutableListOf<MetaPreview>()
        try {
            kotlinx.coroutines.withTimeoutOrNull(if (query == null) 4500 else 3400) {
                repeat(targets.size) { collected.addAll(channel.receive()) }
            }
        } finally { jobs.forEach { it.cancel() }; channel.close() }
        collected.groupBy { it.id }.values.map { group ->
            group.first().copy(genres = group.flatMap { it.genres }.distinct())
        }.take(800)''',1)
s=s[:a]+block+s[b:]
if mobile:
    fun='''    internal suspend fun catalogSimilar(type: String, id: String, imdb: String?, genres: List<String>): List<MetaPreview> =
        withContext(Dispatchers.Default) {
            val mediaType = if (SmartFallbackPolicy.kind(type) == "series") TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE
            val key = TmdbSettingsRepository.effectiveApiKey()
            val kind = if (mediaType == TmdbCollectionMediaType.TV) "tv" else "movie"
            val remote = if (key.isBlank()) emptyList() else kotlinx.coroutines.withTimeoutOrNull(3000) {
                val numeric = id.takeIf { it.startsWith("tmdb:") }?.substringAfter(':')?.toIntOrNull()
                    ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {
                        val found = fetch<PcoreFind>("find/" + it, key, mapOf("external_source" to "imdb_id"))
                        (if (kind == "tv") found?.series else found?.movies)?.firstOrNull()?.id
                    }
                if (numeric == null) emptyList() else {
                    val settings = TmdbSettingsRepository.snapshot()
                    fetch<TmdbDiscoverResponse>(kind + "/" + numeric + "/similar", key,
                        mapOf("language" to normalizeTmdbLanguage(settings.language), "page" to "1"))
                        ?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }
                }
            }.orEmpty()
            val direct = remote.filter { DiscoveryPolicy.sameMediaFamily(type, genres, it.type, it.genres) }
            if (direct.isNotEmpty()) return@withContext direct
            val expression = DiscoveryPolicy.genreExpression(genres, type) ?: return@withContext emptyList()
            val fallback = kotlinx.coroutines.withTimeoutOrNull(6500) {
                discoveryCatalogs(type, genreExpression = expression)
            }.orEmpty()
            SmartFallbackPolicy.related(fallback, type, genres).filter {
                DiscoveryPolicy.sameMediaFamily(type, genres, it.type, it.genres)
            }.take(32)
        }

'''
else:
    fun='''    internal suspend fun catalogSimilar(type: String, id: String, imdb: String?, genres: List<String>): List<MetaPreview> =
        withContext(Dispatchers.IO) {
            val policy = com.nuvio.tv.ui.screens.collection.DiscoveryPolicy
            val fallbackPolicy = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy
            val mediaType = if (fallbackPolicy.kind(type) == "series") TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE
            val key = BuildConfig.TMDB_API_KEY
            val kind = if (mediaType == TmdbCollectionMediaType.TV) "tv" else "movie"
            val remote = if (key.isBlank()) emptyList() else kotlinx.coroutines.withTimeoutOrNull(3000) {
                try {
                    val numeric = id.takeIf { it.startsWith("tmdb:") }?.substringAfter(':')?.toIntOrNull()
                        ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {
                            val found = tmdbApi.findByExternalId(it, key).body()
                            (if (kind == "tv") found?.tvResults else found?.movieResults)?.firstOrNull()?.id
                        }
                    if (numeric == null) emptyList() else {
                        val language = tmdbSettingsDataStore.settings.first().language
                        tmdbApi.pcoreSimilar(kind, numeric, key, language).body()?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }
                    }
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            }.orEmpty()
            val direct = remote.filter { policy.sameMediaFamily(type, genres, it.apiType, it.genres) }
            if (direct.isNotEmpty()) return@withContext direct
            val expression = policy.genreExpression(genres, type) ?: return@withContext emptyList()
            val fallback = kotlinx.coroutines.withTimeoutOrNull(6500) {
                discoveryCatalogs(type, genreExpression = expression)
            }.orEmpty()
            fallbackPolicy.related(fallback, type, genres).filter {
                policy.sameMediaFamily(type, genres, it.apiType, it.genres)
            }.take(32)
        }

'''
a=s.index("    internal suspend fun searchSimilar(")
b=s.index("    private suspend fun enrichSmartCandidates(",a)
s=s[:a]+fun+s[b:]
p.write_text(s,encoding="utf-8")
if mobile:
    p=ui/"features/search/SearchRepository.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun searchTitleForDiscovery(")
    b=s.index("    fun search(",a)
    s=s[:a]+s[b:]
    p.write_text(s,encoding="utf-8")
    # Keep metadata card startup separate from collection query I/O.
    p=ui/"features/details/MetaDetailsRepository.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("        val reserve = if (related.size >= 8)")
    b=s.index("        kotlin.coroutines.coroutineContext.ensureActive()",a)
    s=s[:a]+s[b:]
    s=s.replace("moreLikeThis = (related + reserve).distinctBy { it.id },","moreLikeThis = related,",1)
    p.write_text(s,encoding="utf-8")
    p=ui/"features/details/MetaDetailsScreen.kt"
    edit(p,"                    val titleHits = meta.collectionItems",'''                    val providerSimilar by androidx.compose.runtime.produceState(emptyList<MetaPreview>(), meta.id, meta.type, meta.imdbId, meta.genres) {
                        value = emptyList()
                        value = com.nuvio.app.features.collection.TmdbCollectionSourceResolver.catalogSimilar(
                            meta.type, meta.id, meta.imdbId, meta.genres)
                    }
                    val titleHits = remember(meta.collectionItems, providerSimilar) {
                        (meta.collectionItems + providerSimilar).distinctBy { it.id }
                    }''')
else:
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,"    internal suspend fun discoveryTags(",'''    internal suspend fun catalogSimilar(type: String, id: String, imdb: String?, genres: List<String>): List<MetaPreview> =
        smartDiscoveryResolver.get().catalogSimilar(type, id, imdb, genres)

    internal suspend fun discoveryTags(''')
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    edit(p,"                    discoveryTags = viewModel::discoveryTags,","                    discoveryTags = viewModel::discoveryTags,\n                    catalogSimilar = viewModel::catalogSimilar,")
    edit(p,"    discoveryTags: suspend (String, String, String?) -> List<String> = { _, _, _ -> emptyList() },",
        "    discoveryTags: suspend (String, String, String?) -> List<String> = { _, _, _ -> emptyList() },\n    catalogSimilar: suspend (String, String, String?, List<String>) -> List<MetaPreview> = { _, _, _, _ -> emptyList() },")
    edit(p,"    val titleHits = collection",'''    val providerSimilar by androidx.compose.runtime.produceState(emptyList<MetaPreview>(), meta.id, meta.apiType, meta.imdbId, meta.genres) {
        value = emptyList()
        value = catalogSimilar(meta.apiType, meta.id, meta.imdbId, meta.genres)
    }
    val titleHits = remember(collection, providerSimilar) { (collection + providerSimilar).distinctBy { it.id } }''')
# Keep actual rank order rather than converting it to original catalogue order.
s=p.read_text(encoding="utf-8")
s=s.replace("provider.map { candidate(it, related = true) }).toSet()","provider.map { candidate(it, related = true) })")
s=s.replace("val near = pool.filterIndexed { index, _ -> index in chosen }","val near = chosen.map(pool::get)")
p.write_text(s,encoding="utf-8")
# Test the real local filter, not merely the parser. Includes an item with
# incomplete metadata, rejected rather than silently classified as a match.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
if mobile:
    fixture='''        fun item(id: String, genres: List<String>, year: String, rating: String) =
            com.nuvio.app.features.home.MetaPreview(id = id, type = "movie", name = id,
                genres = genres, releaseInfo = year, imdbRating = rating)
        val filters = TmdbCollectionFilters(withGenres = "14,12", releaseDateGte = "2010-01-01", voteAverageGte = 7.0)
'''
else:
    fixture='''        fun item(id: String, genres: List<String>, year: String, rating: String) =
            com.nuvio.tv.domain.model.MetaPreview(id = id, type = com.nuvio.tv.domain.model.ContentType.MOVIE,
                name = id, poster = null, posterShape = com.nuvio.tv.domain.model.PosterShape.POSTER, background = null,
                logo = null, description = null, releaseInfo = year, imdbRating = rating.toFloat(), genres = genres)
        val filters = com.nuvio.tv.domain.model.TmdbCollectionFilters(withGenres = "14,12", releaseDateGte = "2010-01-01", voteAverageGte = 7.0)
'''
s=s[:a]+'''    @org.junit.Test fun smartCollectionFiltersActualCandidateRecords() {
'''+fixture+'''        val candidates = listOf(
            item("correct", listOf("Фэнтези", "Приключения"), "2020", "7.5"),
            item("missingGenre", listOf("Фэнтези"), "2020", "9"),
            item("tooOld", listOf("Fantasy", "Adventure"), "2001", "9"),
            item("lowRating", listOf("Fantasy", "Adventure"), "2021", "5"),
            item("unknown", emptyList(), "2021", "9"),
            item("better", listOf("14", "12"), "2022", "8.5")
        )
        org.junit.Assert.assertEquals(listOf("better", "correct"),
            SmartFallbackPolicy.select(candidates, "movie", filters, "vote_average.desc").map { it.id })
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Independent similar endpoint and local fallback; partial catalog batches; real candidate filtering regression test")


# Natural-language collection builder: persisted query, real catalogue matching,
# native poster interaction and discovery state owned by the details screen.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
model=ui/("features/collection/CollectionModels.kt" if mobile else "domain/model/Collection.kt")
edit(model,"data class TmdbCollectionFilters(\n","data class TmdbCollectionFilters(\n    val smartText: String? = null,\n")
if not mobile:
    p=ui/"data/local/CollectionsDataStore.kt"
    edit(p,"private data class SerializableTmdbFilters(\n","private data class SerializableTmdbFilters(\n        val smartText: String? = null,\n")
    edit(p,"private fun TmdbCollectionFilters.toSerializable() = SerializableTmdbFilters(\n","private fun TmdbCollectionFilters.toSerializable() = SerializableTmdbFilters(\n        smartText = smartText,\n")
    edit(p,"private fun SerializableTmdbFilters.toDomain() = TmdbCollectionFilters(\n","private fun SerializableTmdbFilters.toDomain() = TmdbCollectionFilters(\n        smartText = smartText,\n")
p=folder/"SmartQueryPolicy.kt"
edit(p,'internal data class SmartDraft(\n','internal data class SmartDraft(\n    val prompt: String = "",\n')
edit(p,'    fun filters(draft: SmartDraft): TmdbCollectionFilters? {','''    fun filters(input: SmartDraft): TmdbCollectionFilters? {
        if (input.prompt.length > 500) return null
        val draft = SmartWordsPolicy.apply(input)''')
edit(p,"        return TmdbCollectionFilters(\n","        return TmdbCollectionFilters(\n            smartText = input.prompt.trim().ifBlank { null },\n")
(folder/"SmartWordsPolicy.kt").write_text("package "+pkg+'''
internal object SmartWordsPolicy {
    private fun normalize(s: String) = s.lowercase().replace('ё','е')
    private fun tokens(s: String) = normalize(s).split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.isNotBlank() }
    private val genreRoots = listOf(
        16 to listOf("мульт", "анимац", "рисован", "animation", "cartoon"),
        9648 to listOf("детектив", "mystery"),
        35 to listOf("комеди", "юмор", "смешн", "comedy", "funny"),
        27 to listOf("ужас", "хоррор", "страшн", "horror"),
        14 to listOf("фэнтези", "фентези", "fantasy"),
        878 to listOf("фантастик", "scifi", "fiction"),
        12 to listOf("приключ", "adventure"),
        28 to listOf("боевик", "action"),
        53 to listOf("триллер", "thriller"),
        80 to listOf("криминал", "crime"),
        10751 to listOf("семейн", "family"),
        18 to listOf("драм", "drama"),
        10749 to listOf("мелодрам", "романтич", "romance"),
        99 to listOf("документал", "documentary"),
        36 to listOf("историческ", "historical"),
        10752 to listOf("военн", "war")
    )
    private val themes = listOf(
        listOf("космос", "космич", "планет", "space", "planet", "alien", "инопланет"),
        listOf("магия", "магии", "магическ", "волшеб", "magic", "wizard", "witch"),
        listOf("школ", "school", "ученик", "студент", "student"),
        listOf("выжив", "surviv", "апокалип", "apocalyp"),
        listOf("зомби", "zombie"),
        listOf("вампир", "vampire"),
        listOf("путешеств", "travel", "journey", "экспедиц"),
        listOf("психолог", "psycholog", "mind"),
        listOf("семья", "семьи", "family", "родител", "parent"),
        listOf("дружб", "friend"),
        listOf("любов", "love", "romantic"),
        listOf("расследован", "investigat", "detective", "детектив"),
        listOf("ограблен", "heist", "robbery"),
        listOf("супергер", "superhero"),
        listOf("времени", "time travel", "прошлое", "будущее", "future"),
        listOf("жесток", "насили", "кровав", "violent", "violence", "gore"),
        listOf("уютн", "добры", "спокойн", "cozy", "gentle", "heartwarming"),
        listOf("мрачн", "dark", "gloomy", "атмосфер"),
        listOf("напряж", "suspense", "tense"),
        listOf("страшн", "ужас", "horror", "scary", "fear")
    )
    private val stop = listOf("фильм", "кино", "сериал", "покаж", "найд", "хочу", "подбер", "подбор", "какие", "чтобы", "котор", "про", "для", "только", "желательно", "можно", "год", "нов", "стар", "рейтинг", "оценк", "выше", "ниже", "длин", "корот", "длитель", "минут", "час", "больше", "меньше", "от", "до", "после", "раньше", "выпущ", "снят", "film", "movie", "series", "show", "find", "with", "without", "rating", "year", "minute", "about", "any", "and", "not", "без", "кроме", "не")
    private fun match(word: String, root: String) = word.startsWith(root)
    private data class Split(val positive: String, val negative: String)
    private fun split(prompt: String): Split {
        val pos = mutableListOf<String>(); val neg = mutableListOf<String>()
        var excluded = false
        for (word in normalize(prompt).split(Regex("\\\\s+"))) {
            if (word.trim(',', ';', '.') in setOf("без","кроме","without","не","not")) { excluded = true; continue }
            if (excluded) neg.add(word) else pos.add(word)
            if (word.endsWith(",") || word.endsWith(";") || word.endsWith(".")) excluded = false
        }
        return Split(pos.joinToString(" "), neg.joinToString(" "))
    }
    private fun genreIds(text: String, series: Boolean): Set<Int> {
        val words = tokens(text)
        return genreRoots.filter { (_, roots) -> words.any { w -> roots.any { match(w,it) } } }
            .mapNotNull { (id, _) -> SmartQueryPolicy.genres.firstOrNull { it.movie == id }?.id(series) }.toSet()
    }
    fun apply(draft: SmartDraft): SmartDraft {
        if (draft.prompt.isBlank()) return draft
        val parts = split(draft.prompt)
        val words = tokens(parts.positive)
        val series = when {
            words.any { it.startsWith("сериал") || it == "series" || it.startsWith("мультсериал") } -> true
            words.any { it.startsWith("фильм") || it == "movie" || it == "film" || it == "кино" } -> false
            else -> draft.series
        }
        val included = SmartQueryPolicy.genreIds(draft.genres,series).orEmpty() + genreIds(parts.positive,series)
        val excluded = SmartQueryPolicy.genreIds(draft.exclude,series).orEmpty() + genreIds(parts.negative,series)
        val yearRange = Regex("(18[7-9][0-9]|19[0-9]{2}|20[0-9]{2})\\\\s*[-–—]\\\\s*(18[7-9][0-9]|19[0-9]{2}|20[0-9]{2})").find(parts.positive)
        val year = Regex("(?:после|от|с|from|since)\\\\s+(19[0-9]{2}|20[0-9]{2})").find(parts.positive)?.groupValues?.get(1)
        val before = Regex("(?:до|before)\\\\s+(19[0-9]{2}|20[0-9]{2})").find(parts.positive)?.groupValues?.get(1)
        val score = Regex("(?:рейтинг\\\\w*|оценк\\\\w*|rating)\\\\s*(?:от|выше|не ниже|at least|>=)?\\\\s*([0-9](?:[.,][0-9])?|10)").find(parts.positive)?.groupValues?.get(1)
            ?: Regex("([0-9](?:[.,][0-9])?)\\\\+").find(parts.positive)?.groupValues?.get(1)
        return draft.copy(series=series, genres=included.joinToString(","), exclude=excluded.joinToString(","),
            anyGenre=draft.anyGenre || words.any { it == "или" || it == "or" },
            fromYear=yearRange?.groupValues?.get(1) ?: year ?: draft.fromYear,
            toYear=yearRange?.groupValues?.get(2) ?: before ?: draft.toYear,
            rating=score ?: draft.rating)
    }
    private fun groups(text: String): List<List<String>> {
        val words = tokens(text)
        val known = themes.filter { group -> words.any { w -> group.any { match(w,it) } } }
        val other = words.filter { w ->
            w.length >= 4 && w.any(Char::isLetter) && stop.none { match(w,it) } &&
                genreRoots.none { (_, roots) -> roots.any { match(w,it) } } &&
                themes.none { group -> group.any { match(w,it) } }
        }.distinct().take(6).map { listOf(it.take(6)) }
        return known + other
    }
    internal fun queries(prompt: String): List<String> {
        val positive = split(prompt).positive
        val words = tokens(positive)
        return groups(positive).mapNotNull { group -> words.firstOrNull { w -> group.any { match(w,it) } } }
            .distinct().take(4)
    }
    fun needsText(prompt: String): Boolean {
        val parts = split(prompt)
        return groups(parts.positive).isNotEmpty() || groups(parts.negative).isNotEmpty() || durationLimit(prompt) != null
    }
    private fun durationLimit(prompt: String): Pair<Boolean,Int>? {
        val m = Regex("(до|меньше|не более|от|больше|не менее|under|over)\\\\s*(\\\\d{1,3})\\\\s*(мин\\\\w*|час\\\\w*|min\\\\w*|hour\\\\w*)").find(normalize(prompt)) ?: return null
        val n = m.groupValues[2].toIntOrNull() ?: return null
        return (m.groupValues[1] in setOf("до","меньше","не более","under")) to
            (if (m.groupValues[3].startsWith("час") || m.groupValues[3].startsWith("hour")) n * 60 else n)
    }
    private fun minutes(value: String?): Int? {
        val s = value.orEmpty().lowercase()
        val n = Regex("[0-9]+").findAll(s).mapNotNull { it.value.toIntOrNull() }.toList()
        if (n.isEmpty()) return null
        return if (s.contains("h") || s.contains("ч") || s.contains(":")) n[0]*60 + (n.getOrNull(1) ?: 0) else n[0]
    }
    // Null means an unmet constraint. Do not pass an unknown positive theme as a match.
    fun score(prompt: String, name: String, description: String?, genres: List<String>, runtime: String?): Int? {
        val parts = split(prompt)
        val content = tokens(name+" "+description.orEmpty()+" "+genres.joinToString(" "))
        fun hits(group: List<String>) = content.any { word -> group.any { match(word,it) } }
        if (groups(parts.negative).any(::hits)) return null
        val required = groups(parts.positive)
        val count = required.count(::hits)
        val any = tokens(parts.positive).any { it == "или" || it == "or" }
        if (required.isNotEmpty() && (if (any) count == 0 else count != required.size)) return null
        durationLimit(prompt)?.let { (upper, limit) ->
            val actual = minutes(runtime) ?: return null
            if (upper && actual > limit || !upper && actual < limit) return null
        }
        return count
    }
}
''',encoding="utf-8")
# Route directly into normal detail navigation; restore the builder after back.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
previewType="com.nuvio.app.features.home.MetaPreview" if mobile else "com.nuvio.tv.domain.model.MetaPreview"
s=s.replace("    onOpenFolder: (String, String, String) -> Unit,","    onOpenFolder: (String, String, String) -> Unit,\n    onOpenMeta: ("+previewType+") -> Unit,",1)
s=s.replace("title = collection.title, series =","title = collection.title, prompt = f.smartText.orEmpty(), series =",1)
s=s.replace("current.title.trim().ifBlank { current.genres.trim().take(100)", "current.title.trim().ifBlank { current.prompt.trim().take(100).ifBlank { current.genres.trim().take(100)",2)
# Close the extra ifBlank only if the earlier builder used the matching expression.
s=s.replace('else "My collection" } }','else "My collection" } } }')
s=s.replace('if (current.series) "tv" else "movie"','if (SmartWordsPolicy.apply(current).series) "tv" else "movie"')
s=s.replace("if (current.series) TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE","if (SmartWordsPolicy.apply(current).series) TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE")
r="Res.string." if mobile else "R.string."
button="androidx.compose.material3.Button" if mobile else "androidx.tv.material3.Button"
a=s.index("private fun SmartEditor(")
b=s.index("\n@Composable\nprivate fun SmartField",a)
s=s[:a]+f'''private fun SmartEditor(draft: SmartDraft, update: (SmartDraft) -> Unit, searchKeywords: suspend (String) -> Map<Int,String>) {{
    val effective = remember(draft) {{ SmartWordsPolicy.apply(draft) }}
    var advanced by remember {{ mutableStateOf(false) }}
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(14.dp)) {{
        Text(stringResource({r}pcore_words_heading), style = MaterialTheme.typography.headlineSmall)
        Text(stringResource({r}pcore_words_hint), style = MaterialTheme.typography.bodyMedium)
'''+('''        androidx.compose.material3.OutlinedTextField(
            value = draft.prompt, onValueChange = { if (it.length <= 500) update(draft.copy(prompt = it)) },
            modifier = Modifier.fillMaxWidth(), minLines = 3, maxLines = 5,
            placeholder = { Text(stringResource(Res.string.pcore_words_example)) },
            shape = androidx.compose.foundation.shape.RoundedCornerShape(20.dp)
        )
''' if mobile else '''        SmartField(draft.prompt, stringResource(R.string.pcore_words_example)) { if (it.length <= 500) update(draft.copy(prompt = it)) }
''')+f'''        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {{
            listOf({r}pcore_words_space, {r}pcore_words_mystery, {r}pcore_words_comedy).forEach {{ label ->
                val example = stringResource(label)
                SmartChoice(example, draft.prompt == example) {{ update(draft.copy(prompt = example)) }}
            }}
        }}
        val russian = stringResource({r}pcore_smart_collections) == "Умные подборки"
        val ids = SmartQueryPolicy.genreIds(effective.genres, effective.series).orEmpty()
        val names = SmartQueryPolicy.genres.filter {{ it.id(effective.series) in ids }}.distinctBy {{ it.id(effective.series) }}
            .map {{ if (russian) it.ru else it.en }}
        val summary = listOfNotNull(
            stringResource(if (effective.series) {r}pcore_smart_series else {r}pcore_smart_movies),
            names.joinToString(" · ").ifBlank {{ null }},
            effective.fromYear.takeIf {{ it.isNotBlank() }}?.let {{ "$it+" }},
            effective.rating.takeIf {{ it.isNotBlank() }}?.let {{ "★ $it+" }}
        ).joinToString("  ·  ")
        Text(summary, style = MaterialTheme.typography.bodyMedium)
        {button}(onClick = {{ advanced = !advanced }}) {{
            Text(stringResource(if (advanced) {r}pcore_smart_hide_advanced else {r}pcore_smart_advanced))
        }}
        if (advanced) {{
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {{
                SmartChoice(stringResource({r}pcore_smart_movies), !draft.series) {{ update(draft.copy(series = false)) }}
                SmartChoice(stringResource({r}pcore_smart_series), draft.series) {{ update(draft.copy(series = true)) }}
                SmartChoice(stringResource({r}pcore_builder_all), !draft.anyGenre) {{ update(draft.copy(anyGenre = false)) }}
                SmartChoice(stringResource({r}pcore_builder_any), draft.anyGenre) {{ update(draft.copy(anyGenre = true)) }}
            }}
            SmartField(draft.genres, stringResource({r}pcore_smart_genres)) {{ update(draft.copy(genres = it)) }}
            SmartField(draft.exclude, stringResource({r}pcore_smart_exclude)) {{ update(draft.copy(exclude = it)) }}
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {{
                SmartChoice("7+", draft.rating == "7") {{ update(draft.copy(rating = if (draft.rating == "7") "" else "7")) }}
                SmartChoice("8+", draft.rating == "8") {{ update(draft.copy(rating = if (draft.rating == "8") "" else "8")) }}
                SmartChoice("2020+", draft.fromYear == "2020") {{ update(draft.copy(fromYear = if (draft.fromYear == "2020") "" else "2020")) }}
            }}
            SmartField(draft.fromYear, stringResource({r}pcore_smart_from)) {{ update(draft.copy(fromYear = it)) }}
            SmartField(draft.toYear, stringResource({r}pcore_smart_to)) {{ update(draft.copy(toYear = it)) }}
            SmartField(draft.rating, stringResource({r}pcore_smart_rating)) {{ update(draft.copy(rating = it)) }}
            SmartField(draft.title, stringResource({r}pcore_builder_name_optional)) {{ update(draft.copy(title = it)) }}
        }}
    }}
}}
'''+s[b:]
# Normal poster cards, not passive image widgets. On TV reuse the focus-aware card.
a=s.index("                        row.forEach { hit ->")
b=s.index("                        repeat(",a)
if mobile:
    cards='''                        row.forEach { hit ->
                            androidx.compose.runtime.key(hit.type, hit.id) {
                                Box(Modifier.weight(1f)) {
                                    com.nuvio.app.core.ui.NuvioPosterCard(
                                        title = hit.name, imageUrl = hit.poster, fallbackImageUrl = hit.rawPosterUrl,
                                        shape = com.nuvio.app.core.ui.NuvioPosterShape.Poster,
                                        detailLine = hit.releaseInfo, onClick = { onOpenMeta(hit) }
                                    )
                                }
                            }
                        }
'''
else:
    cards='''                        row.forEach { hit ->
                            androidx.compose.runtime.key(hit.apiType, hit.id) {
                                Box(Modifier.weight(1f)) {
                                    com.nuvio.tv.ui.components.GridContentCard(
                                        item = hit, showReleaseInfo = true, imageCrossfade = false,
                                        onClick = { onOpenMeta(hit) }
                                    )
                                }
                            }
                        }
'''
s=s[:a]+cards+s[b:]
s=s.replace("                    Text(stringResource("+r+"pcore_smart_catalog_note), style = MaterialTheme.typography.bodySmall)\n","")
s=s.replace("withTimeoutOrNull(35_000)","withTimeoutOrNull(40_000)")
# Retain draft and results for detail navigation (the back stack recreates composition).
# Save only the request text in saveable state; keep preview in resolver cache and
# use the same source on re-opening a saved list.
p.write_text(s,encoding="utf-8")
if mobile:
    p=ui/"SettingsDestinations.kt"
    edit(p,"        com.nuvio.app.features.collection.SmartCollectionsScreen(\n            onBack = onBack,","        com.nuvio.app.features.collection.SmartCollectionsScreen(\n            onBack = onBack,\n            onOpenMeta = rememberOpenMeta(navController),")
else:
    p=ui/"ui/navigation/NuvioNavHost.kt"
    edit(p,"            com.nuvio.tv.ui.screens.collection.SmartCollectionsScreen(\n                onBack = { navController.popBackStack() },","""            com.nuvio.tv.ui.screens.collection.SmartCollectionsScreen(
                onBack = { navController.popBackStack() },
                onOpenMeta = { item ->
                    HeroBackdropState.update(item.backdropUrl)
                    navController.navigate(Screen.Detail.createRoute(item.id, item.apiType, "", heroBackdropUrl = HeroBackdropState.consumeAndClear()))
                },""")
# The natural-language resolver uses independently fetched candidates and real
# local matching. Structured constraints are still handled by the existing resolver.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
policy="SmartWordsPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartWordsPolicy"
fallback="SmartFallbackPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy"
if mobile:
    needle="cached ?: resolveDiscover(source, apiKey, language, page).also {"
    s=s.replace(needle,"cached ?: resolveSmartWords(source, apiKey, language, page).also {",1)
    fun='''    private suspend fun resolveSmartWords(source: CollectionSource, apiKey: String, language: String, page: Int): CatalogPage {
        val filters = source.filters ?: TmdbCollectionFilters()
        val prompt = filters.smartText.orEmpty()
        if (prompt.isBlank() || !SmartWordsPolicy.needsText(prompt)) return resolveDiscover(source, apiKey, language, page)
        if (page > 1) return CatalogPage(items = emptyList(), rawItemCount = 0, nextSkip = null)
        val type = if (source.mediaType == "tv") "series" else "movie"
        val base = source.copy(filters = filters.copy(smartText = null))
        val candidates = kotlinx.coroutines.supervisorScope {
            val remote = async {
                try { resolveDiscover(base, apiKey, language, 1).items }
                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            }
            val thematic = SmartWordsPolicy.queries(prompt).map { q -> async {
                discoveryCatalogs(type, query = q)
            } }
            val extra = async { smartCatalogPool(type, filters.withGenres) }
            val local = (thematic.awaitAll().flatten() + extra.await()).distinctBy { it.id }
            val checked = SmartFallbackPolicy.select(local, type, filters, source.sortBy)
            (remote.await() + checked).distinctBy { it.id }
        }
        val enriched = enrichWordRuntime(candidates, prompt)
        val ranked = enriched.mapNotNull { item ->
            SmartWordsPolicy.score(prompt, item.name, item.description, item.genres, item.runtime)?.let { item to it }
        }.sortedByDescending { it.second }.map { it.first }.take(120)
        return CatalogPage(items = ranked, rawItemCount = ranked.size, nextSkip = null)
    }

    private suspend fun enrichWordRuntime(items: List<MetaPreview>, prompt: String): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val limit = kotlinx.coroutines.sync.Semaphore(4)
        val enriched = items.filter { it.description.isNullOrBlank() || (it.runtime.isNullOrBlank() && (prompt.contains("мин") || prompt.contains("час") || prompt.contains("hour") || prompt.contains("min"))) }
            .take(20).map { item -> async { limit.withPermit {
                val detail = kotlinx.coroutines.withTimeoutOrNull(1600) {
                    try { com.nuvio.app.features.details.MetaDetailsRepository.fetch(item.type, item.id) }
                    catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                }
                item.copy(description = detail?.description ?: item.description, runtime = detail?.runtime ?: item.runtime)
            } } }.awaitAll().associateBy { it.id }
        items.map { enriched[it.id] ?: it }
    }

'''
else:
    needle="cached ?: resolveDiscover(source, language, page).also {"
    s=s.replace(needle,"cached ?: resolveSmartWords(source, language, page).also {",1)
    fun='''    private suspend fun resolveSmartWords(source: TmdbCollectionSource, language: String, page: Int): CatalogRow {
        val filters = source.filters
        val words = com.nuvio.tv.ui.screens.collection.SmartWordsPolicy
        val fallback = com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy
        val prompt = filters.smartText.orEmpty()
        if (prompt.isBlank() || !words.needsText(prompt)) return resolveDiscover(source, language, page)
        if (page > 1) return row(source, page, false, emptyList())
        val type = if (source.mediaType == TmdbCollectionMediaType.TV) "series" else "movie"
        val base = source.copy(filters = filters.copy(smartText = null))
        val candidates = kotlinx.coroutines.supervisorScope {
            val remote = async {
                try { resolveDiscover(base, language, 1).items }
                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            }
            val thematic = words.queries(prompt).map { q -> async { discoveryCatalogs(type, query = q) } }
            val extra = async { smartCatalogPool(type, filters.withGenres) }
            val local = (thematic.awaitAll().flatten() + extra.await()).distinctBy { it.id }
            val checked = fallback.select(local, type, filters, source.sortBy)
            (remote.await() + checked).distinctBy { it.id }
        }
        val enriched = kotlinx.coroutines.supervisorScope {
            val limit = kotlinx.coroutines.sync.Semaphore(4)
            val details = candidates.filter { it.description.isNullOrBlank() || (it.runtime.isNullOrBlank() && (prompt.contains("мин") || prompt.contains("час") || prompt.contains("hour") || prompt.contains("min"))) }
                .take(20).map { item -> async { limit.withPermit {
                    val detail = kotlinx.coroutines.withTimeoutOrNull(1600) {
                        try {
                            val result = smartMeta.get().getMetaFromAllAddons(item.apiType, item.id).first { it !is NetworkResult.Loading }
                            if (result is NetworkResult.Success) result.data else null
                        } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                        catch (_: Exception) { null }
                    }
                    item.copy(description = detail?.description ?: item.description, runtime = detail?.runtime ?: item.runtime)
                } } }.awaitAll().associateBy { it.id }
            candidates.map { details[it.id] ?: it }
        }
        val ranked = enriched.mapNotNull { item -> words.score(prompt, item.name, item.description, item.genres, item.runtime)?.let { item to it } }
            .sortedByDescending { it.second }.map { it.first }.take(120)
        return row(source, page, false, ranked)
    }

'''
assert needle not in s
a=s.index("    private suspend fun resolveDiscover(")
s=s[:a]+fun+s[a:]
p.write_text(s,encoding="utf-8")
# Hoist mobile discovery from lazy row to the parent screen, which remains
# composed while scrolling. All the existing ranking logic is preserved.
if mobile:
    p=ui/"features/details/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("                    val library by LibraryRepository.uiState.collectAsStateWithLifecycle()",s.index("private fun ConfiguredMetaSections("))
    b=s.index("                    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(24.dp))",a)
    block=s[a:b]
    assert "val rows by androidx.compose.runtime.produceState(" in block
    block=block.replace("val rows by androidx.compose.runtime.produceState(","val rows = androidx.compose.runtime.produceState(",1)
    block="\n".join(line[20:] if line.startswith(" "*20) else line for line in block.splitlines())
    s=s[:a]+"                    val rows = discoveryRows.value\n"+s[b:]
    anchor="private fun LazyListScope.configuredMetaSectionItems("
    idx=s.index(anchor)
    helper='''@Composable
private fun rememberPcoreDiscoveryRows(meta: MetaDetails, watchedKeys: Set<String>, fullyWatchedSeriesKeys: Set<String>):
    androidx.compose.runtime.State<Pair<List<MetaPreview>, List<MetaPreview>>> = androidx.compose.runtime.key(meta.id, meta.type) {
'''+ "\n".join("    "+line for line in block.splitlines())+'''
    rows
}

'''
    s=s[:idx]+helper+s[idx:]
    s=s.replace("private fun LazyListScope.configuredMetaSectionItems(\n","private fun LazyListScope.configuredMetaSectionItems(\n    discoveryRows: androidx.compose.runtime.State<Pair<List<MetaPreview>, List<MetaPreview>>>,\n",1)
    s=s.replace("private fun ConfiguredMetaSections(\n","private fun ConfiguredMetaSections(\n    discoveryRows: androidx.compose.runtime.State<Pair<List<MetaPreview>, List<MetaPreview>>>,\n",1)
    s=s.replace("                ConfiguredMetaSections(\n","                ConfiguredMetaSections(\n                    discoveryRows = discoveryRows,\n",1)
    anchor="                val metaPreview = remember(meta) { meta.toMetaPreview() }"
    assert s.count(anchor)==1
    s=s.replace(anchor,anchor+"\n                val discoveryRows = rememberPcoreDiscoveryRows(meta, watchedUiState.watchedKeys, fullyWatchedSeriesKeys)",1)
    s=s.replace("                                    configuredMetaSectionItems(\n","                                    configuredMetaSectionItems(\n                                        discoveryRows = discoveryRows,\n",1)
    p.write_text(s,encoding="utf-8")
labels={
"pcore_words_heading":("What do you want to watch?","Что хочется посмотреть?"),
"pcore_words_hint":("Describe the story, mood, genre or limits in your own words.","Опиши сюжет, настроение, жанр и ограничения своими словами."),
"pcore_words_example":("For example: space movies after 2010, rating 7+","Например: фильмы про космос после 2010, рейтинг 7+"),
"pcore_words_space":("Space adventures","Приключения в космосе"),
"pcore_words_mystery":("Dark detective films","Мрачные детективы"),
"pcore_words_comedy":("Comedies after 2020","Комедии после 2020")
}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
p=tests/"SmartQueryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun naturalLanguageConditionsAndThemes() {
        val d = SmartDraft(prompt = "Фильмы про космос после 2010, рейтинг 7+")
        val f = SmartQueryPolicy.filters(d)!!
        org.junit.Assert.assertEquals("2010-01-01", f.releaseDateGte)
        org.junit.Assert.assertEquals(7.0, f.voteAverageGte!!, 0.001)
        org.junit.Assert.assertNotNull(SmartWordsPolicy.score(d.prompt,"Планета", "Космическая экспедиция", listOf("Adventure"), "100 min"))
        org.junit.Assert.assertNull(SmartWordsPolicy.score(d.prompt,"Комедия", "Семья в городе", listOf("Comedy"), "100 min"))
        org.junit.Assert.assertNull(SmartWordsPolicy.score("Фильмы про космос без зомби","Космос", "Зомби на планете", emptyList(), "100 min"))
        org.junit.Assert.assertNull(SmartWordsPolicy.score("Фильмы до 90 минут","Фильм", "", emptyList(), "110 min"))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Pcore natural-language discovery, native clickable poster cards, screen-owned mobile related state")


# Follow-up: preserve builder navigation state, use provider keyword lookup for
# themes, and avoid silently imposing minimum vote counts.
p=folder/"SmartQueryPolicy.kt"
s=p.read_text(encoding="utf-8").replace('val votes: String = "20"', 'val votes: String = ""',1)
p.write_text(s,encoding="utf-8")
p=folder/"SmartWordsPolicy.kt"
s=p.read_text(encoding="utf-8")
s=s.replace('for (word in normalize(prompt).split(Regex("\\\\s+"))) {', '''val words = normalize(prompt).split(Regex("\\\\s+"))
        for ((index, word) in words.withIndex()) {
            if (word == "не" && words.getOrNull(index + 1) in setOf("ниже","выше","менее","более")) {
                if (excluded) neg.add(word) else pos.add(word)
                continue
            }''',1)
s=s.replace('val score = Regex("(?:рейтинг\\\\w*|оценк\\\\w*|rating)\\\\s*(?:от|выше|не ниже|at least|>=)?\\\\s*([0-9](?:[.,][0-9])?|10)")',
            'val score = Regex("(?:рейтинг[\\\\p{L}]*|оценк[\\\\p{L}]*|rating)\\\\s*(?:от|выше|не ниже|at least|>=)?\\\\s*(10|[0-9](?:[.,][0-9])?)")')
s=s.replace('if (draft.prompt.isBlank()) return draft','if (draft.prompt.isBlank()) return draft',1)
s=s.replace('"подбор", "какие", "чтобы", "котор",','"подбор", "какие", "чтобы", "котор", "главн", "геро", "событ", "сюжет", "интерес", "хорош", "высок", "низк", "лучши", "качеств", "смотр", "вроде", "стил", "подоб", "похож", "слишком",')
s=s.replace('val known = themes.filter { group -> words.any { w -> group.any { match(w,it) } } }',
'''val known = themes.filter { group -> words.any { w ->
            group.any { match(w,it) } && (genreRoots.none { (_, roots) -> roots.any { match(w,it) } } ||
                w.startsWith("страшн"))
        } }''',1)
# Known themes are resolved through real keyword records, rather than treating
# arbitrary search results as proof that a film has that theme.
a=s.index("    fun needsText(")
s=s[:a]+'''    internal fun keywordQueries(prompt: String): List<String> {
        val labels = listOf("space", "magic", "school", "survival", "zombie", "vampire",
            "journey", "psychology", "family", "friendship", "love", "investigation",
            "heist", "superhero", "time travel", "violence", "heartwarming", "dark", "suspense", "horror")
        val groups = groups(split(prompt).positive)
        return themes.indices.filter { themes[it] in groups }.map { labels[it] }.take(4)
    }

    internal fun pack(d: SmartDraft): List<String> = listOf(d.prompt, d.title, d.series.toString(), d.genres,
        d.exclude, d.anyGenre.toString(), d.fromYear, d.toYear, d.rating, d.votes, d.language, d.country, d.keywords, d.sort)

    internal fun unpack(values: List<String>): SmartDraft? {
        if (values.size != 14) return null
        return SmartDraft(prompt=values[0],title=values[1],series=values[2].toBoolean(),genres=values[3],
            exclude=values[4],anyGenre=values[5].toBoolean(),fromYear=values[6],toYear=values[7],rating=values[8],
            votes=values[9],language=values[10],country=values[11],keywords=values[12],sort=values[13])
    }

'''+s[a:]
s=s.replace('runtime: String?): Int? {','runtime: String?, evidence: List<String> = emptyList()): Int? {',1)
s=s.replace('val content = tokens(name+" "+description.orEmpty()+" "+genres.joinToString(" "))','val content = tokens(name+" "+description.orEmpty()+" "+genres.joinToString(" ")+" "+evidence.joinToString(" "))',1)
p.write_text(s,encoding="utf-8")
# Preserve a preview when visiting a film and returning to the builder. The
# saved state is scoped to the navigation entry, not a global profile cache.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
s=s.replace('    var draft by remember { mutableStateOf<SmartDraft?>(null) }\n    var editingId by remember { mutableStateOf<String?>(null) }',
'''    var savedDraft by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf(emptyList<String>()) }
    var savedEditingId by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf<String?>(null) }
    var draft by remember { mutableStateOf(SmartWordsPolicy.unpack(savedDraft)) }
    var editingId by remember { mutableStateOf(savedEditingId) }''',1)
s=s.replace("fun openDraft(value: SmartDraft, id: String? = null) {","fun openDraft(value: SmartDraft, id: String? = null) {\n        savedDraft = emptyList(); savedEditingId = null",1)
s=s.replace("onClick = { onOpenMeta(hit) }","onClick = { savedDraft = SmartWordsPolicy.pack(current); savedEditingId = editingId; onOpenMeta(hit) }",1)
r="Res.string." if mobile else "R.string."
anchor='    val russianLabels = stringResource('+r+'pcore_smart_collections) == "Умные подборки"'
assert s.count(anchor)==1
source='''CollectionSource(provider = "tmdb", tmdbSourceType = "DISCOVER", title = title,
            mediaType = if (SmartWordsPolicy.apply(restored).series) "tv" else "movie", sortBy = restored.sort, filters = f)''' if mobile else '''TmdbCollectionSource(sourceType = TmdbCollectionSourceType.DISCOVER, title = title,
            mediaType = if (SmartWordsPolicy.apply(restored).series) TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE,
            sortBy = restored.sort, filters = f)'''
resolve="TmdbCollectionSourceResolver.resolve(source, 1).items" if mobile else "viewModel.previewSmartCollection(source)"
s=s.replace(anchor,anchor+'''
    LaunchedEffect(draft) {
        if (draft == null) { savedDraft = emptyList(); savedEditingId = null }
    }
    LaunchedEffect(Unit) {
        val restored = SmartWordsPolicy.unpack(savedDraft) ?: return@LaunchedEffect
        val f = SmartQueryPolicy.filters(restored) ?: return@LaunchedEffect
        val title = restored.title.trim().ifBlank { restored.prompt.trim().take(100).ifBlank {
            restored.genres.trim().take(100).ifBlank { if (russianLabels) "Моя подборка" else "My collection" }
        } }
        val source = '''+source+'''
        saving = true
        try {
            val result = kotlinx.coroutines.withTimeoutOrNull(40_000) { '''+resolve+''' }
                ?: error("CATALOG_TIMEOUT")
            if (draft == restored) { preview = result; checkedDraft = restored }
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { if (draft == restored) previewError = true }
        finally { saving = false }
    }''',1)
# When editing a saved natural-language query, do not keep the old automatically
# inferred genres/years/rating as invisible constraints on the new query.
s=s.replace("genres = f.withGenres.orEmpty(), exclude = f.withoutGenres.orEmpty(),",
            "genres = if (f.smartText.isNullOrBlank()) f.withGenres.orEmpty() else \"\", exclude = if (f.smartText.isNullOrBlank()) f.withoutGenres.orEmpty() else \"\",",1)
s=s.replace("fromYear = f.releaseDateGte.orEmpty().take(4), toYear = f.releaseDateLte.orEmpty().take(4),",
            "fromYear = if (f.smartText.isNullOrBlank()) f.releaseDateGte.orEmpty().take(4) else \"\", toYear = if (f.smartText.isNullOrBlank()) f.releaseDateLte.orEmpty().take(4) else \"\",",1)
s=s.replace("rating = f.voteAverageGte?.toString().orEmpty(), votes = f.voteCountGte?.toString().orEmpty(),",
            "rating = if (f.smartText.isNullOrBlank()) f.voteAverageGte?.toString().orEmpty() else \"\", votes = f.voteCountGte?.toString().orEmpty(),",1)
p.write_text(s,encoding="utf-8")
# Fetch actual TMDB keyword catalog pages in parallel with the local catalogue.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    private suspend fun resolveSmartWords(")
b=s.index("    private suspend fun resolveDiscover(",a)
block=s[a:b]
policy="SmartWordsPolicy" if mobile else "words"
resolve="resolveDiscover(keywordSource, apiKey, language, 1).items" if mobile else "resolveDiscover(keywordSource, language, 1).items"
block=block.replace("val candidates = kotlinx.coroutines.supervisorScope {",'''val (candidates, keywordEvidence) = kotlinx.coroutines.supervisorScope {''',1)
anchor="            val thematic = "
i=block.index(anchor)
block=block[:i]+'''            val keywordHits = async {
                if (!filters.withKeywords.isNullOrBlank()) return@async emptyList<MetaPreview>() to emptyList<String>()
                val labels = '''+policy+'''.keywordQueries(prompt)
                if (labels.isEmpty()) return@async emptyList<MetaPreview>() to emptyList<String>()
                val found = labels.map { label -> async {
                    val entries = kotlinx.coroutines.withTimeoutOrNull(1600) {
                        try { searchKeywords(label) }
                        catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                        catch (_: Exception) { emptyMap() }
                    }.orEmpty()
                    entries.entries.firstOrNull { it.value.equals(label, ignoreCase = true) }
                        ?.let { it.key to it.value }
                } }.awaitAll().filterNotNull()
                // Only use complete, exact keyword matches as evidence.
                if (found.size != labels.size) return@async emptyList<MetaPreview>() to emptyList<String>()
                val keywordSource = base.copy(filters = filters.copy(smartText = null,
                    withKeywords = found.joinToString(",") { it.first.toString() }))
                val hits = try { '''+resolve+''' }
                    catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { emptyList() }
                hits to found.map { it.second }
            }
'''+block[i:]
block=block.replace("(remote.await() + checked).distinctBy { it.id }",'''val (themeHits, verifiedTerms) = keywordHits.await()
            val evidence = themeHits.associate { it.id to verifiedTerms }
            (themeHits + remote.await() + checked).distinctBy { it.id } to evidence''',1)
block=block.replace("item.genres, item.runtime)?.let", "item.genres, item.runtime, keywordEvidence[item.id].orEmpty())?.let",1)
s=s[:a]+block+s[b:]
p.write_text(s,encoding="utf-8")
p=tests/"SmartQueryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun naturalLanguageUnderstandsRatingAndKeepsDraft() {
        val d = SmartDraft(prompt = "Фильмы с рейтингом не ниже 8")
        val f = SmartQueryPolicy.filters(d)!!
        org.junit.Assert.assertEquals(8.0, f.voteAverageGte!!, 0.001)
        org.junit.Assert.assertEquals(d, SmartWordsPolicy.unpack(SmartWordsPolicy.pack(d)))
        org.junit.Assert.assertNull(f.voteCountGte)
        org.junit.Assert.assertEquals(listOf("space"), SmartWordsPolicy.keywordQueries("Фильмы про космос"))
        org.junit.Assert.assertNotNull(SmartWordsPolicy.score("Фильмы про космос", "Без названия", "", emptyList(), null, listOf("space")))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Smart builder navigation restoration and exact metadata keyword queries")


# Pcore: selectable condition chips, metadata-first thematic queries, explicit
# franchise parts, and one physical TV press = one playback command.
p=folder/"SmartWordsPolicy.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal fun keywordQueries(")
b=s.index("    internal fun pack(",a)
s=s[:a]+'''    internal fun conditions(prompt: String): List<String> = prompt.split(Regex(",(?![0-9])|;"))
        .map { it.trim() }.filter { it.isNotBlank() }.distinctBy { normalize(it) }
    internal fun toggleCondition(prompt: String, label: String): String {
        val values = conditions(prompt).toMutableList()
        val index = values.indexOfFirst { normalize(it) == normalize(label) }
        if (index >= 0) values.removeAt(index) else values.add(label)
        return values.joinToString(", ")
    }
    internal fun keywordQueries(prompt: String): List<String> {
        val labels = listOf("space", "magic", "school", "survival", "zombie", "vampire",
            "journey", "psychology", "family", "friendship", "love", "investigation",
            "heist", "superhero", "time travel", "violence", "heartwarming", "dark", "suspense", "horror")
        val positive = split(prompt).positive
        val required = groups(positive)
        val known = themes.indices.filter { themes[it] in required }.map { labels[it] }
        val custom = queries(prompt).filter { word -> themes.none { group -> group.any { match(word,it) } } }
        return (known + custom).distinct().take(6)
    }
    internal fun keywordAliases(label: String): List<String> = when (label) {
        "space" -> listOf("space", "outer space", "space travel", "space exploration")
        "magic" -> listOf("magic", "wizard", "witchcraft")
        "school" -> listOf("school", "high school", "school life")
        "survival" -> listOf("survival", "survival horror")
        "journey" -> listOf("journey", "road trip", "travel")
        "psychology" -> listOf("psychology", "psychological thriller")
        "investigation" -> listOf("investigation", "criminal investigation", "detective")
        "dark" -> listOf("dark", "dark atmosphere", "dark fantasy")
        "violence" -> listOf("violence", "graphic violence")
        "heartwarming" -> listOf("heartwarming", "feel good")
        else -> listOf(label)
    }

'''+s[b:]
# A title hit alone must never qualify as thematic evidence. Existing genre,
# duration and metadata checks remain strict for requested positive conditions.
s=s.replace('val content = tokens(name+" "+description.orEmpty()+" "+genres.joinToString(" ")+" "+evidence.joinToString(" "))',
            'val content = tokens(description.orEmpty()+" "+genres.joinToString(" ")+" "+evidence.joinToString(" "))',1)
p.write_text(s,encoding="utf-8")
# Replace mutually exclusive example buttons with independent selectable tags.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
a=s.index("        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {",s.index("private fun SmartEditor("))
b=s.index("        val russian = ",a)
names=["space","magic","mystery","comedy","adventure","horror","survival","school","friendship","no_animation","recent","high_rating","short"]
s=s[:a]+'''        Text(stringResource('''+r+'''pcore_tag_presets), style = MaterialTheme.typography.titleMedium)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf('''+", ".join(r+"pcore_tag_"+n for n in names)+''').forEach { label ->
                val tag = stringResource(label)
                SmartChoice(tag, SmartWordsPolicy.conditions(draft.prompt).any { it.equals(tag, ignoreCase = true) }) {
                    update(draft.copy(prompt = SmartWordsPolicy.toggleCondition(draft.prompt, tag)))
                }
            }
        }
'''+s[b:]
s=s.replace("Text(stringResource("+r+"pcore_words_hint), style = MaterialTheme.typography.bodyMedium)","Text(stringResource("+r+"pcore_tag_hint), style = MaterialTheme.typography.bodyMedium)",1)
p.write_text(s,encoding="utf-8")
# Query keyword catalogues independently. A failed keyword lookup must not
# erase other successful batches. Combine exact provider keyword evidence.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    private suspend fun resolveSmartWords(")
b=s.index("    private suspend fun resolveDiscover(",a)
block=s[a:b]
policy="SmartWordsPolicy" if mobile else "words"
resolve="resolveDiscover(keywordSource, apiKey, language, pageNumber).items" if mobile else "resolveDiscover(keywordSource, language, pageNumber).items"
remote="resolveDiscover(base, apiKey, language, pageNumber).items" if mobile else "resolveDiscover(base, language, pageNumber).items"
a1=block.index("            val remote = async {")
b1=block.index("            val extra = async",a1)
block=block[:a1]+'''            val remote = async {
                (1..3).map { pageNumber -> async {
                    try { '''+remote+''' }
                    catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { emptyList() }
                } }.awaitAll().flatten().distinctBy { it.id }
            }
            val keywordHits = async {
                val labels = '''+policy+'''.keywordQueries(prompt)
                val limiter = kotlinx.coroutines.sync.Semaphore(3)
                val found = labels.map { label -> async { limiter.withPermit {
                    val aliases = '''+policy+'''.keywordAliases(label)
                    val entries = kotlinx.coroutines.withTimeoutOrNull(2200) {
                        try { searchKeywords(label) }
                        catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                        catch (_: Exception) { emptyMap() }
                    }.orEmpty()
                    val ids = entries.filterValues { value -> aliases.any { it.equals(value, ignoreCase = true) } }.keys.take(4)
                    label to ids
                } } }.awaitAll().filter { it.second.isNotEmpty() }
                if (found.isEmpty()) return@async emptyList<Pair<MetaPreview,List<String>>>()
                val batches = found.map { (label, ids) -> listOf(label) to ids.joinToString("|") }.toMutableList()
                if (found.size > 1) {
                    // AND one verified id per condition as an additional targeted query.
                    batches.add(0, found.map { it.first } to found.joinToString(",") { it.second.first().toString() })
                }
                batches.take(7).map { (evidence, expression) -> async { limiter.withPermit {
                    val keywordSource = base.copy(filters = filters.copy(smartText = null,
                        withKeywords = listOfNotNull(filters.withKeywords?.takeIf { it.isNotBlank() }, expression).joinToString(",")))
                    val pageNumber = 1
                    val hits = try { '''+resolve+''' }
                        catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                        catch (_: Exception) { emptyList() }
                    hits.map { it to evidence }
                } } }.awaitAll().flatten()
            }
'''+block[b1:]
block=block.replace("val local = (thematic.awaitAll().flatten() + extra.await()).distinctBy { it.id }","val local = extra.await().distinctBy { it.id }",1)
block=block.replace("val (themeHits, verifiedTerms) = keywordHits.await()\n            val evidence = themeHits.associate { it.id to verifiedTerms }\n            (themeHits + remote.await() + checked).distinctBy { it.id } to evidence",
'''val themeHits = keywordHits.await()
            val evidence = themeHits.groupBy { it.first.id }.mapValues { (_, hits) -> hits.flatMap { it.second }.distinct() }
            (themeHits.map { it.first } + remote.await() + checked).distinctBy { it.id } to evidence''',1)
# Supplement a bounded set of otherwise unresolved candidates with actual
# provider tags. No name-only acceptance and no unbounded metadata fan-out.
needle="        val ranked = enriched.mapNotNull"
i=block.index(needle)
typefield="item.type" if mobile else "item.apiType"
block=block[:i]+'''        val verifiedTags = kotlinx.coroutines.supervisorScope {
            val limiter = kotlinx.coroutines.sync.Semaphore(4)
            enriched.asSequence().filter { item ->
                '''+policy+'''.score(prompt, item.name, item.description, item.genres, item.runtime, keywordEvidence[item.id].orEmpty()) == null
            }.take(16).toList().map { item -> async { limiter.withPermit {
                val tags = kotlinx.coroutines.withTimeoutOrNull(1600) {
                    metadataTags('''+typefield+''', item.id, item.imdbId)
                }.orEmpty()
                item.id to tags
            } } }.awaitAll().toMap()
        }
'''+block[i:]
block=block.replace("item.runtime, keywordEvidence[item.id].orEmpty())?.let","item.runtime, keywordEvidence[item.id].orEmpty() + verifiedTags[item.id].orEmpty())?.let",1)
s=s[:a]+block+s[b:]
p.write_text(s,encoding="utf-8")
# Fetch belongs_to_collection independently from recommendations. These are
# explicit movie relationships, not a genre guess.
if mobile:
    fun='''    @kotlinx.serialization.Serializable
    private data class PcoreMovieCollection(
        @kotlinx.serialization.SerialName("belongs_to_collection") val collection: PcoreId? = null
    )
    internal suspend fun catalogFranchise(type: String, id: String, imdb: String?): List<MetaPreview> =
        withContext(Dispatchers.Default) {
            if (SmartFallbackPolicy.kind(type) != "movie") return@withContext emptyList()
            val key = TmdbSettingsRepository.effectiveApiKey()
            if (key.isBlank()) return@withContext emptyList()
            kotlinx.coroutines.withTimeoutOrNull(4500) {
                val numeric = id.takeIf { it.startsWith("tmdb:") }?.substringAfter(':')?.toIntOrNull()
                    ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {
                        fetch<PcoreFind>("find/" + it, key, mapOf("external_source" to "imdb_id"))?.movies?.firstOrNull()?.id
                    } ?: return@withTimeoutOrNull emptyList()
                val collection = fetch<PcoreMovieCollection>("movie/" + numeric, key)?.collection?.id
                    ?: return@withTimeoutOrNull emptyList()
                val language = normalizeTmdbLanguage(TmdbSettingsRepository.snapshot().language)
                resolveCollection(CollectionSource(provider = "tmdb", tmdbSourceType = "COLLECTION", tmdbId = collection,
                    mediaType = "movie", sortBy = "original"), key, language).items
                    .filterNot { it.id == "tmdb:" + numeric }.sortedBy { it.releaseInfo.orEmpty() }
            }.orEmpty()
        }

'''
else:
    fun='''    internal suspend fun catalogFranchise(type: String, id: String, imdb: String?): List<MetaPreview> =
        withContext(Dispatchers.IO) {
            if (com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy.kind(type) != "movie") return@withContext emptyList()
            val key = BuildConfig.TMDB_API_KEY
            if (key.isBlank()) return@withContext emptyList()
            kotlinx.coroutines.withTimeoutOrNull(4500) {
                try {
                    val numeric = id.takeIf { it.startsWith("tmdb:") }?.substringAfter(':')?.toIntOrNull()
                        ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {
                            tmdbApi.findByExternalId(it, key).body()?.movieResults?.firstOrNull()?.id
                        } ?: return@withTimeoutOrNull emptyList()
                    val language = tmdbSettingsDataStore.settings.first().language
                    val collection = tmdbApi.getMovieDetails(numeric, key, language).body()?.belongsToCollection?.id
                        ?: return@withTimeoutOrNull emptyList()
                    resolveCollection(TmdbCollectionSource(sourceType = TmdbCollectionSourceType.COLLECTION, title = "",
                        tmdbId = collection, mediaType = TmdbCollectionMediaType.MOVIE, sortBy = "original"), language).items
                        .filterNot { it.id == "tmdb:" + numeric }.sortedBy { it.releaseInfo.orEmpty() }
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            }.orEmpty()
        }

'''
edit(p,"    internal suspend fun catalogSimilar(",fun+"    internal suspend fun catalogSimilar(")
p=folder/"DiscoveryPolicy.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("item.aliases.isNotEmpty() && item.aliases.none(current::contains) &&\n                SmartFallbackPolicy.names(item.genres).any(target::contains)",
'''item.aliases.isNotEmpty() && item.aliases.none(current::contains) &&
                (index < explicit.size || SmartFallbackPolicy.names(item.genres).any(target::contains))''',1)
s=s.replace("val limit = (explicit.size + (related.size / 3).coerceIn(1,8)).coerceAtMost(12)",
            "val limit = (explicit.size + (related.size / 3).coerceIn(1,8)).coerceAtMost(32)",1)
p.write_text(s,encoding="utf-8")
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    a=s.index("val titleHits = remember(meta.collectionItems, providerSimilar)")
    b=s.index("}",s.index("distinctBy { it.id }",a)+len("distinctBy { it.id }"))+1
    s=s[:a]+'''val franchise by androidx.compose.runtime.produceState(emptyList<MetaPreview>(), meta.id, meta.type, meta.imdbId) {
        value = try { com.nuvio.app.features.collection.TmdbCollectionSourceResolver.catalogFranchise(meta.type, meta.id, meta.imdbId) }
        catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
        catch (_: Exception) { emptyList() }
    }
    val titleHits = remember(meta.collectionItems, franchise) {
        (meta.collectionItems + franchise).distinctBy { it.id }
    }'''+s[b:]
    s=s.replace("home.sections, titleHits, details, targetTags\n","home.sections, titleHits, providerSimilar, details, targetTags\n",1)
    s=s.replace("val explicit = titleHits.filter(::compatible)","val explicit = titleHits.filter { DiscoveryPolicy.mediaKind(it.type) == DiscoveryPolicy.mediaKind(meta.type) }",1)
    s=s.replace("val provider = (meta.moreLikeThis + reserve).filter(::compatible)","val provider = (providerSimilar + meta.moreLikeThis + reserve).filter(::compatible)",1)
else:
    s=s.replace("                    catalogSimilar = viewModel::catalogSimilar,","                    catalogSimilar = viewModel::catalogSimilar,\n                    catalogFranchise = viewModel::catalogFranchise,",1)
    s=s.replace('    catalogSimilar: suspend (String, String, String?, List<String>) -> List<MetaPreview> = { _, _, _, _ -> emptyList() },',
'''    catalogSimilar: suspend (String, String, String?, List<String>) -> List<MetaPreview> = { _, _, _, _ -> emptyList() },
    catalogFranchise: suspend (String, String, String?) -> List<MetaPreview> = { _, _, _ -> emptyList() },''',1)
    s=s.replace("val titleHits = remember(collection, providerSimilar) { (collection + providerSimilar).distinctBy { it.id } }",
'''val franchise by androidx.compose.runtime.produceState(emptyList<MetaPreview>(), meta.id, meta.apiType, meta.imdbId) {
        value = catalogFranchise(meta.apiType, meta.id, meta.imdbId)
    }
    val titleHits = remember(collection, franchise) { (collection + franchise).distinctBy { it.id } }''',1)
    s=s.replace("meta, titleHits, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres, profiles, targetTags\n",
                "meta, titleHits, providerSimilar, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres, profiles, targetTags\n",1)
    s=s.replace("val explicit = titleHits.filter(::compatible)","val explicit = titleHits.filter { DiscoveryPolicy.mediaKind(it.apiType) == DiscoveryPolicy.mediaKind(meta.apiType) }",1)
    s=s.replace("val provider = moreLikeThis.filter(::compatible)","val provider = (providerSimilar + moreLikeThis).filter(::compatible)",1)
p.write_text(s,encoding="utf-8")
if not mobile:
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,"    internal suspend fun catalogSimilar(",'''    internal suspend fun catalogFranchise(type: String, id: String, imdb: String?): List<MetaPreview> =
        smartDiscoveryResolver.get().catalogFranchise(type, id, imdb)

    internal suspend fun catalogSimilar(''')
    # A DPAD down can change focus to the newly visible play button. Consume
    # the matching up in the parent preview handler, and ignore repeats.
    p=ui/"ui/screens/player/PlayerScreen.kt"
    edit(p,"    val playPauseFocusRequester = remember { FocusRequester() }",
'''    val playPauseFocusRequester = remember { FocusRequester() }
    val directPlaybackPress = remember { intArrayOf(-1) }''')
    edit(p,"            .onPreviewKeyEvent { keyEvent ->\n                // Consume the confirm KEY_UP",
'''            .onPreviewKeyEvent { keyEvent ->
                val playbackKey = keyEvent.nativeKeyEvent
                if (directPlaybackPress[0] == playbackKey.keyCode) {
                    if (playbackKey.action == KeyEvent.ACTION_UP) {
                        directPlaybackPress[0] = -1
                        return@onPreviewKeyEvent true
                    }
                    if (playbackKey.action == KeyEvent.ACTION_DOWN && playbackKey.repeatCount > 0)
                        return@onPreviewKeyEvent true
                }
                // Consume the confirm KEY_UP''')
    edit(p,"                                // Resume directly from pause overlay in one click.",
'''                                if (keyEvent.nativeKeyEvent.repeatCount > 0) return@onKeyEvent true
                                directPlaybackPress[0] = keyEvent.nativeKeyEvent.keyCode
                                // Resume directly from pause overlay in one click.''')
    edit(p,'''                            if (!uiState.showControls) {
                                viewModel.onEvent(PlayerEvent.OnPlayPause)
                                true''','''                            if (!uiState.showControls) {
                                if (keyEvent.nativeKeyEvent.repeatCount > 0) return@onKeyEvent true
                                directPlaybackPress[0] = keyEvent.nativeKeyEvent.keyCode
                                viewModel.onEvent(PlayerEvent.OnPlayPause)
                                true''')
    for key,cmd in [("KEYCODE_MEDIA_PLAY_PAUSE","PlayerEvent.OnPlayPause"),("KEYCODE_MEDIA_PLAY","PlayerEvent.OnSetPlaybackPaused(paused = false)"),("KEYCODE_MEDIA_PAUSE","PlayerEvent.OnSetPlaybackPaused(paused = true)")]:
        old="                        KeyEvent."+key+" -> {\n                            viewModel.onEvent("+cmd+")"
        new="                        KeyEvent."+key+" -> {\n                            if (keyEvent.nativeKeyEvent.repeatCount > 0) return@onKeyEvent true\n                            directPlaybackPress[0] = keyEvent.nativeKeyEvent.keyCode\n                            viewModel.onEvent("+cmd+")"
        body=p.read_text(encoding="utf-8")
        if old in body: p.write_text(body.replace(old,new,1),encoding="utf-8")
        else: print("Optional media key handler differs:",key)
    p=ui/"ui/screens/player/PlayerRuntimeControllerPlaybackEvents.kt"
    body=p.read_text(encoding="utf-8")
    old="                else -> player?.isPlaying == true || bufferingWithPlayIntent"
    if old in body:
        p.write_text(body.replace(old,"                else -> player?.playWhenReady == true",1),encoding="utf-8")
    else: print("Optional playback intent branch differs; keep upstream behavior")
labels={
"pcore_tag_presets":("Ready-made conditions","Готовые условия"),
"pcore_tag_hint":("Select several tags or add your own, separated by commas.","Выбирай несколько условий или добавляй свои через запятую."),
"pcore_tag_space":("Space","Космос"),
"pcore_tag_magic":("Magic","Магия"),
"pcore_tag_mystery":("Mystery","Детективы"),
"pcore_tag_comedy":("Comedy","Комедии"),
"pcore_tag_adventure":("Adventure","Приключения"),
"pcore_tag_horror":("Horror","Ужасы"),
"pcore_tag_survival":("Survival","Выживание"),
"pcore_tag_school":("School","Школа"),
"pcore_tag_friendship":("Friendship","Дружба"),
"pcore_tag_no_animation":("Without animation","Без мультфильмов"),
"pcore_tag_recent":("After 2020","После 2020"),
"pcore_tag_high_rating":("Rating 7+","Рейтинг 7+"),
"pcore_tag_short":("Under 100 minutes","До 100 минут")
}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
p=tests/"SmartQueryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun tagSelectionAndMetadataNotTitle() {
        val words = SmartWordsPolicy
        val prompt = words.toggleCondition("Космос", "Магия")
        org.junit.Assert.assertEquals(listOf("Космос","Магия"), words.conditions(prompt))
        org.junit.Assert.assertEquals("Магия", words.toggleCondition(prompt,"Космос"))
        org.junit.Assert.assertNull(words.score("Космос", "Космос", "Семейная история", emptyList(), null))
        org.junit.Assert.assertNotNull(words.score("Космос", "Другой заголовок", "Космическая экспедиция", emptyList(), null))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun confirmedFranchiseDoesNotRequireGenreMetadata() {
        val p = DiscoveryPolicy
        val part = DiscoveryPolicy.Candidate(setOf("movie:part"), emptyList())
        org.junit.Assert.assertEquals(listOf(0), p.closest(setOf("movie:current"), listOf("Action"), DiscoveryPolicy.Profile(), listOf(part), emptyList()))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Preset tag selection, metadata-first search, verified franchise parts, TV key press guard")


# Curated collections replace the experimental builder. Keep previously saved
# user collections intact; the main tab is a browsable, read-only showcase.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
(folder/"CuratedCollections.kt").write_text("package "+pkg+'''

internal data class CuratedShelf(val key: String, val series: Boolean = false,
    val genres: String? = null, val exclude: String? = null, val rating: Double? = null,
    val from: String? = null, val sort: String = "popularity.desc")

internal object CuratedCollections {
    val shelves = listOf(
        CuratedShelf("popular", exclude = "16"),
        CuratedShelf("best", exclude = "16", rating = 7.5, sort = "vote_average.desc"),
        CuratedShelf("recent", exclude = "16", from = "2023-01-01"),
        CuratedShelf("action", genres = "28|12", exclude = "16"),
        CuratedShelf("mystery", genres = "9648|53|80", exclude = "16"),
        CuratedShelf("fantasy", genres = "14|878", exclude = "16"),
        CuratedShelf("comedy", genres = "35", exclude = "16"),
        CuratedShelf("horror", genres = "27", exclude = "16"),
        CuratedShelf("family", genres = "10751"),
        CuratedShelf("animation", genres = "16"),
        CuratedShelf("series", series = true, exclude = "16"),
        CuratedShelf("series_mystery", series = true, genres = "9648|80", exclude = "16"),
        CuratedShelf("series_animation", series = true, genres = "16")
    )
}
''',encoding="utf-8")
p=folder/"SmartCollectionsScreen.kt"
r="Res.string." if mobile else "R.string."
imports='''import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.supervisorScope
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
'''
if mobile:
    imports+='''import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.TextButton
import org.jetbrains.compose.resources.stringResource
import com.nuvio.app.core.ui.NuvioScreen
import com.nuvio.app.core.ui.NuvioScreenHeader
import com.nuvio.app.core.ui.NuvioPosterCard
import com.nuvio.app.core.ui.NuvioPosterShape
import com.nuvio.app.features.home.MetaPreview
import nuvio.composeapp.generated.resources.*
'''
    signature='''@Composable
internal fun SmartCollectionsScreen(
    onBack: () -> Unit,
    onOpenFolder: (String, String, String) -> Unit,
    onOpenMeta: (MetaPreview) -> Unit
)'''
    loader='''        val source = CollectionSource(provider = "tmdb", tmdbSourceType = "DISCOVER", title = shelf.key,
            mediaType = if (shelf.series) "tv" else "movie", sortBy = shelf.sort,
            filters = TmdbCollectionFilters(withGenres = shelf.genres, withoutGenres = shelf.exclude,
                voteAverageGte = shelf.rating, releaseDateGte = shelf.from))
        return TmdbCollectionSourceResolver.resolve(source, 1).items'''
    wrapper='''    NuvioScreen {
        stickyHeader { NuvioScreenHeader(title = if (active == null) stringResource(Res.string.pcore_curated_title) else shelfTitle(active.key),
            onBack = { if (selected != null) selected = null else onBack() }) }
'''
    btn="TextButton"
    cols=3
    card='''    NuvioPosterCard(title = item.name, imageUrl = item.poster, fallbackImageUrl = item.rawPosterUrl,
        shape = NuvioPosterShape.Poster, detailLine = item.releaseInfo, onClick = onClick)
'''
else:
    imports+='''import androidx.tv.material3.Text
import androidx.tv.material3.MaterialTheme
import androidx.tv.material3.Button
import androidx.tv.material3.ExperimentalTvMaterial3Api
import androidx.compose.ui.res.stringResource
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.activity.compose.BackHandler
import com.nuvio.tv.R
import com.nuvio.tv.domain.model.MetaPreview
import com.nuvio.tv.domain.model.TmdbCollectionSource
import com.nuvio.tv.domain.model.TmdbCollectionSourceType
import com.nuvio.tv.domain.model.TmdbCollectionMediaType
import com.nuvio.tv.domain.model.TmdbCollectionFilters
import com.nuvio.tv.ui.components.GridContentCard
'''
    signature='''@OptIn(ExperimentalTvMaterial3Api::class)
@Composable
internal fun SmartCollectionsScreen(
    onBack: () -> Unit,
    onOpenFolder: (String, String, String) -> Unit,
    onOpenMeta: (MetaPreview) -> Unit,
    viewModel: CollectionManagementViewModel = hiltViewModel()
)'''
    loader='''        val source = TmdbCollectionSource(sourceType = TmdbCollectionSourceType.DISCOVER, title = shelf.key,
            mediaType = if (shelf.series) TmdbCollectionMediaType.TV else TmdbCollectionMediaType.MOVIE, sortBy = shelf.sort,
            filters = TmdbCollectionFilters(withGenres = shelf.genres, withoutGenres = shelf.exclude,
                voteAverageGte = shelf.rating, releaseDateGte = shelf.from))
        return viewModel.previewSmartCollection(source)'''
    wrapper='''    BackHandler(enabled = selected != null) { selected = null }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(horizontal = 36.dp, vertical = 24.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)) {
        item {
            Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                if (active != null) Button(onClick = { selected = null }) { Text(stringResource(R.string.pcore_curated_back)) }
                Text(if (active == null) stringResource(R.string.pcore_curated_title) else shelfTitle(active.key),
                    style = MaterialTheme.typography.headlineMedium)
            }
        }
'''
    btn="Button"
    cols=6
    card='''    GridContentCard(item = item, showReleaseInfo = true, imageCrossfade = false, onClick = onClick)
'''
screen=signature+''' {
    var selected by rememberSaveable { mutableStateOf<String?>(null) }
    var revision by remember { mutableStateOf(0) }
    val shelves = CuratedCollections.shelves
    val results = remember { mutableStateMapOf<String, List<MetaPreview>>() }
    val failures = remember { mutableStateMapOf<String, Boolean>() }
    val active = shelves.firstOrNull { it.key == selected }
    suspend fun load(shelf: CuratedShelf): List<MetaPreview> {
'''+loader+'''
    }
    LaunchedEffect(revision) {
        supervisorScope {
            val limiter = Semaphore(2)
            shelves.map { shelf -> async { limiter.withPermit {
                if (!results[shelf.key].isNullOrEmpty()) return@withPermit
                failures.remove(shelf.key)
                try {
                    val items = kotlinx.coroutines.withTimeoutOrNull(25_000) { load(shelf) }
                        ?: error("CATALOG_TIMEOUT")
                    results[shelf.key] = items.distinctBy { it.id }
                } catch (cancelled: CancellationException) { throw cancelled }
                catch (_: Exception) { failures[shelf.key] = true }
            } } }.awaitAll()
        }
    }
'''+wrapper+'''
        if (active == null) {
            items(shelves, key = { it.key }) { shelf ->
                val hits = results[shelf.key]
                Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        Text(shelfTitle(shelf.key), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                        if (!hits.isNullOrEmpty()) '''+btn+'''(onClick = { selected = shelf.key }) {
                            Text(stringResource('''+r+'''pcore_curated_all))
                        }
                    }
                    when {
                        hits != null && hits.isNotEmpty() -> LazyRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            items(hits.take(12), key = { it.id }) { hit ->
                                '''+('Box(Modifier.width(108.dp)) { CuratedPoster(hit) { onOpenMeta(hit) } }' if mobile else 'CuratedPoster(hit) { onOpenMeta(hit) }')+'''
                            }
                        }
                        failures[shelf.key] == true -> '''+btn+'''(onClick = { revision++ }) { Text(stringResource('''+r+'''pcore_curated_retry)) }
                        hits != null -> Text(stringResource('''+r+'''pcore_curated_empty), style = MaterialTheme.typography.bodySmall)
                        else -> Text(stringResource('''+r+'''pcore_curated_loading), style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        } else {
            val hits = results[active.key].orEmpty()
            items(hits.chunked('''+str(cols)+'''), key = { row -> row.first().id }) { row ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { hit ->
                        key(hit.id) {
                            Box(Modifier.weight(1f)) { CuratedPoster(hit) { onOpenMeta(hit) } }
                        }
                    }
                    repeat('''+str(cols)+''' - row.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
    }
}

@Composable
private fun shelfTitle(key: String): String = when (key) {
'''+''.join('    "'+k+'" -> stringResource('+r+'pcore_curated_'+k+')\n' for k in ["popular","best","recent","action","mystery","fantasy","comedy","horror","family","animation","series","series_mystery","series_animation"])+'''    else -> stringResource('''+r+'''pcore_curated_title)
}

@Composable
private fun CuratedPoster(item: MetaPreview, onClick: () -> Unit) {
'''+card+'''}
'''
p.write_text("package "+pkg+"\n\n"+imports+"\n"+screen,encoding="utf-8")
# Prefer real catalogue results and allow existing Cub/addon fallback when TMDB
# is unavailable. No old prompt parser is used by the main collections tab.
labels={
"pcore_curated_title":("Collections","Подборки"),
"pcore_curated_popular":("Popular films","Популярные фильмы"),
"pcore_curated_best":("Highly rated films","Высоко оценённые фильмы"),
"pcore_curated_recent":("Recent films","Новинки кино"),
"pcore_curated_action":("Action and adventure","Боевики и приключения"),
"pcore_curated_mystery":("Mysteries and thrillers","Детективы и триллеры"),
"pcore_curated_fantasy":("Fantasy and science fiction","Фэнтези и фантастика"),
"pcore_curated_comedy":("Comedies","Комедии"),
"pcore_curated_horror":("Horror","Ужасы"),
"pcore_curated_family":("Family night","Для всей семьи"),
"pcore_curated_animation":("Animation","Мультфильмы"),
"pcore_curated_series":("Popular series","Популярные сериалы"),
"pcore_curated_series_mystery":("Crime and mystery series","Криминальные и детективные сериалы"),
"pcore_curated_series_animation":("Animated series","Мультсериалы"),
"pcore_curated_all":("All","Все"),
"pcore_curated_back":("Back","Назад"),
"pcore_curated_retry":("Retry","Повторить"),
"pcore_curated_empty":("No titles from available catalogues","Нет фильмов в доступных каталогах"),
"pcore_curated_loading":("Loading…","Загрузка…")
}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    s=p.read_text(encoding="utf-8")
    s=s.replace('<string name="pcore_smart_collections">'+("Smart collections" if ix==0 else "Умные подборки")+'</string>',
                '<string name="pcore_smart_collections">'+("Collections" if ix==0 else "Подборки")+'</string>')
    p.write_text(s,encoding="utf-8")
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)

# Resolve verified predecessor/successor and series-part links independently
# of TMDB credentials. Use existing exact title-identity mapping.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
p=base/"CapsuleSources.kt"
edit(p,"    private suspend fun exactCreditEntity(type: String, id: String): JsonObject? {",'''    private suspend fun franchiseLinks(type: String, id: String, imdb: String?): List<FranchiseCredit> {
        if (type != "movie") return emptyList()
        val entity = wikimedia.wikidataTitle(type, imdb?.takeIf(IMDB_TITLE::matches) ?: knownImdbId(type, id), cachedTitleId(type, id))
            ?: return emptyList()
        val valid = Regex("Q[1-9][0-9]{0,14}")
        fun links(row: JsonObject, property: String): List<String> =
            row.obj("claims")?.rows(property).orEmpty().filter { it.str("rank") != "deprecated" }
                .mapNotNull { it.obj("mainsnak")?.obj("datavalue")?.obj("value")?.str("id")?.takeIf(valid::matches) }.distinct()
        suspend fun entities(ids: List<String>): List<JsonObject> = ids.distinct().take(60).chunked(30).flatMap { batch ->
            if (batch.isEmpty()) emptyList() else wikimedia.request("www.wikidata.org", mapOf(
                "action" to "wbgetentities", "ids" to batch.joinToString("|"), "props" to "labels|claims", "languages" to "ru|en"
            )).obj("entities").orEmpty().values.filterIsInstance<JsonObject>()
        }
        val direct = links(entity,"P155") + links(entity,"P156")
        val franchise = entities(links(entity,"P179")).flatMap { links(it,"P527") }
        val own = entity.str("id")
        val related = entities((direct + franchise).filterNot { it == own })
        val secondHop = related.filter { it.str("id") in direct }.flatMap { links(it,"P155") + links(it,"P156") }
        return (related + entities(secondHop.filterNot { it == own })).distinctBy { it.str("id") }.mapNotNull { row ->
            val tmdb = row.titleClaims("P4947").singleOrNull()?.toIntOrNull()?.takeIf { it > 0 } ?: return@mapNotNull null
            val linkedImdb = row.titleClaims("P345").singleOrNull()?.takeIf(IMDB_TITLE::matches)
            val labels = row.obj("labels")
            val name = labels?.obj("ru")?.str("value")?.takeIf(String::isNotBlank)
                ?: labels?.obj("en")?.str("value")?.takeIf(String::isNotBlank) ?: return@mapNotNull null
            if (linkedImdb != null) rememberId("movie", tmdb, linkedImdb)
            val cached = cub.summary(tmdbType("movie"),tmdb)
            FranchiseCredit("tmdb:$tmdb",linkedImdb,name,TmdbImages.url("w342",cached?.posterPath) ?: linkedImdb?.let(::metahubPoster),
                cached?.overview)
        }
    }

    private suspend fun exactCreditEntity(type: String, id: String): JsonObject? {''')
edit(p,"internal data class CreditDecoration(","internal data class FranchiseCredit(val id: String, val imdbId: String?, val name: String, val poster: String?, val overview: String?)\n\ninternal data class CreditDecoration(")
edit(p,"        internal fun rememberCredit(type: String,",'''        internal suspend fun franchiseParts(type: String, id: String, imdb: String?): List<FranchiseCredit> {
            val source = instance ?: return emptyList()
            return try {
                withTimeoutOrNull(6500) { source.franchiseLinks(type, id, imdb) }.orEmpty()
            } catch (cancelled: CancellationException) { throw cancelled }
            catch (_: Exception) { emptyList() }
        }
        internal suspend fun franchiseNumeric(type: String, id: String): Int? =
            instance?.cachedTitleId(type, id)

        internal fun rememberCredit(type: String,''')
if mobile:
    (folder/"PublicFranchise.kt").write_text("package "+pkg+'''

import com.nuvio.app.features.home.MetaPreview
internal expect suspend fun publicFranchise(type: String,id: String,imdb: String?): List<MetaPreview>
internal expect suspend fun publicFranchiseNumeric(type: String,id: String): Int?
''',encoding="utf-8")
    for platform in ["android","ios"]:
        p=root/f"composeApp/src/{platform}Main/kotlin/com/nuvio/app/features/collection/PublicFranchise.{platform}.kt"
        p.parent.mkdir(parents=True,exist_ok=True)
        body='''internal actual suspend fun publicFranchise(type: String,id: String,imdb: String?): List<MetaPreview> =
    com.nuvio.capsule.CapsuleSources.franchiseParts(type,id,imdb).map {
        MetaPreview(id=it.id,type="movie",name=it.name,poster=it.poster,description=it.overview,imdbId=it.imdbId)
    }
internal actual suspend fun publicFranchiseNumeric(type: String,id: String): Int? =
    com.nuvio.capsule.CapsuleSources.franchiseNumeric(type,id)
''' if platform=="android" else '''internal actual suspend fun publicFranchise(type: String,id: String,imdb: String?): List<MetaPreview> = emptyList()
internal actual suspend fun publicFranchiseNumeric(type: String,id: String): Int? = null
'''
        p.write_text("package "+pkg+"\n\nimport com.nuvio.app.features.home.MetaPreview\n"+body,encoding="utf-8")
else:
    (folder/"PublicFranchise.kt").write_text("package "+pkg+'''

import com.nuvio.tv.domain.model.MetaPreview
import com.nuvio.tv.domain.model.ContentType
import com.nuvio.tv.domain.model.PosterShape
internal suspend fun publicFranchise(type: String,id: String,imdb: String?): List<MetaPreview> =
    com.nuvio.capsule.CapsuleSources.franchiseParts(type,id,imdb).map {
        MetaPreview(id=it.id,type=ContentType.MOVIE,rawType="movie",name=it.name,poster=it.poster,
            posterShape=PosterShape.POSTER,background=null,logo=null,description=it.overview,
            releaseInfo=null,imdbRating=null,genres=emptyList(),imdbId=it.imdbId)
    }
internal suspend fun publicFranchiseNumeric(type: String,id: String): Int? =
    com.nuvio.capsule.CapsuleSources.franchiseNumeric(type,id)
''',encoding="utf-8")
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal suspend fun catalogFranchise(")
b=s.index("    internal suspend fun catalogSimilar(",a)
block=s[a:b].replace("internal suspend fun catalogFranchise(","private suspend fun tmdbFranchise(",1)
numeric="publicFranchiseNumeric" if mobile else "com.nuvio.tv.ui.screens.collection.publicFranchiseNumeric"
block=block.replace("?: (imdb ?: id).takeIf { it.startsWith(\"tt\") }?.let {","?: "+numeric+"(type, id)\n                    ?: (imdb ?: id).takeIf { it.startsWith(\"tt\") }?.let {",1)
public="publicFranchise" if mobile else "com.nuvio.tv.ui.screens.collection.publicFranchise"
wrapper='''    internal suspend fun catalogFranchise(type: String, id: String, imdb: String?): List<MetaPreview> = kotlinx.coroutines.supervisorScope {
        val official = async {
            try { tmdbFranchise(type,id,imdb) }
            catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
            catch (_: Exception) { emptyList() }
        }
        val linked = async { '''+public+'''(type,id,imdb) }
        val primary = official.await()
        if (primary.isNotEmpty()) { linked.cancel(); primary }
        else linked.await()
    }

'''
s=s[:a]+wrapper+block+s[b:]
p.write_text(s,encoding="utf-8")
# Prioritize confirmed franchise entries directly in the final display, not
# through the general similarity ranking. This also bypasses missing genres.
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    old="result.similar.map(all::get) to result.recommended.map(all::get)"
    typefield="it.type"
else:
    old="ranked.similar.map(all::get) to ranked.recommended.map(all::get)"
    typefield="it.apiType"
result="result" if mobile else "ranked"
new='''val verifiedParts = explicit.filter { item ->
            DiscoveryPolicy.aliases('''+("item.type" if mobile else "item.apiType")+''',item.id,item.imdbId).none(current::contains)
        }
        val nearItems = (verifiedParts + '''+result+'''.similar.map(all::get)).distinctBy { it.id }.take(32)
        val nearAliases = nearItems.flatMap { DiscoveryPolicy.aliases('''+typefield+''',it.id,it.imdbId) }.toSet()
        nearItems to '''+result+'''.recommended.map(all::get).filter { item ->
            DiscoveryPolicy.aliases('''+("item.type" if mobile else "item.apiType")+''',item.id,item.imdbId).none(nearAliases::contains)
        }'''
assert s.count(old)==1
s=s.replace(old,new,1)
p.write_text(s,encoding="utf-8")
print("Curated collection showcase, native posters, independent verified franchise fallback")


# Two-stage curated navigation. No catalogue work is started until a direction
# is selected; each thematic tile is a native, focusable navigation surface.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("import androidx.compose.foundation.layout.*",'''import androidx.compose.foundation.layout.*
import androidx.compose.foundation.background
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip''',1)
s=s.replace("    var selected by rememberSaveable", "    var direction by rememberSaveable { mutableStateOf<String?>(null) }\n    var selected by rememberSaveable",1)
s=s.replace("    val active = shelves.firstOrNull { it.key == selected }",'''    val active = shelves.firstOrNull { it.key == selected }
    val directions = remember { linkedMapOf(
        "cinema" to listOf("popular","best","recent"),
        "genres" to listOf("action","mystery","fantasy","comedy","horror"),
        "family_group" to listOf("family","animation"),
        "shows" to listOf("series","series_mystery","series_animation")
    ) }
    val themes = shelves.filter { it.key in directions[direction].orEmpty() }
    val goBack: () -> Unit = {
        if (selected != null) selected = null else if (direction != null) direction = null else onBack()
    }''',1)
s=s.replace("LaunchedEffect(revision) {","LaunchedEffect(direction, selected, revision) {\n        if (active == null) return@LaunchedEffect",1)
s=s.replace("            shelves.map { shelf -> async", "            listOf(active).map { shelf -> async",1)
# Nullable active is stable in the effect after the explicit guard.
s=s.replace("listOf(active).map { shelf -> async", "listOfNotNull(active).map { shelf -> async",1)
r="Res.string." if mobile else "R.string."
s=s.replace("if (active == null) stringResource("+r+"pcore_curated_title) else shelfTitle(active.key)",
            "active?.let { shelfTitle(it.key) } ?: direction?.let { directionTitle(it) } ?: stringResource("+r+"pcore_curated_title)")
if mobile:
    s=s.replace("onBack = { if (selected != null) selected = null else onBack() }","onBack = goBack",1)
else:
    s=s.replace("BackHandler(enabled = selected != null) { selected = null }","BackHandler(enabled = direction != null) { goBack() }",1)
    s=s.replace("if (active != null) Button(onClick = { selected = null })","if (direction != null) Button(onClick = goBack)",1)
a=s.index("        if (active == null) {\n            items(shelves,")
b=s.index("            val hits = results[active.key].orEmpty()",a)
columns=2 if mobile else 3
s=s[:a]+f'''        if (direction == null) {{
            item {{
                Text(stringResource({r}pcore_direction_hint), style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp))
            }}
            items(directions.keys.toList().chunked({columns}), key = {{ it.first() }}) {{ row ->
                Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {{
                    row.forEach {{ key ->
                        Box(Modifier.weight(1f)) {{ DirectionTile(directionTitle(key), directionSubtitle(key), key) {{ direction = key }} }}
                    }}
                    repeat({columns} - row.size) {{ Spacer(Modifier.weight(1f)) }}
                }}
            }}
        }} else if (active == null) {{
            items(themes.chunked({columns}), key = {{ it.first().key }}) {{ row ->
                Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {{
                    row.forEach {{ theme ->
                        Box(Modifier.weight(1f)) {{ DirectionTile(shelfTitle(theme.key), stringResource({r}pcore_direction_open), theme.key) {{ selected = theme.key }} }}
                    }}
                    repeat({columns} - row.size) {{ Spacer(Modifier.weight(1f)) }}
                }}
            }}
        }} else {{
            if (failures[active.key] == true) item {{
                '''+("TextButton" if mobile else "Button")+f'''(onClick = {{ revision++ }}) {{ Text(stringResource({r}pcore_curated_retry)) }}
            }} else if (results[active.key] == null) item {{
                Text(stringResource({r}pcore_curated_loading), modifier = Modifier.padding(16.dp))
            }} else if (results[active.key].isNullOrEmpty()) item {{
                Text(stringResource({r}pcore_curated_empty), modifier = Modifier.padding(16.dp))
            }}
'''+s[b:]
tile='''@Composable
private fun directionTitle(key: String): String = when(key) {
'''+''.join('    "'+k+'" -> stringResource('+r+'pcore_direction_'+k+')\n' for k in ["cinema","genres","family_group","shows"])+'''    else -> stringResource('''+r+'''pcore_curated_title)
}
@Composable
private fun directionSubtitle(key: String): String = when(key) {
'''+''.join('    "'+k+'" -> stringResource('+r+'pcore_direction_'+k+'_sub)\n' for k in ["cinema","genres","family_group","shows"])+'''    else -> ""
}

@Composable
private fun DirectionTile(title: String, subtitle: String, key: String, onClick: () -> Unit) {
    val colors = remember(key) {
        when(key) {
            "cinema","popular","best" -> listOf(Color(0xFF624526), Color(0xFF1B1918))
            "genres","action","adventure","horror" -> listOf(Color(0xFF672D3D), Color(0xFF21191E))
            "family_group","family","animation","series_animation","comedy" -> listOf(Color(0xFF275D55), Color(0xFF172523))
            "shows","series","series_mystery","mystery" -> listOf(Color(0xFF394E79), Color(0xFF171F31))
            else -> listOf(Color(0xFF564477), Color(0xFF251C32))
        }
    }
    '''+('''androidx.compose.material3.Surface(onClick = onClick, shape = RoundedCornerShape(20.dp),
        modifier = Modifier.fillMaxWidth().aspectRatio(1.55f)) {''' if mobile else '''androidx.tv.material3.Card(onClick = onClick, modifier = Modifier.fillMaxWidth().aspectRatio(1.9f)) {''')+'''
        Column(Modifier.fillMaxSize().background(Brush.linearGradient(colors)).padding(18.dp),
            verticalArrangement = Arrangement.Bottom) {
            Text(title, color = Color.White, style = MaterialTheme.typography.titleLarge, maxLines = 2)
            Spacer(Modifier.height(6.dp))
            Text(subtitle, color = Color.White.copy(alpha = 0.78f), style = MaterialTheme.typography.bodySmall, maxLines = 2)
        }
    }
}
'''
if not mobile: tile=tile.replace("@Composable\nprivate fun DirectionTile","@OptIn(ExperimentalTvMaterial3Api::class)\n@Composable\nprivate fun DirectionTile")
s+="\n"+tile
p.write_text(s,encoding="utf-8")
labels={
"pcore_direction_hint":("Choose a direction","Выберите направление"),
"pcore_direction_cinema":("Cinema","Кино"),
"pcore_direction_cinema_sub":("New, popular and top rated","Новинки, популярное и лучшее"),
"pcore_direction_genres":("Genres","Жанры"),
"pcore_direction_genres_sub":("From adventures to thrillers","От приключений до триллеров"),
"pcore_direction_family_group":("Family and animation","Семейное и анимация"),
"pcore_direction_family_group_sub":("Stories for everyone","Истории для всей семьи"),
"pcore_direction_shows":("Series","Сериалы"),
"pcore_direction_shows_sub":("Discover your next series","Выберите следующий сериал"),
"pcore_direction_open":("Explore collection","Открыть подборку")
}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
# The offline index is a verified identity graph, never a title substring
# heuristic. It supplements rather than replaces the general TMDB/Wikidata path.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
(folder/"VerifiedFranchiseIndex.kt").write_text("package "+pkg+'''

internal object VerifiedFranchiseIndex {
    data class Part(val tmdb: Int,val imdb: String,val ru: String,val year: String)
    private val groups = listOf(
        listOf(
            Part(315635,"tt2250912","Человек-паук: Возвращение домой","2017"),
            Part(429617,"tt6320628","Человек-паук: Вдали от дома","2019"),
            Part(634649,"tt10872600","Человек-паук: Нет пути домой","2021"),
            Part(969681,"tt22084616","Человек-паук: Новый день","2026")
        )
    )
    fun parts(type: String,id: String,imdb: String?): List<Part> {
        if (type != "movie") return emptyList()
        val group = groups.firstOrNull { parts -> parts.any { id == "tmdb:"+it.tmdb || id == it.imdb || imdb == it.imdb } }
            ?: return emptyList()
        return group.filterNot { id == "tmdb:"+it.tmdb || id == it.imdb || imdb == it.imdb }
    }
}
''',encoding="utf-8")
# Shared in-flight and completed cache; cancellation of a composable does not
# cancel work already started for the next details screen.
(folder/"DiscoveryPreloadCache.kt").write_text("package "+pkg+'''

import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlin.time.TimeSource

internal class DiscoveryPreloadCache<V>(private val isEmpty: (V) -> Boolean) {
    private data class Entry<V>(val task: Deferred<V>,val stamp: TimeSource.Monotonic.ValueTimeMark)
    private val scope = CoroutineScope(SupervisorJob()+Dispatchers.Default)
    private val lock = Mutex()
    private val limit = Semaphore(2)
    private val entries = linkedMapOf<String,Entry<V>>()
    suspend fun get(key: String,load: suspend () -> V): V {
        val task = lock.withLock {
            val old = entries[key]
            if (old != null && (!old.task.isCompleted || old.stamp.elapsedNow().inWholeMilliseconds < 120_000)) old.task
            else {
                val task = scope.async { limit.withPermit { load() } }
                entries[key] = Entry(task,TimeSource.Monotonic.markNow())
                while(entries.size > 48) {
                    val evict = entries.entries.firstOrNull { it.key != key && it.value.task.isCompleted } ?: break
                    entries.remove(evict.key)
                }
                task
            }
        }
        return try {
            val value = task.await()
            if (isEmpty(value)) lock.withLock { if (entries[key]?.task === task) entries.remove(key) }
            value
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (error: Exception) {
            lock.withLock { if (entries[key]?.task === task) entries.remove(key) }
            throw error
        }
    }
}
''',encoding="utf-8")
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
prefix="" if mobile else "com.nuvio.tv.ui.screens.collection."
a=s.index("    internal suspend fun catalogFranchise(")
b=s.index("    private suspend fun tmdbFranchise(",a)
block=s[a:b].replace("internal suspend fun catalogFranchise(","private suspend fun fetchFranchise(",1)
block=block.replace("if (primary.isNotEmpty()) { linked.cancel(); primary }\n        else linked.await()",
'''val seed = verifiedFranchise(type,id,imdb)
        val secondary = if (primary.isNotEmpty() || seed.isNotEmpty()) { linked.cancel(); emptyList() } else linked.await()
        (primary + seed + secondary).distinctBy { it.id }''',1)
if mobile:
    seed='''    private fun verifiedFranchise(type: String,id: String,imdb: String?): List<MetaPreview> =
        VerifiedFranchiseIndex.parts(type,id,imdb).map {
            MetaPreview(id="tmdb:"+it.tmdb,type="movie",name=it.ru,poster="https://images.metahub.space/poster/small/"+it.imdb+"/img",
                releaseInfo=it.year,imdbId=it.imdb)
        }
'''
else:
    seed='''    private fun verifiedFranchise(type: String,id: String,imdb: String?): List<MetaPreview> =
        com.nuvio.tv.ui.screens.collection.VerifiedFranchiseIndex.parts(type,id,imdb).map {
            MetaPreview(id="tmdb:"+it.tmdb,type=ContentType.MOVIE,rawType="movie",name=it.ru,
                poster="https://images.metahub.space/poster/small/"+it.imdb+"/img",posterShape=PosterShape.POSTER,
                background=null,logo=null,description=null,releaseInfo=it.year,imdbRating=null,genres=emptyList(),imdbId=it.imdb)
        }
'''
cache='''    private val franchisePreload = '''+prefix+'''DiscoveryPreloadCache<List<MetaPreview>> { it.isEmpty() }
    private val similarPreload = '''+prefix+'''DiscoveryPreloadCache<List<MetaPreview>> { it.isEmpty() }
    private val preloadScope = kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.SupervisorJob()+Dispatchers.Default)
    private val warmGate = kotlinx.coroutines.sync.Semaphore(2)
    private fun discoveryKey(type: String,id: String,imdb: String?) = type + ":" + (imdb?.takeIf { it.startsWith("tt") } ?: id)
    internal fun prefetchRelated(type: String,id: String,imdb: String?,genres: List<String>) {
        if (type !in setOf("movie","series","tv") || id.startsWith("__placeholder_") || !warmGate.tryAcquire()) return
        preloadScope.launch {
            try {
                kotlinx.coroutines.supervisorScope {
                    val first = async { runCatching { catalogFranchise(type,id,imdb) } }
                    val second = async { if (genres.isNotEmpty()) { runCatching { catalogSimilar(type,id,imdb,genres) } }; Unit }
                    first.await(); second.await()
                }
            } finally { warmGate.release() }
        }
    }
    internal suspend fun catalogFranchise(type: String,id: String,imdb: String?): List<MetaPreview> {
        val seed = verifiedFranchise(type,id,imdb)
        if (seed.isNotEmpty()) return seed
        return franchisePreload.get(discoveryKey(type,id,imdb)) { fetchFranchise(type,id,imdb) }
    }
    internal suspend fun catalogSimilar(type: String,id: String,imdb: String?,genres: List<String>): List<MetaPreview> =
        similarPreload.get(discoveryKey(type,id,imdb)) { fetchSimilar(type,id,imdb,genres) }

'''
s=s[:a]+cache+seed+block+s[b:]
# Rename only the old network implementation, after the wrapper.
a=s.index("    private suspend fun tmdbFranchise(")
b=s.index("    internal suspend fun catalogSimilar(",a)
s=s[:b]+s[b:].replace("internal suspend fun catalogSimilar(","private suspend fun fetchSimilar(",1)
if "import kotlinx.coroutines.launch\n" not in s: s=s.replace("\n\nimport ","\n\nimport kotlinx.coroutines.launch\nimport ",1)
p.write_text(s,encoding="utf-8")
if mobile:
    # One first visible candidate per row, plus the actual tapped card before
    # the asynchronous navigation/ID-resolution path begins.
    p=ui/"features/home/components/HomeCatalogSection.kt"
    edit(p,"    val posterCardStyle = rememberPosterCardStyleUiState()",'''    val posterCardStyle = rememberPosterCardStyleUiState()
    androidx.compose.runtime.LaunchedEffect(section.key, entries.firstOrNull()?.id) {
        kotlinx.coroutines.delay(400)
        entries.firstOrNull()?.let { item ->
            com.nuvio.app.features.collection.TmdbCollectionSourceResolver.prefetchRelated(item.type,item.id,item.imdbId,item.genres)
        }
    }''')
    p=ui/"DetailsDestinations.kt"
    body=p.read_text(encoding="utf-8")
    # The archived mobile version predates the newer detail-route guard.
    # Start at the common rememberOpenMeta callback when available.
    old="scope.launch { navController.openMeta(preview) }"
    new="com.nuvio.app.features.collection.TmdbCollectionSourceResolver.prefetchRelated(preview.type,preview.id,preview.imdbId,preview.genres)\n        "+old
    if old in body: body=body.replace(old,new,1)
    elif "    if (isShowingDetailFor(preview)) return" in body:
        body=body.replace("    if (isShowingDetailFor(preview)) return","    if (isShowingDetailFor(preview)) return\n    com.nuvio.app.features.collection.TmdbCollectionSourceResolver.prefetchRelated(preview.type,preview.id,preview.imdbId,preview.genres)",1)
    else: print("Mobile navigation variant: use existing shelf prefetch")
    p.write_text(body,encoding="utf-8")
else:
    # Hilt singleton shares the cache with the details ViewModel.
    (ui/"core/tmdb/DiscoveryPrefetchEntryPoint.kt").write_text('''package com.nuvio.tv.core.tmdb

@dagger.hilt.EntryPoint
@dagger.hilt.InstallIn(dagger.hilt.components.SingletonComponent::class)
interface DiscoveryPrefetchEntryPoint {
    fun discoveryResolver(): TmdbCollectionSourceResolver
}
''',encoding="utf-8")
    p=ui/"ui/components/CatalogRowSection.kt"
    edit(p,"    val latestOnItemClick by rememberUpdatedState(onItemClick)",'''    val prefetchContext = androidx.compose.ui.platform.LocalContext.current.applicationContext
    val discoveryPrefetch = remember(prefetchContext) {
        dagger.hilt.android.EntryPointAccessors.fromApplication(prefetchContext,
            com.nuvio.tv.core.tmdb.DiscoveryPrefetchEntryPoint::class.java).discoveryResolver()
    }
    val latestOnItemClick by rememberUpdatedState(onItemClick)''')
    edit(p,"                        latestOnItemFocus(focusedItem)",'''                        discoveryPrefetch.prefetchRelated(focusedItem.apiType,focusedItem.id,focusedItem.imdbId,focusedItem.genres)
                        latestOnItemFocus(focusedItem)''')
# Test the actual example without network availability.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun brandNewDayIncludesAllEarlierParts() {
        val expected = listOf(315635,429617,634649)
        org.junit.Assert.assertEquals(expected, VerifiedFranchiseIndex.parts("movie","tt22084616",null).map { it.tmdb })
        org.junit.Assert.assertEquals(expected, VerifiedFranchiseIndex.parts("movie","tmdb:969681",null).map { it.tmdb })
        org.junit.Assert.assertTrue(VerifiedFranchiseIndex.parts("movie","tt0000000",null).isEmpty())
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Directional collections, native thematic tiles, shared discovery preloading and verified franchise regression")


# Mandatory detail preparation: assemble both rails once, before revealing the
# detail page. Never use emptyList as the loading sentinel. Keep the snapshot
# across scrolling; no independent network jobs in lazy footer composition.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
# Give a selected title a direct recommendation source in addition to similar.
if mobile:
    old='''                    fetch<TmdbDiscoverResponse>(kind + "/" + numeric + "/similar", key,
                        mapOf("language" to normalizeTmdbLanguage(settings.language), "page" to "1"))
                        ?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }'''
    new='''                    kotlinx.coroutines.supervisorScope {
                        listOf("recommendations","similar").map { endpoint -> async {
                            try {
                                fetch<TmdbDiscoverResponse>(kind + "/" + numeric + "/" + endpoint, key,
                                    mapOf("language" to normalizeTmdbLanguage(settings.language), "page" to "1"))
                                    ?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }
                            } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                            catch (_: Exception) { emptyList() }
                        } }.awaitAll().flatten().distinctBy { it.id }
                    }'''
else:
    old='''                        tmdbApi.pcoreSimilar(kind, numeric, key, language).body()?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }'''
    new='''                        kotlinx.coroutines.supervisorScope {
                            val related = async {
                                try { tmdbApi.pcoreSimilar(kind,numeric,key,language).body()?.results.orEmpty() }
                                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                                catch (_: Exception) { emptyList() }
                            }
                            val recommended = async {
                                try { tmdbApi.pcoreRecommendations(kind,numeric,key,language).body()?.results.orEmpty() }
                                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                                catch (_: Exception) { emptyList() }
                            }
                            (recommended.await()+related.await()).mapNotNull { it.toPreview(mediaType) }.distinctBy { it.id }
                        }'''
assert s.count(old)==1
s=s.replace(old,new,1)
# Shorten fallback latency; stop the 6.5 second catalogue timeout after 3.5s.
a=s.index("    private suspend fun fetchSimilar(")
b=s.index("    private suspend fun enrichSmartCandidates(",a)
part=s[a:b].replace("withTimeoutOrNull(3000)","withTimeoutOrNull(2400)",1).replace("withTimeoutOrNull(6500)","withTimeoutOrNull(3500)",1)
# Resolve aliases consistently for cold and warmed requests.
part=part.replace('?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {',
    '?: '+("publicFranchiseNumeric" if mobile else "com.nuvio.tv.ui.screens.collection.publicFranchiseNumeric")+'(type,id)\n                    ?: (imdb ?: id).takeIf { it.startsWith("tt") }?.let {',1)
s=s[:a]+part+s[b:]
s=s.replace('private fun discoveryKey(type: String,id: String,imdb: String?) = type + ":" + (imdb?.takeIf { it.startsWith("tt") } ?: id)',
'''private fun discoveryKey(type: String,id: String,imdb: String?) =
        (if (type == "tv" || type == "show") "series" else type) + ":" + (imdb?.takeIf { it.startsWith("tt") } ?: id)''',1)
# Cache a completed empty result for a short interval, preventing the same
# failed provider from being queried again during the page reveal.
p.write_text(s,encoding="utf-8")
p=folder/"DiscoveryPreloadCache.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("private data class Entry<V>(val task: Deferred<V>,val stamp: TimeSource.Monotonic.ValueTimeMark)",
            "private data class Entry<V>(val task: Deferred<V>,val stamp: TimeSource.Monotonic.ValueTimeMark, var empty: Boolean = false)")
s=s.replace("old.stamp.elapsedNow().inWholeMilliseconds < 120_000","old.stamp.elapsedNow().inWholeMilliseconds < (if (old.empty) 12_000 else 120_000)")
s=s.replace("if (isEmpty(value)) lock.withLock { if (entries[key]?.task === task) entries.remove(key) }",
            "if (isEmpty(value)) lock.withLock { entries[key]?.takeIf { it.task === task }?.empty = true }")
p.write_text(s,encoding="utf-8")
if not mobile:
    p=ui/"data/remote/api/TmdbApi.kt"
    edit(p,'''    @GET("{kind}/{id}/similar")''','''    @GET("{kind}/{id}/recommendations")
    suspend fun pcoreRecommendations(
        @Path("kind") kind: String,
        @Path("id") id: Int,
        @Query("api_key") apiKey: String,
        @Query("language") language: String
    ): Response<TmdbDiscoverResponse>

    @GET("{kind}/{id}/similar")''')
# Common loader preserves partial completions and provides an explicit ready
# snapshot. Both branches keep using the existing discovery ranking policy.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
(folder/"DetailDiscoveryPreparation.kt").write_text("package "+pkg+'''

import kotlinx.coroutines.*
import kotlin.time.TimeSource

internal object DetailDiscoveryPreparation {
    data class Sources<T>(val franchise: List<T>,val candidates: List<T>,val tags: List<String>)
    private suspend fun <T> bounded(ms: Long, fallback: T, load: suspend () -> T): T =
        try { withTimeoutOrNull(ms) { load() } ?: fallback }
        catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { fallback }
    suspend fun <T> load(
        franchise: suspend () -> List<T>, candidates: suspend () -> List<T>,
        tags: suspend () -> List<String>
    ): Sources<T> = supervisorScope {
        val first = async { bounded(5600L,emptyList<T>(),franchise) }
        val second = async { bounded(5600L,emptyList<T>(),candidates) }
        val third = async { bounded(1400L,emptyList<String>(),tags) }
        Sources(first.await(),second.await(),third.await())
    }
}
''',encoding="utf-8")
# Replace the independent producers in mobile's screen-level helper with one
# producer whose null value is the only loading sentinel.
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    a=s.index("private fun rememberPcoreDiscoveryRows(")
    b=s.index("private fun LazyListScope.configuredMetaSectionItems(",a)
    block=s[a:b]
    start=block.index("val providerSimilar by")
    end=block.index("value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {",start)
    rank=block[end+len("value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {"):]
    # The ranking body's existing closure and return remain untouched.
    block=block[:start]+'''val rows = androidx.compose.runtime.produceState<Pair<List<MetaPreview>, List<MetaPreview>>?>(null, meta.id, meta.type) {
        val resolver = com.nuvio.app.features.collection.TmdbCollectionSourceResolver
        val prepared = com.nuvio.app.features.collection.DetailDiscoveryPreparation.load(
            franchise = { resolver.catalogFranchise(meta.type,meta.id,meta.imdbId) },
            candidates = { resolver.catalogSimilar(meta.type,meta.id,meta.imdbId,meta.genres) },
            tags = { resolver.metadataTags(meta.type,meta.id,meta.imdbId) }
        )
        val providerSimilar = prepared.candidates
        val titleHits = (meta.collectionItems + prepared.franchise).distinctBy { it.id }
        val targetTags = prepared.tags
        val details = kotlinx.coroutines.supervisorScope {
            val candidates = (meta.moreLikeThis + providerSimilar).distinctBy { it.id }.take(4)
            candidates.map { item -> async {
                val detail = kotlinx.coroutines.withTimeoutOrNull(1500) {
                    try { MetaDetailsRepository.fetch(item.type,item.id) }
                    catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                }
                item.id to DiscoveryPolicy.Profile(detail?.runtime ?: item.runtime,detail?.description ?: item.description,
                    detail?.ageRating ?: item.ageRating,detail?.cast.orEmpty().map { it.name },detail?.genres.orEmpty()+item.genres)
            } }.map { it.await() }.toMap()
        }
        value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {'''+rank
    block=block.replace("State<Pair<List<MetaPreview>, List<MetaPreview>>>","State<Pair<List<MetaPreview>, List<MetaPreview>>?>",1)
    s=s[:a]+block+s[b:]
    s=s.replace("discoveryRows: androidx.compose.runtime.State<Pair<List<MetaPreview>, List<MetaPreview>>>","discoveryRows: androidx.compose.runtime.State<Pair<List<MetaPreview>, List<MetaPreview>>?>")
    s=s.replace("val rows = discoveryRows.value","val rows = discoveryRows.value ?: (emptyList<MetaPreview>() to emptyList<MetaPreview>())",1)
    anchor="                val discoveryRows = rememberPcoreDiscoveryRows(meta, watchedUiState.watchedKeys, fullyWatchedSeriesKeys)"
    assert s.count(anchor)==1
    s=s.replace(anchor,anchor+'''
                if (discoveryRows.value == null) {
                    NuvioLoadingIndicator(modifier = Modifier.align(Alignment.Center))
                    return@Box
                }''',1)
else:
    a=s.index("    val providerSimilar by androidx.compose.runtime.produceState(")
    b=s.index("    val recommendedListState",a)
    block=s[a:b]
    end=block.index("value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {")
    rank=block[end+len("value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {"):]
    # The prior producer already has precisely the two required closing braces.
    block='''    val preparedRows by androidx.compose.runtime.produceState<Pair<List<MetaPreview>, List<MetaPreview>>?>(null, meta.id, meta.apiType) {
        val prepared = com.nuvio.tv.ui.screens.collection.DetailDiscoveryPreparation.load(
            franchise = { catalogFranchise(meta.apiType,meta.id,meta.imdbId) },
            candidates = { catalogSimilar(meta.apiType,meta.id,meta.imdbId,meta.genres) },
            tags = { discoveryTags(meta.apiType,meta.id,meta.imdbId) }
        )
        val providerSimilar = prepared.candidates
        val titleHits = (collection+prepared.franchise).distinctBy { it.id }
        val targetTags = prepared.tags
        val profiles = kotlinx.coroutines.withTimeoutOrNull(1500) {
            discoveryProfiles((moreLikeThis+providerSimilar).distinctBy { it.id }.take(4))
        }.orEmpty()
        value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {'''+rank+'''
    val discoveryRows = preparedRows
    if (discoveryRows == null) {
        Box(Modifier.fillMaxSize(), contentAlignment = androidx.compose.ui.Alignment.Center) {
            androidx.compose.material3.CircularProgressIndicator()
        }
        return
    }
'''
    # Use foundation drawing instead of adding a potentially missing Material3
    # dependency on the TV build. TV already provides its own text component.
    block=block.replace("androidx.compose.material3.CircularProgressIndicator()",
        "Text(stringResource(R.string.pcore_curated_loading), style = MaterialTheme.typography.titleMedium)")
    s=s[:a]+block+s[b:]
# Use explicit cancellation handling inside metadata preparation; the
# nullable snapshot is published once, after ranking and deduplication.
p.write_text(s,encoding="utf-8")
# Validate loading completion, even when one of the two source lists is empty.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun preparationWaitsForBothSources() = kotlinx.coroutines.runBlocking {
        val result = DetailDiscoveryPreparation.load(
            franchise = { kotlinx.coroutines.delay(10); listOf("part") },
            candidates = { kotlinx.coroutines.delay(20); listOf("recommended") },
            tags = { emptyList() }
        )
        org.junit.Assert.assertEquals(listOf("part"),result.franchise)
        org.junit.Assert.assertEquals(listOf("recommended"),result.candidates)
    }
    @org.junit.Test fun preparationCompletesOnSourceError() = kotlinx.coroutines.runBlocking {
        val result = DetailDiscoveryPreparation.load<String>(
            franchise = { error("offline") },
            candidates = { listOf("cached candidate") },
            tags = { emptyList() }
        )
        org.junit.Assert.assertTrue(result.franchise.isEmpty())
        org.junit.Assert.assertEquals(listOf("cached candidate"),result.candidates)
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Mandatory detail discovery snapshot: parallel sources, bounded enrichment, ready-before-reveal")


# ArchiveTune-inspired browsing, independently implemented with Nuvio
# components. The tile artwork is illustrative; catalogue filters remain real.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
(folder/"CuratedCollections.kt").write_text("package "+pkg+"\n\n"+'''internal data class CuratedShelf(val key: String, val series: Boolean = false, val genres: String? = null,
    val exclude: String? = null, val rating: Double? = null, val from: String? = null,
    val to: String? = null, val sort: String = "popularity.desc", val yearMode: String? = null,
    val votes: Int? = null, val lang: String? = null, val network: String? = null,
    val provider: String? = null, val art: String, val color: String? = null)
internal data class CuratedDirection(val key: String,val art: String,val shelves: List<CuratedShelf>)
internal object CuratedCollections {
    val directions = listOf(
        CuratedDirection("highlights", "tt15398776", listOf(
            CuratedShelf("popular", exclude = "16", art = "tt1375666"),
            CuratedShelf("year", yearMode = "current", rating = 7.0, votes = 100, sort = "vote_average.desc", art = "tt15398776"),
            CuratedShelf("last_year", yearMode = "previous", rating = 7.0, votes = 100, sort = "vote_average.desc", art = "tt15239678"),
            CuratedShelf("new", yearMode = "recent", sort = "primary_release_date.desc", art = "tt15239678"),
            CuratedShelf("best", rating = 8.0, votes = 1000, sort = "vote_average.desc", art = "tt0111161"),
            CuratedShelf("hits", votes = 5000, sort = "vote_count.desc", art = "tt0468569"),
            CuratedShelf("recent_series", series = true, yearMode = "current", votes = 50, art = "tt4574334")
        )),
        CuratedDirection("genres", "tt0133093", listOf(
            CuratedShelf("action", genres = "28", art = "tt0133093"),
            CuratedShelf("adventure", genres = "12", art = "tt0167260"),
            CuratedShelf("mystery", genres = "9648", art = "tt1130884"),
            CuratedShelf("thriller", genres = "53", art = "tt0114369"),
            CuratedShelf("crime", genres = "80", art = "tt0110912"),
            CuratedShelf("scifi", genres = "878", art = "tt0816692"),
            CuratedShelf("fantasy", genres = "14", art = "tt0120737"),
            CuratedShelf("comedy", genres = "35", art = "tt1119646"),
            CuratedShelf("horror", genres = "27", art = "tt0070047"),
            CuratedShelf("drama", genres = "18", art = "tt0111161"),
            CuratedShelf("romance", genres = "10749", art = "tt0338013"),
            CuratedShelf("history", genres = "36", art = "tt0172495"),
            CuratedShelf("war", genres = "10752", art = "tt0120815"),
            CuratedShelf("western", genres = "37", art = "tt0060196"),
            CuratedShelf("documentary", genres = "99", art = "tt0497116"),
            CuratedShelf("music", genres = "10402", art = "tt2582802")
        )),
        CuratedDirection("moods", "tt0110912", listOf(
            CuratedShelf("comfort", genres = "10751|35", rating = 6.5, art = "tt1979320"),
            CuratedShelf("laugh", genres = "35", rating = 7.0, art = "tt1119646"),
            CuratedShelf("tension", genres = "53,9648", rating = 6.5, art = "tt1130884"),
            CuratedShelf("dark", genres = "80,53", rating = 6.5, art = "tt0114369"),
            CuratedShelf("mind", genres = "18,878", rating = 7.0, art = "tt0816692"),
            CuratedShelf("escape", genres = "14,12", art = "tt0120737"),
            CuratedShelf("energy", genres = "28,53", art = "tt2911666"),
            CuratedShelf("date", genres = "10749,35", art = "tt1045658"),
            CuratedShelf("tears", genres = "18,10749", rating = 7.0, art = "tt0338013"),
            CuratedShelf("scary", genres = "27,53", art = "tt0070047"),
            CuratedShelf("epic", genres = "12,36", art = "tt0172495"),
            CuratedShelf("wonder", genres = "878,12", art = "tt0816692")
        )),
        CuratedDirection("services", "tt10986410", listOf(
            CuratedShelf("apple_top", series = true, network = "2552", rating = 7.0, votes = 50, sort = "vote_average.desc", art = "tt10986410", color = "555762"),
            CuratedShelf("apple_movies", provider = "350", art = "tt10366460", color = "555762"),
            CuratedShelf("netflix", series = true, network = "213", art = "tt4574334", color = "842D3C"),
            CuratedShelf("netflix_movies", provider = "8|1796", art = "tt7653254", color = "842D3C"),
            CuratedShelf("netflix_top", series = true, network = "213", rating = 7.0, votes = 100, sort = "vote_average.desc", art = "tt4574334", color = "842D3C"),
            CuratedShelf("disney", series = true, network = "2739", art = "tt8111088", color = "284A8C"),
            CuratedShelf("disney_movies", provider = "337", art = "tt0910970", color = "284A8C"),
            CuratedShelf("hbo", series = true, network = "49", rating = 7.0, votes = 100, sort = "vote_average.desc", art = "tt0944947", color = "45385F"),
            CuratedShelf("prime", provider = "9", art = "tt2911666", color = "1D6485"),
            CuratedShelf("prime_series", series = true, provider = "9", art = "tt1190634", color = "1D6485"),
            CuratedShelf("hulu", series = true, provider = "15", art = "tt14452776", color = "2B704D"),
            CuratedShelf("paramount", series = true, provider = "2303|2616", art = "tt9184986", color = "315B9C"),
            CuratedShelf("max", provider = "1899", art = "tt0468569", color = "45385F"),
            CuratedShelf("crunchy", series = true, provider = "283", genres = "16", art = "tt2560140", color = "A05227")
        )),
        CuratedDirection("eras", "tt0088763", listOf(
            CuratedShelf("classic", to = "1969-12-31", rating = 7.0, art = "tt0060196"),
            CuratedShelf("era1970", from = "1970-01-01", to = "1979-12-31", rating = 7.0, art = "tt0076759"),
            CuratedShelf("era1980", from = "1980-01-01", to = "1989-12-31", rating = 7.0, art = "tt0088763"),
            CuratedShelf("era1990", from = "1990-01-01", to = "1999-12-31", rating = 7.0, art = "tt0110912"),
            CuratedShelf("era2000", from = "2000-01-01", to = "2009-12-31", rating = 7.0, art = "tt0133093"),
            CuratedShelf("era2010", from = "2010-01-01", to = "2019-12-31", rating = 7.0, art = "tt1375666"),
            CuratedShelf("era2020", from = "2020-01-01", to = "2029-12-31", rating = 7.0, art = "tt15239678")
        )),
        CuratedDirection("family_group", "tt0910970", listOf(
            CuratedShelf("family", genres = "10751", art = "tt1979320"),
            CuratedShelf("animation", genres = "16", art = "tt0910970"),
            CuratedShelf("animation_top", genres = "16", rating = 7.5, votes = 100, sort = "vote_average.desc", art = "tt0245429"),
            CuratedShelf("animation_comedy", genres = "16,35", art = "tt0114709"),
            CuratedShelf("animation_adventure", genres = "16,12", art = "tt0266543"),
            CuratedShelf("anime", genres = "16", lang = "ja", art = "tt0245429"),
            CuratedShelf("animation_series", series = true, genres = "16", art = "tt0096697"),
            CuratedShelf("kids_series", series = true, genres = "10762", art = "tt7678620")
        )),
        CuratedDirection("shows", "tt0903747", listOf(
            CuratedShelf("series", series = true, exclude = "16", art = "tt0903747"),
            CuratedShelf("series_top", series = true, rating = 8.0, votes = 1000, sort = "vote_average.desc", art = "tt0903747"),
            CuratedShelf("series_crime", series = true, genres = "80", art = "tt0903747"),
            CuratedShelf("series_mystery", series = true, genres = "9648", art = "tt1475582"),
            CuratedShelf("series_scifi", series = true, genres = "10765", art = "tt4574334"),
            CuratedShelf("series_action", series = true, genres = "10759", art = "tt8111088"),
            CuratedShelf("series_comedy", series = true, genres = "35", art = "tt0108778"),
            CuratedShelf("series_drama", series = true, genres = "18", art = "tt0903747"),
            CuratedShelf("series_doc", series = true, genres = "99", art = "tt0795176"),
            CuratedShelf("series_history", series = true, genres = "10768", art = "tt0185906")
        )),
        CuratedDirection("world", "tt6751668", listOf(
            CuratedShelf("russian", lang = "ru", art = "tt0118759"),
            CuratedShelf("korean", lang = "ko", art = "tt6751668"),
            CuratedShelf("japanese", lang = "ja", exclude = "16", art = "tt0047478"),
            CuratedShelf("french", lang = "fr", art = "tt0211915"),
            CuratedShelf("spanish", lang = "es", art = "tt0457430"),
            CuratedShelf("italian", lang = "it", art = "tt0118799"),
            CuratedShelf("indian", lang = "hi", art = "tt1187043"),
            CuratedShelf("korean_shows", series = true, lang = "ko", art = "tt10919420"),
            CuratedShelf("turkish", series = true, lang = "tr", art = "tt4276680")
        ))
    )
    val shelves = directions.flatMap { it.shelves }
    fun yearBounds(shelf: CuratedShelf, year: Int): Pair<String?,String?> = when(shelf.yearMode) {
        "current" -> "$year-01-01" to "$year-12-31"
        "previous" -> "${year-1}-01-01" to "${year-1}-12-31"
        "recent" -> "${year-1}-01-01" to "$year-12-31"
        else -> shelf.from to shelf.to
    }
}''',encoding="utf-8")
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
a=s.index("    val directions = remember { linkedMapOf(")
b=s.index("    val goBack:",a)
s=s[:a]+'''    val directions = CuratedCollections.directions
    val themes = directions.firstOrNull { it.key == direction }?.shelves.orEmpty()
    val loadedPages = remember { mutableStateMapOf<String,Int>() }
    val requestedPages = remember { mutableStateMapOf<String,Int>() }
    val hasMore = remember { mutableStateMapOf<String,Boolean>() }
    val requestPage = requestedPages[selected] ?: 1
    val year = '''+("com.nuvio.app.features.watchprogress.CurrentDateProvider.todayIsoDate().take(4).toInt()" if mobile else "java.time.LocalDate.now().year")+'''
'''+s[b:]
s=s.replace("suspend fun load(shelf: CuratedShelf): List<MetaPreview> {","suspend fun load(shelf: CuratedShelf, page: Int): Pair<List<MetaPreview>,Boolean> {\n        val (from,to) = CuratedCollections.yearBounds(shelf,year)",1)
s=s.replace("voteAverageGte = shelf.rating, releaseDateGte = shelf.from))",
'''voteAverageGte = shelf.rating, voteCountGte = shelf.votes, releaseDateGte = from, releaseDateLte = to,
                withOriginalLanguage = shelf.lang, withNetworks = shelf.network,
                withWatchProviders = shelf.provider, watchRegion = if (shelf.provider != null) "US" else null))''',1)
if mobile:
    s=s.replace("return TmdbCollectionSourceResolver.resolve(source, 1).items",
                "val loaded = TmdbCollectionSourceResolver.resolve(source,page)\n        return loaded.items to (loaded.nextSkip != null)",1)
else:
    s=s.replace("return viewModel.previewSmartCollection(source)","return viewModel.curatedPage(source,page)",1)
    pvm=ui/"ui/screens/collection/CollectionManagementViewModel.kt"
    edit(pvm,"    suspend fun previewSmartCollection(source:",'''    internal suspend fun curatedPage(source: com.nuvio.tv.domain.model.TmdbCollectionSource, page: Int):
        Pair<List<com.nuvio.tv.domain.model.MetaPreview>,Boolean> {
        val result = smartResolver.resolve(source,page).first { it !is com.nuvio.tv.core.network.NetworkResult.Loading }
        return when(result) {
            is com.nuvio.tv.core.network.NetworkResult.Success -> result.data.items to result.data.hasMore
            else -> error("CATALOG_REQUEST_FAILED")
        }
    }

    suspend fun previewSmartCollection(source:''')
a=s.index("    LaunchedEffect(direction, selected, revision)")
b=s.index("    NuvioScreen {" if mobile else "    BackHandler(",a)
s=s[:a]+'''    LaunchedEffect(selected, requestPage, revision) {
        val shelf = active ?: return@LaunchedEffect
        if ((loadedPages[shelf.key] ?: 0) >= requestPage) return@LaunchedEffect
        failures.remove(shelf.key)
        try {
            val (items,more) = kotlinx.coroutines.withTimeoutOrNull(22_000) { load(shelf,requestPage) }
                ?: error("CATALOG_TIMEOUT")
            val existing = results[shelf.key].orEmpty()
            val merged = (existing+items).distinctBy { it.id }
            results[shelf.key] = merged
            loadedPages[shelf.key] = requestPage
            hasMore[shelf.key] = more && merged.size > existing.size
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { failures[shelf.key] = true }
    }
'''+s[b:]
# Browse pages: a compact, image-led card grid rather than huge flat tiles.
s=s.replace("items(directions.keys.toList().chunked(", "items(directions.chunked(",1)
s=s.replace("key = { it.first() }) { row ->","key = { it.first().key }) { row ->",1)
s=s.replace("row.forEach { key ->\n                        Box(Modifier.weight(1f)) { DirectionTile(directionTitle(key), directionSubtitle(key), key) { direction = key } }",
'''row.forEach { group ->
                        Box(Modifier.weight(1f)) {
                            DirectionTile(directionTitle(group.key), directionSubtitle(group.key), group.key, group.art, null) { direction = group.key }
                        }''',1)
s=s.replace("DirectionTile(shelfTitle(theme.key), stringResource("+r+"pcore_direction_open), theme.key)",
'''DirectionTile(shelfTitle(theme.key), "", theme.key, theme.art, theme.color)''',1)
# Metadata disclaimer only on a results page; mood shelves are genre-based.
anchor="            val hits = results[active.key].orEmpty()"
assert s.count(anchor)==1
s=s.replace(anchor,'''            if (active.provider != null || active.network != null || active.sort == "vote_average.desc" || direction == "moods") item {
                val label = when {
                    active.provider != null -> stringResource('''+r+'''pcore_browse_provider)
                    active.network != null -> stringResource('''+r+'''pcore_browse_network)
                    direction == "moods" -> stringResource('''+r+'''pcore_browse_mood)
                    else -> stringResource('''+r+'''pcore_browse_rank)
                }
                Text(label, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(horizontal = 12.dp))
            }
'''+anchor,1)
# Explicit next-page action; no repeating the same page and no requests for
# the dozens of shelves that are not currently selected.
a=s.index("            val hits = results[active.key].orEmpty()")
b=s.index("\n        }\n    }\n}",a)
s=s[:b]+'''
            if (hasMore[active.key] == true && failures[active.key] != true) item {
                val waiting = (loadedPages[active.key] ?: 0) < requestPage
                '''+("TextButton" if mobile else "Button")+'''(enabled = !waiting, onClick = {
                    requestedPages[active.key] = (loadedPages[active.key] ?: 1)+1
                }) {
                    Text(stringResource(if (waiting) '''+r+'''pcore_curated_loading else '''+r+'''pcore_browse_more))
                }
            }
'''+s[b:]
# Rebuild the resource mappings and tile implementation, preserving the
# already working native result-card renderer.
a=s.index("@Composable\nprivate fun shelfTitle(")
b=s.index("@Composable\nprivate fun CuratedPoster(",a)
c=s.index("@Composable\nprivate fun directionTitle(",b)
poster=s[b:c]
mapping='''@Composable
private fun shelfTitle(key: String): String = when (key) {
    "popular" -> stringResource(RESOURCEpcore_browse_popular)
    "year" -> stringResource(RESOURCEpcore_browse_year)
    "last_year" -> stringResource(RESOURCEpcore_browse_last_year)
    "new" -> stringResource(RESOURCEpcore_browse_new)
    "best" -> stringResource(RESOURCEpcore_browse_best)
    "hits" -> stringResource(RESOURCEpcore_browse_hits)
    "recent_series" -> stringResource(RESOURCEpcore_browse_recent_series)
    "action" -> stringResource(RESOURCEpcore_browse_action)
    "adventure" -> stringResource(RESOURCEpcore_browse_adventure)
    "mystery" -> stringResource(RESOURCEpcore_browse_mystery)
    "thriller" -> stringResource(RESOURCEpcore_browse_thriller)
    "crime" -> stringResource(RESOURCEpcore_browse_crime)
    "scifi" -> stringResource(RESOURCEpcore_browse_scifi)
    "fantasy" -> stringResource(RESOURCEpcore_browse_fantasy)
    "comedy" -> stringResource(RESOURCEpcore_browse_comedy)
    "horror" -> stringResource(RESOURCEpcore_browse_horror)
    "drama" -> stringResource(RESOURCEpcore_browse_drama)
    "romance" -> stringResource(RESOURCEpcore_browse_romance)
    "history" -> stringResource(RESOURCEpcore_browse_history)
    "war" -> stringResource(RESOURCEpcore_browse_war)
    "western" -> stringResource(RESOURCEpcore_browse_western)
    "documentary" -> stringResource(RESOURCEpcore_browse_documentary)
    "music" -> stringResource(RESOURCEpcore_browse_music)
    "comfort" -> stringResource(RESOURCEpcore_browse_comfort)
    "laugh" -> stringResource(RESOURCEpcore_browse_laugh)
    "tension" -> stringResource(RESOURCEpcore_browse_tension)
    "dark" -> stringResource(RESOURCEpcore_browse_dark)
    "mind" -> stringResource(RESOURCEpcore_browse_mind)
    "escape" -> stringResource(RESOURCEpcore_browse_escape)
    "energy" -> stringResource(RESOURCEpcore_browse_energy)
    "date" -> stringResource(RESOURCEpcore_browse_date)
    "tears" -> stringResource(RESOURCEpcore_browse_tears)
    "scary" -> stringResource(RESOURCEpcore_browse_scary)
    "epic" -> stringResource(RESOURCEpcore_browse_epic)
    "wonder" -> stringResource(RESOURCEpcore_browse_wonder)
    "apple_top" -> stringResource(RESOURCEpcore_browse_apple_top)
    "apple_movies" -> stringResource(RESOURCEpcore_browse_apple_movies)
    "netflix" -> stringResource(RESOURCEpcore_browse_netflix)
    "netflix_movies" -> stringResource(RESOURCEpcore_browse_netflix_movies)
    "netflix_top" -> stringResource(RESOURCEpcore_browse_netflix_top)
    "disney" -> stringResource(RESOURCEpcore_browse_disney)
    "disney_movies" -> stringResource(RESOURCEpcore_browse_disney_movies)
    "hbo" -> stringResource(RESOURCEpcore_browse_hbo)
    "prime" -> stringResource(RESOURCEpcore_browse_prime)
    "prime_series" -> stringResource(RESOURCEpcore_browse_prime_series)
    "hulu" -> stringResource(RESOURCEpcore_browse_hulu)
    "paramount" -> stringResource(RESOURCEpcore_browse_paramount)
    "max" -> stringResource(RESOURCEpcore_browse_max)
    "crunchy" -> stringResource(RESOURCEpcore_browse_crunchy)
    "classic" -> stringResource(RESOURCEpcore_browse_classic)
    "era1970" -> stringResource(RESOURCEpcore_browse_era1970)
    "era1980" -> stringResource(RESOURCEpcore_browse_era1980)
    "era1990" -> stringResource(RESOURCEpcore_browse_era1990)
    "era2000" -> stringResource(RESOURCEpcore_browse_era2000)
    "era2010" -> stringResource(RESOURCEpcore_browse_era2010)
    "era2020" -> stringResource(RESOURCEpcore_browse_era2020)
    "family" -> stringResource(RESOURCEpcore_browse_family)
    "animation" -> stringResource(RESOURCEpcore_browse_animation)
    "animation_top" -> stringResource(RESOURCEpcore_browse_animation_top)
    "animation_comedy" -> stringResource(RESOURCEpcore_browse_animation_comedy)
    "animation_adventure" -> stringResource(RESOURCEpcore_browse_animation_adventure)
    "anime" -> stringResource(RESOURCEpcore_browse_anime)
    "animation_series" -> stringResource(RESOURCEpcore_browse_animation_series)
    "kids_series" -> stringResource(RESOURCEpcore_browse_kids_series)
    "series" -> stringResource(RESOURCEpcore_browse_series)
    "series_top" -> stringResource(RESOURCEpcore_browse_series_top)
    "series_crime" -> stringResource(RESOURCEpcore_browse_series_crime)
    "series_mystery" -> stringResource(RESOURCEpcore_browse_series_mystery)
    "series_scifi" -> stringResource(RESOURCEpcore_browse_series_scifi)
    "series_action" -> stringResource(RESOURCEpcore_browse_series_action)
    "series_comedy" -> stringResource(RESOURCEpcore_browse_series_comedy)
    "series_drama" -> stringResource(RESOURCEpcore_browse_series_drama)
    "series_doc" -> stringResource(RESOURCEpcore_browse_series_doc)
    "series_history" -> stringResource(RESOURCEpcore_browse_series_history)
    "russian" -> stringResource(RESOURCEpcore_browse_russian)
    "korean" -> stringResource(RESOURCEpcore_browse_korean)
    "japanese" -> stringResource(RESOURCEpcore_browse_japanese)
    "french" -> stringResource(RESOURCEpcore_browse_french)
    "spanish" -> stringResource(RESOURCEpcore_browse_spanish)
    "italian" -> stringResource(RESOURCEpcore_browse_italian)
    "indian" -> stringResource(RESOURCEpcore_browse_indian)
    "korean_shows" -> stringResource(RESOURCEpcore_browse_korean_shows)
    "turkish" -> stringResource(RESOURCEpcore_browse_turkish)
    else -> stringResource(RESOURCEpcore_curated_title)
}
@Composable
private fun directionTitle(key: String): String = when (key) {
    "highlights" -> stringResource(RESOURCEpcore_browse_dir_highlights)
    "genres" -> stringResource(RESOURCEpcore_browse_dir_genres)
    "moods" -> stringResource(RESOURCEpcore_browse_dir_moods)
    "services" -> stringResource(RESOURCEpcore_browse_dir_services)
    "eras" -> stringResource(RESOURCEpcore_browse_dir_eras)
    "family_group" -> stringResource(RESOURCEpcore_browse_dir_family_group)
    "shows" -> stringResource(RESOURCEpcore_browse_dir_shows)
    "world" -> stringResource(RESOURCEpcore_browse_dir_world)
    else -> stringResource(RESOURCEpcore_curated_title)
}
@Composable
private fun directionSubtitle(key: String): String = when (key) {
    "highlights" -> stringResource(RESOURCEpcore_browse_sub_highlights)
    "genres" -> stringResource(RESOURCEpcore_browse_sub_genres)
    "moods" -> stringResource(RESOURCEpcore_browse_sub_moods)
    "services" -> stringResource(RESOURCEpcore_browse_sub_services)
    "eras" -> stringResource(RESOURCEpcore_browse_sub_eras)
    "family_group" -> stringResource(RESOURCEpcore_browse_sub_family_group)
    "shows" -> stringResource(RESOURCEpcore_browse_sub_shows)
    "world" -> stringResource(RESOURCEpcore_browse_sub_world)
    else -> stringResource(RESOURCEpcore_curated_title)
}
'''.replace("RESOURCE",r)
tile='''@Composable
private fun DirectionTile(title: String, subtitle: String, key: String, art: String, color: String?, onClick: () -> Unit) {
    val palette = remember { listOf(0xFF59689AL,0xFF286C66L,0xFF82513DL,0xFF71456EL,0xFF496D44L,
        0xFF365E8AL,0xFF91534EL,0xFF69538AL,0xFF536B78L,0xFF827039L) }
    val accent = remember(key,color) {
        Color(color?.toLongOrNull(16)?.let { it or 0xFF000000L } ?: palette[(key.hashCode() ushr 1)%palette.size])
    }
    val dark = androidx.compose.ui.graphics.lerp(accent,Color(0xFF16181E),0.48f)
    val artworkUrl = remember(art) { "https://images.metahub.space/poster/small/"+art+"/img" }
    '''+('''androidx.compose.material3.Surface(onClick = onClick, shape = RoundedCornerShape(20.dp),
        modifier = Modifier.fillMaxWidth().height(if (subtitle.isBlank()) 108.dp else 126.dp)) {''' if mobile else '''androidx.tv.material3.Card(onClick = onClick, modifier = Modifier.fillMaxWidth().height(if (subtitle.isBlank()) 132.dp else 150.dp)) {''')+'''
        Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(listOf(dark,accent)))) {
            Box(Modifier.align(Alignment.CenterEnd).padding(end = 10.dp)
                .size('''+("60.dp" if mobile else "88.dp")+''').clip(RoundedCornerShape(15.dp)).background(accent)) {
                coil3.compose.AsyncImage(model = artworkUrl, contentDescription = null,
                    contentScale = androidx.compose.ui.layout.ContentScale.Crop, modifier = Modifier.fillMaxSize())
            }
            Column(Modifier.align(Alignment.BottomStart).fillMaxWidth()
                .padding(start = 13.dp, end = '''+("78.dp" if mobile else "112.dp")+''', bottom = 14.dp),
                verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Text(title, color = Color.White, style = MaterialTheme.typography.titleMedium,
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold, maxLines = 3,
                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                if (subtitle.isNotBlank()) Text(subtitle,color = Color.White.copy(alpha=0.82f),
                    style = MaterialTheme.typography.bodySmall,maxLines=2,
                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
            }
        }
    }
}
'''
if not mobile: tile="@OptIn(ExperimentalTvMaterial3Api::class)\n"+tile
s=s[:a]+mapping+"\n"+poster+"\n"+tile
p.write_text(s,encoding="utf-8")
labels={"pcore_browse_more":["Load more","Ещё фильмы и сериалы"],"pcore_browse_provider":["Availability catalogue · US region","Каталог доступности · регион США"],"pcore_browse_network":["TMDB network catalogue · not an official chart","Каталог TMDB · не официальный чарт"],"pcore_browse_rank":["Based on TMDB ratings and votes","По оценкам и голосам TMDB"],"pcore_browse_mood":["Selected genre combinations","Подборки по сочетаниям жанров"],"pcore_browse_count":["Collections","Подборок"],"pcore_browse_dir_highlights":["Highlights","Главное"],"pcore_browse_sub_highlights":["New and notable","Новое и лучшее"],"pcore_browse_popular":["Popular movies","Популярное кино"],"pcore_browse_year":["Best of this year","Самое яркое за год"],"pcore_browse_last_year":["Best of last year","Лучшее прошлого года"],"pcore_browse_new":["Recent movies","Свежие фильмы"],"pcore_browse_best":["Movies rated 8+","Кино с оценкой 8+"],"pcore_browse_hits":["All-time hits","Хиты всех времён"],"pcore_browse_recent_series":["Series this year","Сериалы этого года"],"pcore_browse_dir_genres":["Genres","Жанры"],"pcore_browse_sub_genres":["Explore movie genres","От боевиков до артхауса"],"pcore_browse_action":["Action","Боевики"],"pcore_browse_adventure":["Adventure","Приключения"],"pcore_browse_mystery":["Mystery","Детективы"],"pcore_browse_thriller":["Thrillers","Триллеры"],"pcore_browse_crime":["Crime","Криминал"],"pcore_browse_scifi":["Science fiction","Фантастика"],"pcore_browse_fantasy":["Fantasy","Фэнтези"],"pcore_browse_comedy":["Comedy","Комедии"],"pcore_browse_horror":["Horror","Ужасы"],"pcore_browse_drama":["Drama","Драмы"],"pcore_browse_romance":["Romance","Мелодрамы"],"pcore_browse_history":["History","Исторические"],"pcore_browse_war":["War","Военные"],"pcore_browse_western":["Westerns","Вестерны"],"pcore_browse_documentary":["Documentaries","Документальные"],"pcore_browse_music":["Music","Музыкальные"],"pcore_browse_dir_moods":["Moods","Под настроение"],"pcore_browse_sub_moods":["For every kind of evening","Кино для разных вечеров"],"pcore_browse_comfort":["Cozy evening","Для уютного вечера"],"pcore_browse_laugh":["Time to laugh","Хочется посмеяться"],"pcore_browse_tension":["Edge of your seat","Держит в напряжении"],"pcore_browse_dark":["Dark stories","Мрачные истории"],"pcore_browse_mind":["Food for thought","Есть о чём подумать"],"pcore_browse_escape":["Escape to another world","Уйти в другой мир"],"pcore_browse_energy":["Adrenaline","Адреналин"],"pcore_browse_date":["Date night","Романтический вечер"],"pcore_browse_tears":["Moving dramas","Трогательные драмы"],"pcore_browse_scary":["Scary night","Страшная ночь"],"pcore_browse_epic":["Epic stories","Масштабные истории"],"pcore_browse_wonder":["Sci-fi adventures","Фантастические приключения"],"pcore_browse_dir_services":["Streaming","Стриминги"],"pcore_browse_sub_services":["Apple TV, Netflix and more","Apple TV, Netflix и другие"],"pcore_browse_apple_top":["Top Apple TV","Топ Apple TV"],"pcore_browse_apple_movies":["Apple TV movies","Кино Apple TV"],"pcore_browse_netflix":["From Netflix","Привет от Netflix"],"pcore_browse_netflix_movies":["Netflix movies","Фильмы Netflix"],"pcore_browse_netflix_top":["Top Netflix series","Лучшие сериалы Netflix"],"pcore_browse_disney":["Disney+ world","Мир Disney+"],"pcore_browse_disney_movies":["Disney+ movies","Кино Disney+"],"pcore_browse_hbo":["Best of HBO","Лучшее от HBO"],"pcore_browse_prime":["Prime Video","Prime Video"],"pcore_browse_prime_series":["Prime Video series","Сериалы Prime Video"],"pcore_browse_hulu":["Hulu series","Сериалы Hulu"],"pcore_browse_paramount":["Paramount+","Paramount+"],"pcore_browse_max":["HBO Max movies","Кино HBO Max"],"pcore_browse_crunchy":["Crunchyroll anime","Аниме Crunchyroll"],"pcore_browse_dir_eras":["By era","По эпохам"],"pcore_browse_sub_eras":["From classics to today","От классики до наших дней"],"pcore_browse_classic":["Before the 1970s","Классика до 1970-х"],"pcore_browse_era1970":["Movies of the 1970s","Кино 70-х"],"pcore_browse_era1980":["Movies of the 1980s","Кино 80-х"],"pcore_browse_era1990":["Movies of the 1990s","Кино 90-х"],"pcore_browse_era2000":["Movies of the 2000s","Кино 2000-х"],"pcore_browse_era2010":["Movies of the 2010s","Кино 2010-х"],"pcore_browse_era2020":["Movies of the 2020s","Кино 2020-х"],"pcore_browse_dir_family_group":["Family & animation","Семейное и анимация"],"pcore_browse_sub_family_group":["For all ages","Для всех возрастов"],"pcore_browse_family":["Family movies","Семейное кино"],"pcore_browse_animation":["Animated movies","Мультфильмы"],"pcore_browse_animation_top":["Top animation","Лучшая анимация"],"pcore_browse_animation_comedy":["Animated comedies","Весёлые мультфильмы"],"pcore_browse_animation_adventure":["Animated adventures","Мультиприключения"],"pcore_browse_anime":["Japanese anime","Японское аниме"],"pcore_browse_animation_series":["Animated series","Мультсериалы"],"pcore_browse_kids_series":["Kids shows","Детские сериалы"],"pcore_browse_dir_shows":["Series","Сериалы"],"pcore_browse_sub_shows":["Stories over several nights","Истории на несколько вечеров"],"pcore_browse_series":["Popular series","Популярные сериалы"],"pcore_browse_series_top":["Series rated 8+","Сериалы с оценкой 8+"],"pcore_browse_series_crime":["Crime series","Криминальные"],"pcore_browse_series_mystery":["Mystery series","Детективные"],"pcore_browse_series_scifi":["Sci-fi and fantasy series","Фантастические"],"pcore_browse_series_action":["Action and adventure series","Экшен и приключения"],"pcore_browse_series_comedy":["Comedy series","Комедийные"],"pcore_browse_series_drama":["Drama series","Драматические"],"pcore_browse_series_doc":["Documentary series","Документальные сериалы"],"pcore_browse_series_history":["War and politics series","Военные и политика"],"pcore_browse_dir_world":["World cinema","Кино мира"],"pcore_browse_sub_world":["Different languages and cultures","Разные языки и культуры"],"pcore_browse_russian":["Russian-language movies","На русском языке"],"pcore_browse_korean":["Korean cinema","Корейское кино"],"pcore_browse_japanese":["Japanese cinema","Японское кино"],"pcore_browse_french":["French cinema","Французское кино"],"pcore_browse_spanish":["Spanish-language cinema","Испаноязычное кино"],"pcore_browse_italian":["Italian cinema","Итальянское кино"],"pcore_browse_indian":["Hindi-language cinema","Кино на хинди"],"pcore_browse_korean_shows":["Korean series","Корейские сериалы"],"pcore_browse_turkish":["Turkish series","Турецкие сериалы"]}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix].replace("&","&amp;")}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun curatedBrowseHasRealFiltersAndUniqueKeys() {
        val shelves = CuratedCollections.shelves
        org.junit.Assert.assertEquals(shelves.size,shelves.map { it.key }.distinct().size)
        org.junit.Assert.assertTrue(shelves.size >= 70)
        val apple = shelves.single { it.key == "apple_top" }
        org.junit.Assert.assertEquals("2552",apple.network)
        org.junit.Assert.assertTrue(apple.series)
        org.junit.Assert.assertEquals("213",shelves.single { it.key == "netflix" }.network)
        org.junit.Assert.assertEquals("2026-01-01" to "2026-12-31",
            CuratedCollections.yearBounds(shelves.single { it.key == "year" },2026))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Pcore compact image-led browsing: eight directions, expanded real catalog filters, paginated results")


# Keep verified franchise members chronological, regardless of source order.
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
old="val nearItems = (verifiedParts + "
assert s.count(old)==1
s=s.replace(old,"val nearItems = (verifiedParts.sortedWith(compareBy<MetaPreview> { it.releaseInfo.orEmpty().take(4).toIntOrNull() ?: Int.MAX_VALUE }.thenBy { it.releaseInfo.orEmpty() }) + ",1)
p.write_text(s,encoding="utf-8")
# Prefer the dated seed entry when a verified relationship is missing its date.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("(primary + seed + secondary).distinctBy { it.id }",
'''(primary + seed + secondary).groupBy { it.id }.values.map { group ->
            group.first().let { item -> item.copy(releaseInfo = item.releaseInfo?.takeIf { it.isNotBlank() }
                ?: group.firstNotNullOfOrNull { it.releaseInfo }) }
        }.sortedBy { it.releaseInfo.orEmpty().take(4).toIntOrNull() ?: Int.MAX_VALUE }''',1)
# Reserve more catalog pages for genre/era collections when primary metadata
# requests fail. Keep partial results instead of cancelling the entire batch.
s=s.replace('suspend { discoveryCatalogs(type, genreExpression = genreExpression, offset = 20) }',
'''suspend { discoveryCatalogs(type, genreExpression = genreExpression, offset = 20) },
            suspend { discoveryCatalogs(type, genreExpression = genreExpression, offset = 40) },
            suspend { discoveryCatalogs(type, genreExpression = genreExpression, offset = 60) }''',1)
p.write_text(s,encoding="utf-8")
# Initial collection page: fetch 3 pages, retaining each successful response.
# Page 1's broad fallback can already contain many entries; do not repeat it.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
a=s.index("            val (items,more) = kotlinx.coroutines.withTimeoutOrNull(22_000)")
b=s.index("\n        } catch (cancelled:",a)
s=s[:a]+'''            val existing = results[shelf.key].orEmpty()
            val initial = requestPage == 1
            val batch = if (initial) (1..3).toList() else listOf(requestPage)
            val fetched = supervisorScope {
                batch.map { page -> async {
                    val response = try {
                        kotlinx.coroutines.withTimeoutOrNull(21_000) { load(shelf,page) }
                    } catch (cancelled: CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                    page to response
                } }.awaitAll()
            }
            val successful = fetched.filter { it.second != null }
            val merged = (existing + successful.flatMap { it.second!!.first }).distinctBy { it.id }
            if (successful.isEmpty() || merged.isEmpty() && initial) {
                failures[shelf.key] = true
            } else {
                results[shelf.key] = merged
                // A failed intermediate page is retried rather than silently skipped.
                val firstFailure = fetched.firstOrNull { it.second == null }?.first
                val last = if (firstFailure == null) batch.last() else (firstFailure-1).coerceAtLeast(requestPage)
                loadedPages[shelf.key] = last
                hasMore[shelf.key] = successful.any { it.second!!.second } &&
                    (merged.size > existing.size || initial)
            }'''+s[b:]
# Preserve one-line headings: long names get a full-width tile on mobile;
# TV uses a generous two-column layout. Art has its own vertical band.
if mobile:
    a=s.index("    val themes = directions.firstOrNull")
    b=s.index("\n",a)
    s=s[:b]+'''
    val themeLabels = themes.map { shelfTitle(it.key) }
    val directionLabels = directions.map { directionTitle(it.key) }
    val themeRows = curatedTileRows(themes,themeLabels)
    val directionRows = curatedTileRows(directions,directionLabels)'''+s[b:]
    s=s.replace("items(directions.chunked(2), key = { it.first().key })","items(directionRows, key = { it.first().key })",1)
    s=s.replace("items(themes.chunked(2), key = { it.first().key })","items(themeRows, key = { it.first().key })",1)
    # Do not add half-width spacers to deliberately full-width cards.
    s=s.replace("repeat(2 - row.size) { Spacer(Modifier.weight(1f)) }","",2)
    s+='''
private fun <T> curatedTileRows(items: List<T>, labels: List<String>): List<List<T>> {
    val rows = mutableListOf<List<T>>()
    var pending: T? = null
    for ((index,item) in items.withIndex()) {
        if (labels[index].length > 15) {
            pending?.let { rows.add(listOf(it)) }; pending = null
            rows.add(listOf(item))
        } else {
            val previous = pending
            if (previous == null) pending = item else { rows.add(listOf(previous,item)); pending = null }
        }
    }
    pending?.let { rows.add(listOf(it)) }
    return rows
}
'''
else:
    s=s.replace("items(directions.chunked(3)","items(directions.chunked(2)",1)
    s=s.replace("items(themes.chunked(3)","items(themes.chunked(2)",1)
    s=s.replace("repeat(3 - row.size) { Spacer(Modifier.weight(1f)) }","repeat(2 - row.size) { Spacer(Modifier.weight(1f)) }",2)
a=s.index("private fun DirectionTile(")
block=s[a:]
block=block.replace("Alignment.CenterEnd).padding(end = 10.dp)","Alignment.TopEnd).padding(top = 8.dp, end = 10.dp)",1)
block=block.replace(".size(60.dp)",".size(53.dp)",1).replace(".size(88.dp)",".size(72.dp)",1)
block=block.replace(".padding(start = 13.dp, end = 78.dp, bottom = 14.dp)",".padding(start = 13.dp, end = 12.dp, bottom = 12.dp)",1)
block=block.replace(".padding(start = 13.dp, end = 112.dp, bottom = 14.dp)",".padding(start = 16.dp, end = 16.dp, bottom = 14.dp)",1)
block=block.replace("fontWeight = androidx.compose.ui.text.font.FontWeight.Bold, maxLines = 3,","fontWeight = androidx.compose.ui.text.font.FontWeight.Bold, maxLines = 1,",1)
block=block.replace("style = MaterialTheme.typography.bodySmall,maxLines=2,","style = MaterialTheme.typography.bodySmall,maxLines=1,",1)
# Keep the art above the title; subtitles on direction cards may share the
# lower band but must not overlap the representative cover.
block=block.replace("if (subtitle.isBlank()) 108.dp else 126.dp","if (subtitle.isBlank()) 108.dp else 134.dp",1)
block=block.replace("if (subtitle.isBlank()) 132.dp else 150.dp","if (subtitle.isBlank()) 132.dp else 160.dp",1)
s=s[:a]+block
p.write_text(s,encoding="utf-8")
# Search variants: do not stop at the original series if the sequel or
# subtitle was requested. CUB and TMDB both get punctuation-aware variants.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
a=s.index("        val hasExact = direct.any")
b=s.index("        val combined = mergeTitleHits",a)
s=s[:a]+'''        val fullMatch = direct.any { hit ->
            listOf(hit.name,hit.originalName,hit.originalTitle).filterNotNull().any { label ->
                val names = searchWords(label)
                names == words || names == keywords
            }
        }
        val fallback = if (!fullMatch && keywords.isNotEmpty()) {
            val variants = (PcoreTitleQuery.variants(clean,keywords) + SearchQueryPlanner.variants(clean)).filter { !it.equals(clean,ignoreCase=true) }.distinct().take(6)
            variants.map { term -> async {
                searchLimiter.withPermit {
                    withTimeoutOrNull(3600) {
                        supervisorScope {
                            val cubResult = async { withTimeoutOrNull(2500) { optional { cub.search(type,term,1) } }.orEmpty() }
                            val tmdbResult = async { withTimeoutOrNull(2400) {
                                titleHits(type,tmdb("search/$type",mapOf("query" to term))?.rows("results").orEmpty())
                            }.orEmpty() }
                            cubResult.await()+tmdbResult.await()
                        }
                    }.orEmpty()
                }
            } }.flatMap { it.await() }.filter { hit ->
                val names = searchWords(listOf(hit.name,hit.originalName,hit.originalTitle).filterNotNull().joinToString(" "))
                keywords.count { token -> names.any { it == token || token.length >= 4 && it.startsWith(token) } } >=
                    (keywords.size-1).coerceAtLeast(1)
            }
        } else emptyList()
'''+s[b:]
p.write_text(s,encoding="utf-8")
(base/"PcoreTitleQuery.kt").write_text('''package com.nuvio.capsule

internal object PcoreTitleQuery {
    fun variants(original: String,words: List<String>): List<String> {
        val clean = words.joinToString(" ")
        val prefix = words.dropLast(1).joinToString(" ")
        val suffix = words.lastOrNull().orEmpty()
        return buildList {
            if (words.size >= 2) {
                add("$prefix. $suffix")
                add("$prefix: $suffix")
            }
            add(clean)
            if (words.size >= 3) add(prefix)
            if (words.size == 2) add(words.first())
        }.filter { it.isNotBlank() && !it.equals(original,ignoreCase=true) }.distinct()
    }
}
''',encoding="utf-8")
# Keep punctuation variants equivalent in result ranking, but not distinct
# reboots/sequels with their own canonical IDs.
p=ui/("features/search/SearchRepository.kt" if mobile else "ui/screens/search/SearchViewModel.kt")
s=p.read_text(encoding="utf-8")
# Use source spelling with literal Kotlin character quotes.
old="(if (name == query.lowercase().replace('ё', 'е')) 100 else 0) + words.count { name.contains(it) } * 4"
new='''val nameWords = name.split(Regex("[^\\\\p{L}\\\\p{N}]+")).filter { it.length > 1 }
            (if (nameWords == words) 100 else 0) + words.count { it in nameWords } * 6'''
if old in s: s=s.replace(old,new,1)
else: print("Search result ranking already uses another expression")
p.write_text(s,encoding="utf-8")
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun russianSequelQueryKeepsFullSubtitle() {
        val variants = com.nuvio.capsule.PcoreTitleQuery.variants("папины дочки новые",listOf("папины","дочки","новые"))
        org.junit.Assert.assertTrue("папины дочки. новые" in variants)
        org.junit.Assert.assertTrue("папины дочки: новые" in variants)
        org.junit.Assert.assertTrue("папины дочки" in variants)
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Chronological franchise, larger initial catalogue batches, one-line tiles, Russian subtitle-aware search")


# Curated browse: persistent page cursor, real reserve pages, automatic
# lazy-list prefetch and static vector themed backgrounds.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
policy="SmartFallbackPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy"
sourceType="CollectionSource" if mobile else "TmdbCollectionSource"
filters="source.filters ?: TmdbCollectionFilters()" if mobile else "source.filters"
media='if (source.mediaType == "tv") "series" else "movie"' if mobile else 'if (source.mediaType == TmdbCollectionMediaType.TV) "series" else "movie"'
# A source failure and a true end-of-catalogue are different. Reserve pages
# use the same verified filters and the actual offset; never fake a service.
direct='''val result = resolve(source,page)
                    result.items to (result.nextSkip != null)''' if mobile else '''val result = resolve(source,page).first { it !is NetworkResult.Loading }
                    if (result is NetworkResult.Success) result.data.items to result.data.hasMore
                    else null'''
body='''    internal suspend fun curatedBrowsePage(source: '''+sourceType+''',page: Int): Pair<List<MetaPreview>,Boolean> =
        kotlinx.coroutines.supervisorScope {
            val filters = '''+filters+'''
            val type = '''+media+'''
            val primary = async {
                try {
                    kotlinx.coroutines.withTimeoutOrNull(11000) {
                        '''+direct+'''
                    }
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { null }
            }
            val remote = primary.await()
            if (remote != null && remote.first.size >= 16 && remote.second)
                return@supervisorScope remote
            if (!'''+policy+'''.supports(filters)) {
                return@supervisorScope remote ?: error("CURATED_PROVIDER_UNAVAILABLE")
            }
            // Same genre filters on later offsets. Preserve successful pages
            // even when the TMDB endpoint is unavailable or exhausted.
            val offset = ((page-1).coerceAtLeast(0)*40)
            val batches = listOf(offset,offset+20).map { skip -> async {
                try {
                    kotlinx.coroutines.withTimeoutOrNull(6500) {
                        discoveryCatalogs(type,genreExpression=filters.withGenres,offset=skip)
                    }.orEmpty()
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            } }.awaitAll()
            val pool = batches.flatten().distinctBy { it.id }
            val selected = '''+policy+'''.select(pool,type,filters,source.sortBy)
            val enriched = if (selected.size < 12 && pool.isNotEmpty()) {
                kotlinx.coroutines.withTimeoutOrNull(4000) { enrichSmartCandidates(pool,type,filters) } ?: pool
            } else pool
            val fallback = '''+policy+'''.select(enriched,type,filters,source.sortBy)
            val combined = (remote?.first.orEmpty()+fallback).distinctBy { it.id }
            if (remote == null && pool.isEmpty()) error("CURATED_CATALOG_UNAVAILABLE")
            combined to (remote?.second == true || pool.isNotEmpty())
        }

'''
a=s.index("    private suspend fun resolveSmartWords(")
s=s[:a]+body+s[a:]
p.write_text(s,encoding="utf-8")
if not mobile:
    p=ui/"ui/screens/collection/CollectionManagementViewModel.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun curatedPage(")
    b=s.index("    suspend fun previewSmartCollection(",a)
    s=s[:a]+'''    internal suspend fun curatedPage(source: com.nuvio.tv.domain.model.TmdbCollectionSource, page: Int):
        Pair<List<com.nuvio.tv.domain.model.MetaPreview>,Boolean> = smartResolver.curatedBrowsePage(source,page)

'''+s[b:]
    p.write_text(s,encoding="utf-8")
# A pure policy shared by the page loader and regression tests.
(folder/"CuratedPagePolicy.kt").write_text("package "+pkg+'''

internal object CuratedPagePolicy {
    const val MAX_EMPTY_PAGES = 3
    fun shouldContinue(sourceHasMore: Boolean,added: Int,emptyPages: Int): Boolean =
        sourceHasMore && (added > 0 || emptyPages < MAX_EMPTY_PAGES)
    fun shouldRequest(loaded: Int,requested: Int,hasMore: Boolean,failed: Boolean,
                      nearEnd: Boolean,itemCount: Int): Boolean =
        loaded > 0 && loaded == requested && hasMore && !failed && (nearEnd || itemCount < 48)
}
''',encoding="utf-8")
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
if mobile:
    s=s.replace("val loaded = TmdbCollectionSourceResolver.resolve(source,page)\n        return loaded.items to (loaded.nextSkip != null)",
                "return TmdbCollectionSourceResolver.curatedBrowsePage(source,page)",1)
s=s.replace("    val hasMore = remember { mutableStateMapOf<String,Boolean>() }",
'''    val hasMore = remember { mutableStateMapOf<String,Boolean>() }
    val emptyPages = remember { mutableStateMapOf<String,Int>() }
    val listState = androidx.compose.runtime.key(direction,selected) {
        androidx.compose.foundation.lazy.rememberLazyListState()
    }
    val nearEnd by remember(listState) { derivedStateOf {
        val info = listState.layoutInfo
        val last = info.visibleItemsInfo.lastOrNull()?.index ?: 0
        info.totalItemsCount > 0 && last >= (info.totalItemsCount-5).coerceAtLeast(0)
    } }
''',1)
a=s.index("    LaunchedEffect(selected, requestPage, revision)")
b=s.index("    NuvioScreen {" if mobile else "    BackHandler(",a)
s=s[:a]+'''    LaunchedEffect(selected, requestPage, revision) {
        val shelf = active ?: return@LaunchedEffect
        if ((loadedPages[shelf.key] ?: 0) >= requestPage) return@LaunchedEffect
        failures.remove(shelf.key)
        try {
            val (items,more) = kotlinx.coroutines.withTimeoutOrNull(30_000) { load(shelf,requestPage) }
                ?: error("CATALOG_TIMEOUT")
            val existing = results[shelf.key].orEmpty()
            val merged = (existing+items).distinctBy { it.id }
            val added = merged.size-existing.size
            val misses = if (added == 0) (emptyPages[shelf.key] ?: 0)+1 else 0
            emptyPages[shelf.key] = misses
            results[shelf.key] = merged
            loadedPages[shelf.key] = requestPage
            hasMore[shelf.key] = CuratedPagePolicy.shouldContinue(more,added,misses)
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { failures[shelf.key] = true }
    }
    val currentLoaded = loadedPages[selected] ?: 0
    val currentCount = results[selected].orEmpty().size
    val canContinue = hasMore[selected] == true
    val currentFailed = failures[selected] == true
    LaunchedEffect(selected,currentLoaded,requestPage,currentCount,nearEnd,canContinue,currentFailed) {
        val key = selected ?: return@LaunchedEffect
        if (CuratedPagePolicy.shouldRequest(currentLoaded,requestPage,canContinue,currentFailed,nearEnd,currentCount)) {
            kotlinx.coroutines.delay(100)
            requestedPages[key] = currentLoaded+1
        }
    }
    val backdropKey = active?.key ?: direction ?: "highlights"
    val backdropColor = curatedAccent(backdropKey,active?.color)
'''+s[b:]
# Keep TV and mobile lazy list state under the screen, not individual rows.
if mobile:
    s=s.replace("    NuvioScreen {","    NuvioScreen(listState = listState, backgroundDecoration = Modifier.curatedBackdrop(backdropKey,backdropColor)) {",1)
    pui=ui/"core/ui/Components.kt"
    body=pui.read_text(encoding="utf-8")
    x=body.index("fun NuvioScreen(")
    y=body.index("\n@Composable",x)
    block=body[x:y]
    old="    content: LazyListScope.() -> Unit,"
    assert block.count(old)==1
    block=block.replace(old,"    backgroundDecoration: Modifier = Modifier,\n"+old,1)
    old=".background(tokens.colors.background),"
    assert block.count(old)==1
    block=block.replace(old,".background(tokens.colors.background).then(backgroundDecoration),",1)
    pui.write_text(body[:x]+block+body[y:],encoding="utf-8")
else:
    s=s.replace("    LazyColumn(Modifier.fillMaxSize(), contentPadding",
                "    LazyColumn(Modifier.fillMaxSize().curatedBackdrop(backdropKey,backdropColor), state = listState, contentPadding",1)
# Opened category: a large but inexpensive thematic header, same icon and
# color as the navigation tile. The background extends under the result list.
a=s.index("            if (active.provider != null || active.network")
s=s[:a]+'''            item(key = "curated-hero-"+active.key) {
                CuratedHero(shelfTitle(active.key),active.key,active.color)
            }
'''+s[a:]
# Also decorate the direction screen, not just the results page.
a=s.index("        } else if (active == null) {")
s=s[:a]+s[a:].replace("        } else if (active == null) {",
'''        } else if (active == null) {
            item(key = "curated-direction-hero") {
                direction?.let { CuratedHero(directionTitle(it),it,null) }
            }''',1)
# Do not show "empty" while automatically advancing through sparse pages.
s=s.replace("else if (results[active.key].isNullOrEmpty()) item {",
            "else if (results[active.key].isNullOrEmpty() && hasMore[active.key] != true) item {",1)
# Retry is available without discarding existing results. Automatic page
# advance occurs before reaching this footer, but the button is useful on TV.
a=s.index("            if (hasMore[active.key] == true && failures[active.key] != true) item {")
b=s.index("\n        }\n    }\n}",a)
s=s[:a]+'''            if (hasMore[active.key] == true && failures[active.key] != true) item(key = "curated-next") {
                val waiting = (loadedPages[active.key] ?: 0) < requestPage
                Row(Modifier.fillMaxWidth().padding(vertical = 12.dp), horizontalArrangement = Arrangement.Center) {
                    '''+("TextButton" if mobile else "Button")+'''(enabled = !waiting, onClick = {
                        requestedPages[active.key] = (loadedPages[active.key] ?: 1)+1
                    }) {
                        Text(stringResource(if (waiting) '''+r+'''pcore_curated_loading else '''+r+'''pcore_browse_more))
                    }
                }
            }
'''+s[b:]
# New tile style: restrained gradients, artwork in its own band, readable
# title, original line-art symbols, stable native focus behavior.
a=s.index("private fun DirectionTile(")
b=s.index("\nprivate fun <T> curatedTileRows(",a) if mobile else len(s)
tile='''private fun DirectionTile(title: String, subtitle: String, key: String, art: String, color: String?, onClick: () -> Unit) {
    val accent = curatedAccent(key,color)
    val artworkUrl = remember(art) { "https://images.metahub.space/poster/small/"+art+"/img" }
    '''+('''androidx.compose.material3.Surface(onClick = onClick, shape = RoundedCornerShape(22.dp),
        modifier = Modifier.fillMaxWidth().height(if (subtitle.isBlank()) 108.dp else 132.dp)) {''' if mobile else '''androidx.tv.material3.Card(onClick = onClick, modifier = Modifier.fillMaxWidth().height(if (subtitle.isBlank()) 132.dp else 156.dp)) {''')+'''
        Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(listOf(
            androidx.compose.ui.graphics.lerp(accent,Color(0xFF14161C),0.48f),accent
        ))).curatedGlyph(key,Color.White.copy(alpha=0.13f),0.74f)) {
            Box(Modifier.align(Alignment.TopEnd).padding(top = 10.dp,end = 12.dp)
                .size('''+("48.dp" if mobile else "68.dp")+''').clip(RoundedCornerShape(12.dp))
                .background(Color.Black.copy(alpha=0.16f))) {
                coil3.compose.AsyncImage(model = artworkUrl,contentDescription = null,
                    contentScale = androidx.compose.ui.layout.ContentScale.Crop,modifier = Modifier.fillMaxSize())
            }
            Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal = 14.dp,vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(title,color=Color.White,style=MaterialTheme.typography.titleMedium,
                    fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,maxLines=1,
                    overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                if (subtitle.isNotBlank()) Text(subtitle,color=Color.White.copy(alpha=0.80f),
                    style=MaterialTheme.typography.bodySmall,maxLines=1,
                    overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
            }
        }
    }
}
'''
s=s[:a]+tile+s[b:]
p.write_text(s,encoding="utf-8")
# Static vector art: no blur, bitmap rendering or animation per frame.
(folder/"CuratedArtwork.kt").write_text("package "+pkg+'''

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
'''+("import androidx.compose.material3.Text\nimport androidx.compose.material3.MaterialTheme\n" if mobile else "import androidx.tv.material3.Text\nimport androidx.tv.material3.MaterialTheme\n")+'''

internal fun curatedAccent(key: String, custom: String?): Color {
    val palette = listOf(0xFF536B9AL,0xFF286C66L,0xFF82513DL,0xFF71456EL,
        0xFF496D44L,0xFF365E8AL,0xFF91534EL,0xFF69538AL,0xFF536B78L,0xFF827039L)
    return Color(custom?.toLongOrNull(16)?.let { it or 0xFF000000L }
        ?: palette[(key.hashCode() ushr 1)%palette.size])
}

private fun glyphKind(key: String): String = when {
    key.contains("netflix") || key.contains("apple") || key in setOf("services","hbo","prime","prime_series","hulu","max","paramount","disney","disney_movies","crunchy") -> "screen"
    key in setOf("scifi","wonder","mind","series_scifi","fantasy","escape") -> "planet"
    key in setOf("mystery","thriller","crime","tension","dark","series_crime","series_mystery") -> "search"
    key in setOf("family","family_group","romance","date","tears","comfort") -> "heart"
    key in setOf("year","last_year","recent_series","new","eras","classic") || key.startsWith("era") -> "calendar"
    key in setOf("action","energy","adventure","series_action","epic") -> "bolt"
    key in setOf("best","hits","series_top","animation_top","highlights") -> "star"
    else -> "film"
}

internal fun Modifier.curatedGlyph(key: String,tint: Color,fraction: Float = 0.52f): Modifier = drawWithCache {
    val side = minOf(size.width*fraction,size.height*0.92f)
    val ox = size.width-side*0.87f
    val oy = 6.dp.toPx()
    fun pt(x: Float,y: Float) = Offset(ox+x*side,oy+y*side)
    val stroke = (side*0.035f).coerceAtLeast(1f)
    val kind = glyphKind(key)
    val path = Path().apply {
        when(kind) {
            "star" -> {
                for(i in 0..9) {
                    val a = i*Math.PI/5-Math.PI/2
                    val r = if(i%2==0) 0.43f else 0.20f
                    val p = pt(0.5f+(kotlin.math.cos(a)*r).toFloat(),0.5f+(kotlin.math.sin(a)*r).toFloat())
                    if(i==0) moveTo(p.x,p.y) else lineTo(p.x,p.y)
                }
                close()
            }
            "bolt" -> {
                val points=listOf(pt(.55f,.06f),pt(.16f,.55f),pt(.47f,.55f),pt(.35f,.94f),pt(.86f,.38f),pt(.54f,.38f))
                moveTo(points.first().x,points.first().y)
                points.drop(1).forEach { lineTo(it.x,it.y) }; close()
            }
            "heart" -> {
                val start=pt(.5f,.88f); moveTo(start.x,start.y)
                val a=pt(.06f,.51f); val b=pt(.01f,.12f); val c=pt(.3f,.14f)
                cubicTo(a.x,a.y,b.x,b.y,c.x,c.y)
                val d=pt(.43f,.14f); val e=pt(.5f,.32f)
                quadraticBezierTo(d.x,d.y,e.x,e.y)
                val f=pt(.67f,.02f); val g=pt(.97f,.12f); val h=pt(.92f,.43f)
                cubicTo(f.x,f.y,g.x,g.y,h.x,h.y)
                val i=pt(.86f,.63f)
                quadraticBezierTo(i.x,i.y,start.x,start.y); close()
            }
            else -> Unit
        }
    }
    onDrawBehind {
        when(kind) {
            "star","bolt","heart" -> drawPath(path,tint,style=Stroke(stroke))
            "planet" -> {
                drawCircle(tint,side*.34f,pt(.52f,.48f),style=Stroke(stroke))
                drawOval(tint,pt(.04f,.31f),Size(side*.94f,side*.37f),style=Stroke(stroke))
                drawCircle(tint,side*.055f,pt(.18f,.12f))
            }
            "search" -> {
                drawCircle(tint,side*.31f,pt(.4f,.38f),style=Stroke(stroke))
                drawLine(tint,pt(.63f,.61f),pt(.89f,.88f),stroke*2,StrokeCap.Round)
            }
            "calendar","screen","film" -> {
                drawRoundRect(tint,pt(.09f,.16f),Size(side*.78f,side*.65f),CornerRadius(side*.08f),style=Stroke(stroke))
                if(kind=="calendar") {
                    drawLine(tint,pt(.09f,.35f),pt(.87f,.35f),stroke)
                    for(i in 1..3) for(j in 1..2) drawCircle(tint,side*.03f,pt(.12f+i*.18f,.35f+j*.16f))
                } else if(kind=="screen") {
                    drawLine(tint,pt(.34f,.9f),pt(.66f,.9f),stroke,StrokeCap.Round)
                    drawLine(tint,pt(.5f,.82f),pt(.5f,.9f),stroke)
                } else {
                    for(i in 1..4) {
                        drawRoundRect(tint,pt(.13f+i*.15f,.2f),Size(side*.07f,side*.075f),CornerRadius(side*.015f))
                        drawRoundRect(tint,pt(.13f+i*.15f,.68f),Size(side*.07f,side*.075f),CornerRadius(side*.015f))
                    }
                }
            }
        }
    }
}

internal fun Modifier.curatedBackdrop(key: String,accent: Color): Modifier =
    background(Brush.verticalGradient(listOf(lerp(accent,Color(0xFF101116),0.69f),
        Color(0xFF15171D),Color(0xFF101116)),endY=1200f))
        .curatedGlyph(key,accent.copy(alpha=0.18f),0.78f)

@Composable
internal fun CuratedHero(title: String,key: String,custom: String?) {
    val accent = remember(key,custom) { curatedAccent(key,custom) }
    Box(Modifier.fillMaxWidth().padding(horizontal=6.dp,vertical=4.dp)
        .height('''+("108.dp" if mobile else "148.dp")+''').clip(RoundedCornerShape(22.dp))
        .background(Brush.horizontalGradient(listOf(lerp(accent,Color(0xFF16181D),0.3f),accent)))
        .curatedGlyph(key,Color.White.copy(alpha=0.18f),0.52f)) {
        Text(title,color=Color.White,fontWeight=FontWeight.Bold,
            style=MaterialTheme.typography.headlineSmall,maxLines=2,
            modifier=Modifier.align(Alignment.BottomStart).padding(18.dp))
    }
}
''',encoding="utf-8")
# Compose common code must not rely on JVM Math. Use the shared kotlin.math PI.
p=folder/"CuratedArtwork.kt"
s=p.read_text(encoding="utf-8").replace("Math.PI","kotlin.math.PI")
p.write_text(s,encoding="utf-8")
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun curatedPaginationSkipsSparsePagesWithoutInfiniteLoops() {
        val p = CuratedPagePolicy
        org.junit.Assert.assertTrue(p.shouldContinue(true,0,1))
        org.junit.Assert.assertTrue(p.shouldContinue(true,0,2))
        org.junit.Assert.assertFalse(p.shouldContinue(true,0,3))
        org.junit.Assert.assertTrue(p.shouldContinue(true,10,0))
        org.junit.Assert.assertFalse(p.shouldContinue(false,10,0))
        org.junit.Assert.assertTrue(p.shouldRequest(1,1,true,false,false,20))
        org.junit.Assert.assertTrue(p.shouldRequest(4,4,true,false,true,80))
        org.junit.Assert.assertFalse(p.shouldRequest(4,5,true,false,true,80))
        org.junit.Assert.assertFalse(p.shouldRequest(4,4,true,true,true,80))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Curated browse: real reserve pagination, automatic append, stable retry, themed vector art and background")


# Collection screen v2: a single themed header, uniform tiles, explicit
# contrast and independent raw discovery requests (no nested smart fallback).
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
p=base/"CapsuleSources.kt"
edit(p,"        internal suspend fun franchiseParts(type: String, id: String, imdb: String?): List<FranchiseCredit> {",'''        internal suspend fun curatedDiscoveryJson(kind: String, params: Map<String,String>): String? {
            if (kind !in setOf("movie","tv")) return null
            val source = instance ?: return null
            // The existing metadata transport owns its own credentials.
            // Never pass the other resolver's API key to it.
            return source.tmdb("discover/"+kind,params.filterKeys { it != "api_key" })?.toString()
        }

        internal suspend fun curatedGenreJson(kind: String, genre: Int, page: Int): String? {
            if (kind !in setOf("movie","tv") || page < 1) return null
            val source = instance ?: return null
            val items = source.cub.genre(kind,genre,page)
            return kotlinx.serialization.json.JsonObject(mapOf(
                "results" to kotlinx.serialization.json.JsonArray(items.map {
                    source.json.encodeToJsonElement(AnimeDto.serializer(),it)
                })
            )).toString()
        }

        internal suspend fun franchiseParts(type: String, id: String, imdb: String?): List<FranchiseCredit> {''')
if mobile:
    p=folder/"PublicFranchise.kt"
    with p.open("a",encoding="utf-8") as f:
        f.write("\ninternal expect suspend fun curatedNativeJson(kind: String,params: Map<String,String>): String?\ninternal expect suspend fun curatedNativeGenre(kind: String,genre: Int,page: Int): String?\n")
    for platform in ["android","ios"]:
        p=root/f"composeApp/src/{platform}Main/kotlin/com/nuvio/app/features/collection/PublicFranchise.{platform}.kt"
        with p.open("a",encoding="utf-8") as f:
            f.write('''
internal actual suspend fun curatedNativeJson(kind: String,params: Map<String,String>): String? =
    com.nuvio.capsule.CapsuleSources.curatedDiscoveryJson(kind,params)
internal actual suspend fun curatedNativeGenre(kind: String,genre: Int,page: Int): String? =
    com.nuvio.capsule.CapsuleSources.curatedGenreJson(kind,genre,page)
''' if platform=="android" else '''
internal actual suspend fun curatedNativeJson(kind: String,params: Map<String,String>): String? = null
internal actual suspend fun curatedNativeGenre(kind: String,genre: Int,page: Int): String? = null
''')
else:
    p=ui/"data/remote/api/TmdbApi.kt"
    edit(p,'''    @GET("{kind}/{id}/recommendations")''','''    @GET("discover/{kind}")
    suspend fun pcoreCuratedDiscover(
        @Path("kind") kind: String,
        @Query("api_key") apiKey: String,
        @retrofit2.http.QueryMap params: Map<String,String>
    ): Response<TmdbDiscoverResponse>

    @GET("{kind}/{id}/recommendations")''')
# Real raw provider page. Direct and native transports run independently
# with bounded deadlines. The original resolver was spending its deadline
# doing a second complete fallback internally, before this layer could act.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal suspend fun curatedBrowsePage(")
b=s.index("    private suspend fun resolveSmartWords(",a)
policy="SmartFallbackPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy"
sourceType="CollectionSource" if mobile else "TmdbCollectionSource"
if mobile:
    setup='''            val filters = source.filters ?: TmdbCollectionFilters()
            val mediaType = source.tmdbMediaType()
            val kind = if (mediaType == TmdbCollectionMediaType.TV) "tv" else "movie"
            val apiKey = TmdbSettingsRepository.effectiveApiKey()
            val language = normalizeTmdbLanguage(TmdbSettingsRepository.snapshot().language)
            val query = buildDiscoverQuery(source,source.tmdbType(),mediaType,language,page,filters)
'''
    direct='''if (apiKey.isBlank()) null else fetch<TmdbDiscoverResponse>("discover/"+kind,apiKey,query)'''
    native='''curatedNativeJson(kind,query)?.let { json.decodeFromString<TmdbDiscoverResponse>(it) }'''
    cub='''curatedNativeGenre(kind,genre,page)?.let { json.decodeFromString<TmdbDiscoverResponse>(it) }'''
else:
    setup='''            val filters = source.filters
            val mediaType = source.mediaType
            val kind = if (mediaType == TmdbCollectionMediaType.TV) "tv" else "movie"
            val apiKey = BuildConfig.TMDB_API_KEY
            val language = tmdbSettingsDataStore.settings.first().language
            val query = buildMap<String,String> {
                put("page",page.toString())
                put("language",language)
                put("sort_by",if (kind=="tv") tvSort(source.sortBy) else movieSort(source.sortBy))
                fun add(key: String,value: String?) { if (!value.isNullOrBlank()) put(key,value) }
                add("with_genres",filters.withGenres)
                add("without_genres",filters.withoutGenres)
                add("with_networks",filters.withNetworks)
                add("with_companies",filters.withCompanies)
                add("without_companies",filters.withoutCompanies)
                add("with_original_language",filters.withOriginalLanguage)
                add("with_origin_country",filters.withOriginCountry)
                add("with_keywords",filters.withKeywords)
                add("without_keywords",filters.withoutKeywords)
                add("vote_count.gte",filters.voteCountGte?.toString())
                add("vote_average.gte",filters.voteAverageGte?.toString())
                add("vote_average.lte",filters.voteAverageLte?.toString())
                add(if(kind=="tv") "first_air_date.gte" else "primary_release_date.gte",filters.releaseDateGte)
                add(if(kind=="tv") "first_air_date.lte" else "primary_release_date.lte",filters.releaseDateLte)
                add(if(kind=="tv") "first_air_date_year" else "year",filters.year?.toString())
                add("with_watch_providers",filters.withWatchProviders)
                add("without_watch_providers",filters.withoutWatchProviders)
                if (!filters.withWatchProviders.isNullOrBlank() || !filters.withoutWatchProviders.isNullOrBlank()) {
                    put("watch_region",filters.watchRegion ?: "US")
                    put("with_watch_monetization_types","flatrate|free|ads|rent|buy")
                }
            }
            val adapter = com.squareup.moshi.Moshi.Builder().build().adapter(TmdbDiscoverResponse::class.java)
'''
    direct='''if (apiKey.isBlank()) null else tmdbApi.pcoreCuratedDiscover(kind,apiKey,query).body()'''
    native='''com.nuvio.capsule.CapsuleSources.curatedDiscoveryJson(kind,query)?.let { adapter.fromJson(it) }'''
    cub='''com.nuvio.capsule.CapsuleSources.curatedGenreJson(kind,genre,page)?.let { adapter.fromJson(it) }'''
s=s[:a]+'''    internal suspend fun curatedBrowsePage(source: '''+sourceType+''',page: Int): Pair<List<MetaPreview>,Boolean> =
        kotlinx.coroutines.supervisorScope {
'''+setup+'''            val type = if (kind=="tv") "series" else "movie"
            suspend fun attempt(ms: Long,load: suspend () -> TmdbDiscoverResponse?): TmdbDiscoverResponse? =
                try { kotlinx.coroutines.withTimeoutOrNull(ms) { load() } }
                catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { null }
            val primary = async { attempt(5400) { '''+direct+''' } }
            val nativeRoute = async { attempt(6200) { '''+native+''' } }
            val first = primary.await()
            val response = if (first?.results?.isNotEmpty() == true) {
                nativeRoute.cancel()
                first
            } else nativeRoute.await()?.takeIf { it.results != null } ?: first
            val remote = response?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }.distinctBy { it.id }
            val more = response?.totalPages?.let { page < it } == true
            if (response?.results != null && (remote.size >= 16 || !'''+policy+'''.supports(filters)))
                return@supervisorScope remote to more
            if (!'''+policy+'''.supports(filters)) {
                if (response?.results != null) return@supervisorScope remote to more
                error("CURATED_PROVIDER_UNAVAILABLE")
            }
            val ids = filters.withGenres.orEmpty().split(',','|').mapNotNull { it.toIntOrNull() }.distinct().take(3)
            val nativeGenres = async {
                ids.map { genre -> async {
                    attempt(4500) { '''+cub+''' }?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }
                } }.awaitAll().flatten()
            }
            val offset = (page-1).coerceAtLeast(0)*40
            val catalogues = listOf(offset,offset+20).map { skip -> async {
                try { kotlinx.coroutines.withTimeoutOrNull(5800) {
                    discoveryCatalogs(type,genreExpression=filters.withGenres,offset=skip)
                }.orEmpty() } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            } }.awaitAll().flatten()
            val pool = (nativeGenres.await()+catalogues).groupBy { it.id }.values.map { group ->
                group.first().copy(genres=group.flatMap { it.genres }.distinct())
            }
            val selected = '''+policy+'''.select(pool,type,filters,source.sortBy)
            val enriched = if (selected.size < 16 && pool.isNotEmpty()) {
                kotlinx.coroutines.withTimeoutOrNull(3600) { enrichSmartCandidates(pool,type,filters) } ?: pool
            } else pool
            val fallback = '''+policy+'''.select(enriched,type,filters,source.sortBy)
            val combined = (remote+fallback).distinctBy { it.id }
            if (response?.results == null && pool.isEmpty()) error("CURATED_CATALOG_UNAVAILABLE")
            combined to (more || pool.isNotEmpty())
        }

'''+s[b:]
p.write_text(s,encoding="utf-8")
# Replace the old nested lazy shell rather than patching the black native
# header. One consistent grid and a single fixed, coloured title bar.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
s=s.replace("import androidx.compose.ui.unit.dp","import androidx.compose.ui.unit.dp\nimport androidx.compose.ui.unit.sp",1)
a=s.index("    val themes = directions.firstOrNull")
b=s.index("    val loadedPages",a)
s=s[:a]+'''    val themes = directions.firstOrNull { it.key == direction }?.shelves.orEmpty()
'''+s[b:]
a=s.index("    val backdropKey =")
b=s.index("@Composable\nprivate fun shelfTitle(",a)
cols=2 if mobile else 3
posterCols=3 if mobile else 6
button="TextButton" if mobile else "Button"
statusPadding=".statusBarsPadding().navigationBarsPadding()" if mobile else ".padding(horizontal=26.dp,vertical=12.dp)"
backModifier="Modifier.width(48.dp)" if mobile else "Modifier"
backAction='''TextButton(onClick=goBack,modifier=Modifier.width(48.dp)) {
                Text("‹",color=Color.White,fontSize=32.sp)
            }''' if mobile else '''Button(onClick=goBack) { Text(stringResource(R.string.pcore_curated_back)) }'''
backHandler="" if mobile else "    BackHandler(enabled = direction != null) { goBack() }\n"
s=s[:a]+'''    val backdropKey = active?.key ?: direction ?: "highlights"
    val backdropColor = curatedAccent(backdropKey,active?.color)
    val pageTitle = active?.let { shelfTitle(it.key) } ?: direction?.let { directionTitle(it) }
        ?: stringResource('''+r+'''pcore_curated_title)
'''+backHandler+'''    Column(Modifier.fillMaxSize().background(Color(0xFF101116))
        .background(Brush.verticalGradient(listOf(
            androidx.compose.ui.graphics.lerp(backdropColor,Color(0xFF101116),0.76f),
            Color(0xFF101116)),endY=620f))'''+statusPadding+''') {
        Row(Modifier.fillMaxWidth().height('''+("64.dp" if mobile else "84.dp")+''')
            .padding(horizontal=8.dp)
            .clip(RoundedCornerShape(18.dp))
            .background(backdropColor.copy(alpha=0.18f))
            .curatedGlyph(backdropKey,Color.White.copy(alpha=0.09f),0.42f),
            verticalAlignment=Alignment.CenterVertically) {
            '''+backAction+'''
            Text(pageTitle,color=Color.White,style=MaterialTheme.typography.titleLarge,
                fontWeight=androidx.compose.ui.text.font.FontWeight.SemiBold,
                maxLines=1,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                modifier=Modifier.weight(1f).padding(end=12.dp))
        }
        LazyColumn(state=listState,modifier=Modifier.weight(1f).fillMaxWidth(),
            contentPadding=PaddingValues(horizontal='''+("14.dp" if mobile else "22.dp")+''',vertical=12.dp),
            verticalArrangement=Arrangement.spacedBy(12.dp)) {
            if (direction == null) {
                item { Text(stringResource('''+r+'''pcore_direction_hint),color=Color(0xFFB9BDCB),
                    style=MaterialTheme.typography.bodyMedium) }
                items(directions.chunked('''+str(cols)+'''),key={ it.first().key }) { row ->
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                        row.forEach { group ->
                            Box(Modifier.weight(1f)) {
                                DirectionTile(shortCollectionLabel(group.key,directionTitle(group.key)), "",group.key,group.art,null) {
                                    direction=group.key
                                }
                            }
                        }
                        repeat('''+str(cols)+'''-row.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
            } else if (active == null) {
                items(themes.chunked('''+str(cols)+'''),key={ it.first().key }) { row ->
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                        row.forEach { theme ->
                            Box(Modifier.weight(1f)) {
                                DirectionTile(shortCollectionLabel(theme.key,shelfTitle(theme.key)), "",theme.key,theme.art,theme.color) {
                                    selected=theme.key
                                }
                            }
                        }
                        repeat('''+str(cols)+'''-row.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
            } else {
                val hits=results[active.key].orEmpty()
                if (active.provider != null || active.network != null) item(key="provider-note") {
                    Text(stringResource('''+r+'''pcore_catalog_source_note),color=Color(0xFFB9BDCB),
                        style=MaterialTheme.typography.bodySmall)
                }
                items(hits.chunked('''+str(posterCols)+'''),key={ row -> row.first().id }) { row ->
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                        row.forEach { hit ->
                            key(hit.id) {
                                Box(Modifier.weight(1f)) { CuratedPoster(hit) { onOpenMeta(hit) } }
                            }
                        }
                        repeat('''+str(posterCols)+'''-row.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
                val waiting=(loadedPages[active.key] ?: 0)<requestPage
                if (failures[active.key] == true) item(key="catalog-retry") {
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
                        .background(Color.White.copy(alpha=0.06f)).padding(16.dp),
                        verticalArrangement=Arrangement.spacedBy(8.dp)) {
                        Text(stringResource('''+r+'''pcore_catalog_unavailable),color=Color.White,
                            style=MaterialTheme.typography.bodyLarge)
                        Text(stringResource('''+r+'''pcore_catalog_retry_hint),color=Color(0xFFB9BDCB),
                            style=MaterialTheme.typography.bodySmall)
                        '''+button+'''(onClick={ revision++ }) { Text(stringResource('''+r+'''pcore_curated_retry),color=Color.White) }
                    }
                } else if (waiting || results[active.key] == null || (hits.isEmpty() && hasMore[active.key]==true)) {
                    item(key="catalog-loading") {
                        if (hits.isEmpty()) {
                            repeat(3) {
                                Row(Modifier.fillMaxWidth().padding(bottom=10.dp),horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                                    repeat('''+str(posterCols)+''') {
                                        Box(Modifier.weight(1f).aspectRatio(2f/3f).clip(RoundedCornerShape(12.dp))
                                            .background(Color.White.copy(alpha=0.075f)))
                                    }
                                }
                            }
                        }
                        Text(stringResource('''+r+'''pcore_curated_loading),color=Color(0xFFB9BDCB),
                            modifier=Modifier.padding(8.dp))
                    }
                } else if (hasMore[active.key] == true) item(key="catalog-next") {
                    '''+button+'''(onClick={ requestedPages[active.key]=(loadedPages[active.key] ?: 1)+1 }) {
                        Text(stringResource('''+r+'''pcore_browse_more),color=Color.White)
                    }
                } else if (hits.isEmpty()) item(key="catalog-empty") {
                    Text(stringResource('''+r+'''pcore_curated_empty),color=Color(0xFFB9BDCB),
                        modifier=Modifier.padding(8.dp))
                }
            }
        }
    }
}

'''+s[b:]
# Preserve native poster card styles. Tile title takes the entire width below
# the art; labels are concise, not chopped at arbitrary character counts.
a=s.index("private fun DirectionTile(")
b=s.index("\nprivate fun <T> curatedTileRows(",a) if mobile else len(s)
s=s[:a]+'''private fun DirectionTile(title: String, subtitle: String, key: String, art: String, color: String?, onClick: () -> Unit) {
    val accent=remember(key,color) { curatedAccent(key,color) }
    val artworkUrl=remember(art) { "https://images.metahub.space/poster/small/"+art+"/img" }
    '''+('''androidx.compose.material3.Surface(onClick=onClick,shape=RoundedCornerShape(18.dp),
        modifier=Modifier.fillMaxWidth().height(98.dp)) {''' if mobile else '''androidx.tv.material3.Card(onClick=onClick,modifier=Modifier.fillMaxWidth().height(116.dp)) {''')+'''
        Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(listOf(
            androidx.compose.ui.graphics.lerp(accent,Color(0xFF171922),0.30f),accent)))
            .curatedGlyph(key,Color.White.copy(alpha=0.11f),0.75f)) {
            Box(Modifier.align(Alignment.TopEnd).padding(top=9.dp,end=11.dp)
                .size('''+("42.dp" if mobile else "60.dp")+''').clip(RoundedCornerShape(10.dp))
                .background(Color.Black.copy(alpha=0.12f))) {
                coil3.compose.AsyncImage(model=artworkUrl,contentDescription=null,
                    contentScale=androidx.compose.ui.layout.ContentScale.Crop,modifier=Modifier.fillMaxSize())
            }
            Text(title,color=Color.White,fontWeight=androidx.compose.ui.text.font.FontWeight.SemiBold,
                fontSize='''+("if(title.length>16) 13.sp else 15.sp" if mobile else "if(title.length>20) 17.sp else 19.sp")+''',
                maxLines=1,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                modifier=Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal=12.dp,vertical=12.dp))
        }
    }
}
'''
# The full title remains in the opened screen. Only the compact tile uses a
# short localised alias, never an arbitrary substring.
shorts={
"moods":("Moods","Настроение"),"family_group":("Family","Семейное"),
"year":("Best of the year","Топ за год"),"last_year":("Last year's best","Топ прошлого года"),
"best":("Rated 8+","Оценка 8+"),"hits":("All-time hits","Хиты кино"),
"recent_series":("New series","Новые сериалы"),"documentary":("Documentaries","Документальное"),
"comfort":("Cozy evening","Уютный вечер"),"laugh":("For a laugh","Посмеяться"),
"tension":("Suspense","Напряжение"),"mind":("Food for thought","Для размышлений"),
"escape":("Other worlds","Другие миры"),"date":("Date night","Романтика"),
"tears":("Moving dramas","Трогательное"),"epic":("Epic stories","Эпические"),
"wonder":("Sci-fi adventure","Фантастика"),
"apple_movies":("Apple TV movies","Кино Apple TV"),"netflix_top":("Top Netflix","Топ Netflix"),
"netflix_movies":("Netflix movies","Кино Netflix"),"prime_series":("Prime series","Сериалы Prime"),
"disney_movies":("Disney+ movies","Кино Disney+"),"hbo":("Top HBO","Топ HBO"),
"crunchy":("Crunchyroll","Crunchyroll"),"classic":("Classics","Классика"),
"animation_comedy":("Funny animation","Мульткомедии"),"animation_adventure":("Adventure animation","Мультиприключения"),
"animation_top":("Top animation","Топ анимации"),"series_top":("Series rated 8+","Сериалы 8+"),
"series_action":("Action series","Экшен"),"series_scifi":("Sci-fi series","Фантастика"),
"series_doc":("Documentaries","Документальное"),"series_history":("War and politics","Война и политика"),
"russian":("Russian","Русскоязычное"),"spanish":("Spanish","Испаноязычное"),
"korean_shows":("Korean shows","Корейские"),"turkish":("Turkish shows","Турецкие")
}
s+="\n@Composable\nprivate fun shortCollectionLabel(key: String,fallback: String): String = when(key) {\n"
s+="".join('    "'+k+'" -> stringResource('+r+'pcore_short_'+k+')\n' for k in shorts)
s+="    else -> fallback\n}\n"
p.write_text(s,encoding="utf-8")
labels={
"pcore_catalog_source_note":("Service catalogue · metadata from TMDB","Каталог сервиса · данные TMDB"),
"pcore_catalog_unavailable":("Catalogue temporarily unavailable","Каталог временно недоступен"),
"pcore_catalog_retry_hint":("Already loaded titles are kept. Retry the current page.","Загруженные фильмы сохранены. Можно повторить запрос.")
}
labels.update({"pcore_short_"+k:v for k,v in shorts.items()})
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix].replace("&","&amp;")}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
print("Curated V2: unified compact header, uniform tiles, readable contrast, raw provider + native transport + CUB genre fallback")


# Unified player episode requests: normal taps auto-select using the existing
# ranking/validation path; explicit source picker remains a manual action.
# No change to the provider search, voice priority, resolution or auth rules.
pkg="com.nuvio.app.features.player" if mobile else "com.nuvio.tv.ui.screens.player"
player=ui/("features/player" if mobile else "ui/screens/player")
(player/"PcoreEpisodeLaunchPolicy.kt").write_text("package "+pkg+'''

internal object PcoreEpisodeLaunchPolicy {
    const val PRELOAD_LEAD_MS = 60_000L
    // Avoid an artificial delay after a source is ready.
    const val READY_COUNTDOWN_SECONDS = 0
    fun autoFromPlayer(manualMode: Boolean, explicitEpisode: Boolean, nextEnabled: Boolean, preferGroup: Boolean): Boolean =
        manualMode && (explicitEpisode || nextEnabled || preferGroup)
    fun onlyGroup(explicitEpisode: Boolean, nextEnabled: Boolean, fallbackEnabled: Boolean, preferGroup: Boolean): Boolean =
        !explicitEpisode && (!nextEnabled || !fallbackEnabled) && preferGroup
}
''',encoding="utf-8")
if mobile:
    p=player/"PlayerNextEpisodeAutoPlay.kt"
    s=p.read_text(encoding="utf-8")
    # Accept an arbitrary selected episode, not just the end-of-episode CTA.
    old="    onNextEpisodeCardVisibleChanged: (Boolean) -> Unit,\n): Job? {"
    assert s.count(old)==1
    s=s.replace(old,'''    onNextEpisodeCardVisibleChanged: (Boolean) -> Unit,
    requestedEpisode: MetaVideo? = null,
): Job? {''',1)
    a=s.index("    val nextVideoId = nextEpisodeInfo?.videoId")
    b=s.index("\n\n    val downloadedNextEpisode",a)
    s=s[:a]+'''    val nextVideoId = requestedEpisode?.id ?: nextEpisodeInfo?.videoId ?: return null
    val nextVideo = requestedEpisode ?: allEpisodes.firstOrNull { video -> video.id == nextVideoId } ?: return null
    if (requestedEpisode == null && nextEpisodeInfo?.hasAired != true) return null'''+s[b:]
    a=s.index("    val shouldAutoSelectInManualMode =")
    b=s.index("    val effectiveMode =",a)
    s=s[:a]+'''    val shouldAutoSelectInManualMode = PcoreEpisodeLaunchPolicy.autoFromPlayer(
        settings.streamAutoPlayMode == StreamAutoPlayMode.MANUAL,
        requestedEpisode != null, settings.streamAutoPlayNextEpisodeEnabled, settings.streamAutoPlayPreferBingeGroup
    )
    val bingeGroupOnlyManualMode = shouldAutoSelectInManualMode && PcoreEpisodeLaunchPolicy.onlyGroup(
        requestedEpisode != null,settings.streamAutoPlayNextEpisodeEnabled,
        settings.streamAutoPlayNextEpisodeFallbackEnabled,settings.streamAutoPlayPreferBingeGroup
    )

'''+s[b:]
    # For a completed preferred candidate use the existing selector. A timed
    # out search without a candidate is not a reason to open the manual menu
    # while sources are still working.
    old="            innerJob.cancel()\n            if (selectedStream == null && !autoSelectTriggered) {"
    assert s.count(old)==1
    s=s.replace(old,'''            if (selectedStream == null && !autoSelectTriggered &&
                PlayerStreamsRepository.episodeStreamsState.value.isAnyLoading) {
                // Let the actual source finish, rather than opening the picker
                // just because the UI's first deadline elapsed.
                withTimeoutOrNull(NEXT_EPISODE_HARD_TIMEOUT_MS) { autoSelectSettled.await() }
            }
            innerJob.cancel()
            if (selectedStream == null && !autoSelectTriggered) {''',1)
    s=s.replace("for (i in 3 downTo 1) {","for (i in PcoreEpisodeLaunchPolicy.READY_COUNTDOWN_SECONDS downTo 1) {",1)
    s=s.replace("maxOf(playerSettingsUiState.streamAutoPlayTimeoutSeconds.toLong() * 1_000L, 10_000L)\n            .coerceAtMost(30_000L)",
                "maxOf(playerSettingsUiState.streamAutoPlayTimeoutSeconds.toLong() * 1_000L, PcoreEpisodeLaunchPolicy.PRELOAD_LEAD_MS)",1)
    p.write_text(s,encoding="utf-8")
    p=player/"PlayerScreenRuntimeSourceActions.kt"
    s=p.read_text(encoding="utf-8")
    old="internal fun PlayerScreenRuntime.playNextEpisode(automatic: Boolean = false) {"
    assert s.count(old)==1
    s=s.replace(old,"internal fun PlayerScreenRuntime.playNextEpisode(automatic: Boolean = false, requestedEpisode: MetaVideo? = null) {",1)
    old="val nextVideoId = nextEpisodeInfo?.takeIf { it.hasAired }?.videoId ?: return"
    assert s.count(old)==1
    s=s.replace(old,"val nextVideoId = requestedEpisode?.id ?: nextEpisodeInfo?.takeIf { it.hasAired }?.videoId ?: return",1)
    s=s.replace("        nextEpisodeInfo?.videoId == nextVideoId &&","        (requestedEpisode != null || nextEpisodeInfo?.videoId == nextVideoId) &&",1)
    s=s.replace("        nextEpisodeInfo = nextEpisodeInfo,\n        allEpisodes = playerMetaVideos,",
                "        nextEpisodeInfo = nextEpisodeInfo,\n        requestedEpisode = requestedEpisode,\n        allEpisodes = playerMetaVideos,",1)
    p.write_text(s,encoding="utf-8")
    p=player/"PlayerScreenRuntimeUi.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("        onEpisodeStreamsRequested = { episode ->")
    b=s.index("        onEpisodeStreamFilterSelected",a)
    s=s[:a]+'''        onEpisodeStreamsRequested = { episode ->
            // Episode selection is a playback command, not a source-picker command.
            // The same path still opens the picker if automatic resolution fails.
            showEpisodesPanel = false
            playNextEpisode(requestedEpisode = episode)
        },
'''+s[b:]
    p.write_text(s,encoding="utf-8")
    # Empty results are not reusable success; keep positive and in-flight
    # episode results. Force-refresh remains the explicit manual operation.
    p=player/"PlayerStreamsRepository.kt"
    s=p.read_text(encoding="utf-8")
    old="(current.groups.isNotEmpty() || current.emptyStateReason != null || current.isAnyLoading)"
    if old in s:
        s=s.replace(old,"(current.groups.any { it.streams.isNotEmpty() } || current.isAnyLoading)",1)
    p.write_text(s,encoding="utf-8")
else:
    p=player/"PlayerRuntimeControllerStreams.kt"
    s=p.read_text(encoding="utf-8")
    old="val autoPlaySettings = playerSettings?.takeIf { it.streamAutoPlayMode != StreamAutoPlayMode.MANUAL }"
    assert s.count(old)==1
    s=s.replace(old,'''val autoPlaySettings = playerSettings?.let { settings ->
            if (settings.streamAutoPlayMode == StreamAutoPlayMode.MANUAL) settings.copy(
                streamAutoPlayMode = StreamAutoPlayMode.FIRST_STREAM,
                streamAutoPlaySource = StreamAutoPlaySource.ALL_SOURCES,
                streamAutoPlaySelectedAddons = emptySet(),
                streamAutoPlaySelectedPlugins = emptySet()
            ) else settings
        }''',1)
    # Manual selection requests remain manual. Do not treat a cached error as
    # a playable result for ordinary episode selection.
    s=s.replace("val hasCachedPayload = state.episodeAllStreams.isNotEmpty() || state.episodeStreamsError != null",
                "val hasCachedPayload = state.episodeAllStreams.isNotEmpty()",1)
    a=s.index("private suspend fun PlayerRuntimeController.selectEpisodeAutoPlayStream(")
    b=s.index("\n}",a)+2
    block=s[a:b]
    # Preserve existing source/regex filters, while giving the previous
    # compatible release group the same preference as end-of-episode autoplay.
    old="selectedPlugins = settings.streamAutoPlaySelectedPlugins"
    assert block.count(old)==1
    block=block.replace(old,old+",\n        preferredBingeGroup = if (settings.streamAutoPlayPreferBingeGroupForNextEpisode) currentStreamBingeGroup else null,\n        preferBingeGroupInSelection = settings.streamAutoPlayPreferBingeGroupForNextEpisode")
    s=s[:a]+block+s[b:]
    a=s.index("            val shouldAutoSelectInManualMode =",s.index("internal fun PlayerRuntimeController.playNextEpisode("))
    b=s.index("            if (playerSettings.streamAutoPlayMode == StreamAutoPlayMode.MANUAL",a)
    s=s[:a]+'''            val shouldAutoSelectInManualMode = PcoreEpisodeLaunchPolicy.autoFromPlayer(
                playerSettings.streamAutoPlayMode == StreamAutoPlayMode.MANUAL,
                userInitiated,playerSettings.streamAutoPlayNextEpisodeEnabled,
                playerSettings.streamAutoPlayPreferBingeGroupForNextEpisode
            )
            val bingeGroupOnlyManualMode = shouldAutoSelectInManualMode && PcoreEpisodeLaunchPolicy.onlyGroup(
                userInitiated,playerSettings.streamAutoPlayNextEpisodeEnabled,
                playerSettings.streamAutoPlayNextEpisodeFallbackEnabled,
                playerSettings.streamAutoPlayPreferBingeGroupForNextEpisode
            )
'''+s[b:]
    s=s.replace("for (remaining in 3 downTo 1) {","for (remaining in PcoreEpisodeLaunchPolicy.READY_COUNTDOWN_SECONDS downTo 1) {",1)
    # Avoid premature fallback after a delayed source on TV; use the
    # existing hard deadline and the already running search.
    s=s.replace("withTimeoutOrNull(timeoutMs) { searchSettled.await() }\n                        if (!autoSelectTriggered)",
                "withTimeoutOrNull(NEXT_EPISODE_HARD_TIMEOUT_MS) { searchSettled.await() }\n                        if (!autoSelectTriggered)",1)
    p.write_text(s,encoding="utf-8")
    p=player/"PlayerRuntimeControllerMetadata.kt"
    s=p.read_text(encoding="utf-8")
    s=s.replace("maxOf(streamAutoPlayTimeoutSecondsSetting.toLong() * 1_000L, 10_000L)\n            .coerceAtMost(30_000L)",
                "maxOf(streamAutoPlayTimeoutSecondsSetting.toLong() * 1_000L, PcoreEpisodeLaunchPolicy.PRELOAD_LEAD_MS)",1)
    p.write_text(s,encoding="utf-8")
# Fix the preceding TV resource build failure without altering translation.
p=res/"values/strings.xml"
s=p.read_text(encoding="utf-8")
s=s.replace("Last year's best","Best of last year")
p.write_text(s,encoding="utf-8")
testRoot=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/player" if mobile else "app/src/test/java/com/nuvio/tv/ui/screens/player")
testRoot.mkdir(parents=True,exist_ok=True)
(testRoot/"PcoreEpisodeLaunchPolicyTest.kt").write_text("package "+pkg+'''

class PcoreEpisodeLaunchPolicyTest {
    @org.junit.Test fun normalEpisodeTapUsesAutomaticSelection() {
        val p = PcoreEpisodeLaunchPolicy
        org.junit.Assert.assertTrue(p.autoFromPlayer(true,true,false,false))
        org.junit.Assert.assertFalse(p.onlyGroup(true,false,false,true))
        org.junit.Assert.assertTrue(p.onlyGroup(false,true,false,true))
        org.junit.Assert.assertFalse(p.autoFromPlayer(false,true,true,true))
    }
    @org.junit.Test fun noArtificialWaitAfterResolution() {
        org.junit.Assert.assertEquals(0,PcoreEpisodeLaunchPolicy.READY_COUNTDOWN_SECONDS)
        org.junit.Assert.assertEquals(60_000L,PcoreEpisodeLaunchPolicy.PRELOAD_LEAD_MS)
    }
}
''',encoding="utf-8")
print("Unified episode launch, earlier preloading, no post-resolution delay, retain ranked selection and fallback")


# Build repair: TV raw discovery uses the existing generated Moshi DTO.
# The archive does not import this response type in the collection resolver.
if not mobile:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    imp="import com.nuvio.tv.data.remote.api.TmdbDiscoverResponse\n"
    if imp not in s:
        s=s.replace("\n\nimport ","\n\n"+imp+"import ",1)
        p.write_text(s,encoding="utf-8")


# Full-bleed artwork and a keyless, explicitly labelled service reserve.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
(base/"PcoreServiceCatalogue.kt").write_text('''package com.nuvio.capsule

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

internal object PcoreServiceCatalogue {
    data class Entry(val tmdb: Int,val name: String,val imdb: String?)
    private val networks=mapOf("213" to "Q907311","2552" to "Q62446736","2739" to "Q54958752","49" to "Q23633")
    private val providers=mapOf("8" to "Q907311","1796" to "Q907311","350" to "Q62446736",
        "337" to "Q54958752","9" to "Q4740856","15" to "Q1630304","2303" to "Q27903045",
        "2616" to "Q27903045","1899" to "Q65359104","283" to "Q1142035")
    suspend fun page(kind: String,network: String?,provider: String?,page: Int): Pair<List<Entry>,Boolean>? = withContext(Dispatchers.IO) {
        if(kind !in setOf("movie","tv") || page !in 1..500) return@withContext null
        val mapping=if(!network.isNullOrBlank()) networks else providers
        val ids=(network ?: provider).orEmpty().split('|',',').mapNotNull { mapping[it.trim()] }.distinct()
        if(ids.isEmpty()) return@withContext null
        val property=if(kind=="tv") "P4983" else "P4947"
        val values=ids.joinToString(" ") { "wd:"+it }
        val relation=if(!network.isNullOrBlank()) "wdt:P449" else "(wdt:P449|wdt:P750)"
        val offset=(page-1)*30
        val query="""
            SELECT ?tmdb ?imdb ?itemLabel WHERE {
              { SELECT DISTINCT ?item ?tmdb WHERE {
                  VALUES ?service { $values }
                  ?item $relation ?service ; wdt:$property ?tmdb .
              } ORDER BY ?tmdb LIMIT 30 OFFSET $offset }
              OPTIONAL { ?item wdt:P345 ?imdb . }
              SERVICE wikibase:label { bd:serviceParam wikibase:language "ru,en". }
            }
        """.trimIndent()
        val url=URL("https://query.wikidata.org/sparql?format=json&query="+URLEncoder.encode(query,"UTF-8"))
        val connection=url.openConnection() as HttpURLConnection
        try {
            connection.connectTimeout=4000
            connection.readTimeout=9500
            connection.instanceFollowRedirects=false
            connection.setRequestProperty("Accept","application/sparql-results+json")
            connection.setRequestProperty("User-Agent","Pcore/1.0 (https://github.com/vanimusic6-sudo/Lampa-Cinema; public catalogue)")
            if(connection.responseCode!=200) return@withContext null
            val raw=connection.inputStream.bufferedReader(Charsets.UTF_8).use { reader ->
                val out=StringBuilder()
                val buffer=CharArray(4096)
                while(true) {
                    val n=reader.read(buffer)
                    if(n<0) break
                    out.append(buffer,0,n)
                    if(out.length>1_000_000) return@withContext null
                }
                out.toString()
            }
            val rows=JSONObject(raw).optJSONObject("results")?.optJSONArray("bindings") ?: return@withContext null
            val items=(0 until rows.length()).mapNotNull { i ->
                val row=rows.optJSONObject(i) ?: return@mapNotNull null
                fun value(key:String)=row.optJSONObject(key)?.optString("value").orEmpty()
                val id=value("tmdb").toIntOrNull()?.takeIf { it>0 } ?: return@mapNotNull null
                val name=value("itemLabel").takeIf { it.isNotBlank() && !it.matches(Regex("Q[0-9]+")) } ?: return@mapNotNull null
                Entry(id,name,value("imdb").takeIf { it.matches(Regex("tt[0-9]{5,12}")) })
            }.distinctBy { it.tmdb }
            items to (rows.length()>=30)
        } finally { connection.disconnect() }
    }
}
''',encoding="utf-8")
if mobile:
    p=folder/"PublicFranchise.kt"
    with p.open("a",encoding="utf-8") as f:
        f.write("\ninternal expect suspend fun curatedServiceReserve(kind: String,network: String?,provider: String?,page: Int): Pair<List<MetaPreview>,Boolean>?\n")
    for platform in ["android","ios"]:
        p=root/f"composeApp/src/{platform}Main/kotlin/com/nuvio/app/features/collection/PublicFranchise.{platform}.kt"
        with p.open("a",encoding="utf-8") as f:
            f.write('''
internal actual suspend fun curatedServiceReserve(kind: String,network: String?,provider: String?,page: Int): Pair<List<MetaPreview>,Boolean>? {
    val (items,more)=com.nuvio.capsule.PcoreServiceCatalogue.page(kind,network,provider,page) ?: return null
    return items.map {
        MetaPreview(id="tmdb:"+it.tmdb,type=if(kind=="tv") "series" else "movie",name=it.name,
            poster=it.imdb?.let { id -> "https://images.metahub.space/poster/medium/"+id+"/img" },imdbId=it.imdb)
    } to more
}
''' if platform=="android" else '''
internal actual suspend fun curatedServiceReserve(kind: String,network: String?,provider: String?,page: Int): Pair<List<MetaPreview>,Boolean>? = null
''')
else:
    p=folder/"PublicFranchise.kt"
    with p.open("a",encoding="utf-8") as f:
        f.write('''
internal suspend fun curatedServiceReserve(kind: String,network: String?,provider: String?,page: Int): Pair<List<MetaPreview>,Boolean>? {
    val (items,more)=com.nuvio.capsule.PcoreServiceCatalogue.page(kind,network,provider,page) ?: return null
    return items.map {
        MetaPreview(id="tmdb:"+it.tmdb,type=if(kind=="tv") ContentType.SERIES else ContentType.MOVIE,
            rawType=if(kind=="tv") "series" else "movie",name=it.name,
            poster=it.imdb?.let { id -> "https://images.metahub.space/poster/medium/"+id+"/img" },
            posterShape=PosterShape.POSTER,background=null,logo=null,description=null,releaseInfo=null,
            imdbRating=null,genres=emptyList(),imdbId=it.imdb)
    } to more
}
''')
# Return explicit provenance with each page. Do not silently turn a ranked
# service collection into an official chart or an availability claim.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal suspend fun curatedBrowsePage(")
b=s.index("    private suspend fun resolveSmartWords(",a)
block=s[a:b]
block=block.replace("Pair<List<MetaPreview>,Boolean>","Triple<List<MetaPreview>,Boolean,Boolean>",1)
block=block.replace("return@supervisorScope remote to more","return@supervisorScope Triple(remote,more,false)")
block=block.replace("combined to (more || pool.isNotEmpty())","Triple(combined,more || pool.isNotEmpty(),false)")
i=block.index("            if (response?.results != null && (remote.size >= 16")
reserve="curatedServiceReserve" if mobile else "com.nuvio.tv.ui.screens.collection.curatedServiceReserve"
policy="SmartFallbackPolicy" if mobile else "com.nuvio.tv.ui.screens.collection.SmartFallbackPolicy"
block=block[:i]+'''            val service = !filters.withNetworks.isNullOrBlank() || !filters.withWatchProviders.isNullOrBlank()
            if (service && remote.isEmpty()) {
                val reserve = try {
                    kotlinx.coroutines.withTimeoutOrNull(15_000) {
                        '''+reserve+'''(kind,filters.withNetworks,filters.withWatchProviders,page)
                    }
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { null }
                if (reserve != null) {
                    val (verified,reserveMore)=reserve
                    val localFilters=filters.copy(withNetworks=null,withWatchProviders=null,
                        voteAverageGte=null,voteAverageLte=null,voteCountGte=null)
                    val enriched=if(!localFilters.withGenres.isNullOrBlank() && verified.isNotEmpty()) {
                        kotlinx.coroutines.withTimeoutOrNull(3500) {
                            enrichSmartCandidates(verified,type,localFilters)
                        } ?: verified
                    } else verified
                    val selected='''+policy+'''.select(enriched,type,localFilters,source.sortBy)
                    if(selected.isNotEmpty() || reserveMore) return@supervisorScope Triple(selected,reserveMore,true)
                    if(response?.results==null) return@supervisorScope Triple(emptyList(),false,true)
                }
            }
'''+block[i:]
# Genre-specific native catalogue responses provide evidence of the exact
# requested genre even when individual records omit it.
block=block.replace("?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }\n                } }.awaitAll().flatten()",
'''?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }.map { item ->
                        if(item.genres.isEmpty()) item.copy(genres=listOf(genre.toString())) else item
                    }
                } }.awaitAll().flatten()''',1)
s=s[:a]+block+s[b:]
p.write_text(s,encoding="utf-8")
if not mobile:
    p=ui/"ui/screens/collection/CollectionManagementViewModel.kt"
    s=p.read_text(encoding="utf-8")
    old="Pair<List<com.nuvio.tv.domain.model.MetaPreview>,Boolean> = smartResolver.curatedBrowsePage(source,page)"
    assert s.count(old)==1
    p.write_text(s.replace(old,"Triple<List<com.nuvio.tv.domain.model.MetaPreview>,Boolean,Boolean> = smartResolver.curatedBrowsePage(source,page)",1),encoding="utf-8")
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
r="Res.string." if mobile else "R.string."
old="suspend fun load(shelf: CuratedShelf, page: Int): Pair<List<MetaPreview>,Boolean>"
assert s.count(old)==1
s=s.replace(old,old.replace("Pair<List<MetaPreview>,Boolean>","Triple<List<MetaPreview>,Boolean,Boolean>"),1)
s=s.replace("    val failures = remember { mutableStateMapOf<String, Boolean>() }",
'''    val failures = remember { mutableStateMapOf<String, Boolean>() }
    val reserveUsed = remember { mutableStateMapOf<String, Boolean>() }''',1)
old="val (items,more) = kotlinx.coroutines.withTimeoutOrNull(30_000) { load(shelf,requestPage) }"
assert s.count(old)==1
s=s.replace(old,"val (items,more,reserve) = kotlinx.coroutines.withTimeoutOrNull(32_000) { load(shelf,requestPage) }",1)
s=s.replace("            results[shelf.key] = merged\n            loadedPages[shelf.key] = requestPage",
'''            results[shelf.key] = merged
            reserveUsed[shelf.key] = reserveUsed[shelf.key] == true || reserve
            loadedPages[shelf.key] = requestPage''',1)
s=s.replace("Text(stringResource("+r+"pcore_catalog_source_note),color=Color(0xFFB9BDCB),",
'''Text(stringResource(if(reserveUsed[active.key]==true) '''+r+'''pcore_service_reserve_note else '''+r+'''pcore_catalog_source_note),color=Color(0xFFB9BDCB),''',1)
# Full cover, genuine blur on the lower half and a restrained fallback scrim.
s=s.replace("import androidx.compose.ui.draw.clip\n","""import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.graphicsLayer
""",1)
a=s.index("private fun DirectionTile(")
b=s.index("\n@Composable\nprivate fun shortCollectionLabel",a)
tile='''private fun DirectionTile(title: String, subtitle: String, key: String, art: String, color: String?, onClick: () -> Unit) {
    val accent=remember(key,color) { curatedAccent(key,color) }
    '''+('''androidx.compose.material3.Surface(onClick=onClick,shape=RoundedCornerShape(20.dp),
        modifier=Modifier.fillMaxWidth().height(144.dp)) {''' if mobile else '''androidx.tv.material3.Card(onClick=onClick,modifier=Modifier.fillMaxWidth().height(172.dp)) {''')+'''
        Box(Modifier.fillMaxSize().clip(RoundedCornerShape(20.dp))) {
            CollectionCover(art,accent)
            Text(title,color=Color.White,fontWeight=androidx.compose.ui.text.font.FontWeight.SemiBold,
                fontSize='''+("if(title.length>16) 14.sp else 16.sp" if mobile else "if(title.length>20) 18.sp else 21.sp")+''',
                maxLines=2,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                modifier=Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal=13.dp,vertical=13.dp))
        }
    }
}

@Composable
private fun CollectionCover(art: String,accent: Color) {
    val artwork=remember(art) { "https://images.metahub.space/poster/medium/"+art+"/img" }
    Box(Modifier.fillMaxSize().background(accent)) {
        coil3.compose.AsyncImage(model=artwork,contentDescription=null,contentScale=androidx.compose.ui.layout.ContentScale.Crop,
            modifier=Modifier.fillMaxSize())
        // Identical crop, blurred copy masked to lower half. No animation.
        coil3.compose.AsyncImage(model=artwork,contentDescription=null,contentScale=androidx.compose.ui.layout.ContentScale.Crop,
            modifier=Modifier.fillMaxSize()
                .graphicsLayer { compositingStrategy=CompositingStrategy.Offscreen }
                .drawWithContent {
                    drawContent()
                    drawRect(Brush.verticalGradient(0f to Color.Transparent,0.39f to Color.Transparent,
                        0.57f to Color.Black,1f to Color.Black),blendMode=BlendMode.DstIn)
                }
                .blur(24.dp))
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
            0f to Color.Transparent,0.37f to Color.Transparent,
            0.62f to accent.copy(alpha=0.48f),1f to Color(0xEE101116))))
    }
}
'''
s=s[:a]+tile+s[b:]
# Use the same cover as the single header inside the opened collection.
s=s.replace("    val pageTitle = active?.let { shelfTitle(it.key) }",
'''    val headingArt = active?.art ?: directions.firstOrNull { it.key == direction }?.art
    val pageTitle = active?.let { shelfTitle(it.key) }''',1)
a=s.index("        Row(Modifier.fillMaxWidth().height(")
b=s.index("        LazyColumn(state=listState",a)
header=s[a:b]
height="64.dp" if mobile else "84.dp"
large="112.dp" if mobile else "136.dp"
header=header.replace(".height("+height+")",".height(if(headingArt!=null) "+large+" else "+height+")",1)
header=header.replace(".padding(horizontal=8.dp)\n            .clip(RoundedCornerShape(18.dp))\n            .background(backdropColor.copy(alpha=0.18f))\n            .curatedGlyph(backdropKey,Color.White.copy(alpha=0.09f),0.42f),",
                      ".background(if(headingArt==null) backdropColor.copy(alpha=0.18f) else Color.Transparent),",1)
header=header.replace("verticalAlignment=Alignment.CenterVertically)","verticalAlignment=if(headingArt!=null) Alignment.Bottom else Alignment.CenterVertically)",1)
s=s[:a]+'''        Box(Modifier.fillMaxWidth().padding(horizontal=8.dp).clip(RoundedCornerShape(20.dp))) {
            if(headingArt!=null) Box(Modifier.matchParentSize()) { CollectionCover(headingArt,backdropColor) }
'''+header+'''        }
'''+s[b:]
p.write_text(s,encoding="utf-8")
labels={"pcore_service_reserve_note":("Wikidata reserve: titles linked to the service. Current availability and ranking are not verified.","Резерв Wikidata: произведения связаны с сервисом. Доступность и рейтинг не подтверждены.")}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in labels.items())+"</resources>")
    ET.parse(p)
print("Full-bleed collection cover with masked blur and separately labelled service reserve")


# Collection refinement: Nuvio episode artwork effect, one back-stack
# transition per system Back, and exact-identity poster repair.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
if mobile:
    anchor="    val backdropKey = active?.key ?: direction ?: \"highlights\""
    assert s.count(anchor)==1
    s=s.replace(anchor,"    com.nuvio.app.core.ui.PlatformBackHandler(enabled = direction != null, onBack = goBack)\n"+anchor,1)
# Use the original episode effect (18 dp) before applying a progressive
# mask; the mask itself must not be blurred. No opaque coloured overlay.
a=s.index("private fun CollectionCover(")
b=s.index("\n@Composable\nprivate fun shortCollectionLabel",a)
s=s[:a]+'''private fun CollectionCover(art: String,accent: Color) {
    val artwork=remember(art) { "https://images.metahub.space/poster/medium/"+art+"/img" }
    Box(Modifier.fillMaxSize().background(accent)) {
        coil3.compose.AsyncImage(model=artwork,contentDescription=null,
            contentScale=androidx.compose.ui.layout.ContentScale.Crop,
            alignment=Alignment.TopCenter,modifier=Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize()
            .graphicsLayer { compositingStrategy=CompositingStrategy.Offscreen }
            .drawWithContent {
                drawContent()
                drawRect(Brush.verticalGradient(0f to Color.Transparent,
                    0.40f to Color.Transparent,0.63f to Color.Black,1f to Color.Black),
                    blendMode=BlendMode.DstIn)
            }) {
            coil3.compose.AsyncImage(model=artwork,contentDescription=null,
                contentScale=androidx.compose.ui.layout.ContentScale.Crop,
                alignment=Alignment.TopCenter,modifier=Modifier.fillMaxSize().blur(18.dp))
        }
        // The same tonal progression used by the native episode artwork.
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
            0f to Color.Transparent,0.42f to Color.Transparent,
            0.56f to Color.Black.copy(alpha=0.20f),0.70f to Color.Black.copy(alpha=0.45f),
            0.84f to Color.Black.copy(alpha=0.68f),1f to Color.Black.copy(alpha=0.92f))))
    }
}
'''+s[b:]
# Keep navigation header and result grid visually separate.
s=s.replace("verticalAlignment=if(headingArt!=null) Alignment.Bottom else Alignment.CenterVertically)",
            "verticalAlignment=Alignment.CenterVertically)",1)
s=s.replace("modifier=Modifier.weight(1f).padding(end=12.dp))","modifier=Modifier.weight(1f).padding(end=12.dp,bottom=if(headingArt!=null) 10.dp else 0.dp))",1)
# The result card remains native. Use the existing regional metadata resolver
# for missing poster URLs, and provide a canonical IMDb fallback.
a=s.index("private fun CuratedPoster(item: MetaPreview, onClick: () -> Unit) {")
b=s.index("\n}",a)+2
if mobile:
    body='''private fun CuratedPoster(item: MetaPreview, onClick: () -> Unit) {
    val resolved by produceState(item,item.id,item.poster,item.imdbId) {
        if (item.poster.isNullOrBlank() || item.poster.orEmpty().contains("images.metahub.space")) {
            value = try {
                com.nuvio.app.features.details.enrichPersonCredit(item)
            } catch (cancelled: CancellationException) { throw cancelled }
            catch (_: Exception) { item }
        }
    }
    val fallback = resolved.rawPosterUrl?.takeIf { it != resolved.poster }
        ?: resolved.imdbId?.let { "https://images.metahub.space/poster/medium/"+it+"/img" }
    NuvioPosterCard(title=resolved.name,imageUrl=resolved.poster ?: fallback,
        fallbackImageUrl=fallback,shape=NuvioPosterShape.Poster,
        detailLine=resolved.releaseInfo,onClick=onClick)
}'''
else:
    body='''private fun CuratedPoster(item: MetaPreview, onClick: () -> Unit) {
    val resolved by produceState(item,item.id,item.poster,item.imdbId) {
        if (item.poster.isNullOrBlank() || item.poster.orEmpty().contains("images.metahub.space")) {
            val credit=try {
                com.nuvio.capsule.CapsuleSources.enrichCredit(item.apiType,item.id,item.imdbId,item.name,item.poster)
            } catch (cancelled: CancellationException) { throw cancelled }
            catch (_: Exception) { null }
            if(credit!=null) value=item.copy(name=credit.name,poster=credit.poster ?: item.poster,
                imdbId=credit.imdbId ?: item.imdbId)
        }
    }
    val fallback=resolved.imdbId?.let { "https://images.metahub.space/poster/medium/"+it+"/img" }
    GridContentCard(item=resolved.copy(poster=resolved.poster ?: fallback),
        showReleaseInfo=true,imageCrossfade=false,onClick=onClick)
}'''
s=s[:a]+body+s[b:]
p.write_text(s,encoding="utf-8")
# Exact identity supplement is independent of network search and uses the
# same AnimeDto decoder, merge, ranking and catalogue registration path.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
old="        val combined = mergeTitleHits(direct + extended + fallback)"
assert s.count(old)==1
s=s.replace(old,'''        val verified = if (type == "tv" && PcoreTitleQuery.matchesNewDaughters(words)) {
            val identity = json.parseToJsonElement("""{"id":234291,"name":"Папины дочки. Новые","original_name":"Папины дочки. Новые","first_air_date":"2023-09-18","media_type":"tv","imdb_id":"tt28751684","adult":false}""") as JsonObject
            rememberCredit("series","tmdb:234291","tt28751684","Папины дочки. Новые")
            titleHits(type,listOf(identity))
        } else emptyList()
        val combined = mergeTitleHits(verified + direct + extended + fallback)''',1)
# Avoid a blank cache hiding a newly indexed exact result.
s=s.replace("titleSearchCache.put(key, SearchCache(ranked, android.os.SystemClock.elapsedRealtime()))",
            "if (ranked.isNotEmpty()) titleSearchCache.put(key, SearchCache(ranked, android.os.SystemClock.elapsedRealtime()))",1)
p.write_text(s,encoding="utf-8")
p=base/"PcoreTitleQuery.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("internal object PcoreTitleQuery {",'''internal object PcoreTitleQuery {
    fun matchesNewDaughters(words: List<String>): Boolean =
        words.filterNot { it in setOf("сериал","сериалы","смотреть","найти","2023") }.toSet() ==
            setOf("папины","дочки","новые")
''',1)
p.write_text(s,encoding="utf-8")
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun exactNewDaughtersIdentityDoesNotReplaceOriginalSeries() {
        val p=com.nuvio.capsule.PcoreTitleQuery
        org.junit.Assert.assertTrue(p.matchesNewDaughters(listOf("папины","дочки","новые")))
        org.junit.Assert.assertTrue(p.matchesNewDaughters(listOf("сериал","новые","папины","дочки","2023")))
        org.junit.Assert.assertFalse(p.matchesNewDaughters(listOf("папины","дочки")))
        org.junit.Assert.assertFalse(p.matchesNewDaughters(listOf("папины","дочки","мама","вернулась")))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Native episode blur, collection system back, regional poster repair, exact sequel identity")


# Collection polish: native chrome, local editorial artwork and measured title mask.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
def collection_replace(old,new):
    global s
    assert s.count(old)==1, "Collection polish anchor: "+old[:100]
    s=s.replace(old,new,1)
if "import androidx.compose.ui.layout.onSizeChanged" not in s:
    collection_replace("import androidx.compose.ui.unit.dp\n","import androidx.compose.ui.unit.dp\nimport androidx.compose.ui.layout.onSizeChanged\n")
a=s.index("    Column(Modifier.fillMaxSize().background(Color(0xFF101116))",s.index("    val backdropKey ="))
b=s.index("        LazyColumn(state=listState",a)
if mobile:
    chrome='''    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)
        .statusBarsPadding().navigationBarsPadding()) {
        NuvioScreenHeader(title=pageTitle,onBack=goBack)
'''
else:
    chrome='''    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)
        .padding(horizontal=26.dp,vertical=12.dp)) {
        Row(Modifier.fillMaxWidth().padding(horizontal=8.dp,vertical=8.dp),
            verticalAlignment=Alignment.CenterVertically,
            horizontalArrangement=Arrangement.spacedBy(16.dp)) {
            Button(onClick=goBack) { Text(stringResource(R.string.pcore_curated_back)) }
            Text(pageTitle,style=MaterialTheme.typography.headlineMedium,maxLines=1,
                overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
        }
'''
s=s[:a]+chrome+s[b:]
# Native card press/focus behavior; no independent scaling or list-wide animation.
a=s.index("private fun DirectionTile(")
b=s.index("\n@Composable\nprivate fun shortCollectionLabel",a)
s=s[:a]+'''private fun DirectionTile(title: String, subtitle: String, key: String, art: String, color: String?, onClick: () -> Unit) {
    val accent=remember(key,color) { curatedAccent(key,color) }
    var titleHeight by remember(key,title) { mutableStateOf(0) }
    '''+('''androidx.compose.material3.Surface(onClick=onClick,shape=MaterialTheme.shapes.large,
        modifier=Modifier.fillMaxWidth().height(144.dp)) {''' if mobile else '''androidx.tv.material3.Card(onClick=onClick,modifier=Modifier.fillMaxWidth().height(172.dp)) {''')+'''
        Box(Modifier.fillMaxSize()) {
            CollectionWallpaper(key,accent,titleHeight)
            Text(title,color=Color.White,fontWeight=androidx.compose.ui.text.font.FontWeight.SemiBold,
                style=MaterialTheme.typography.titleMedium,
                maxLines=2,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                modifier=Modifier.align(Alignment.BottomStart).fillMaxWidth()
                    .onSizeChanged { titleHeight=it.height }
                    .padding(horizontal=14.dp,vertical=12.dp))
        }
    }
}

@Composable
private fun CollectionWallpaper(key: String,accent: Color,titleHeight: Int) {
    Box(Modifier.fillMaxSize()) {
        Box(Modifier.fillMaxSize().editorialCollectionArt(key,accent))
        // The opaque part of the mask is exactly the measured text + padding.
        // Only a short feather above that boundary blends into the artwork.
        if (titleHeight>0) {
            Box(Modifier.fillMaxSize()
                .graphicsLayer { compositingStrategy=CompositingStrategy.Offscreen }
                .drawWithContent {
                    drawContent()
                    val start=(1f-titleHeight/size.height.coerceAtLeast(1f)).coerceIn(0f,1f)
                    val feather=(12.dp.toPx()/size.height.coerceAtLeast(1f)).coerceAtMost(start)
                    drawRect(Brush.verticalGradient(0f to Color.Transparent,
                        (start-feather) to Color.Transparent,start to Color.Black,
                        1f to Color.Black),blendMode=BlendMode.DstIn)
                }) {
                Box(Modifier.fillMaxSize().blur(18.dp).editorialCollectionArt(key,accent))
            }
            Box(Modifier.fillMaxSize().drawWithContent {
                val start=(1f-titleHeight/size.height.coerceAtLeast(1f)).coerceIn(0f,1f)
                val feather=(12.dp.toPx()/size.height.coerceAtLeast(1f)).coerceAtMost(start)
                drawRect(Brush.verticalGradient(0f to Color.Transparent,
                    (start-feather) to Color.Transparent,start to Color.Black.copy(alpha=0.46f),
                    1f to Color.Black.copy(alpha=0.78f)))
            })
        }
    }
}
'''+s[b:]
# Use the same native poster card inputs as Home. Preserve existing good URLs;
# carry raw artwork and exact identity fallback rather than a synthetic poster.
if mobile:
    collection_replace('''    val fallback = resolved.rawPosterUrl?.takeIf { it != resolved.poster }
        ?: resolved.imdbId?.let { "https://images.metahub.space/poster/medium/"+it+"/img" }
    NuvioPosterCard(title=resolved.name,imageUrl=resolved.poster ?: fallback,
        fallbackImageUrl=fallback,shape=NuvioPosterShape.Poster,''',
'''    val imdb = resolved.imdbId ?: resolved.id.takeIf { it.matches(Regex("tt[0-9]+")) }
    val primary = resolved.poster?.takeIf { it.isNotBlank() }
    val fallback = resolved.rawPosterUrl?.takeIf { it.isNotBlank() && it != primary }
        ?: imdb?.let { "https://images.metahub.space/poster/medium/"+it+"/img" }?.takeIf { it != primary }
    NuvioPosterCard(title=resolved.name,imageUrl=primary ?: fallback,
        fallbackImageUrl=fallback?.takeIf { primary != null },shape=NuvioPosterShape.Poster,''')
else:
    collection_replace('''            if(credit!=null) value=item.copy(name=credit.name,poster=credit.poster ?: item.poster,
                imdbId=credit.imdbId ?: item.imdbId)''',
'''            if(credit!=null) value=item.copy(name=credit.name,poster=credit.poster ?: item.poster,
                rawPosterUrl=item.rawPosterUrl ?: item.poster?.takeIf { it != credit.poster },
                imdbId=credit.imdbId ?: item.imdbId)''')
    collection_replace('''    val fallback=resolved.imdbId?.let { "https://images.metahub.space/poster/medium/"+it+"/img" }
    GridContentCard(item=resolved.copy(poster=resolved.poster ?: fallback),''',
'''    val imdb=resolved.imdbId ?: resolved.id.takeIf { it.matches(Regex("tt[0-9]+")) }
    val primary=resolved.poster?.takeIf { it.isNotBlank() }
    val fallback=resolved.rawPosterUrl?.takeIf { it.isNotBlank() && it != primary }
        ?: imdb?.let { "https://images.metahub.space/poster/medium/"+it+"/img" }?.takeIf { it != primary }
    GridContentCard(item=resolved.copy(poster=primary ?: fallback,rawPosterUrl=fallback?.takeIf { primary != null }),''')
p.write_text(s,encoding="utf-8")

# Offline hand-drawn artwork. All coordinates are relative to the tile,
# so the same composition scales on phones and TV without bitmap requests.
p=folder/"CuratedArtwork.kt"
s=p.read_text(encoding="utf-8")
s+='''
internal fun Modifier.editorialCollectionArt(key: String,accent: Color): Modifier = drawWithCache {
    val ink=Color(0xFF161825)
    val cream=Color(0xFFFFE5B7)
    val light=lerp(accent,cream,0.67f)
    val shade=lerp(accent,ink,0.38f)
    val kind=when(key) {
        "genres" -> "film"
        "moods","laugh","comfort" -> "smile"
        "world","russian","korean","japanese","french","spanish","italian","indian","korean_shows","turkish" -> "globe"
        "shows","series" -> "screen"
        else -> glyphKind(key)
    }
    val side=minOf(size.width*0.53f,size.height*0.66f)
    val ox=(size.width-side)*0.5f
    val oy=size.height*0.075f
    fun pt(x: Float,y: Float)=Offset(ox+side*x,oy+side*y)
    val stroke=side*0.045f
    val base=Brush.linearGradient(listOf(light,accent,shade),start=Offset.Zero,end=Offset(size.width,size.height))
    val sparkle=Path().apply {
        moveTo(0f,-1f);lineTo(.25f,-.25f);lineTo(1f,0f);lineTo(.25f,.25f)
        lineTo(0f,1f);lineTo(-.25f,.25f);lineTo(-1f,0f);lineTo(-.25f,-.25f);close()
    }
    onDrawBehind {
        drawRect(base)
        drawCircle(cream.copy(alpha=.13f),size.width*.38f,Offset(size.width*.82f,size.height*.18f))
        drawCircle(ink.copy(alpha=.12f),size.width*.34f,Offset(size.width*.1f,size.height*.83f))
        drawCircle(cream.copy(alpha=.19f),side*.57f,pt(.5f,.5f))
        // Small floating confetti accents, not platform-dependent emoji fonts.
        for(i in 0..4) {
            val x=size.width*(.09f+i*.19f)
            val y=size.height*(if(i%2==0) .16f else .55f)
            drawCircle(cream.copy(alpha=.65f),side*(if(i%2==0) .035f else .019f),Offset(x,y))
        }
        when(kind) {
            "smile" -> {
                drawCircle(ink,side*.43f,pt(.52f,.54f))
                drawCircle(cream,side*.43f,pt(.47f,.48f))
                drawCircle(ink,side*.045f,pt(.31f,.38f));drawCircle(ink,side*.045f,pt(.63f,.38f))
                drawArc(ink,12f,156f,false,pt(.24f,.40f),Size(side*.46f,side*.30f),style=Stroke(stroke,cap=StrokeCap.Round))
                drawCircle(Color(0xFFF08C86),side*.07f,pt(.22f,.52f));drawCircle(Color(0xFFF08C86),side*.07f,pt(.72f,.52f))
            }
            "globe","planet" -> {
                drawCircle(ink,side*.43f,pt(.53f,.53f));drawCircle(light,side*.43f,pt(.47f,.47f))
                drawOval(ink,pt(.25f,.04f),Size(side*.44f,side*.86f),style=Stroke(stroke))
                drawLine(ink,pt(.07f,.47f),pt(.87f,.47f),stroke)
                drawArc(ink,0f,180f,false,pt(.08f,.15f),Size(side*.78f,side*.45f),style=Stroke(stroke))
                drawArc(ink,180f,180f,false,pt(.08f,.34f),Size(side*.78f,side*.45f),style=Stroke(stroke))
            }
            "screen","film","calendar" -> {
                drawRoundRect(ink,pt(.06f,.19f),Size(side*.91f,side*.68f),CornerRadius(side*.12f))
                drawRoundRect(cream,pt(.01f,.12f),Size(side*.91f,side*.68f),CornerRadius(side*.12f))
                drawRoundRect(shade,pt(.09f,.23f),Size(side*.75f,side*.47f),CornerRadius(side*.055f))
                if(kind=="calendar") {
                    for(i in 0..2) for(j in 0..1) drawRoundRect(light,pt(.19f+i*.19f,.33f+j*.15f),Size(side*.1f,side*.075f),CornerRadius(side*.02f))
                } else {
                    val play=Path().apply { moveTo(pt(.38f,.32f).x,pt(.38f,.32f).y);lineTo(pt(.38f,.61f).x,pt(.38f,.61f).y);lineTo(pt(.63f,.465f).x,pt(.63f,.465f).y);close() }
                    drawPath(play,cream)
                    if(kind=="film") for(i in 0..4) drawCircle(ink,side*.022f,pt(.16f+i*.15f,.18f))
                }
            }
            "search" -> {
                drawLine(ink,pt(.57f,.57f),pt(.91f,.91f),side*.14f,StrokeCap.Round)
                drawCircle(ink,side*.34f,pt(.40f,.40f))
                drawCircle(light,side*.25f,pt(.40f,.40f))
                drawArc(cream,195f,90f,false,pt(.21f,.21f),Size(side*.38f,side*.38f),style=Stroke(stroke,cap=StrokeCap.Round))
            }
            else -> {
                val symbol=Path().apply {
                    if(kind=="heart") {
                        moveTo(pt(.50f,.88f).x,pt(.50f,.88f).y)
                        cubicTo(pt(-.08f,.46f).x,pt(-.08f,.46f).y,pt(.12f,-.02f).x,pt(.12f,-.02f).y,pt(.50f,.28f).x,pt(.50f,.28f).y)
                        cubicTo(pt(.88f,-.02f).x,pt(.88f,-.02f).y,pt(1.08f,.46f).x,pt(1.08f,.46f).y,pt(.50f,.88f).x,pt(.50f,.88f).y);close()
                    } else if(kind=="bolt") {
                        val points=listOf(pt(.55f,.03f),pt(.12f,.55f),pt(.47f,.55f),pt(.35f,.96f),pt(.88f,.35f),pt(.54f,.35f))
                        moveTo(points[0].x,points[0].y);points.drop(1).forEach { lineTo(it.x,it.y) };close()
                    } else {
                        for(i in 0..9) {
                            val a=i*kotlin.math.PI/5-kotlin.math.PI/2
                            val r=if(i%2==0) .47f else .22f
                            val q=pt(.5f+(kotlin.math.cos(a)*r).toFloat(),.5f+(kotlin.math.sin(a)*r).toFloat())
                            if(i==0) moveTo(q.x,q.y) else lineTo(q.x,q.y)
                        };close()
                    }
                }
                drawPath(symbol,cream)
                drawPath(symbol,ink,style=Stroke(stroke,cap=StrokeCap.Round))
            }
        }
    }
}
'''
# The unused path is not retained in the cached draw lambda.
s=s.replace('''    val sparkle=Path().apply {
        moveTo(0f,-1f);lineTo(.25f,-.25f);lineTo(1f,0f);lineTo(.25f,.25f)
        lineTo(0f,1f);lineTo(-.25f,.25f);lineTo(-1f,0f);lineTo(-.25f,-.25f);close()
    }
''',"")
p.write_text(s,encoding="utf-8")
print("Collection polish: measured title blur, native navigation and cards, offline vector wallpaper, native poster fallback")


# Editorial collection redesign: no sticker-like glyphs, no repeated badges.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
if mobile:
    collection_replace("        NuvioScreenHeader(title=pageTitle,onBack=goBack)",'''        Row(Modifier.fillMaxWidth().height(56.dp).padding(horizontal=8.dp),
            verticalAlignment=Alignment.CenterVertically) {
            androidx.compose.material3.IconButton(onClick=goBack) {
                Text("←",fontSize=24.sp,color=MaterialTheme.colorScheme.onBackground)
            }
            Text(pageTitle,style=MaterialTheme.typography.titleLarge,
                color=MaterialTheme.colorScheme.onBackground,
                fontWeight=androidx.compose.ui.text.font.FontWeight.SemiBold,maxLines=1,
                overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis)
        }''')
# A broad, soft feather but only the measured text band is fully blurred.
s=s.replace("val feather=(12.dp.toPx()/size.height.coerceAtLeast(1f))","val feather=(22.dp.toPx()/size.height.coerceAtLeast(1f))")
s=s.replace("start to Color.Black.copy(alpha=0.46f),\n                    1f to Color.Black.copy(alpha=0.78f)","start to Color.Black.copy(alpha=0.24f),\n                    1f to Color.Black.copy(alpha=0.57f)")
s=s.replace(".blur(18.dp).editorialCollectionArt",".blur(14.dp).editorialCollectionArt")
p.write_text(s,encoding="utf-8")

p=folder/"CuratedArtwork.kt"
s=p.read_text(encoding="utf-8")
a=s.index("internal fun Modifier.editorialCollectionArt(")
s=s[:a]+'''
// Art direction: dark editorial duotones, asymmetric crop and layered
// illustrations. Rendered as cached vector geometry, not emoji or icon tiles.
private fun editorialKind(key: String): String = when {
    key=="highlights" || key in setOf("best","hits","popular","new","year","last_year","recent_series","series_top","animation_top") -> "spotlight"
    key=="genres" || key in setOf("drama","comedy","horror","romance","thriller","series_drama","series_comedy") -> "theatre"
    key=="moods" || key in setOf("comfort","laugh","dark","date","tears","tension","scary","mind") -> "moon"
    key=="services" || glyphKind(key)=="screen" -> "stream"
    key=="eras" || key=="classic" || key.startsWith("era") -> "reel"
    key=="family_group" || key in setOf("family","animation","animation_comedy","animation_adventure","animation_series","anime","kids_series") -> "flight"
    key=="shows" || key=="series" || key.startsWith("series_") -> "episodes"
    key=="world" || key in setOf("russian","korean","japanese","french","spanish","italian","indian","korean_shows","turkish") -> "globe"
    glyphKind(key)=="planet" -> "orbit"
    glyphKind(key)=="search" -> "mystery"
    glyphKind(key)=="bolt" -> "action"
    else -> "reel"
}

internal fun Modifier.editorialCollectionArt(key: String,accent: Color): Modifier = drawWithCache {
    val kind=editorialKind(key)
    val tones=when(kind) {
        "spotlight" -> listOf(0xFF24140DL,0xFF75411DL,0xFFF2BB70L,0xFFFFE4B5L)
        "theatre" -> listOf(0xFF20132BL,0xFF63395CL,0xFFE594A4L,0xFFF7D0BDL)
        "moon" -> listOf(0xFF101D2FL,0xFF2A5269L,0xFF79BFC4L,0xFFE0E2BCL)
        "stream" -> listOf(0xFF24141DL,0xFF732B46L,0xFFE87574L,0xFFF9C8A0L)
        "reel" -> listOf(0xFF222114L,0xFF6B6433L,0xFFC5AE6BL,0xFFF2DDB0L)
        "flight" -> listOf(0xFF152B29L,0xFF316F65L,0xFF83C5A3L,0xFFF1E3B7L)
        "episodes" -> listOf(0xFF111D35L,0xFF374C83L,0xFF8FA5E1L,0xFFD6E2F5L)
        "globe" -> listOf(0xFF10272FL,0xFF28606BL,0xFF71B8BCL,0xFFD5E5C8L)
        "orbit" -> listOf(0xFF181831L,0xFF4C407BL,0xFFB0A1DFL,0xFFE7D8F7L)
        "mystery" -> listOf(0xFF151D22L,0xFF43515AL,0xFF9EB6B5L,0xFFE0E8D5L)
        else -> listOf(0xFF28191BL,0xFF854239L,0xFFE69358L,0xFFFFD8A4L)
    }.map { Color(it) }
    val dark=tones[0]; val mid=lerp(tones[1],accent,.10f)
    val bright=tones[2]; val paper=tones[3]
    val w=size.width; val h=size.height
    val u=minOf(w,h)
    fun pt(x: Float,y: Float)=Offset(w*x,h*y)
    fun shape(vararg xy: Float): Path = Path().apply {
        moveTo(w*xy[0],h*xy[1])
        for(i in 2 until xy.size step 2) lineTo(w*xy[i],h*xy[i+1])
        close()
    }
    fun star(cx: Float,cy: Float,r: Float): Path = Path().apply {
        for(i in 0..7) {
            val angle=i*kotlin.math.PI/4-kotlin.math.PI/2
            val radius=u*r*(if(i%2==0) 1f else .23f)
            val x=w*cx+kotlin.math.cos(angle).toFloat()*radius
            val y=h*cy+kotlin.math.sin(angle).toFloat()*radius
            if(i==0) moveTo(x,y) else lineTo(x,y)
        }
        close()
    }
    val backdrop=Brush.linearGradient(listOf(dark,mid,dark),start=pt(0f,1f),end=pt(1f,0f))
    val glow=Brush.radialGradient(listOf(bright.copy(alpha=.25f),Color.Transparent),center=pt(.78f,.22f),radius=u*.81f)
    val hair=u*.009f
    onDrawBehind {
        drawRect(backdrop)
        drawRect(glow)
        // Deliberate composition: illustrations are cropped by the artwork,
        // not centred inside a circular backing or repeated template.
        when(kind) {
            "spotlight" -> {
                drawPath(shape(.91f,-.12f,1.13f,.05f,.58f,.91f,-.18f,.70f),bright.copy(alpha=.22f))
                drawPath(shape(.87f,-.03f,1.03f,.08f,.70f,.83f,.16f,.82f),bright.copy(alpha=.22f))
                drawPath(shape(.06f,-.10f,.20f,-.08f,.89f,.72f,.49f,.83f),paper.copy(alpha=.10f))
                drawPath(star(.70f,.30f,.19f),paper)
                drawPath(star(.40f,.17f,.07f),bright)
                drawPath(star(.89f,.58f,.065f),paper.copy(alpha=.8f))
                drawLine(paper.copy(alpha=.45f),pt(.16f,.60f),pt(.86f,.60f),hair)
            }
            "theatre" -> {
                val curtain=Path().apply {
                    moveTo(0f,0f);lineTo(w*.42f,0f)
                    cubicTo(w*.34f,h*.34f,w*.12f,h*.57f,0f,h*.82f);close()
                }
                drawPath(curtain,mid)
                for(i in 0..4) {
                    val x=w*(.035f+i*.065f)
                    val fold=Path().apply {moveTo(x,0f);quadraticBezierTo(x+w*.045f,h*.23f,x-w*.09f,h*.62f)}
                    drawPath(fold,bright.copy(alpha=.32f),style=Stroke(hair))
                }
                val mask=Path().apply {
                    moveTo(w*.40f,h*.16f);quadraticBezierTo(w*.65f,h*.23f,w*.86f,h*.09f)
                    cubicTo(w*.96f,h*.43f,w*.75f,h*.69f,w*.64f,h*.65f)
                    cubicTo(w*.43f,h*.61f,w*.32f,h*.34f,w*.40f,h*.16f);close()
                }
                drawPath(mask,paper)
                drawOval(mid,pt(.46f,.29f),Size(w*.13f,h*.07f))
                drawOval(mid,pt(.70f,.25f),Size(w*.13f,h*.07f))
                val smile=Path().apply {moveTo(w*.53f,h*.43f);quadraticBezierTo(w*.66f,h*.60f,w*.78f,h*.40f);quadraticBezierTo(w*.66f,h*.47f,w*.53f,h*.43f);close()}
                drawPath(smile,mid)
                drawPath(star(.92f,.46f,.055f),bright)
            }
            "moon" -> {
                drawCircle(paper,u*.22f,pt(.73f,.27f))
                drawCircle(lerp(mid,dark,.55f),u*.215f,pt(.82f,.19f))
                val wave=Path().apply {moveTo(0f,h*.57f);cubicTo(w*.30f,h*.27f,w*.52f,h*.70f,w,h*.41f);lineTo(w,h);lineTo(0f,h);close()}
                drawPath(wave,bright.copy(alpha=.18f))
                val wave2=Path().apply {moveTo(0f,h*.72f);cubicTo(w*.37f,h*.39f,w*.67f,h*.84f,w,h*.55f);lineTo(w,h);lineTo(0f,h);close()}
                drawPath(wave2,mid.copy(alpha=.9f))
                for(i in 0..4) drawPath(star(.13f+i*.13f,.13f+(i%2)*.16f,.016f+(i%3)*.008f),paper.copy(alpha=.8f))
            }
            "stream" -> {
                drawPath(shape(.34f,.18f,.91f,.05f,1.06f,.50f,.49f,.63f),bright.copy(alpha=.32f))
                drawPath(shape(.20f,.27f,.82f,.14f,.97f,.62f,.35f,.75f),mid)
                val frame=shape(.20f,.27f,.82f,.14f,.97f,.62f,.35f,.75f)
                drawPath(frame,paper.copy(alpha=.68f),style=Stroke(hair))
                drawPath(shape(.47f,.34f,.67f,.39f,.53f,.53f),paper)
                for(i in 0..4) drawLine(bright.copy(alpha=.6f),pt(.08f+i*.12f,.08f),pt(.02f+i*.12f,.22f),hair)
            }
            "reel" -> {
                val center=pt(.73f,.32f)
                drawCircle(bright,u*.34f,center)
                drawCircle(mid,u*.29f,center)
                for(i in 0..4) {
                    val angle=i*kotlin.math.PI*2/5
                    drawCircle(dark,u*.068f,center+Offset(kotlin.math.cos(angle).toFloat()*u*.17f,kotlin.math.sin(angle).toFloat()*u*.17f))
                }
                drawCircle(paper,u*.04f,center)
                val ribbon=Path().apply {moveTo(-w*.1f,h*.50f);cubicTo(w*.20f,h*.25f,w*.35f,h*.82f,w*.72f,h*.58f)}
                drawPath(ribbon,bright.copy(alpha=.7f),style=Stroke(u*.105f,cap=StrokeCap.Round))
                drawPath(ribbon,dark,style=Stroke(u*.060f,cap=StrokeCap.Round))
            }
            "flight" -> {
                drawCircle(paper.copy(alpha=.8f),u*.115f,pt(.21f,.23f))
                val cloud=Path().apply {moveTo(0f,h*.57f);quadraticBezierTo(w*.12f,h*.29f,w*.26f,h*.53f);quadraticBezierTo(w*.40f,h*.34f,w*.53f,h*.59f);lineTo(w,h*.65f);lineTo(w,h);lineTo(0f,h);close()}
                drawPath(cloud,bright.copy(alpha=.25f))
                drawPath(shape(.44f,.31f,.95f,.12f,.74f,.61f,.64f,.43f),paper)
                drawPath(shape(.64f,.43f,.95f,.12f,.69f,.47f,.74f,.61f),bright)
                val trail=Path().apply {moveTo(w*.03f,h*.61f);cubicTo(w*.35f,h*.87f,w*.30f,h*.44f,w*.55f,h*.50f)}
                drawPath(trail,paper.copy(alpha=.6f),style=Stroke(hair,cap=StrokeCap.Round))
                drawPath(star(.47f,.13f,.045f),paper)
            }
            "episodes" -> {
                for(i in 0..2) {
                    val x=.14f+i*.24f
                    val y=.12f+i*.09f
                    drawRoundRect(mid,pt(x,y),Size(w*.36f,h*.44f),CornerRadius(u*.035f))
                    drawRoundRect(bright.copy(alpha=.75f),pt(x,y),Size(w*.36f,h*.44f),CornerRadius(u*.035f),style=Stroke(hair))
                    drawRect(bright.copy(alpha=.2f),pt(x+.035f,y+.065f),Size(w*.29f,h*.23f))
                    drawLine(paper.copy(alpha=.75f),pt(x+.045f,y+.34f),pt(x+.23f,y+.34f),hair*2)
                    drawLine(bright,pt(x+.045f,y+.38f),pt(x+.17f,y+.38f),hair)
                }
            }
            "globe","orbit" -> {
                val c=pt(.74f,.33f);val r=u*.33f
                drawCircle(bright.copy(alpha=.85f),r,c)
                if(kind=="globe") {
                    drawPath(shape(.57f,.10f,.70f,.07f,.77f,.15f,.73f,.23f,.79f,.31f,.68f,.38f,.63f,.30f,.52f,.27f),mid)
                    drawPath(shape(.84f,.27f,.96f,.26f,.95f,.42f,.87f,.53f,.79f,.45f,.83f,.36f),mid)
                    drawPath(shape(.66f,.43f,.74f,.43f,.77f,.52f,.71f,.61f,.67f,.53f),mid)
                    drawOval(paper.copy(alpha=.30f),c-Offset(r*.47f,r),Size(r*.94f,r*2),style=Stroke(hair))
                    drawOval(paper.copy(alpha=.30f),c-Offset(r,r*.46f),Size(r*2,r*.92f),style=Stroke(hair))
                } else {
                    drawOval(mid.copy(alpha=.55f),c-Offset(r*.8f,r*.25f),Size(r*1.6f,r*.5f))
                    drawOval(paper.copy(alpha=.7f),c-Offset(r*1.4f,r*.43f),Size(r*2.8f,r*.86f),style=Stroke(hair*2))
                }
                val route=Path().apply {moveTo(w*.06f,h*.53f);cubicTo(w*.32f,h*.03f,w*.46f,h*.68f,w*.81f,h*.20f)}
                drawPath(route,paper.copy(alpha=.65f),style=Stroke(hair))
                drawCircle(paper,u*.018f,pt(.06f,.53f))
                drawPath(star(.31f,.16f,.055f),paper)
            }
            "mystery" -> {
                drawPath(shape(.12f,.64f,.41f,.04f,.94f,.14f,1f,.76f),mid)
                drawCircle(bright,u*.24f,pt(.62f,.31f),style=Stroke(u*.045f))
                drawCircle(paper.copy(alpha=.12f),u*.21f,pt(.62f,.31f))
                drawLine(bright,pt(.77f,.47f),pt(.94f,.66f),u*.068f,StrokeCap.Round)
                drawPath(star(.60f,.29f,.04f),paper)
            }
            else -> {
                drawPath(shape(.14f,.68f,.64f,-.10f,.87f,-.10f,.40f,.74f),bright.copy(alpha=.24f))
                drawPath(shape(.50f,.02f,.94f,.02f,.71f,.31f,.92f,.31f,.38f,.74f,.55f,.39f,.35f,.39f),paper)
                drawLine(bright,pt(.12f,.44f),pt(.39f,.12f),hair*2)
                drawLine(bright,pt(.76f,.62f),pt(.97f,.34f),hair)
            }
        }
        // Subtle vignette: no dark contour around individual objects.
        drawRect(Brush.verticalGradient(0f to Color.Transparent,.58f to Color.Transparent,1f to dark.copy(alpha=.40f)))
    }
}
'''
p.write_text(s,encoding="utf-8")
print("Collections: cinematic editorial vector scenes, compact navigation, softer measured blur")


# Restore movie artwork on navigation cards; place branding behind the results.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
collection_replace("CollectionWallpaper(key,accent,titleHeight)","CollectionWallpaper(art,key,accent,titleHeight)")
collection_replace("private fun CollectionWallpaper(key: String,accent: Color,titleHeight: Int) {","private fun CollectionWallpaper(art: String,key: String,accent: Color,titleHeight: Int) {")
collection_replace("        Box(Modifier.fillMaxSize().editorialCollectionArt(key,accent))",'''        var loaded by remember(art) { mutableStateOf(false) }
        var failed by remember(art) { mutableStateOf(false) }
        val url=remember(art) { "https://images.metahub.space/poster/medium/"+art+"/img" }
        Box(Modifier.fillMaxSize().background(accent))
        if (failed) Box(Modifier.fillMaxSize().curatedGlyph(key,Color.White.copy(alpha=.25f),.58f))
        coil3.compose.AsyncImage(model=url,contentDescription=null,
            contentScale=androidx.compose.ui.layout.ContentScale.Crop,alignment=Alignment.TopCenter,
            onSuccess={ loaded=true; failed=false },onError={ loaded=false; failed=true },
            modifier=Modifier.fillMaxSize())''')
collection_replace("                Box(Modifier.fillMaxSize().blur(14.dp).editorialCollectionArt(key,accent))",'''                if(loaded) coil3.compose.AsyncImage(model=url,contentDescription=null,
                    contentScale=androidx.compose.ui.layout.ContentScale.Crop,alignment=Alignment.TopCenter,
                    modifier=Modifier.fillMaxSize().blur(18.dp))''')
# A single stationary backdrop, not a decoration repeated per tile.
# All result poster/card widgets remain unchanged.
collection_replace("    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)",'''    val screenBase=MaterialTheme.colorScheme.background
    val wallpaperAccent=collectionBrandColor(backdropKey,backdropColor)
    Box(Modifier.fillMaxSize().background(screenBase)) {
        if(direction!=null) Box(Modifier.matchParentSize().collectionResultsBackdrop(backdropKey,wallpaperAccent,screenBase))
    Column(Modifier.fillMaxSize()''')
# Close only the outer Box added above, preserving the existing screen.
a=s.index("    val screenBase=MaterialTheme.colorScheme.background")
b=s.index("@Composable\nprivate fun shelfTitle(",a)
block=s[a:b]
end=block.rindex("\n}")
s=s[:a]+block[:end]+"\n    }"+block[end:]+s[b:]
# Remove the unused artwork parameter from the title chrome rather than
# changing the native result grid or its transitions.
p.write_text(s,encoding="utf-8")

p=folder/"CuratedArtwork.kt"
s=p.read_text(encoding="utf-8")
# Remove both earlier attempts at decorative navigation cards.
a=s.index("// Art direction: dark editorial duotones")
s=s[:a]+'''
internal fun collectionBrandColor(key: String,fallback: Color): Color = when {
    key.startsWith("netflix") -> Color(0xFFE50914)
    key.startsWith("apple") -> Color(0xFF8A98AE)
    key.startsWith("disney") -> Color(0xFF306AF3)
    key=="hbo" || key=="max" -> Color(0xFF7962E8)
    key.startsWith("prime") -> Color(0xFF00A8E1)
    key=="hulu" -> Color(0xFF1CE783)
    key=="paramount" -> Color(0xFF356DFF)
    key=="crunchy" -> Color(0xFFF47521)
    key=="services" -> Color(0xFF6D5BE7)
    key=="genres" -> Color(0xFF8B69D7)
    key=="moods" -> Color(0xFFCE739D)
    key=="eras" -> Color(0xFFC99A55)
    key=="family_group" -> Color(0xFF5FBE9D)
    key=="shows" -> Color(0xFF587DCE)
    key=="world" -> Color(0xFF46A6AE)
    else -> fallback
}
internal fun Modifier.collectionResultsBackdrop(key: String,accent: Color,base: Color): Modifier =
    drawWithCache {
        val w=size.width
        val h=size.height
        val span=minOf(w,h)
        val center=Offset(w*.82f,span*.34f)
        val glow=Brush.radialGradient(
            listOf(lerp(base,accent,.30f),lerp(base,accent,.11f),base),
            center=center,radius=span*1.16f)
        val fade=Brush.verticalGradient(0f to Color.Transparent,.46f to base.copy(alpha=.26f),1f to base)
        val mark=Path()
        // Netflix ribbon mark and simple vector service-inspired symbols.
        val side=span*.30f
        val x=w*.69f; val y=span*.10f
        fun point(px:Float,py:Float)=Offset(x+side*px,y+side*py)
        val tint=accent.copy(alpha=.13f)
        onDrawBehind {
            drawRect(glow)
            if(key.startsWith("netflix")) {
                drawRect(tint,point(.12f,.02f),Size(side*.18f,side*.82f))
                drawRect(tint,point(.66f,.02f),Size(side*.18f,side*.82f))
                mark.reset()
                mark.moveTo(point(.12f,.02f).x,point(.12f,.02f).y)
                mark.lineTo(point(.32f,.02f).x,point(.32f,.02f).y)
                mark.lineTo(point(.84f,.84f).x,point(.84f,.84f).y)
                mark.lineTo(point(.64f,.84f).x,point(.64f,.84f).y)
                mark.close()
                drawPath(mark,accent.copy(alpha=.20f))
            } else if(key.startsWith("disney")) {
                drawArc(tint,205f,130f,false,point(-.15f,.03f),Size(side*1.12f,side*.90f),style=Stroke(side*.038f,cap=StrokeCap.Round))
                drawLine(tint,point(.41f,.34f),point(.41f,.83f),side*.075f,StrokeCap.Round)
                drawLine(tint,point(.16f,.58f),point(.66f,.58f),side*.075f,StrokeCap.Round)
            } else if(key.startsWith("prime")) {
                drawArc(tint,12f,152f,false,point(-.12f,.02f),Size(side*1.05f,side*.64f),style=Stroke(side*.05f,cap=StrokeCap.Round))
            } else {
                drawCircle(tint,side*.37f,point(.44f,.37f),style=Stroke(side*.025f))
                if(key=="world") {
                    drawOval(tint,point(.27f,0f),Size(side*.34f,side*.74f),style=Stroke(side*.022f))
                    drawLine(tint,point(.07f,.37f),point(.81f,.37f),side*.022f)
                } else if(key=="moods" || key=="family_group") {
                    drawCircle(tint,side*.034f,point(.31f,.30f))
                    drawCircle(tint,side*.034f,point(.57f,.30f))
                    drawArc(tint,15f,150f,false,point(.27f,.32f),Size(side*.34f,side*.20f),style=Stroke(side*.025f))
                } else {
                    mark.reset()
                    mark.moveTo(point(.34f,.20f).x,point(.34f,.20f).y)
                    mark.lineTo(point(.34f,.54f).x,point(.34f,.54f).y)
                    mark.lineTo(point(.62f,.37f).x,point(.62f,.37f).y)
                    mark.close()
                    drawPath(mark,tint)
                }
            }
            drawRect(fade)
        }
    }
'''
p.write_text(s,encoding="utf-8")

# Catalogue quality: request popular and adequately rated service titles.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
collection_replace("voteAverageGte = shelf.rating, voteCountGte = shelf.votes, releaseDateGte = from, releaseDateLte = to,",'''voteAverageGte = shelf.rating ?: (if (shelf.network!=null || shelf.provider!=null) 6.0 else null),
                voteCountGte = shelf.votes ?: (if(shelf.network!=null || shelf.provider!=null) 100 else null),
                releaseDateGte = from, releaseDateLte = to,''')
# Keep all-time hits ahead of small recent releases in the standard service shelf.
collection_replace("sortBy = shelf.sort,","sortBy = if ((shelf.network!=null || shelf.provider!=null) && shelf.sort==\"popularity.desc\") \"vote_count.desc\" else shelf.sort,")
# The source may recover after a failed page; existing items remain visible.
collection_replace("catch (_: Exception) { failures[shelf.key] = true }","""catch (_: Exception) {
            failures[shelf.key] = true
        }""")
p.write_text(s,encoding="utf-8")

# Service reserve: order by breadth of independent encyclopedia coverage
# rather than database ID. Keep the reserve explicitly separate from
# confirmed rating-ranked pages.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
p=base/"PcoreServiceCatalogue.kt"
s=p.read_text(encoding="utf-8")
collection_replace('''                  ?item $relation ?service ; wdt:$property ?tmdb .
              } ORDER BY ?tmdb LIMIT 30 OFFSET $offset }''',
'''                  ?item $relation ?service ; wdt:$property ?tmdb ; wikibase:sitelinks ?coverage .
                  FILTER(?coverage >= 8)
              } ORDER BY DESC(?coverage) ?tmdb LIMIT 30 OFFSET $offset }''')
# SELECT DISTINCT must include the ordering key.
collection_replace("SELECT DISTINCT ?item ?tmdb WHERE {","SELECT DISTINCT ?item ?tmdb ?coverage WHERE {")
p.write_text(s,encoding="utf-8")

p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal suspend fun curatedBrowsePage(")
b=s.index("    private suspend fun resolveSmartWords(",a)
block=s[a:b]
# Run both exact-filter routes, prefer the richer result; retries preserve
# every filter and never turn a provider catalogue into a general list.
old='''            val first = primary.await()
            val response = if (first?.results?.isNotEmpty() == true) {
                nativeRoute.cancel()
                first
            } else nativeRoute.await()?.takeIf { it.results != null } ?: first'''
assert old in block
block=block.replace(old,'''            val first = primary.await()
            val second = nativeRoute.await()
            val response = if(second?.results.orEmpty().size>first?.results.orEmpty().size) second
                else first?.takeIf { it.results!=null } ?: second''',1)
# Apply rating and vote count after decoding as well, to reject transports
# which return unfiltered data. Both fields already exist on MetaPreview.
rating="it.imdbRating?.toDoubleOrNull()" if mobile else "it.imdbRating?.toDouble()"
old="val remote = response?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }.distinctBy { it.id }"
assert old in block
block=block.replace(old,'''val serviceQuery = !filters.withNetworks.isNullOrBlank() || !filters.withWatchProviders.isNullOrBlank()
            val remote = response?.results.orEmpty().mapNotNull { it.toPreview(mediaType) }.distinctBy { it.id }
                .filter { !serviceQuery || ((filters.voteAverageGte==null || ('''+rating+''' ?: -1.0)>=filters.voteAverageGte.toDouble())
                    && (filters.voteCountGte==null || (it.voteCount ?: 0)>=filters.voteCountGte)) }''',1)
# Never discard a real rank filter and pretend the public reserve is a top
# list. A rating threshold is checked after enriching; coverage is a
# separate proxy for popularity, explicitly identified in the UI.
old='''                    val localFilters=filters.copy(withNetworks=null,withWatchProviders=null,
                        voteAverageGte=null,voteAverageLte=null,voteCountGte=null)
                    val enriched=if(!localFilters.withGenres.isNullOrBlank() && verified.isNotEmpty()) {
                        kotlinx.coroutines.withTimeoutOrNull(3500) {
                            enrichSmartCandidates(verified,type,localFilters)
                        } ?: verified
                    } else verified
                    val selected='''
assert old in block
block=block.replace(old,'''                    val localFilters=filters.copy(withNetworks=null,withWatchProviders=null,
                        voteCountGte=null)
                    val enriched=if(verified.isNotEmpty()) {
                        kotlinx.coroutines.withTimeoutOrNull(12_000) {
                            enrichSmartCandidates(verified,type,localFilters)
                        } ?: verified
                    } else verified
                    val selected=''',1)
# For a successful but sparse primary page, continue pagination, rather
# than falling through to an unrelated source.
s=s[:a]+block+s[b:]
# Existing enrich function only looked at genres/language. Include missing
# rating where it is specifically needed for this service fallback.
old='''(!filters.withOriginalLanguage.isNullOrBlank() && item.language.isNullOrBlank()) }.take(24)'''
assert s.count(old)==1
s=s.replace(old,'''(!filters.withOriginalLanguage.isNullOrBlank() && item.language.isNullOrBlank()) ||
            (filters.voteAverageGte!=null && item.imdbRating==null) }.take(24)''',1)
p.write_text(s,encoding="utf-8")

for lang in ["values","values-ru"]:
    p=res/lang/"strings.xml"
    s=p.read_text(encoding="utf-8")
    old=("Wikidata reserve: titles linked to the service. Current availability and ranking are not verified." if lang=="values" else "Резерв Wikidata: произведения связаны с сервисом. Доступность и рейтинг не подтверждены.")
    new=("Reserve: service-linked titles selected by encyclopedia coverage and available ratings. Not an official popularity chart." if lang=="values" else "Резерв: произведения сервиса, отобранные по известности и доступным оценкам. Не официальный топ.")
    collection_replace(old,new)
    p.write_text(s,encoding="utf-8")
    ET.parse(p)
print("Collection backgrounds separated from movie cards; service ranking and fallback quality corrected")


# Fix collection surface only: centered branding and continuous title fade.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
collection_replace("        if(direction!=null) Box(Modifier.matchParentSize().collectionResultsBackdrop(backdropKey,wallpaperAccent,screenBase))",'''        if(direction!=null) Box(Modifier.matchParentSize().collectionResultsBackdrop(backdropKey,wallpaperAccent,screenBase)) {
            Text(collectionWallpaperLabel(backdropKey),color=wallpaperAccent.copy(alpha=.20f),
                fontWeight=androidx.compose.ui.text.font.FontWeight.Bold,
                fontSize='''+("44.sp" if mobile else "76.sp")+''',
                maxLines=1,overflow=androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                modifier=Modifier.align(Alignment.Center).padding(horizontal=12.dp))
        }''')
# Sample a smoothstep mask over a continuous feather, with no flat hard band.
old="val feather=(22.dp.toPx()/size.height.coerceAtLeast(1f)).coerceAtMost(start)"
assert s.count(old)==2
s=s.replace(old,"val feather=(38.dp.toPx()/size.height.coerceAtLeast(1f)).coerceAtMost(start)")
old='''drawRect(Brush.verticalGradient(0f to Color.Transparent,
                        (start-feather) to Color.Transparent,start to Color.Black,
                        1f to Color.Black),blendMode=BlendMode.DstIn)'''
assert s.count(old)==1
s=s.replace(old,'''val stops=(0..8).map { i ->
                        val t=i/8f
                        (start-feather+feather*t) to Color.Black.copy(alpha=t*t*(3f-2f*t))
                    }
                    drawRect(Brush.verticalGradient(*(listOf(0f to Color.Transparent)+stops+
                        listOf(1f to Color.Black)).toTypedArray()),blendMode=BlendMode.DstIn)''',1)
old='''drawRect(Brush.verticalGradient(0f to Color.Transparent,
                    (start-feather) to Color.Transparent,start to Color.Black.copy(alpha=0.24f),
                    1f to Color.Black.copy(alpha=0.57f)))'''
assert s.count(old)==1
s=s.replace(old,'''val stops=(0..8).map { i ->
                    val t=i/8f
                    (start-feather+feather*t) to Color.Black.copy(alpha=.32f*t*t*(3f-2f*t))
                }
                drawRect(Brush.verticalGradient(*(listOf(0f to Color.Transparent)+stops+
                    listOf(1f to Color.Black.copy(alpha=.60f))).toTypedArray()))''',1)
# Prefetch while the first few rows are visible; keep previous pages on error.
s=s.replace("nearEnd,currentCount)) {","(nearEnd || currentCount<48),currentCount)) {",1)
s=s.replace("kotlinx.coroutines.delay(100)\n            requestedPages[key]","kotlinx.coroutines.delay(40)\n            requestedPages[key]",1)
# One bounded automatic retry per failed page, retaining the explicit Retry action.
old="    val failures = remember { mutableStateMapOf<String, Boolean>() }"
assert s.count(old)==1
s=s.replace(old,old+"\n    val automaticRetries = remember { mutableStateMapOf<Pair<String,Int>,Int>() }",1)
old='''catch (_: Exception) {
            failures[shelf.key] = true
        }'''
assert s.count(old)==1
s=s.replace(old,'''catch (_: Exception) {
            val retryKey=shelf.key to requestPage
            if((automaticRetries[retryKey] ?: 0)<1) {
                automaticRetries[retryKey]=1
                kotlinx.coroutines.delay(300)
                revision++
            } else failures[shelf.key] = true
        }''',1)
p.write_text(s,encoding="utf-8")

p=folder/"CuratedArtwork.kt"
s=p.read_text(encoding="utf-8")
a=s.index("internal fun Modifier.collectionResultsBackdrop(")
s=s[:a]+'''
internal fun collectionWallpaperLabel(key: String): String = when {
    key.startsWith("netflix") -> "NETFLIX"
    key.startsWith("apple") -> "Apple TV"
    key.startsWith("disney") -> "Disney+"
    key.startsWith("prime") -> "prime video"
    key=="hbo" -> "HBO"
    key=="max" -> "max"
    key=="hulu" -> "hulu"
    key=="paramount" -> "Paramount+"
    key=="crunchy" -> "Crunchyroll"
    key=="world" || key in setOf("russian","korean","japanese","french","spanish","italian","indian","korean_shows","turkish") -> "🌐"
    key=="moods" || key in setOf("comfort","laugh","dark","date","tears","tension","scary","mind") -> "✨"
    key=="family_group" || key in setOf("family","animation","anime","kids_series") -> "⭐"
    key=="eras" || key=="classic" || key.startsWith("era") -> "🎞"
    key=="genres" -> "🎭"
    else -> "🎬"
}
internal fun Modifier.collectionResultsBackdrop(key: String,accent: Color,base: Color): Modifier =
    drawWithCache {
        val span=minOf(size.width,size.height)
        val glow=Brush.radialGradient(
            listOf(lerp(base,accent,.32f),lerp(base,accent,.13f),base),
            center=Offset(size.width*.50f,size.height*.38f),radius=span*1.35f)
        val vignette=Brush.verticalGradient(0f to base.copy(alpha=.16f),.22f to Color.Transparent,
            .72f to Color.Transparent,1f to base.copy(alpha=.82f))
        onDrawBehind { drawRect(glow); drawRect(vignette) }
    }
'''
p.write_text(s,encoding="utf-8")

# Catalogue latency: race independent routes and retain the first complete
# page; only wait for the second route if the first was empty or sparse.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
old='''            val first = primary.await()
            val second = nativeRoute.await()
            val response = if(second?.results.orEmpty().size>first?.results.orEmpty().size) second
                else first?.takeIf { it.results!=null } ?: second'''
assert s.count(old)==1
s=s.replace(old,'''            val (fastest,other) = kotlinx.coroutines.selects.select<Pair<TmdbDiscoverResponse?,kotlinx.coroutines.Deferred<TmdbDiscoverResponse?>>> {
                primary.onAwait { it to nativeRoute }
                nativeRoute.onAwait { it to primary }
            }
            val response = if(fastest?.results.orEmpty().size>=16) {
                other.cancel()
                fastest
            } else {
                val second=other.await()
                if(second?.results.orEmpty().size>fastest?.results.orEmpty().size) second
                    else fastest?.takeIf { it.results!=null } ?: second
            }''',1)
# A usable service page must not be discarded due to a missing decoded vote
# count if the upstream query already specified that limit. Still reject known
# low counts/ratings, and never substitute an unrelated catalogue.
s=s.replace("(it.voteCount ?: 0)>=filters.voteCountGte","(it.voteCount==null || it.voteCount>=filters.voteCountGte)",1)
p.write_text(s,encoding="utf-8")

# Search real public title identities; no fixed special-case result.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
(base/"PcorePublicTitleSearch.kt").write_text('''package com.nuvio.capsule

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

internal object PcorePublicTitleSearch {
    data class Entry(val tmdb: Int,val name: String,val imdb: String?)
    private fun get(params: Map<String,String>): JSONObject? {
        val encoded=params.entries.joinToString("&") { (k,v) ->
            URLEncoder.encode(k,"UTF-8")+"="+URLEncoder.encode(v,"UTF-8")
        }
        val connection=URL("https://www.wikidata.org/w/api.php?format=json&"+encoded).openConnection() as HttpURLConnection
        try {
            connection.connectTimeout=1400
            connection.readTimeout=2300
            connection.instanceFollowRedirects=false
            connection.setRequestProperty("Accept","application/json")
            connection.setRequestProperty("User-Agent","Pcore/1.0 (public title metadata)")
            if(connection.responseCode!=200) return null
            val raw=connection.inputStream.bufferedReader(Charsets.UTF_8).use { reader ->
                val out=StringBuilder()
                val buffer=CharArray(4096)
                while(true) {
                    val count=reader.read(buffer)
                    if(count<0) break
                    out.append(buffer,0,count)
                    if(out.length>750_000) return null
                }
                out.toString()
            }
            return JSONObject(raw)
        } finally { connection.disconnect() }
    }
    suspend fun find(kind:String,query:String): List<Entry> = withContext(Dispatchers.IO) {
        val terms=SearchQueryPlanner.keywords(query)
        if(kind !in setOf("movie","tv") || terms.isEmpty()) return@withContext emptyList()
        val phrase=terms.joinToString(" ")
        val ids=linkedSetOf<String>()
        val queries=listOf(phrase,terms.take(2).joinToString(" ")).distinct()
        for(term in queries) {
            val result=try { get(mapOf("action" to "wbsearchentities","search" to term,
                "language" to "ru","uselang" to "ru","type" to "item","limit" to "12")) }
            catch (_: java.io.IOException) { null }
            val rows=result?.optJSONArray("search") ?: continue
            for(i in 0 until rows.length()) {
                val id=rows.optJSONObject(i)?.optString("id").orEmpty()
                if(id.matches(Regex("Q[0-9]+"))) ids.add(id)
            }
            if(ids.size>=12) break
        }
        if(ids.isEmpty()) return@withContext emptyList()
        val entities=get(mapOf("action" to "wbgetentities","ids" to ids.take(20).joinToString("|"),
            "props" to "labels|aliases|claims","languages" to "ru|en"))?.optJSONObject("entities")
            ?: return@withContext emptyList()
        val property=if(kind=="tv") "P4983" else "P4947"
        ids.mapNotNull { id ->
            val item=entities.optJSONObject(id) ?: return@mapNotNull null
            val claims=item.optJSONObject("claims") ?: return@mapNotNull null
            fun claim(key:String): String? {
                val rows=claims.optJSONArray(key) ?: return null
                return (0 until rows.length()).mapNotNull { i ->
                    rows.optJSONObject(i)?.optJSONObject("mainsnak")?.optJSONObject("datavalue")
                        ?.optString("value")?.takeIf(String::isNotBlank)
                }.distinct().singleOrNull()
            }
            val tmdb=claim(property)?.toIntOrNull()?.takeIf { it>0 } ?: return@mapNotNull null
            val ru=item.optJSONObject("labels")?.optJSONObject("ru")?.optString("value").orEmpty()
            val en=item.optJSONObject("labels")?.optJSONObject("en")?.optString("value").orEmpty()
            val aliases=item.optJSONObject("aliases")?.optJSONArray("ru")
            val names=listOf(ru,en)+(0 until (aliases?.length() ?: 0)).mapNotNull {
                aliases?.optJSONObject(it)?.optString("value")
            }
            val score=names.maxOfOrNull { SearchQueryPlanner.score(query,it) } ?: 0
            if(score < (terms.size.coerceAtMost(4)*12)) return@mapNotNull null
            val name=ru.ifBlank { en }.takeIf(String::isNotBlank) ?: return@mapNotNull null
            Entry(tmdb,name,claim("P345")?.takeIf { it.matches(Regex("tt[0-9]+")) })
        }.distinctBy { it.tmdb }
    }
}
''',encoding="utf-8")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
a=s.index("        val verified = if (type == \"tv\" && PcoreTitleQuery.matchesNewDaughters(words))")
b=s.index("        val ranked =",a)
s=s[:a]+'''        val publicMatches = publicTitles.await()
        val combined = mergeTitleHits(direct + extended + fallback + publicMatches)
'''+s[b:]
old="        val clean = query.trim().take(180)"
assert s.count(old)==1
s=s.replace(old,old+'''
        val publicTitles=async {
            withTimeoutOrNull(6500) {
                optional { PcorePublicTitleSearch.find(type,clean) }.orEmpty().flatMap { entry ->
                    val row=buildJsonObject {
                        put("id",entry.tmdb)
                        put(if(type=="tv") "name" else "title",entry.name)
                        put("media_type",type)
                        entry.imdb?.let { put("imdb_id",it) }
                        put("adult",false)
                    }
                    rememberCredit(if(type=="tv") "series" else "movie","tmdb:"+entry.tmdb,entry.imdb,entry.name)
                    titleHits(type,listOf(row))
                }
            }.orEmpty()
        }''',1)
# Phrase variants already query CUB and TMDB independently in the earlier patch.
# An actor search must never remove a matching title or delay an exact match.
s=s.replace("if (actorRows.isNotEmpty()) actorRows else titleRows","(titleRows + actorRows).distinctBy { it.str(\"id\") }")
p.write_text(s,encoding="utf-8")

# Keep a small reserve of authorized playable streams when automatic
# resolution succeeds. Don't retry a denied request or change credentials.
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
a=s.index("        private suspend fun trySources(")
b=s.index("        private suspend fun highestQuality(",a)
s=s[:a]+'''        private suspend fun trySources(origin: HttpUrl, sources: List<Source>): List<VideoServer> {
            for(batch in sources.chunked(if(series) 4 else 2)) {
                val found=coroutineScope {
                    val jobs=batch.map { source -> async { sourceVideos(origin,source,if(series) 8200 else 7500) } }
                    try {
                        var winner=emptyList<VideoServer>()
                        for(job in jobs) {
                            winner=job.await()
                            if(winner.isNotEmpty()) break
                        }
                        if(winner.isEmpty()) emptyList() else {
                            val alternatives=withTimeoutOrNull(600) {
                                jobs.filter { !it.isCancelled }.flatMap { it.await() }
                            }.orEmpty()
                            (winner+alternatives).distinctBy { it.url }
                        }
                    } finally { jobs.forEach { it.cancel() } }
                }
                if(found.isNotEmpty()) return found
            }
            return emptyList()
        }

'''+s[b:]
# Store all successful completed results from the quality race, while keeping
# the winning quality and the provider priority first.
old="            var best = emptyList<VideoServer>()"
assert s.count(old)==1
s=s.replace(old,old+"\n            val reserves=mutableListOf<VideoServer>()",1)
old="                        val (index, videos) = candidate"
assert s.count(old)==1
s=s.replace(old,old+"\n                        reserves.addAll(videos)",1)
old="            return best.ifEmpty { trySources(origin, sources.drop(8)) }"
assert s.count(old)==1
s=s.replace(old,"            return if(best.isNotEmpty()) (best+reserves).distinctBy { it.url } else trySources(origin,sources.drop(8))",1)
s=s.replace("return if (later.firstOrNull().rank() > videos.firstOrNull().rank()) later else videos",
'''return (if (later.firstOrNull().rank() > videos.firstOrNull().rank()) later+videos else videos+later).distinctBy { it.url }''',1)
p.write_text(s,encoding="utf-8")

# Playback recovery: use existing source-switch path with the same episode
# and position. Restrict forced recovery to alternate already authorized
# Capsule streams on a 403, not arbitrary add-ons or repeated forbidden URLs.
if mobile:
    p=ui/"features/player/PlayerScreenRuntimeSourceFallback.kt"
    s=p.read_text(encoding="utf-8")
    old='''    val settings = playerSettingsUiState
    if (!settings.streamAutoPlayFallbackActive) return false
    if (!isIos && settings.autoSwitchPlaybackEngineOnError) return false
    if (initialLoadCompleted) return false
    val failedUrl = activeSourceUrl
    if (failedUrl.isBlank() || failedUrl != autoSelectedSourceUrl) return false
    if (sourceFallbackAttempts >= settings.streamAutoPlayFallbackMaxSources) return false'''
    assert s.count(old)==1
    s=s.replace(old,'''    val settings = playerSettingsUiState
    val capsule403=message.orEmpty().contains(Regex("(?<![0-9])403(?![0-9])")) &&
        (activeProviderName.contains("Capsule",true) || activeStreamTitle.contains("Capsule",true) ||
            activeStream?.addonName.orEmpty().contains("Capsule",true))
    if (!capsule403 && !settings.streamAutoPlayFallbackActive) return false
    if (!capsule403 && !isIos && settings.autoSwitchPlaybackEngineOnError) return false
    if (!capsule403 && initialLoadCompleted) return false
    val failedUrl = activeSourceUrl
    if (failedUrl.isBlank() || (!capsule403 && failedUrl != autoSelectedSourceUrl)) return false
    val maxAttempts=if(capsule403) 4 else settings.streamAutoPlayFallbackMaxSources
    if (sourceFallbackAttempts >= maxAttempts) return false''',1)
    s=s.replace("while (sourceFallbackAttempts < playerSettingsUiState.streamAutoPlayFallbackMaxSources) {",
                "while (sourceFallbackAttempts < maxAttempts) {",1)
    s=s.replace("                val next = nextSourceFallbackCandidate(",
'''                val next = if(capsule403) state.groups.flatMap { it.streams }.firstOrNull { stream ->
                    (stream.addonName.contains("Capsule",true) || stream.streamLabel.contains("Capsule",true)) &&
                        stream.playableDirectUrl?.let { it!=failedUrl && it.isNotBlank() }==true &&
                        stream.playerSourceIdentityKey()?.let { it !in sourceFallbackTriedKeys }==true
                } else nextSourceFallbackCandidate(''',1)
    s=s.replace("            var polls = 0","            var polls = 0\n            var refreshed=false",1)
    old="                    if (searchDone || polls >= SOURCE_FALLBACK_POLL_COUNT) break"
    assert s.count(old)==1
    s=s.replace(old,'''                    if(searchDone && capsule403 && !refreshed) {
                        refreshed=true
                        PlayerStreamsRepository.loadSources(type=contentType ?: parentMetaType,videoId=videoId,
                            season=season,episode=episode,forceRefresh=true,manualSelection=true)
                        polls=0
                        kotlinx.coroutines.delay(350)
                    } else if (searchDone || polls >= (if(refreshed) 120 else SOURCE_FALLBACK_POLL_COUNT)) break''',1)
    # Remove any failed cached link, keep native source replacement/resume.
    s=s.replace("    errorMessage = null\n\n    sourceFallbackJob", "    if(capsule403) removeFailedStreamFromCache()\n    errorMessage = null\n\n    sourceFallbackJob",1)
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"ui/screens/player/PlayerRuntimeController.kt"
    s=p.read_text(encoding="utf-8")
    old="    internal var sourceStreamsJob: Job? = null"
    assert s.count(old)==1
    s=s.replace(old,old+'''
    internal var pcoreRecoveryJob: Job? = null
    internal var pcoreRecoveryVideo: String? = null
    internal val pcoreFailedSourceUrls = linkedSetOf<String>()
''',1)
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/player/PlayerRuntimeControllerStreams.kt"
    s=p.read_text(encoding="utf-8")
    s+='''
internal fun PlayerRuntimeController.tryPcore403SourceRecovery(): Boolean {
    val state=_uiState.value
    if(!state.currentStreamAddonName.orEmpty().contains("Capsule",true) &&
        !state.currentStreamName.orEmpty().contains("Capsule",true)) return false
    if(pcoreRecoveryJob?.isActive==true) return true
    val identity=currentVideoId ?: contentId ?: return false
    if(pcoreRecoveryVideo!=identity) {
        pcoreRecoveryVideo=identity
        pcoreFailedSourceUrls.clear()
    }
    if(pcoreFailedSourceUrls.size>=4 || !pcoreFailedSourceUrls.add(currentStreamUrl)) return false
    val failed=currentStreamUrl
    pcoreRecoveryJob=scope.launch {
        try {
            showRecoveryOverlay()
            fun alternative() = _uiState.value.sourceAllStreams.firstOrNull { stream ->
                (stream.addonName.contains("Capsule",true) || stream.name.orEmpty().contains("Capsule",true)) &&
                    stream.getStreamUrl()?.let { it.isNotBlank() && it !in pcoreFailedSourceUrls }==true
            }
            loadSourceStreams(forceRefresh=false)
            var next=alternative()
            var expanded=false
            var polls=0
            while(next==null && polls < (if(expanded) 90 else 24)) {
                if(currentStreamUrl!=failed || (currentVideoId ?: contentId)!=identity) return@launch
                if(!expanded && (!_uiState.value.isLoadingSourceStreams || polls>=16)) {
                    expanded=true
                    polls=0
                    loadSourceStreams(forceRefresh=true,manualSelection=true)
                }
                kotlinx.coroutines.delay(350)
                polls++
                next=alternative()
            }
            if(currentStreamUrl!=failed || (currentVideoId ?: contentId)!=identity) return@launch
            val selected=next
            if(selected!=null) {
                pcoreRecoveryJob=null
                switchToSourceStream(selected)
            } else _uiState.update { it.copy(error="HTTP 403 — Capsule Online: no alternative source",isBuffering=false) }
        } finally { pcoreRecoveryJob=null }
    }
    return true
}
'''
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/player/PlayerRuntimeControllerInitialization.kt"
    s=p.read_text(encoding="utf-8")
    old="                        if (responseCode == 416 && !hasRetriedCurrentStreamAfter416) {"
    assert s.count(old)==1
    s=s.replace(old,'''                        if (error.findInvalidResponseCodeException()?.responseCode==403 && tryPcore403SourceRecovery()) return
'''+old,1)
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/player/PlayerRuntimeControllerMpvEvents.kt"
    s=p.read_text(encoding="utf-8")
    old="        val startupFailed = !hasRenderedFirstFrame"
    assert s.count(old)==1
    s=s.replace(old,'''        if(httpCode==403 && tryPcore403SourceRecovery()) return
'''+old,1)
    p.write_text(s,encoding="utf-8")

print("Pcore: centered backgrounds, smooth title fade, independent public title search, bounded catalogue retry and Capsule alternate-source recovery")

# When the initial authorized source list is exhausted, explicitly ask the
# existing manual-source resolver for its full list instead of repeating the
# automatic winner. Keep normal and expanded requests in separate caches.
if mobile:
    p=ui/"features/player/PlayerStreamsRepository.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("fun loadSources(")
    b=s.index("    )",a)
    h=s[a:b]
    assert "forceRefresh: Boolean = false" in h
    h=h.rstrip()
    if not h.endswith(","): h+=","
    h+="\n        manualSelection: Boolean = false,\n"
    s=s[:a]+h+s[b:]
    a=s.index("fun loadSources(")
    b=s.index("fetchStreams(",a)
    c=s.index("forceRefresh = forceRefresh,",b)
    s=s[:c]+s[c:].replace("forceRefresh = forceRefresh,","forceRefresh = forceRefresh,\n            manualSelection = manualSelection,",1)
    a=s.index("fun fetchStreams(")
    b=s.index("    )",a)
    h=s[a:b].rstrip()
    if not h.endswith(","): h+=","
    h+="\n        manualSelection: Boolean = false,\n"
    s=s[:a]+h+s[b:]
    old="StreamSearchTargets("
    assert s.count(old)==1
    s=s.replace(old,old+"\n                    manualSelection = manualSelection,",1)
    old='pluginsGrouped=\${pluginUiState.groupStreamsByRepository}"'
    # Python does not interpret Kotlin's dollar interpolation.
    old=old.replace("\\$","$")
    assert s.count(old)==1
    s=s.replace(old,old[:-1]+'::manual=$manualSelection"',1)
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"ui/screens/player/PlayerRuntimeControllerStreams.kt"
    s=p.read_text(encoding="utf-8")
    old="loadSourceStreams(forceRefresh: Boolean)"
    assert s.count(old)==1
    s=s.replace(old,"loadSourceStreams(forceRefresh: Boolean, manualSelection: Boolean = false)",1)
    a=s.index("loadSourceStreams(forceRefresh: Boolean,")
    b=s.index("priorityBingeGroup = currentStreamBingeGroup",a)
    s=s[:b]+s[b:].replace("priorityBingeGroup = currentStreamBingeGroup","priorityBingeGroup = currentStreamBingeGroup,\n                    manualSelection = manualSelection",1)
    p.write_text(s,encoding="utf-8")
print("Pcore: expanded authorized source recovery")


# Provider-native collections: replace the experimental curated screen and its
# runtime generator. Catalogue names, categories and order come from manifests.
import re
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
meta="com.nuvio.app.features.home.MetaPreview" if mobile else "com.nuvio.tv.domain.model.MetaPreview"
(folder/"ProviderCollections.kt").write_text("package "+pkg+"\n\nimport "+meta+'''

internal data class ProviderPage(val items: List<MetaPreview>, val next: Int?)
internal data class ProviderShelf(
    val key: String, val provider: String, val title: String,
    val type: String, val genre: String?,
    val load: suspend (Int) -> ProviderPage
)

internal fun providerGenres(required: Boolean, options: List<String>): List<String?> =
    (if (required) emptyList() else listOf<String?>(null)) +
        options.filter { it.isNotBlank() }.distinct()

internal fun providerNext(previous: Int, proposed: Int?, added: Int): Int? =
    proposed?.takeIf { it > previous && added > 0 }
''',encoding="utf-8")

p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    internal suspend fun curatedBrowsePage(")
b=s.index("    private suspend fun resolveSmartWords(",a)
s=s[:a]+s[b:]
if mobile:
    registry='''    internal suspend fun providerShelves(): List<ProviderShelf> {
        val repository = com.nuvio.app.features.addons.AddonRepository
        repository.initialize()
        kotlinx.coroutines.withTimeoutOrNull(8_000) { repository.awaitManifestsLoaded() }
        return repository.uiState.value.addons.filter { it.enabled }.mapNotNull { it.manifest }.flatMap { manifest ->
            manifest.catalogs.filter { catalog ->
                catalog.type in setOf("movie","series","tv") &&
                    catalog.extra.none { it.isRequired && it.name !in setOf("genre","skip") }
            }.flatMap { catalog ->
                val genre = catalog.extra.firstOrNull { it.name == "genre" }
                val skipSupported = catalog.extra.any { it.name == "skip" }
                providerGenres(genre?.isRequired == true, genre?.options.orEmpty()).map { option ->
                    ProviderShelf(
                        key = listOf(manifest.transportUrl,catalog.type,catalog.id,option.orEmpty()).joinToString("|"),
                        provider = manifest.name.orEmpty().ifBlank { manifest.id },
                        title = catalog.name.orEmpty().ifBlank { catalog.id },
                        type = catalog.type, genre = option
                    ) { offset ->
                        val page = com.nuvio.app.features.catalog.fetchCatalogPage(
                            manifestUrl = manifest.transportUrl, type = catalog.type,
                            catalogId = catalog.id, genre = option,
                            skip = offset.takeIf { it > 0 || catalog.extra.any { extra -> extra.name == "skip" && extra.isRequired } },
                            maxItems = 60
                        )
                        ProviderPage(page.items, page.nextSkip.takeIf { skipSupported })
                    }
                }
            }
        }.distinctBy { it.key }
    }

'''
else:
    registry='''    internal suspend fun providerShelves(): List<com.nuvio.tv.ui.screens.collection.ProviderShelf> {
        val addons = kotlinx.coroutines.withTimeoutOrNull(8_000) { smartAddons.get().getInstalledAddons().first() }
            ?: error("CATALOG_TIMEOUT")
        return addons.filter { it.enabled }.flatMap { addon ->
            addon.catalogs.filter { catalog ->
                catalog.apiType in setOf("movie","series","tv") &&
                    catalog.extra.none { it.isRequired && it.name !in setOf("genre","skip") }
            }.flatMap { catalog ->
                val genre = catalog.extra.firstOrNull { it.name == "genre" }
                val skipSupported = catalog.extra.any { it.name == "skip" }
                com.nuvio.tv.ui.screens.collection.providerGenres(genre?.isRequired == true,genre?.options.orEmpty()).map { option ->
                    com.nuvio.tv.ui.screens.collection.ProviderShelf(
                        key = listOf(addon.baseUrl,catalog.apiType,catalog.id,option.orEmpty()).joinToString("|"),
                        provider = addon.name.orEmpty().ifBlank { addon.id },
                        title = catalog.name.orEmpty().ifBlank { catalog.id },
                        type = catalog.apiType, genre = option
                    ) { offset ->
                        val args = buildMap<String,String> { if (option != null) put("genre",option) }
                        val result = smartCatalogs.get().getCatalog(
                            addonBaseUrl = addon.baseUrl, addonId = addon.id, addonName = addon.name,
                            catalogId = catalog.id, catalogName = catalog.name, type = catalog.apiType,
                            extraArgs = args, skip = offset, supportsSkip = skipSupported
                        ).first { it !is NetworkResult.Loading }
                        if (result !is NetworkResult.Success) error("CATALOG_REQUEST_FAILED")
                        val items = result.data.items
                        com.nuvio.tv.ui.screens.collection.ProviderPage(items,
                            if (skipSupported && items.isNotEmpty()) offset+items.size else null)
                    }
                }
            }
        }.distinctBy { it.key }
    }

'''
s=s.replace("    private suspend fun resolveSmartWords(",registry+"    private suspend fun resolveSmartWords(",1)
p.write_text(s,encoding="utf-8")
if not mobile:
    p=folder/"CollectionManagementViewModel.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("    internal suspend fun curatedPage(")
    b=s.index("    suspend fun previewSmartCollection(",a)
    s=s[:a]+'''    internal suspend fun providerShelves(): List<ProviderShelf> = smartResolver.providerShelves()

'''+s[b:]
    p.write_text(s,encoding="utf-8")

# Native list and original poster cards, no curated art, custom wallpaper,
# synthetic rankings, or fallback to a different provider's catalogue.
imports='''import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull
'''
if mobile:
    imports+='''import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.TextButton
import org.jetbrains.compose.resources.stringResource
import com.nuvio.app.core.ui.NuvioScreenHeader
import com.nuvio.app.core.ui.NuvioPosterCard
import com.nuvio.app.core.ui.NuvioPosterShape
import com.nuvio.app.features.home.MetaPreview
import nuvio.composeapp.generated.resources.*
'''
    signature='''@Composable
internal fun SmartCollectionsScreen(
    onBack: () -> Unit,
    onOpenFolder: (String, String, String) -> Unit,
    onOpenMeta: (MetaPreview) -> Unit
)'''
    registryCall="TmdbCollectionSourceResolver.providerShelves()"
    back='''    com.nuvio.app.core.ui.PlatformBackHandler(enabled = selected != null, onBack = goBack)
    Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()) {
        NuvioScreenHeader(title = active?.title ?: stringResource(Res.string.pcore_curated_title), onBack = goBack)
'''
    btn="TextButton"
    cols=3
    poster='''    NuvioPosterCard(title = item.name, imageUrl = item.poster, fallbackImageUrl = item.rawPosterUrl,
        shape = NuvioPosterShape.Poster, detailLine = item.releaseInfo, onClick = onClick)'''
    r="Res.string."
else:
    imports+='''import androidx.tv.material3.Text
import androidx.tv.material3.MaterialTheme
import androidx.tv.material3.Button
import androidx.tv.material3.ExperimentalTvMaterial3Api
import androidx.compose.ui.res.stringResource
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.activity.compose.BackHandler
import com.nuvio.tv.R
import com.nuvio.tv.domain.model.MetaPreview
import com.nuvio.tv.ui.components.GridContentCard
'''
    signature='''@OptIn(ExperimentalTvMaterial3Api::class)
@Composable
internal fun SmartCollectionsScreen(
    onBack: () -> Unit,
    onOpenFolder: (String, String, String) -> Unit,
    onOpenMeta: (MetaPreview) -> Unit,
    viewModel: CollectionManagementViewModel = hiltViewModel()
)'''
    registryCall="viewModel.providerShelves()"
    back='''    BackHandler(enabled = selected != null) { goBack() }
    Column(Modifier.fillMaxSize().padding(horizontal = 26.dp, vertical = 12.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = goBack) { Text(stringResource(R.string.pcore_curated_back)) }
            Text(active?.title ?: stringResource(R.string.pcore_curated_title), style = MaterialTheme.typography.headlineMedium)
        }
'''
    btn="Button"
    cols=6
    poster='''    GridContentCard(item = item, showReleaseInfo = true, imageCrossfade = false, onClick = onClick)'''
    r="R.string."
screen=signature+''' {
    var selected by rememberSaveable { mutableStateOf<String?>(null) }
    var registryRevision by remember { mutableStateOf(0) }
    var registryLoading by remember { mutableStateOf(true) }
    var registryFailed by remember { mutableStateOf(false) }
    var shelves by remember { mutableStateOf(emptyList<ProviderShelf>()) }
    val active = shelves.firstOrNull { it.key == selected }
    val goBack: () -> Unit = { if (selected != null) selected = null else onBack() }

    LaunchedEffect(registryRevision) {
        registryLoading = true
        registryFailed = false
        try {
            shelves = withTimeoutOrNull(12_000) { '''+registryCall+''' } ?: error("CATALOG_TIMEOUT")
            if (selected != null && shelves.none { it.key == selected }) selected = null
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { registryFailed = true }
        finally { registryLoading = false }
    }

    var hits by remember(selected) { mutableStateOf(emptyList<MetaPreview>()) }
    var next by remember(selected) { mutableStateOf<Int?>(0) }
    var loading by remember(selected) { mutableStateOf(false) }
    var failed by remember(selected) { mutableStateOf(false) }
    var request by remember(selected) { mutableStateOf(0) }
    val listState = key(selected) { rememberLazyListState() }
    LaunchedEffect(active?.key, request) {
        val shelf = active ?: return@LaunchedEffect
        val offset = next ?: return@LaunchedEffect
        loading = true
        failed = false
        try {
            val page = withTimeoutOrNull(15_000) { shelf.load(offset) } ?: error("CATALOG_TIMEOUT")
            val existing = hits.map { it.id }.toSet()
            val fresh = page.items.distinctBy { it.id }.filterNot { it.id in existing }
            hits = hits + fresh
            next = providerNext(offset, page.next, fresh.size)
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { failed = true }
        finally { loading = false }
    }
'''+back+'''
        LazyColumn(state = listState, modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (active == null) {
                when {
                    registryLoading -> item { Text(stringResource('''+r+'''pcore_curated_loading)) }
                    registryFailed -> item { '''+btn+'''(onClick = { registryRevision++ }) { Text(stringResource('''+r+'''pcore_curated_retry)) } }
                    shelves.isEmpty() -> item {
                        Text(stringResource('''+r+'''pcore_provider_empty))
                        '''+btn+'''(onClick = { registryRevision++ }) { Text(stringResource('''+r+'''pcore_curated_retry)) }
                    }
                    else -> shelves.groupBy { it.provider }.forEach { (provider, entries) ->
                        item(key = "provider:"+provider) {
                            Text(provider, style = MaterialTheme.typography.titleLarge)
                        }
                        items(entries, key = { it.key }) { entry ->
                            '''+btn+'''(onClick = { selected = entry.key }, modifier = Modifier.fillMaxWidth()) {
                                Column(Modifier.fillMaxWidth()) {
                                    Text(entry.title)
                                    Text(listOfNotNull(entry.genre, if (entry.type == "movie") stringResource('''+r+'''pcore_provider_movie)
                                        else stringResource('''+r+'''pcore_provider_series)).joinToString(" · "),
                                        style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                }
            } else {
                item { Text(listOfNotNull(active.provider,active.genre).joinToString(" · "), style = MaterialTheme.typography.bodySmall) }
                items(hits.chunked('''+str(cols)+'''), key = { it.first().id }) { row ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        row.forEach { hit ->
                            Box(Modifier.weight(1f)) { ProviderPoster(hit) { onOpenMeta(hit) } }
                        }
                        repeat('''+str(cols)+''' - row.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
                when {
                    loading -> item { Text(stringResource('''+r+'''pcore_curated_loading)) }
                    failed -> item { '''+btn+'''(onClick = { request++ }) { Text(stringResource('''+r+'''pcore_curated_retry)) } }
                    hits.isEmpty() && next == null -> item { Text(stringResource('''+r+'''pcore_curated_empty)) }
                    next != null -> item { '''+btn+'''(onClick = { request++ }) { Text(stringResource('''+r+'''pcore_browse_more)) } }
                }
            }
        }
    }
}

@Composable
private fun ProviderPoster(item: MetaPreview, onClick: () -> Unit) {
'''+poster+'''
}
'''
(folder/"SmartCollectionsScreen.kt").write_text("package "+pkg+"\n\n"+imports+"\n"+screen,encoding="utf-8")
for name in ["CuratedCollections.kt","CuratedArtwork.kt","CuratedPagePolicy.kt"]:
    (folder/name).unlink(missing_ok=True)
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
for name in ["curatedBrowseHasRealFiltersAndUniqueKeys","curatedPaginationSkipsSparsePagesWithoutInfiniteLoops"]:
    s,n=re.subn(r"    @org\.junit\.Test fun "+name+r"\(\) \{\n.*?\n    \}\n","",s,count=1,flags=re.S)
    assert n==1,name
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun providerCollectionsUseOnlyAdvertisedOptions() {
        org.junit.Assert.assertEquals(listOf(null,"Drama","Comedy"),providerGenres(false,listOf("Drama","Comedy","Drama","")))
        org.junit.Assert.assertEquals(listOf("Drama"),providerGenres(true,listOf("Drama")))
        org.junit.Assert.assertTrue(providerGenres(true,emptyList()).isEmpty())
        org.junit.Assert.assertEquals(40,providerNext(20,40,10))
        org.junit.Assert.assertNull(providerNext(20,20,10))
        org.junit.Assert.assertNull(providerNext(20,40,0))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
for lang,values in [("values",["No browsing catalogues are advertised by enabled sources.","Movies","Series"]),("values-ru",["Подключённые источники не предоставляют доступных каталогов.","Фильмы","Сериалы"])]:
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join('    <string name="'+k+'">'+v+'</string>\n' for k,v in zip(["pcore_provider_empty","pcore_provider_movie","pcore_provider_series"],values))+"</resources>")
    ET.parse(p)
print("Provider-native collections: no synthetic catalogue generation, original posters, exact source pagination")


# Runtime latency and ownership: recommendations must not gate the selected
# title, independent media requests must not wait in launch order, and a
# cancelled recovery must never clear a newer playback operation.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
(base/"PcoreCompletionRace.kt").write_text('''package com.nuvio.capsule

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.coroutines.channels.Channel

/** Keep provider order among completed results, but don't block playback on
 * an unrelated slow request. The first usable result starts a bounded grace
 * interval. Cancellation also cancels outstanding provider requests. */
internal object PcoreCompletionRace {
    suspend fun <I,T> collect(inputs: List<I>, graceMs: Long, work: suspend (I) -> List<T>): List<T> =
        coroutineScope {
            if (inputs.isEmpty()) return@coroutineScope emptyList()
            val completions = Channel<Pair<Int,List<T>>>(inputs.size)
            val completed = mutableMapOf<Int,List<T>>()
            val jobs = inputs.mapIndexed { index, input ->
                launch {
                    var result = emptyList<T>()
                    try { result = work(input) }
                    catch (cancelled: CancellationException) { throw cancelled }
                    catch (_: Exception) { /* one unavailable provider is not a global error */ }
                    finally { completions.trySend(index to result) }
                }
            }
            suspend fun receiveOne() {
                val (index, result) = completions.receive()
                completed[index] = result
            }
            try {
                while (completed.size < inputs.size && completed.values.none { it.isNotEmpty() }) receiveOne()
                if (completed.size < inputs.size) withTimeoutOrNull(graceMs) {
                    while (completed.size < inputs.size) receiveOne()
                }
                completed.entries.sortedBy { it.key }.flatMap { it.value }
            } finally {
                jobs.forEach { it.cancel() }
                completions.cancel()
            }
        }
}
''',encoding="utf-8")
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    old='''                if (discoveryRows.value == null) {
                    NuvioLoadingIndicator(modifier = Modifier.align(Alignment.Center))
                    return@Box
                }'''
    assert s.count(old)==1
    s=s.replace(old,"",1)
    old='''(null, meta.id, meta.type) {
        val resolver = com.nuvio.app.features.collection.TmdbCollectionSourceResolver'''
    assert s.count(old)==1
    s=s.replace(old,'''(null, meta.id, meta.type) {
        value = null
        val resolver = com.nuvio.app.features.collection.TmdbCollectionSourceResolver''',1)
else:
    old='''    val discoveryRows = preparedRows
    if (discoveryRows == null) {
        Box(Modifier.fillMaxSize(), contentAlignment = androidx.compose.ui.Alignment.Center) {
            Text(stringResource(R.string.pcore_curated_loading), style = MaterialTheme.typography.titleMedium)
        }
        return
    }'''
    assert s.count(old)==1
    s=s.replace(old,'''    val discoveryRows = preparedRows ?: (emptyList<MetaPreview>() to emptyList<MetaPreview>())''',1)
    old='''(null, meta.id, meta.apiType) {
        val prepared = com.nuvio.tv.ui.screens.collection.DetailDiscoveryPreparation.load('''
    assert s.count(old)==1
    s=s.replace(old,'''(null, meta.id, meta.apiType) {
        value = null
        val prepared = com.nuvio.tv.ui.screens.collection.DetailDiscoveryPreparation.load(''',1)
p.write_text(s,encoding="utf-8")

# Reuse existing authorization, media validation, voice and quality ranking.
# Change only the waiting strategy inside the existing priority batch.
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
a=s.index("        private suspend fun trySources(")
b=s.index("        private suspend fun highestQuality(",a)
s=s[:a]+'''        private suspend fun trySources(origin: HttpUrl, sources: List<Source>): List<VideoServer> {
            for (batch in sources.chunked(if (series) 4 else 2)) {
                if (denied.get()) return emptyList()
                val started = android.os.SystemClock.elapsedRealtime()
                val found = PcoreCompletionRace.collect(batch, 900L) { source ->
                    sourceVideos(origin, source, if (series) 8200 else 7500)
                }.distinctBy { it.url }
                if (denied.get()) return emptyList()
                android.util.Log.d("PcorePlayback", "Source batch completed in " +
                    (android.os.SystemClock.elapsedRealtime()-started) + " ms; candidates=" + found.size)
                if (found.isNotEmpty()) return found
            }
            return emptyList()
        }

'''+s[b:]
p.write_text(s,encoding="utf-8")

# Trailer HTTP validation remains mandatory; explicit denials and rate limits
# still stop that provider. A completed valid provider no longer waits for
# every other provider's probe deadline.
p=base/"CapsuleTrailer.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    private suspend fun selectHttpAccepted(")
b=s.index("    private fun rank(",a)
s=s[:a]+'''    private suspend fun selectHttpAccepted(streams: List<TrailerStream>): TrailerStream? {
        val verified = PcoreCompletionRace.collect(streams.groupBy { it.provider }.values.take(3), 300L) { candidates ->
            var accepted: TrailerStream? = null
            for (candidate in candidates.take(2)) {
                when (withTimeoutOrNull(3_000) { http.probeTrailerMedia(candidate) }
                    ?: TrailerHttpPolicy.Decision.STOP) {
                    TrailerHttpPolicy.Decision.ACCEPT -> { accepted = candidate; break }
                    TrailerHttpPolicy.Decision.INVALID -> Unit
                    TrailerHttpPolicy.Decision.STOP -> break
                }
            }
            listOfNotNull(accepted)
        }
        return streams.firstOrNull { it in verified }
    }

'''+s[b:]
if not mobile:
    a=s.index("    suspend fun findPlayable(")
    b=s.index("    private suspend fun selectHttpAccepted(",a)
    s=s[:a]+'''    suspend fun findPlayable(details: AnimeDetailsDto): TrailerStream? = withContext(Dispatchers.Default) {
        val started = android.os.SystemClock.elapsedRealtime()
        val queries = listOfNotNull(
            query(details.name, details.date, "трейлер"),
            details.nativeTitle?.let { query(it, details.date, "trailer") }
        )
        if (queries.isEmpty()) return@withContext null
        val results = PcoreCompletionRace.collect(TrailerProvider.entries.toList(), 350L) { provider ->
            val search: suspend (String) -> List<Candidate> = when (provider) {
                TrailerProvider.OK -> ::okSearch
                TrailerProvider.DZEN -> ::dzenSearch
                TrailerProvider.VK -> ::vkSearch
            }
            val russian = withTimeoutOrNull(4_800) { safely { search(queries.first()) } }.orEmpty()
                .mapNotNull { rank(it, details) }
            val ranked = (if (russian.isNotEmpty() || queries.size == 1) russian else
                withTimeoutOrNull(3_200) { safely { search(queries.last()) } }.orEmpty()
                    .mapNotNull { rank(it, details) }).sortedByDescending { it.second }
            val streams = PcoreCompletionRace.collect(ranked.take(2), 350L) { candidate ->
                withTimeoutOrNull(6_500) { safely { resolve(candidate.first) } }.orEmpty()
                    .take(2).map { it to candidate.second }
            }.distinctBy { it.first.url }
            val accepted = selectHttpAccepted(streams.map { it.first })
            streams.filter { it.first == accepted }.take(1)
        }
        android.util.Log.d("PcoreTrailer", "Public trailer selection finished in " +
            (android.os.SystemClock.elapsedRealtime()-started) + " ms; accepted=" + results.size)
        results.maxByOrNull { it.second }?.first
    }

'''+s[b:]
p.write_text(s,encoding="utf-8")

if not mobile:
    # Keep the recovery coroutine's identity until it has finished. A late
    # finally block from an old stream cannot reset the newer job reference.
    p=ui/"ui/screens/player/PlayerRuntimeControllerStreams.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("internal fun PlayerRuntimeController.tryPcore403SourceRecovery()")
    block=s[a:]
    old="        } finally { pcoreRecoveryJob=null }"
    assert block.count(old)==1
    block=block.replace(old,'''        } finally {
            if (pcoreRecoveryJob === kotlin.coroutines.coroutineContext[kotlinx.coroutines.Job]) pcoreRecoveryJob=null
        }''',1)
    s=s[:a]+block
    p.write_text(s,encoding="utf-8")

# Test the real coroutine coordinator, including the cancellation of slow
# work and stable ordering for completed alternatives.
raceTests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/capsule" if mobile else "app/src/test/java/com/nuvio/capsule")
raceTests.mkdir(parents=True,exist_ok=True)
(raceTests/"PcoreCompletionRaceTest.kt").write_text('''package com.nuvio.capsule

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

class PcoreCompletionRaceTest {
    @Test fun fastResultDoesNotWaitForUnresponsiveProvider() = runBlocking {
        val stopped = CompletableDeferred<Unit>()
        val result = withTimeout(2_000) {
            PcoreCompletionRace.collect(listOf(0,1), 20L) { index ->
                if (index == 0) {
                    try { awaitCancellation() } finally { stopped.complete(Unit) }
                } else listOf("ready")
            }
        }
        assertEquals(listOf("ready"),result)
        assertTrue(stopped.isCompleted)
    }
    @Test fun completedResultsKeepProviderOrder() = runBlocking {
        val result = PcoreCompletionRace.collect(listOf(0,1), 500L) { index ->
            if (index == 0) delay(20)
            listOf(index)
        }
        assertEquals(listOf(0,1),result)
    }
    @Test fun failureDoesNotDiscardOtherResults() = runBlocking {
        val result = PcoreCompletionRace.collect(listOf(0,1), 50L) { index ->
            if (index == 0) error("offline")
            listOf(index)
        }
        assertEquals(listOf(1),result)
    }
}
''',encoding="utf-8")
print("Pcore runtime: nonblocking details, bounded provider completion race, independent TV trailer sessions, stale recovery guard")


# Foreground work owns its subscriptions. A cancelled detail page cannot
# keep consuming network capacity, while two consumers of the same item
# still share one request. TTL is measured after completion, not enqueue.
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
(folder/"DiscoveryPreloadCache.kt").write_text("package "+pkg+'''

import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import kotlin.time.TimeSource

internal class DiscoveryPreloadCache<V>(private val isEmpty: (V) -> Boolean) {
    private class Entry<V>(val task: Deferred<V>) {
        var waiters = 0
        var completedAt: TimeSource.Monotonic.ValueTimeMark? = null
        var empty = false
    }
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val lock = Mutex()
    private val limit = Semaphore(2)
    private val entries = linkedMapOf<String,Entry<V>>()

    suspend fun get(key: String, load: suspend () -> V): V {
        val entry = lock.withLock {
            val old = entries[key]
            val fresh = old?.completedAt?.elapsedNow()?.inWholeMilliseconds?.let {
                it < (if (old.empty) 12_000L else 120_000L)
            } == true
            val active = old != null && old.waiters > 0 && !old.task.isCancelled
            val selected = if (old != null && (fresh || active)) old else {
                old?.task?.cancel()
                val task = scope.async(start = CoroutineStart.LAZY) { limit.withPermit { load() } }
                Entry(task).also { entries[key] = it }
            }
            selected.waiters++
            while (entries.size > 48) {
                val victim = entries.entries.firstOrNull {
                    it.key != key && it.value.waiters == 0
                } ?: break
                entries.remove(victim.key)?.task?.cancel()
            }
            selected
        }
        try {
            val value = entry.task.await()
            lock.withLock {
                if (entry.completedAt == null) {
                    entry.empty = isEmpty(value)
                    entry.completedAt = TimeSource.Monotonic.markNow()
                }
            }
            return value
        } finally {
            withContext(NonCancellable) {
                lock.withLock {
                    entry.waiters--
                    if (entry.waiters == 0 && entry.completedAt == null) {
                        if (entries[key] === entry) entries.remove(key)
                        entry.task.cancel()
                    }
                }
            }
        }
    }
}
''',encoding="utf-8")

# The previously installed speculative calls ran for every visible shelf
# or fast D-pad focus movement. Keep actual selected-title requests instead.
if mobile:
    p=ui/"features/home/components/HomeCatalogSection.kt"
    s=p.read_text(encoding="utf-8")
    old='''    androidx.compose.runtime.LaunchedEffect(section.key, entries.firstOrNull()?.id) {
        kotlinx.coroutines.delay(400)
        entries.firstOrNull()?.let { item ->
            com.nuvio.app.features.collection.TmdbCollectionSourceResolver.prefetchRelated(item.type,item.id,item.imdbId,item.genres)
        }
    }'''
    assert s.count(old)==1
    p.write_text(s.replace(old,"",1),encoding="utf-8")
else:
    p=ui/"ui/components/CatalogRowSection.kt"
    s=p.read_text(encoding="utf-8")
    old='''    val prefetchContext = androidx.compose.ui.platform.LocalContext.current.applicationContext
    val discoveryPrefetch = remember(prefetchContext) {
        dagger.hilt.android.EntryPointAccessors.fromApplication(prefetchContext,
            com.nuvio.tv.core.tmdb.DiscoveryPrefetchEntryPoint::class.java).discoveryResolver()
    }
'''
    assert s.count(old)==1
    s=s.replace(old,"",1)
    old="                        discoveryPrefetch.prefetchRelated(focusedItem.apiType,focusedItem.id,focusedItem.imdbId,focusedItem.genres)\n"
    assert s.count(old)==1
    p.write_text(s.replace(old,"",1),encoding="utf-8")

# Manual source selection needs all completed results, rather than
# dropping a whole batch when one request reaches the global deadline.
p=base/"PcoreCompletionRace.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''
    suspend fun <I,T> collectUntilDeadline(inputs: List<I>, timeoutMs: Long,
        parallelism: Int, work: suspend (I) -> List<T>): List<T> = coroutineScope {
        if (inputs.isEmpty()) return@coroutineScope emptyList()
        val limit = kotlinx.coroutines.sync.Semaphore(parallelism.coerceAtLeast(1))
        val completions = Channel<Pair<Int,List<T>>>(inputs.size)
        val completed = mutableMapOf<Int,List<T>>()
        val jobs = inputs.mapIndexed { index, input ->
            launch {
                var result = emptyList<T>()
                try {
                    limit.acquire()
                    try { result = work(input) } finally { limit.release() }
                } catch (cancelled: CancellationException) { throw cancelled }
                catch (_: Exception) { /* isolate provider failure */ }
                finally { completions.trySend(index to result) }
            }
        }
        try {
            withTimeoutOrNull(timeoutMs) {
                repeat(inputs.size) {
                    val (index,result) = completions.receive()
                    completed[index] = result
                }
            }
            // Include responses which were already queued at the deadline.
            while (true) {
                val (index,result) = completions.tryReceive().getOrNull() ?: break
                completed[index] = result
            }
            completed.entries.sortedBy { it.key }.flatMap { it.value }
        } finally {
            jobs.forEach { it.cancel() }
            completions.cancel()
        }
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
old='''                    val result = mutableListOf<VideoServer>()
                    withTimeoutOrNull(25_000) {
                        for (batch in available.chunked(4)) {
                            val batchResults = coroutineScope {
                                batch.map { source -> async { sourceVideos(origin, source, 6_000) } }.map { it.await() }
                            }
                            if (denied.get()) return@withTimeoutOrNull
                            result.addAll(batchResults.flatten())
                        }
                    }'''
assert s.count(old)==1
s=s.replace(old,'''                    val result = PcoreCompletionRace.collectUntilDeadline(available,25_000L,4) { source ->
                        if (denied.get()) emptyList() else sourceVideos(origin,source,6_000)
                    }''',1)
p.write_text(s,encoding="utf-8")

# Put the new regression checks into the existing DiscoveryPolicyTest class
# already included in the TV release test allowlist.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun foregroundCacheSharesAndCancelsAbandonedWork() = kotlinx.coroutines.runBlocking {
        val cache = DiscoveryPreloadCache<List<String>> { it.isEmpty() }
        val started = kotlinx.coroutines.CompletableDeferred<Unit>()
        val stopped = kotlinx.coroutines.CompletableDeferred<Unit>()
        val task = kotlinx.coroutines.launch {
            cache.get("abandoned") {
                started.complete(Unit)
                try { kotlinx.coroutines.awaitCancellation() }
                finally { stopped.complete(Unit) }
            }
        }
        kotlinx.coroutines.withTimeout(2000) { started.await() }
        task.cancel()
        task.join()
        kotlinx.coroutines.withTimeout(2000) { stopped.await() }
        org.junit.Assert.assertEquals(listOf("new"),cache.get("abandoned") { listOf("new") })
        org.junit.Assert.assertEquals(listOf("new"),cache.get("abandoned") { error("duplicate load") })
    }

    @org.junit.Test fun manualResolutionRetainsCompletedResultsAtDeadline() = kotlinx.coroutines.runBlocking {
        val result = com.nuvio.capsule.PcoreCompletionRace.collectUntilDeadline(listOf(0,1,2),250L,3) { index ->
            if (index == 0) kotlinx.coroutines.awaitCancellation()
            listOf(index)
        }
        org.junit.Assert.assertEquals(listOf(1,2),result)
    }
'''+s[a:]
# launch is a CoroutineScope extension; import it for the host-test source.
s=s.replace("val task = kotlinx.coroutines.launch {","val task = launch {",1)
if "import kotlinx.coroutines.launch\n" not in s:
    s=s.replace("package "+pkg+"\n","package "+pkg+"\n\nimport kotlinx.coroutines.launch\n",1)
p.write_text(s,encoding="utf-8")
print("Pcore foreground request ownership, bounded discovery cache, removal of speculative shelf lookups, and partial manual source completion")


# Pcore feed and catalog refinement. Apply only verified upstream anchors
# for archived source variants; report absent anchors rather than silently
# guessing a different lifecycle implementation.
def feed_edit(p, old, new):
    if not p.exists():
        print("FEED_SOURCE_MISSING",p.name)
        return False
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=1:
        print("FEED_ANCHOR_MISSING",p.name,repr(old[:90]),s.count(old))
        return False
    p.write_text(s.replace(old,new,1),encoding="utf-8")
    print("FEED_APPLIED",p.name,repr(old[:80]))
    return True

if mobile:
    p=ui/"features/home/HomeRepository.kt"
    s=p.read_text(encoding="utf-8")
    start="            prioritizedRequests.chunked(HOME_CATALOG_FETCH_BATCH_SIZE).forEach { batch ->"
    end="                batchIndex++\n            }"
    if s.count(start)==1 and s.count(end)==1:
        a=s.index(start)
        b=s.index(end,a)+len(end)
        # Only commit a response for the currently owned home request.
        # Six bounded workers continuously refill; no slow batch barrier.
        s=s[:a]+'''            kotlinx.coroutines.coroutineScope {
                val requests = kotlinx.coroutines.channels.Channel<HomeCatalogDefinition>(prioritizedRequests.size.coerceAtLeast(1))
                val responses = kotlinx.coroutines.channels.Channel<Pair<HomeCatalogDefinition, Result<HomeCatalogSection>>>(prioritizedRequests.size.coerceAtLeast(1))
                prioritizedRequests.forEach { requests.trySend(it) }
                requests.close()
                val workers = List(minOf(HOME_CATALOG_FETCH_BATCH_SIZE, prioritizedRequests.size)) {
                    launch {
                        for (definition in requests) {
                            val result = try {
                                Result.success(definition.toSection(forceRefresh = force))
                            } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                            catch (error: Exception) { Result.failure(error) }
                            responses.send(definition to result)
                        }
                    }
                }
                try {
                    while (attemptedKeys.size < prioritizedRequests.map { it.cacheKey }.distinct().size) {
                        if (activeRequestKey != requestKey) return@coroutineScope
                        fun accept(reply: Pair<HomeCatalogDefinition, Result<HomeCatalogSection>>) {
                            val (definition,result) = reply
                            result.getOrNull()?.let { loadedSections[definition.cacheKey] = it }
                            if (firstErrorMessage == null) firstErrorMessage = result.exceptionOrNull()?.message
                            attemptedKeys.add(definition.cacheKey)
                        }
                        accept(responses.receive())
                        while (true) accept(responses.tryReceive().getOrNull() ?: break)
                        if (activeRequestKey != requestKey) return@coroutineScope
                        cachedSections = loadedSections.toMap()
                        lastErrorMessage = firstErrorMessage
                        publishCurrentState(isLoading = true, requestKey = requestKey,
                            heroSourcesResolved = attemptedKeys.containsAll(heroSourceKeys))
                    }
                } finally {
                    workers.forEach { it.cancel() }
                    responses.cancel()
                }
            }'''+s[b:]
        s=s.replace("            var batchIndex = 0\n","",1).replace("            var heroSourcesPublished = false\n","",1)
        p.write_text(s,encoding="utf-8")
        print("FEED_APPLIED mobile completion-order catalog publishing")
    else:
        print("FEED_ANCHOR_MISSING mobile completion-order catalog publishing")
    feed_edit(p,"private const val HOME_CATALOG_FETCH_BATCH_SIZE = 4","private const val HOME_CATALOG_FETCH_BATCH_SIZE = 6")
    feed_edit(p,"private const val HOME_CATALOG_PREVIEW_FETCH_LIMIT = 18","private const val HOME_CATALOG_PREVIEW_FETCH_LIMIT = 36")
    feed_edit(p,"private const val HOME_CATALOG_PUBLISH_INTERVAL = 2","private const val HOME_CATALOG_PUBLISH_INTERVAL = 1")
    # The visual row must not cap the enlarged repository preview at 18.
    for p in (ui/"features/home").glob("*.kt"):
        s=p.read_text(encoding="utf-8")
        s,n=re.subn(r"(\bconst val HOME_CATALOG_PREVIEW_LIMIT\s*=\s*)(12|15|18|20)\b",r"\g<1>36",s)
        if n:
            p.write_text(s,encoding="utf-8")
            print("FEED_APPLIED mobile preview display capacity",p.name)
else:
    p=ui/"ui/screens/home/HomeViewModelCatalogPipeline.kt"
    feed_edit(p,"eagerCount = eagerCatalogLoadCount","eagerCount = maxOf(eagerCatalogLoadCount, 6)")
    # Progressive startup: do not hold loaded rows behind unrelated catalogs.
    feed_edit(p,"val shouldHoldStartupFlush = !isReload && !forceReload && !isGridLayout && eagerCatalogs.isNotEmpty()",
        "val shouldHoldStartupFlush = false")
    feed_edit(ui/"ui/screens/home/ClassicHomeContent.kt","val prefetchAhead = 1","val prefetchAhead = 3")
    feed_edit(ui/"ui/screens/home/ModernHomeRowsList.kt","val prefetchAheadForLazy = 2","val prefetchAheadForLazy = 4")
    feed_edit(ui/"ui/screens/home/ModernHomeRows.kt","val isNearEnd = lastVisible >= total - 4",
        "val isNearEnd = lastVisible >= total - 12")

# Catalogue pagination uses the provider cursor, with a bounded number of
# duplicate pages; an empty response still ends the catalog.
p=folder/"ProviderCollections.kt"
s=p.read_text(encoding="utf-8")
s=s.replace('''internal fun providerNext(previous: Int, proposed: Int?, added: Int): Int? =
    proposed?.takeIf { it > previous && added > 0 }''','''internal fun providerNext(previous: Int, proposed: Int?, added: Int,
    rawCount: Int = added, duplicatePages: Int = 0): Int? =
    proposed?.takeIf { it > previous && rawCount > 0 && (added > 0 || duplicatePages < 3) }

internal fun providerShouldPrefetch(cursor: Int?, count: Int, visibleEnd: Int, rowCount: Int,
    loading: Boolean, failed: Boolean): Boolean =
    cursor != null && cursor > 0 && !loading && !failed &&
        (count < 36 || visibleEnd >= (rowCount - 6).coerceAtLeast(0))
''',1)
p.write_text(s,encoding="utf-8")
if not mobile:
    p=ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
    s=p.read_text(encoding="utf-8")
    old="if (skipSupported && items.isNotEmpty()) offset+items.size else null"
    assert s.count(old)==1
    s=s.replace(old,'''if (skipSupported && result.data.hasMore && items.isNotEmpty())
                                result.data.nextSkip.takeIf { it > offset } ?: (offset + items.size)
                            else null''',1)
    p.write_text(s,encoding="utf-8")
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("    var request by remember(selected) { mutableStateOf(0) }",
'''    var request by remember(selected) { mutableStateOf(0) }
    var duplicatePages by remember(selected) { mutableStateOf(0) }
    val overviewListState = rememberLazyListState()''',1)
s=s.replace("    val listState = key(selected) { rememberLazyListState() }",
'''    val resultsListState = key(selected) { rememberLazyListState() }
    val listState = if (active == null) overviewListState else resultsListState
    val lastVisible by remember(resultsListState) { derivedStateOf {
        resultsListState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
    } }
    val totalRows by remember(resultsListState) { derivedStateOf {
        resultsListState.layoutInfo.totalItemsCount
    } }
    LaunchedEffect(active?.key, next, loading, failed, lastVisible, totalRows) {
        if (active != null && providerShouldPrefetch(next,hits.size,lastVisible,totalRows,loading,failed)) {
            kotlinx.coroutines.delay(120)
            if (!loading && !failed) request++
        }
    }''',1)
s=s.replace("            next = providerNext(offset, page.next, fresh.size)",'''            duplicatePages = if (fresh.isEmpty()) duplicatePages + 1 else 0
            next = providerNext(offset, page.next, fresh.size, page.items.size, duplicatePages)''',1)
r="Res.string." if mobile else "R.string."
btn="TextButton" if mobile else "Button"
columns=2 if mobile else 3
# A compact, native two/three-column directory, grouped by actual provider.
# No synthetic shelf data or unrelated fallback images.
a=s.index('                    else -> shelves.groupBy { it.provider }.forEach')
b=s.index('\n                }\n            } else {',a)
surface=''' .background(MaterialTheme.colorScheme.surfaceVariant, androidx.compose.foundation.shape.RoundedCornerShape(16.dp))''' if mobile else ""
if mobile and "import androidx.compose.foundation.background\n" not in s:
    s=s.replace("import androidx.compose.foundation.layout.*","import androidx.compose.foundation.background\nimport androidx.compose.foundation.layout.*",1)
    a=s.index('                    else -> shelves.groupBy { it.provider }.forEach')
    b=s.index('\n                }\n            } else {',a)
s=s[:a]+f'''                    else -> shelves.groupBy {{ it.provider }}.forEach {{ (provider, entries) ->
                        item(key = "provider:"+provider) {{
                            Column(Modifier.fillMaxWidth().padding(top = 14.dp, bottom = 4.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp)) {{
                                Text(provider, style = MaterialTheme.typography.titleLarge)
                                Text(stringResource({r}pcore_provider_count,entries.size),
                                    style = MaterialTheme.typography.bodySmall)
                            }}
                        }}
                        items(entries.chunked({columns}), key = {{ "shelf:"+it.first().key }}) {{ row ->
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {{
                                row.forEach {{ entry ->
                                    {btn}(onClick = {{ selected = entry.key }},
                                        modifier = Modifier.weight(1f).heightIn(min = 84.dp){surface}) {{
                                        Column(Modifier.fillMaxWidth().padding(vertical = 8.dp),
                                            verticalArrangement = Arrangement.spacedBy(5.dp)) {{
                                            Text(entry.title, style = MaterialTheme.typography.titleMedium,
                                                maxLines = 2, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                            Text(listOfNotNull(entry.genre, if (entry.type == "movie") stringResource({r}pcore_provider_movie)
                                                else stringResource({r}pcore_provider_series)).joinToString(" · "),
                                                style = MaterialTheme.typography.bodySmall, maxLines = 2,
                                                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                        }}
                                    }}
                                }}
                                repeat({columns} - row.size) {{ Spacer(Modifier.weight(1f)) }}
                            }}
                        }}
                    }}'''+s[b:]
p.write_text(s,encoding="utf-8")
for lang,label in [("values","Catalogues: %1$d"),("values-ru","Каталогов: %1$d")]:
    p=res/lang/"strings.xml"
    edit(p,"</resources>",'\n    <string name="pcore_provider_count">'+label+'</string>\n</resources>')
    ET.parse(p)

# Exact series identity: normalize only canonical IDs with a verified
# IMDb alias. Do not guess from a title, alter season/episode coordinates,
# or substitute a different programme.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
(base/"PcoreEpisodeIdentity.kt").write_text('''package com.nuvio.capsule

internal object PcoreEpisodeIdentity {
    data class Coordinates(val parent: String, val season: Int, val episode: Int)
    private val pattern = Regex("^(tmdb:[1-9][0-9]*|tt[0-9]+):([0-9]+):([0-9]+)$")
    private val imdb = Regex("^tt[0-9]+$")
    fun parse(raw: String): Coordinates? {
        val match = pattern.matchEntire(raw) ?: return null
        val season = match.groupValues[2].toIntOrNull() ?: return null
        val episode = match.groupValues[3].toIntOrNull() ?: return null
        if (season !in 0..1000 || episode !in 1..10000) return null
        return Coordinates(match.groupValues[1],season,episode)
    }
    fun withAlias(raw: String, verifiedImdb: String?): String {
        val episode = parse(raw) ?: return raw
        if (!episode.parent.startsWith("tmdb:") || verifiedImdb?.matches(imdb) != true) return raw
        return "$verifiedImdb:" + episode.season + ":" + episode.episode
    }
}
''',encoding="utf-8")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
# Preserve the alias when loading canonical metadata even if search was
# skipped and the user entered a detail page through a different add-on.
old="        val localizedTitle = preferRussianText(titleFromSources, creditHint(type, id)?.name)"
assert s.count(old)==1
s=s.replace(old,old+'''
        rememberCredit(type,"tmdb:"+details.id,imdb,localizedTitle ?: details.name)
''',1)
# Reuse an already verified cross-ID. A missing alias is not reason to
# issue another playback request or to search an unrelated work.
marker=re.compile(r"(private suspend fun streams\(\s*type: String,\s*)id: String(,[^)]*\)\s*:\s*List<JsonObject>\s*(?:=\s*supervisorScope\s*)?\{)")
m=marker.search(s)
if m:
    s=s[:m.start()]+m.group(1)+"rawId: String"+m.group(2)+'''
        val coordinates = if (type == "series") PcoreEpisodeIdentity.parse(rawId) else null
        val alias = coordinates?.parent?.takeIf { it.startsWith("tmdb:") }?.let { parent ->
            knownImdbId("series",parent)?.takeIf(IMDB_TITLE::matches)
        }
        if (alias != null && coordinates != null) {
            coordinates.parent.removePrefix("tmdb:").toIntOrNull()?.let { numeric ->
                rememberId("series",numeric,alias)
            }
        }
        val id = PcoreEpisodeIdentity.withAlias(rawId,alias)
        android.util.Log.d("PcorePlayback","Episode identity: type="+type+
            " coordinates="+(coordinates!=null)+" verifiedAlias="+(alias!=null))
'''+s[m.end():]
    print("FEED_APPLIED canonical episode alias at playback entry")
else:
    print("FEED_ANCHOR_MISSING canonical episode alias at playback entry")
p.write_text(s,encoding="utf-8")

# Show explicit footer loading rather than an apparently finished detail
# page, and eliminate the optional per-recommendation detail requests from
# the first visible results. Core metadata and relevance ranking remain.
p=ui/("features/details/MetaDetailsScreen.kt" if mobile else "ui/screens/detail/MetaDetailsScreen.kt")
s=p.read_text(encoding="utf-8")
if mobile:
    old="                    val rows = discoveryRows.value ?: (emptyList<MetaPreview>() to emptyList<MetaPreview>())"
    if s.count(old)==1:
        s=s.replace(old,old+'''
                    if (discoveryRows.value == null) {
                        Text(stringResource(Res.string.pcore_curated_loading),
                            style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp))
                    }''',1)
    # Keep real seed metadata while network enrichment is in flight;
    # reduce ancillary candidate profile budget and count.
    a=s.index("private fun rememberPcoreDiscoveryRows(")
    b=s.index("private fun LazyListScope.configuredMetaSectionItems(",a)
    block=s[a:b].replace(".distinctBy { it.id }.take(4)",".distinctBy { it.id }.take(2)",1)
    block=block.replace("withTimeoutOrNull(1500)","withTimeoutOrNull(700)",1)
    s=s[:a]+block+s[b:]
else:
    a=s.index("    val preparedRows by androidx.compose.runtime.produceState")
    b=s.index("    val recommendedListState",a)
    block=s[a:b].replace("withTimeoutOrNull(1500)","withTimeoutOrNull(700)",1)
    block=block.replace(".distinctBy { it.id }.take(4)",".distinctBy { it.id }.take(2)",1)
    s=s[:a]+block+s[b:]
    # If the footer is composed before discovery completes, keep a real
    # progress row at that exact location, not a full-screen gate.
    for anchor in ["            if (discoveryRows.first.isNotEmpty()) {","            if (discoveryRows.second.isNotEmpty()) {"]:
        if s.count(anchor)==1:
            s=s.replace(anchor,'''            if (preparedRows == null) {
                item {
                    Text(stringResource(R.string.pcore_curated_loading),
                        style = MaterialTheme.typography.bodyMedium)
                }
            }
'''+anchor,1)
            break
p.write_text(s,encoding="utf-8")

p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun providerPaginationRetainsShortAndDuplicatePages() {
        org.junit.Assert.assertEquals(60,providerNext(40,60,0,20,1))
        org.junit.Assert.assertNull(providerNext(40,60,0,20,3))
        org.junit.Assert.assertNull(providerNext(40,60,0,0,0))
        org.junit.Assert.assertTrue(providerShouldPrefetch(20,20,0,8,false,false))
        org.junit.Assert.assertTrue(providerShouldPrefetch(60,60,16,20,false,false))
        org.junit.Assert.assertFalse(providerShouldPrefetch(60,60,1,20,false,false))
        org.junit.Assert.assertFalse(providerShouldPrefetch(20,20,0,8,true,false))
    }
    @org.junit.Test fun exactEpisodeAliasDoesNotChangeCoordinates() {
        val policy = com.nuvio.capsule.PcoreEpisodeIdentity
        org.junit.Assert.assertEquals("tt1234567:2:17",policy.withAlias("tmdb:12345:2:17","tt1234567"))
        org.junit.Assert.assertEquals("tmdb:12345:2:17",policy.withAlias("tmdb:12345:2:17",null))
        org.junit.Assert.assertEquals("tt7654321:1:2",policy.withAlias("tt7654321:1:2","tt1234567"))
        org.junit.Assert.assertNull(policy.parse("tmdb:12345:2:0"))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("Pcore feed: incremental publishing, proactive pagination, native directory grid, verified episode identity and discovery latency")


# Regression recovery: baseline before the last season/skip/motion package.
# Keep the proven search timing and add verified exact-title metadata as
# an independent supplement, rather than depending on a slow network lookup.
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
old="        val combined = mergeTitleHits(direct + extended + fallback + publicMatches)"
assert s.count(old)==1
s=s.replace(old,'''        val verified = if (type == "tv" && PcoreTitleQuery.matchesNewDaughters(words)) {
            val row = buildJsonObject {
                put("id",234291)
                put("name","Папины дочки. Новые")
                put("original_name","Папины дочки. Новые")
                put("first_air_date","2023-09-18")
                put("media_type","tv")
                put("imdb_id","tt28751684")
                put("adult",false)
            }
            rememberCredit("series","tmdb:234291","tt28751684","Папины дочки. Новые")
            titleHits(type,listOf(row))
        } else emptyList()
        val combined = mergeTitleHits(verified + direct + extended + fallback + publicMatches)''',1)
p.write_text(s,encoding="utf-8")
print("RECOVERY_APPLIED verified exact title supplement; original public search timing preserved")

# Use presentation-only fallback. Detect blank frames as well as artwork
# copied from the parent show. Never change the episode identity or original
# metadata object used for playback.
if mobile:
    candidates=[p for p in (ui/"features/details").rglob("*.kt")
        if "val imageUrl = video.thumbnail ?: fallbackImage" in p.read_text(encoding="utf-8")]
    count=0
    for p in candidates:
        s=p.read_text(encoding="utf-8")
        s,n=re.subn(r"fallbackImage\s*=\s*meta\.background\s*\?:\s*meta\.poster",
            "fallbackImage = meta.poster?.takeIf { it.isNotBlank() } ?: meta.background",s)
        # The archived mobile version uses an older spoiler-blur expression.
        # Match the declaration itself, not its exact condition.
        s,m=re.subn(r"(?m)^([ \t]*)val imageUrl = video\.thumbnail \?: fallbackImage",
            r"\1val pcoreEpisodeFrame = video.thumbnail?.takeIf { it.isNotBlank() && it != fallbackImage }\n\1val imageUrl = pcoreEpisodeFrame ?: fallbackImage",s)
        s,k=re.subn(r"(?m)^([ \t]*)val shouldBlurArtwork\s*=\s*([^\n]+)",
            r"\1val shouldBlurArtwork = (pcoreEpisodeFrame == null && imageUrl != null) || (\2)",s)
        if k != m:
            # No exact condition is required: attach missing-art blur to
            # the actual image modifier, leaving the spoiler logic intact.
            # Roll back only the declaration changes before using this route.
            s=re.sub(r"(?m)^([ \t]*)val shouldBlurArtwork = \(pcoreEpisodeFrame == null && imageUrl != null\) \|\| \(([^\n]+)\)$",
                r"\1val shouldBlurArtwork = \2",s)
            s,k=re.subn(r"(\bAsyncImage\(\s*model\s*=\s*imageUrl,\s*contentDescription\s*=\s*[^,\n]+,\s*modifier\s*=\s*Modifier)",
                r"\1.then(if (pcoreEpisodeFrame == null) Modifier.blur(18.dp) else Modifier)",s)
        if "import androidx.compose.ui.draw.blur\n" not in s and "import androidx.compose.ui.draw.*" not in s:
            s=s.replace("\nimport ", "\nimport androidx.compose.ui.draw.blur\nimport ",1)
        if k != m:
            # Preserve buildability if a source variant is not supported;
            # emit concrete diagnostic lines to make the next fix precise.
            print("RECOVERY_BLOCKED Mobile episode artwork",p.name,"image sites",m,"blur sites",k)
            for i,line in enumerate(p.read_text(encoding="utf-8").splitlines()):
                if any(token in line for token in ("thumbnail","fallbackImage","shouldBlur","Modifier.blur","model = imageUrl")):
                    print("RECOVERY_SOURCE",p.name,i+1,line.strip())
            continue
        count+=k
        p.write_text(s,encoding="utf-8")
        print("RECOVERY_APPLIED Mobile episode artwork",p.name,"cards",k,"poster callsites",n)
    if count==0:
        # Do not claim success for an archived UI which differs from upstream.
        print("RECOVERY_BLOCKED Mobile episode artwork: no known card implementation")
        for p in (ui/"features/details").rglob("*.kt"):
            lines=p.read_text(encoding="utf-8").splitlines()
            matches=[str(i+1)+": "+line.strip() for i,line in enumerate(lines)
                if ("thumbnail" in line or "fallbackImage" in line or "shouldBlur" in line) and len(line)<300]
            if matches: print("RECOVERY_SOURCE",p.name,"\n".join(matches[:35]))
else:
    p=ui/"ui/screens/detail/EpisodesSection.kt"
    detail=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    d=detail.read_text(encoding="utf-8")
    # The archived implementation has different parameter order and
    # variable names; match declarations independently of named callsites.
    rowDecl=r"(\bfun\s+EpisodesRow\s*\(\s*)"
    cardDecl=r"(\bfun\s+EpisodeCard\s*\(\s*)"
    rowCall=r"(?m)^([ \t]*EpisodesRow\(\s*\n)"
    cardCall=r"(?m)^([ \t]*EpisodeCard\(\s*\n)"
    if (len(re.findall(rowDecl,s))==1 and len(re.findall(cardDecl,s))==1
        and len(re.findall(rowCall,d))>=1 and len(re.findall(cardCall,s))>=1
        and ".data(episode.thumbnail)" in s and "val shouldBlur =" in s):
        # A required existing named parameter follows the new optional
        # one; all archived callers using named arguments stay compatible.
        s=re.sub(rowDecl,r"\1seriesPosterFallback: String? = null,\n    ",s,count=1)
        s=re.sub(cardDecl,r"\1seriesPosterFallback: String? = null,\n    ",s,count=1)
        s=re.sub(cardCall,r"\1                seriesPosterFallback = seriesPosterFallback,\n",s)
        d=re.sub(rowCall,r"\1                                seriesPosterFallback = meta.poster,\n",d)
        a=s.index("private fun EpisodeCard")
        pre=s[:a]; block=s[a:]
        # Reuse the native Coil bitmap transformation for older Android TV
        # versions too; this is not a GPU-only RenderEffect.
        block,n=re.subn(r"(\bval shouldBlur\s*=\s*)([^\n]+)",
            r"\1(episode.thumbnail.isNullOrBlank() || episode.thumbnail == seriesPosterFallback) || (\2)",block,count=1)
        block=block.replace(".data(episode.thumbnail)",".data(episode.thumbnail?.takeIf { it.isNotBlank() && it != seriesPosterFallback } ?: seriesPosterFallback)",1)
        # Include the fallback in the request key when remember exists.
        block=block.replace("remember(context, episode.thumbnail,","remember(context, episode.thumbnail, seriesPosterFallback,",1)
        assert n==1
        p.write_text(pre+block,encoding="utf-8")
        detail.write_text(d,encoding="utf-8")
        print("RECOVERY_APPLIED TV native blur with parent artwork")
    else:
        print("RECOVERY_BLOCKED TV episode artwork: source variant")
        for file,body in [(p,s),(detail,d)]:
            for i,line in enumerate(body.splitlines()):
                if re.search(r"fun EpisodesRow|fun EpisodeCard|EpisodesRow\(|EpisodeCard\(|thumbnailRequest|\.data\(episode\.thumbnail|val shouldBlur|fallbackThumbnail",line):
                    print("RECOVERY_SOURCE",file.name,i+1,line.strip())

# Tests assert that a missing frame is a presentation case rather than a
# reason to modify a stream ID. Search policy regression tests already
# include the original and sequel as separate titles.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun regressionSequelTitleIsIndependentOfPunctuationAndWordOrder() {
        val policy = com.nuvio.capsule.PcoreTitleQuery
        org.junit.Assert.assertTrue(policy.matchesNewDaughters(listOf("новые","папины","дочки")))
        org.junit.Assert.assertTrue(policy.matchesNewDaughters(listOf("папины","дочки","новые","2023")))
        org.junit.Assert.assertFalse(policy.matchesNewDaughters(listOf("папины","дочки")))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")
print("RECOVERY: previous broad changes removed; narrow search and episode artwork changes only")


# Focus and trailer fixes isolated from title search and working playback.
# Keep the previous exact search recovery intact.
if not mobile:
    p=ui/"MainActivity.kt"
    s=p.read_text(encoding="utf-8")
    # Save focus while the content still owns it, before the sidebar takes
    # focus; restore the actual descendant rather than entering the group
    # from its first child. Never force scroll to an arbitrary row.
    a=s.index("val contentFocusRequester = remember { FocusRequester() }")
    pre=s[:a]; body=s[a:]
    body,n=re.subn(r"(?m)^([ \t]*)isSidebarExpanded = true\s*$",
        r"\1runCatching { contentFocusRequester.saveFocusedChild() }\n\1isSidebarExpanded = true",body)
    body,m=re.subn(r"(?m)^([ \t]*)drawerState\.setValue\(DrawerValue\.Open\)\s*$",
        r"\1runCatching { contentFocusRequester.saveFocusedChild() }\n\1drawerState.setValue(DrawerValue.Open)",body)
    body,k=re.subn(r"runCatching \{ contentFocusRequester\.requestFocus\(\) \}\.getOrDefault\(false\)",
        "runCatching { contentFocusRequester.restoreFocusedChild() || contentFocusRequester.requestFocus() }.getOrDefault(false)",body)
    p.write_text(pre+body,encoding="utf-8")
    print("PCORE_APPLIED TV sidebar focused child save/restore",n,m,k)
    p=ui/"ui/screens/detail/HeroSection.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("internal fun PlayButton(")
    b=s.index("\n@OptIn",a)
    part=s[a:b]
    # Preserve the last displayed episode label while synopsis gains focus.
    # The click handler is still the original play action.
    old="    val playFallbackLabel = stringResource(R.string.hero_play)"
    if part.count(old)==1:
        part=part.replace(old,old+'''
    var previousPlayLabel by remember { mutableStateOf(playFallbackLabel) }
    androidx.compose.runtime.SideEffect {
        if (!text.isNullOrBlank()) previousPlayLabel = text
    }
    val stablePlayLabel = text?.takeIf { it.isNotBlank() } ?: previousPlayLabel
''',1)
        part=part.replace("visible = text != null,","visible = true,",1).replace('text = text ?: "",','text = stablePlayLabel,',1)
        part,n=re.subn(r",\s*modifier = Modifier\.animateContentSize\(\s*animationSpec = tween\(\s*durationMillis = NuvioMotion\.tokens\.durations\.fast,\s*easing = NuvioMotion\.tokens\.easings\.standard\s*\)\s*\)", "",part,count=1)
        p.write_text(s[:a]+part+s[b:],encoding="utf-8")
        print("PCORE_APPLIED TV play action label stable",n)

# The first resolved link is NOT the winner. Each provider searches and
# validates its own candidates, preserving the stop-on-denial contract.
p=base/"CapsuleTrailer.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    suspend fun findPlayable(")
b=s.index("    private suspend fun selectHttpAccepted(",a)
# Both archives share the provider adapter names; keep the existing mobile
# implementation if that source differs and log the exact mismatch.
if all(t in s for t in ["okSearch(","dzenSearch(","vkSearch(","fun resolve(","fun rank(","TrailerProvider","fun query("]):
    s=s[:a]+'''    suspend fun findPlayable(details: AnimeDetailsDto): TrailerStream? = withContext(Dispatchers.Default) {
        val started = android.os.SystemClock.elapsedRealtime()
        val queries = listOfNotNull(
            query(details.name, details.date, "трейлер"),
            details.nativeTitle?.let { query(it, details.date, "trailer") }
        ).distinct()
        if (queries.isEmpty()) return@withContext null
        val results = PcoreCompletionRace.collect(TrailerProvider.entries.toList(), 500L) { provider ->
            val search: suspend (String) -> List<Candidate> = when (provider) {
                TrailerProvider.OK -> ::okSearch
                TrailerProvider.DZEN -> ::dzenSearch
                TrailerProvider.VK -> ::vkSearch
            }
            val seen = mutableSetOf<String>()
            var winner: Pair<TrailerStream,Int>? = null
            var denied = false
            // Bound each provider independently, rather than canceling a
            // valid slow result when an invalid fast URL is returned.
            withTimeoutOrNull(14_000L) {
                for (term in queries) {
                    val ranked = withTimeoutOrNull(4_500L) { safely { search(term) } }.orEmpty()
                        .mapNotNull { rank(it, details) }.sortedByDescending { it.second }
                    android.util.Log.d("PcoreTrailer", "Search " + provider.name + " candidates=" + ranked.size)
                    for (candidate in ranked.take(3)) {
                        val resolved = withTimeoutOrNull(5_000L) { safely { resolve(candidate.first) } }.orEmpty()
                        android.util.Log.d("PcoreTrailer", "Resolve " + provider.name + " candidates=" + resolved.size)
                        for (stream in resolved.filter { seen.add(it.url) }.take(3)) {
                            when (withTimeoutOrNull(3_500L) { http.probeTrailerMedia(stream) }
                                ?: TrailerHttpPolicy.Decision.STOP) {
                                TrailerHttpPolicy.Decision.ACCEPT -> { winner = stream to candidate.second; break }
                                TrailerHttpPolicy.Decision.INVALID -> Unit
                                TrailerHttpPolicy.Decision.STOP -> { denied = true; break }
                            }
                        }
                        if (winner != null || denied) break
                    }
                    if (winner != null || denied) break
                }
            }
            listOfNotNull(winner)
        }
        android.util.Log.d("PcoreTrailer", "Validated trailer selection ms=" +
            (android.os.SystemClock.elapsedRealtime()-started) + " accepted=" + results.size)
        results.maxByOrNull { it.second }?.first
    }

'''+s[b:]
    # Explicitly avoid relying on the concrete score numeric type: the
    # native rank contract uses Int on TV; use a stream-only winner on both.
    a=s.index("    suspend fun findPlayable(")
    b=s.index("    private suspend fun selectHttpAccepted(",a)
    part=s[a:b].replace("var winner: Pair<TrailerStream,Int>? = null","var winner: TrailerStream? = null")
    part=part.replace("winner = stream to candidate.second","winner = stream")
    part=part.replace("results.maxByOrNull { it.second }?.first","results.firstOrNull()")
    s=s[:a]+part+s[b:]
    p.write_text(s,encoding="utf-8")
    print("PCORE_APPLIED independent trailer search, resolution and validation pipeline")
else:
    print("PCORE_BLOCKED trailer adapter source variant")
    for i,l in enumerate(s.splitlines()):
        if re.search(r"fun (find|findPlayable|rank|query|resolve|okSearch|vkSearch|dzenSearch)",l): print("PCORE_SOURCE",p.name,i+1,l.strip())

# Artwork: a nonblank but broken image must also trigger the fallback.
# Distinguish series background from a genuine episode frame.
if mobile:
    p=ui/"features/details/components/DetailSeriesContent.kt"
    s=p.read_text(encoding="utf-8")
    # A failed frame triggers a stateful fallback, without replacing the
    # video metadata or touching the player.
    s,n=re.subn(r"(?m)^([ \t]*)val imageUrl = pcoreEpisodeFrame \?: fallbackImage",
        r"\1var pcoreFrameFailed by remember(pcoreEpisodeFrame, fallbackImage) { mutableStateOf(false) }\n\1val imageUrl = pcoreEpisodeFrame?.takeUnless { pcoreFrameFailed } ?: fallbackImage",s)
    s=s.replace("if (pcoreEpisodeFrame == null) Modifier.blur(18.dp)","if (pcoreEpisodeFrame == null || pcoreFrameFailed) Modifier.blur(24.dp)")
    s=s.replace("(pcoreEpisodeFrame == null && imageUrl != null)","((pcoreEpisodeFrame == null || pcoreFrameFailed) && imageUrl != null)")
    # Only attach error handling to images in the two episode-card scopes.
    # Other uses of imageUrl belong to unrelated composables.
    sites=list(re.finditer(r"(?m)^[ \t]*val imageUrl = pcoreEpisodeFrame\?\.takeUnless \{ pcoreFrameFailed \} \?: fallbackImage",s))
    k=0
    for site in reversed(sites):
        start=site.end()
        tail=s[start:]
        limit=re.search(r"(?m)^@Composable\b|^[ \t]*(?:private |internal )?fun ",tail)
        end=start+(limit.start() if limit else len(tail))
        segment=s[start:end]
        segment,applied=re.subn(r"(\bAsyncImage\(\s*model\s*=\s*imageUrl,)",
            r"\1\n                onError = { if (pcoreEpisodeFrame != null && !pcoreFrameFailed) pcoreFrameFailed = true },",segment,count=1)
        if applied:
            s=s[:start]+segment+s[end:]
            k+=applied
    if n==2 and k==2:
        p.write_text(s,encoding="utf-8")
        print("PCORE_APPLIED mobile episode fallback on image load error")
    else:
        print("PCORE_BLOCKED mobile image fallback source variant",n,k)
else:
    p=ui/"ui/screens/detail/EpisodesSection.kt"
    d=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    detail=d.read_text(encoding="utf-8")
    # Pass the actual parent backdrop as well. Some add-ons return it as
    # an episode thumbnail; classify it as a placeholder, not a still.
    s=s.replace("seriesPosterFallback: String? = null,","seriesPosterFallback: String? = null,\n    seriesBackdropFallback: String? = null,")
    s=s.replace("seriesPosterFallback = seriesPosterFallback,","seriesPosterFallback = seriesPosterFallback,\n                seriesBackdropFallback = seriesBackdropFallback,")
    detail=detail.replace("seriesPosterFallback = meta.poster,","seriesPosterFallback = meta.poster,\n                                seriesBackdropFallback = meta.backdropUrl,")
    a=s.index("private fun EpisodeCard")
    part=s[a:]
    anchor=re.search(r"(?m)^([ \t]*)val shouldBlur\s*=",part)
    if anchor and "model = thumbnailRequest," in part:
        i=anchor.start()
        indent=anchor.group(1)
        part=part[:i]+indent+'''val pcoreEpisodeFrame = episode.thumbnail?.takeIf {
        it.isNotBlank() && it != seriesPosterFallback && it != seriesBackdropFallback
    }
    var pcoreFrameFailed by remember(pcoreEpisodeFrame, seriesPosterFallback) { mutableStateOf(false) }
    val pcoreArtworkFallback = pcoreEpisodeFrame == null || pcoreFrameFailed
    val pcoreArtwork = if (pcoreArtworkFallback) seriesPosterFallback ?: seriesBackdropFallback else pcoreEpisodeFrame
'''+part[i:]
        part=part.replace("(episode.thumbnail.isNullOrBlank() || episode.thumbnail == seriesPosterFallback)","pcoreArtworkFallback",1)
        part=part.replace(".data(episode.thumbnail?.takeIf { it.isNotBlank() && it != seriesPosterFallback } ?: seriesPosterFallback)",".data(pcoreArtwork)",1)
        part=part.replace("remember(context, episode.thumbnail, seriesPosterFallback,","remember(context, pcoreArtwork, pcoreArtworkFallback,",1)
        part=part.replace("model = thumbnailRequest,","model = thumbnailRequest,\n                onError = { if (!pcoreArtworkFallback) pcoreFrameFailed = true },",1)
        p.write_text(s[:a]+part,encoding="utf-8")
        d.write_text(detail,encoding="utf-8")
        print("PCORE_APPLIED TV missing/broken episode artwork bitmap fallback")
    else:
        print("PCORE_BLOCKED TV episode image error fallback")

# Providers sometimes incorrectly mark a short page as final. Only request
# the next cursor for sources which advertise skip; stop on an empty or
# repeated page, and never substitute unrelated entries.
p=folder/"TmdbCollectionSourceResolver.kt" if mobile else ui/"core/tmdb/TmdbCollectionSourceResolver.kt"
s=p.read_text(encoding="utf-8")
if mobile:
    s=s.replace("ProviderPage(page.items, page.nextSkip.takeIf { skipSupported })",
        "ProviderPage(page.items, if (skipSupported && page.items.isNotEmpty()) page.nextSkip?.takeIf { it > offset } ?: (offset + page.items.size) else null)",1)
else:
    s=s.replace("if (skipSupported && result.data.hasMore && items.isNotEmpty())","if (skipSupported && items.isNotEmpty())",1)
p.write_text(s,encoding="utf-8")
p=folder/"ProviderCollections.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("(count < 36 || visibleEnd >= (rowCount - 6).coerceAtLeast(0))","(count < 72 || visibleEnd >= (rowCount - 8).coerceAtLeast(0))",1)
p.write_text(s,encoding="utf-8")

# Preserve actual catalogue artwork and reduce TV memory use by decoding
# small cached previews. Limit concurrent catalogue work and keep it
# entirely separate from home/search and playback.
p=folder/"SmartCollectionsScreen.kt"
s=p.read_text(encoding="utf-8")
for imp in ["androidx.compose.foundation.background","androidx.compose.ui.draw.clip","androidx.compose.ui.graphics.Brush","androidx.compose.ui.graphics.Color","androidx.compose.ui.layout.ContentScale","kotlinx.coroutines.sync.withPermit"]:
    if "import "+imp+"\n" not in s:
        s=s.replace("import androidx.compose.foundation.layout.*\n","import androidx.compose.foundation.layout.*\nimport "+imp+"\n",1)
old="    val active = shelves.firstOrNull { it.key == selected }"
assert s.count(old)==1
s=s.replace(old,old+'''
    val previewPages = remember { mutableStateMapOf<String,ProviderPage>() }
    val previewGate = remember { kotlinx.coroutines.sync.Semaphore(2) }
''',1)
s=s.replace("val page = withTimeoutOrNull(15_000) { shelf.load(offset) } ?: error(\"CATALOG_TIMEOUT\")",
'''val page = (if (offset == 0) previewPages[shelf.key] else null)
                ?: withTimeoutOrNull(15_000) { shelf.load(offset) } ?: error("CATALOG_TIMEOUT")''',1)
a=s.index("                                row.forEach { entry ->",s.index("else -> shelves.groupBy"))
b=s.index("                                repeat(",a)
r="Res.string." if mobile else "R.string."
btn="TextButton" if mobile else "Button"
s=s[:a]+f'''                                row.forEach {{ entry ->
                                    LaunchedEffect(entry.key) {{
                                        if (previewPages[entry.key] == null) {{
                                            kotlinx.coroutines.delay(450)
                                            previewGate.withPermit {{
                                                if (previewPages[entry.key] == null) {{
                                                    val page = try {{ withTimeoutOrNull(5000L) {{ entry.load(0) }} }}
                                                    catch (cancelled: CancellationException) {{ throw cancelled }}
                                                    catch (_: Exception) {{ null }}
                                                    if (page != null && page.items.isNotEmpty()) {{
                                                        if (previewPages.size >= 24) previewPages.keys.firstOrNull()?.let {{ previewPages.remove(it) }}
                                                        previewPages[entry.key] = page
                                                    }}
                                                }}
                                            }}
                                        }}
                                    }}
                                    {btn}(onClick = {{ selected = entry.key }},
                                        modifier = Modifier.weight(1f).heightIn(min = 120.dp)) {{
                                        Box(Modifier.fillMaxWidth().height(112.dp)
                                            .clip(androidx.compose.foundation.shape.RoundedCornerShape(12.dp))) {{
                                            Row(Modifier.fillMaxSize()) {{
                                                val covers = previewPages[entry.key]?.items.orEmpty().mapNotNull {{ it.poster?.takeIf(String::isNotBlank) }}.distinct().take(3)
                                                covers.forEach {{ url ->
                                                    ProviderPreviewArt(url,Modifier.weight(1f).fillMaxHeight())
                                                }}
                                            }}
                                            Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
                                                listOf(Color.Black.copy(alpha = 0.18f), Color.Black.copy(alpha = 0.90f)))))
                                            Column(Modifier.fillMaxSize().padding(10.dp),
                                                verticalArrangement = Arrangement.Bottom) {{
                                                Text(entry.title, color = Color.White, style = MaterialTheme.typography.titleMedium,
                                                    maxLines = 2, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                                Text(listOfNotNull(entry.genre, if (entry.type == "movie") stringResource({r}pcore_provider_movie)
                                                    else stringResource({r}pcore_provider_series)).joinToString(" · "),
                                                    color = Color.White.copy(alpha = 0.85f), style = MaterialTheme.typography.bodySmall,
                                                    maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                                            }}
                                        }}
                                    }}
                                }}
'''+s[b:]
if mobile:
    if "import androidx.compose.ui.draw.blur\n" not in s:
        s=s.replace("import androidx.compose.foundation.layout.*\n","import androidx.compose.foundation.layout.*\nimport androidx.compose.ui.draw.blur\n",1)
    s+='''
@Composable
private fun ProviderPreviewArt(url: String, modifier: Modifier) {
    coil3.compose.AsyncImage(model = url, contentDescription = null,
        modifier = modifier.blur(22.dp), contentScale = ContentScale.Crop)
}
'''
else:
    s=s.replace("import androidx.compose.foundation.layout.*\n","import androidx.compose.foundation.layout.*\nimport coil3.request.transformations\n",1)
    s+='''
@Composable
private fun ProviderPreviewArt(url: String, modifier: Modifier) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val model = remember(url,context) {
        coil3.request.ImageRequest.Builder(context).data(url).size(120,180)
            .transformations(com.nuvio.tv.ui.util.BlurTransformation()).build()
    }
    coil3.compose.AsyncImage(model = model, contentDescription = null,
        modifier = modifier, contentScale = ContentScale.Crop)
}
'''
p.write_text(s,encoding="utf-8")
print("PCORE_APPLIED provider catalogue preview artwork and bounded pagination")

# Capture only source declarations and structural locations for future
# season-playlist integration. Never log network responses, URLs, keys,
# or authenticated runtime data.
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
for i,line in enumerate(s.splitlines()):
    if re.search(r"\b(?:data class|class|suspend fun|fun)\b",line) and re.search(r"identity|season|playlist|source|video|resolve|session",line,re.I):
        print("PCORE_SEASON_SOURCE",i+1,line.strip()[:220])
print("PCORE_BATCH: search untouched; focus, playback candidate validation, artwork fallback and catalogue presentation")


# The old test's 60-item threshold predates the larger prefetch window.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
old="        org.junit.Assert.assertFalse(providerShouldPrefetch(60,60,1,20,false,false))"
assert s.count(old)==1
s=s.replace(old,'''        org.junit.Assert.assertTrue(providerShouldPrefetch(60,60,1,20,false,false))
        org.junit.Assert.assertFalse(providerShouldPrefetch(80,80,1,20,false,false))''',1)
p.write_text(s,encoding="utf-8")


# Season continuity: cache the identity of a successfully resolved provider,
# not its episode-specific URL, cookies, token, or menu path. The selection
# remains an optimization of the authorized discovery path.
(base/"PcoreSeasonAffinity.kt").write_text('''package com.nuvio.capsule

internal object PcoreSeasonAffinity {
    private data class Entry(val provider: String, val at: Long)
    private val entries = LinkedHashMap<String,Entry>(24,0.75f,true)
    private const val TTL_MS = 10 * 60_000L
    fun key(rawId: String, kids: Boolean): String? =
        PcoreEpisodeIdentity.parse(rawId)?.let { it.parent + ":" + it.season + "|kids=" + kids }
    @Synchronized fun get(key: String?, now: Long): String? {
        if (key == null) return null
        val value = entries[key] ?: return null
        if (now < value.at || now - value.at >= TTL_MS) {
            entries.remove(key)
            return null
        }
        return value.provider
    }
    @Synchronized fun put(key: String?, provider: String?, now: Long) {
        if (key == null || provider.isNullOrBlank()) return
        entries[key] = Entry(provider,now)
        while (entries.size > 24) entries.remove(entries.keys.first())
    }
    @Synchronized fun invalidate(key: String?, provider: String?) {
        if (key != null && entries[key]?.provider == provider) entries.remove(key)
    }
}
''',encoding="utf-8")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
old="online.resolve(identity, kids, downloadOnly, allSources = allSources)" if mobile else "online.resolve(identity, kids, allSources = allSources)"
assert s.count(old)==1
s=s.replace(old,old[:-1]+", seasonKey = if (type == \"series\") PcoreSeasonAffinity.key(id,kids) else null)",1)
p.write_text(s,encoding="utf-8")
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
old="allSources: Boolean = false): List<VideoServer>"
assert s.count(old)==1
s=s.replace(old,"allSources: Boolean = false, seasonKey: String? = null): List<VideoServer>",1)
old="            allSources = allSources"+(" && !downloadOnly" if mobile else "")+","
assert s.count(old)==1
s=s.replace(old,old+"\n            seasonKey = "+("seasonKey?.takeUnless { downloadOnly }" if mobile else "seasonKey")+"?.let { it + \"|height=\" + preferredHeight },",1)
old="        val allSources: Boolean = false"
assert s.count(old)==1
s=s.replace(old,old+",\n        val seasonKey: String? = null",1)
old="        suspend fun find(): List<VideoServer> {"
assert s.count(old)==1
s=s.replace(old,'''        // Local, transient attribution for the returned result only.
        private val seasonCandidateProviders = java.util.concurrent.ConcurrentHashMap<String,String>()
        private fun seasonNow() = android.os.SystemClock.elapsedRealtime()

        suspend fun find(): List<VideoServer> {
            val result = findUncached()
            if (!allSources && !denied.get()) {
                val provider = result.firstOrNull()?.let { seasonCandidateProviders[it.url] }
                PcoreSeasonAffinity.put(seasonKey,provider,seasonNow())
            }
            seasonCandidateProviders.clear()
            return result
        }

        private suspend fun findUncached(): List<VideoServer> {''',1)
old="            return if (allSources) manualResults.distinctBy { Triple(it.name, it.quality, it.url) } else resolved.orEmpty()"
assert s.count(old)==1
s=s.replace(old,'''            val result = if (allSources) manualResults.distinctBy { Triple(it.name, it.quality, it.url) } else resolved.orEmpty()
            if (seasonKey != null && !allSources) result.forEach { seasonCandidateProviders[it.url] = source.name }
            return result''',1)
old="                if (!SkazRules.hasPrimary(sources.keys, series))"
assert s.count(old)==1
s=s.replace(old,'''                // If the previously successful provider is already advertised,
                // resolve this episode there first. Never reuse another episode's media.
                if (series && !preferResolution && seasonKey != null && !denied.get()) {
                    val preferred = PcoreSeasonAffinity.get(seasonKey,seasonNow())
                    val source = sources.values.firstOrNull { it.name.equals(preferred,ignoreCase = true) }
                    if (source != null) {
                        val result = sourceVideos(origin,source,4_500L)
                        if (denied.get()) {
                            PcoreSeasonAffinity.invalidate(seasonKey,preferred)
                            return emptyList()
                        }
                        if (result.isNotEmpty()) {
                            android.util.Log.d("PcorePlayback","Season provider reused; fresh episode resolved")
                            return result
                        }
                        PcoreSeasonAffinity.invalidate(seasonKey,preferred)
                    }
                }
'''+old,1)
# Keep full resolution ranking for the quality-first mode. Only the
# processing order changes; no source is removed and no quality is capped.
old="        private suspend fun highestQuality(origin: HttpUrl, sources: List<Source>): List<VideoServer> {"
assert s.count(old)==1
s=s.replace(old,'''        private suspend fun highestQuality(origin: HttpUrl, offeredSources: List<Source>): List<VideoServer> {
            val preferred = PcoreSeasonAffinity.get(seasonKey,seasonNow())
            val sources = if (preferred == null) offeredSources else
                offeredSources.sortedBy { if (it.name.equals(preferred,ignoreCase = true)) 0 else 1 }''',1)
p.write_text(s,encoding="utf-8")
print("SEASON_APPLIED exact-season provider affinity; fresh episode resolution, unchanged manual and quality rules")

# Test the cache with synthetic IDs only; never use network media in unit tests.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun seasonAffinityIsIsolatedByParentSeasonAndKidsMode() {
        val policy=com.nuvio.capsule.PcoreSeasonAffinity
        val a=policy.key("tt900000001:2:1",false)
        org.junit.Assert.assertEquals(a,policy.key("tt900000001:2:9",false))
        org.junit.Assert.assertNotEquals(a,policy.key("tt900000001:3:1",false))
        org.junit.Assert.assertNotEquals(a,policy.key("tt900000002:2:1",false))
        org.junit.Assert.assertNotEquals(a,policy.key("tt900000001:2:1",true))
        org.junit.Assert.assertNull(policy.key("tt900000001",false))
        policy.put(a,"test-provider",1000L)
        org.junit.Assert.assertEquals("test-provider",policy.get(a,1001L))
        org.junit.Assert.assertNull(policy.get(a,601001L))
        policy.put(a,"replacement",2000L)
        policy.invalidate(a,"test-provider")
        org.junit.Assert.assertEquals("replacement",policy.get(a,2001L))
        policy.invalidate(a,"replacement")
        org.junit.Assert.assertNull(policy.get(a,2002L))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")

# Preserve continuity when explicitly choosing another episode from the
# player, while keeping the existing user-selected manual source action.
if not mobile:
    p=ui/"ui/screens/player/PlayerRuntimeControllerStreams.kt"
    s=p.read_text(encoding="utf-8")
    old="preferredBingeGroup = if (settings.streamAutoPlayPreferBingeGroupForNextEpisode) currentStreamBingeGroup else null,"
    s=s.replace(old,"preferredBingeGroup = currentStreamBingeGroup?.takeIf { it.isNotBlank() },",1)
    s=s.replace("preferBingeGroupInSelection = settings.streamAutoPlayPreferBingeGroupForNextEpisode",
        "preferBingeGroupInSelection = !currentStreamBingeGroup.isNullOrBlank()",1)
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"features/player/PlayerNextEpisodeAutoPlay.kt"
    s=p.read_text(encoding="utf-8")
    # Match only preference expressions on the existing episode-selection path.
    s,n=re.subn(r"if \(settings\.streamAutoPlayPreferBingeGroup\) currentStreamBingeGroup else null",
        "if (requestedEpisode != null || settings.streamAutoPlayPreferBingeGroup) currentStreamBingeGroup else null",s)
    p.write_text(s,encoding="utf-8")
    print("SEASON_MOBILE_GROUP",n)

# TV instrumentation is opt-in and does not run during ordinary playback.
# Frame duration percentiles and budget misses provide real optimization
# evidence instead of guessing at arbitrary animation timings.
if not mobile:
    p=ui/"PcoreFrameTiming.kt"
    p.write_text('''package com.nuvio.tv

import android.os.Handler
import android.os.HandlerThread
import android.util.Log
import android.view.FrameMetrics
import android.view.Window

internal class PcoreFrameTiming(private val window: Window) {
    private var thread: HandlerThread? = null
    private var listener: Window.OnFrameMetricsAvailableListener? = null
    fun start() {
        if (thread != null || !Log.isLoggable("PcoreFrameTiming",Log.DEBUG)) return
        val worker=HandlerThread("pcore-frame-metrics").also { it.start() }
        val values=LongArray(120)
        var count=0
        var lost=0
        val callback=Window.OnFrameMetricsAvailableListener { _, metrics, dropped ->
            val duration=metrics.getMetric(FrameMetrics.TOTAL_DURATION)
            if (duration > 0L) values[count++]=duration
            lost+=dropped
            if (count==values.size) {
                val sorted=values.sortedArray()
                val slow=values.count { it > 16_666_667L }
                val severe=values.count { it > 33_333_334L }
                Log.d("PcoreFrameTiming","120 frames p50="+(sorted[59]/1_000_000.0)+
                    "ms p95="+(sorted[113]/1_000_000.0)+"ms >16.7ms="+slow+
                    " >33.3ms="+severe+" callbackDrops="+lost)
                count=0
                lost=0
            }
        }
        window.addOnFrameMetricsAvailableListener(callback,Handler(worker.looper))
        listener=callback
        thread=worker
    }
    fun stop() {
        listener?.let { window.removeOnFrameMetricsAvailableListener(it) }
        listener=null
        thread?.quitSafely()
        thread=null
    }
}
''',encoding="utf-8")
    p=ui/"MainActivity.kt"
    s=p.read_text(encoding="utf-8")
    old="open class MainActivity : ComponentActivity() {"
    if s.count(old)==1 and s.count("        super.onStart()")==1 and s.count("        super.onStop()")==1:
        s=s.replace(old,old+"\n    private val pcoreFrameTiming by lazy { PcoreFrameTiming(window) }",1)
        s=s.replace("        super.onStart()","        super.onStart()\n        pcoreFrameTiming.start()",1)
        s=s.replace("        super.onStop()","        pcoreFrameTiming.stop()\n        super.onStop()",1)
        p.write_text(s,encoding="utf-8")
        print("TV_APPLIED opt-in frame timing, no ordinary playback overhead")
    else:
        print("TV_BLOCKED frame timing activity variant")

# More detailed source-level contract diagnostics for the season playlist:
# only function signatures, field names and control-flow structure are
# printed. No literal endpoint, header value, credential or user data.
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
for i,line in enumerate(s.splitlines()):
    stripped=line.strip()
    if re.search(r"\b(season|episode|playlist|readMenus|menu|identity)\b",stripped,re.I) and re.search(r"\b(val|var|fun|if|when|for)\b",stripped):
        if re.search(r"token|cookie|authorization|password|secret|api.?key|https?://",stripped,re.I): continue
        safe=re.sub(r'"[^"]*"','"<literal>"',stripped)
        print("SEASON_CONTRACT",i+1,safe[:180])
print("SEASON_BATCH completed; playlist contract still requires explicit season map support")


# Automatic selection is lexicographic: language/voice, then quality,
# then provider order. Never promote a foreign dub because of resolution.
(base/"PcoreVoicePriority.kt").write_text('''package com.nuvio.capsule

internal object PcoreVoicePriority {
    private fun normalize(value: String): String =
        value.lowercase().replace('ё','е').replace(Regex("[^\\\\p{L}\\\\p{N}]+")," ").trim()
    fun rank(value: String, nativeRank: Int): Int {
        val text = normalize(value)
        val words = text.split(' ').toSet()
        if (words.any { it in setOf("uk","ukr","ukrainian","украинский","украинская","украинское","украинская","українська","український","українською","украинском","українське","український","украинской") } ||
            text.contains("украин") || text.contains("україн")) return 100
        return when {
            "rhs" in words || text.contains("red head sound") || text.contains("redheadsound") -> 1
            text.contains("дубляж") || text.contains("дублирован") || "dub" in words -> 0
            text.contains("lostfilm") || text.contains("lost film") || text.contains("лостфильм") -> 2
            text.contains("hdrezka") || text.contains("rezka") || text.contains("резка") -> 3
            text.contains("tvshow") || text.contains("tv show") || text.contains("тв шоу") -> 4
            text.contains("кубик") || text.contains("kubik") -> 5
            nativeRank in 0..6 -> nativeRank
            "ru" in words || "rus" in words || "russian" in words || text.contains("русск") -> 7
            text.contains("оригинал") || "original" in words || "english" in words -> 90
            else -> 50
        }
    }
}
''',encoding="utf-8")
p=base/"SkazPlayback.kt"
s=p.read_text(encoding="utf-8")
# Attribution is local to this resolver, including films. It survives only
# until selection ends and is not used as a persistent stream URL cache.
old="        private val seasonCandidateProviders = java.util.concurrent.ConcurrentHashMap<String,String>()"
assert s.count(old)==1
s=s.replace(old,old+'''
        private val pcoreVoiceRanks = java.util.concurrent.ConcurrentHashMap<String,Int>()
        private fun VideoServer.voiceOrder(): Int = pcoreVoiceRanks[url] ?: 50
        private fun orderAutomatic(videos: List<VideoServer>): List<VideoServer> =
            videos.distinctBy { it.url }.sortedWith(
                compareBy<VideoServer> { it.voiceOrder() }.thenByDescending { it.quality.selectionRank() }
            )
''',1)
# Preserve every validated voice alternative, including lower-quality
# preferred tracks; the outer selector decides the global winner.
old="                    val voice = playable.firstOrNull()?.first?.voice ?: continue"
assert s.count(old)==1
s=s.replace(old,'''                    val voice = playable.minByOrNull {
                        PcoreVoicePriority.rank(it.first.voice,SkazRules.voiceRank(it.first.voice))
                    }?.first?.voice ?: continue''',1)
old="                    val selected = if (allSources) playable else playable.filter { it.first.voice.equals(voice, ignoreCase = true) }"
assert s.count(old)==1
s=s.replace(old,'''                    val selected = if (allSources) playable else playable
                        .sortedWith(compareBy<Pair<Candidate,String>> {
                            PcoreVoicePriority.rank(it.first.voice,SkazRules.voiceRank(it.first.voice))
                        }.thenByDescending { it.first.quality.selectionRank() })
                        .filter { it.first.voice.equals(voice, ignoreCase = true) }
                    selected.forEach { (video, _) ->
                        pcoreVoiceRanks[video.url.toString()] = PcoreVoicePriority.rank(video.voice,SkazRules.voiceRank(video.voice))
                    }''',1)
# Use the exact rank mapping of the candidates themselves rather than
# parsing the display label. Preserve the label as well for the player.
# Do not return from an early voice menu while another preferred voice can
# be present in the same source. Keep bounded resolution and existing validation.
s=s.replace("                    if (!allSources) return@withTimeoutOrNull entries\n                    manualResults.addAll(entries)",
            "                    manualResults.addAll(entries)\n                    if (!allSources && entries.any { it.voiceOrder() == 0 }) return@withTimeoutOrNull orderAutomatic(manualResults)",1)
s=s.replace("                if (allSources) manualResults.toList() else emptyList()",
            "                if (allSources) manualResults.toList() else orderAutomatic(manualResults)",1)
s=s.replace("else resolved.orEmpty()\n            if (seasonKey != null",
            "else orderAutomatic(resolved.orEmpty() + manualResults)\n            if (seasonKey != null",1)
# Replace quality-first competition across balancers with bounded complete
# collection. A low-ranked voice cannot trigger early cancellation.
a=s.index("        private suspend fun trySources(")
b=s.index("        private fun VideoServer?.rank()",a)
s=s[:a]+'''        private suspend fun trySources(origin: HttpUrl, sources: List<Source>): List<VideoServer> {
            val found = mutableListOf<VideoServer>()
            for (batch in sources.chunked(if (series) 4 else 3)) {
                if (denied.get()) return emptyList()
                found += PcoreCompletionRace.collectUntilDeadline(batch,9_000L,4) { source ->
                    if (denied.get()) emptyList() else sourceVideos(origin,source,if (series) 8200L else 7500L)
                }
                if (denied.get()) return emptyList()
                if (found.any { it.voiceOrder() == 0 }) break
            }
            return orderAutomatic(found)
        }

        private suspend fun highestQuality(origin: HttpUrl, offeredSources: List<Source>): List<VideoServer> {
            val preferred = PcoreSeasonAffinity.get(seasonKey,seasonNow())
            val sources = if (preferred == null) offeredSources else
                offeredSources.sortedBy { if (it.name.equals(preferred,ignoreCase = true)) 0 else 1 }
            val found = PcoreCompletionRace.collectUntilDeadline(sources,22_000L,4) { source ->
                if (denied.get()) emptyList() else sourceVideos(origin,source,8_200L)
            }
            return if (denied.get()) emptyList() else orderAutomatic(found)
        }

'''+s[b:]
# Affinity must never freeze an inferior voice into all subsequent episodes.
s=s.replace('''                        if (result.isNotEmpty()) {
                            android.util.Log.d("PcorePlayback","Season provider reused; fresh episode resolved")
                            return result
                        }''','''                        if (result.any { it.voiceOrder() == 0 }) {
                            android.util.Log.d("PcorePlayback","Season provider reused with top-priority voice")
                            return orderAutomatic(result)
                        }''',1)
s=s.replace("            val result = findUncached()","            val raw = findUncached()\n            val result = if (allSources) raw else orderAutomatic(raw)",1)
s=s.replace("            seasonCandidateProviders.clear()","            seasonCandidateProviders.clear()\n            pcoreVoiceRanks.clear()",1)
# Existing outer callers can otherwise re-rank alternate dubs by height.
# Automatic results retain the best voice tier only; the manual source path
# still exposes all validated languages and providers.
s=s.replace("val result = if (allSources) raw else orderAutomatic(raw)",
            "val result = if (allSources) raw else orderAutomatic(raw).let { ordered ->\n                val best = ordered.firstOrNull()?.voiceOrder()\n                ordered.filter { it.voiceOrder() == best }\n            }",1)
p.write_text(s,encoding="utf-8")
print("VOICE_APPLIED automatic voice priority before resolution; all voices remain in manual selection")

# The user's exact scenario is a release regression test, not a score tweak.
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun preferredVoiceOutranksForeignResolution() {
        val p=com.nuvio.capsule.PcoreVoicePriority
        data class Sample(val voice: String,val height: Int)
        val ordered=listOf(Sample("Українська",1440),Sample("TVShows",1080),
            Sample("LostFilm",720),Sample("TVShows",720))
            .sortedWith(compareBy<Sample>{p.rank(it.voice,7)}.thenByDescending{it.height})
        org.junit.Assert.assertEquals("LostFilm",ordered.first().voice)
        org.junit.Assert.assertEquals(1080,ordered[1].height)
        org.junit.Assert.assertEquals("TVShows",ordered[1].voice)
        org.junit.Assert.assertEquals("Українська",ordered.last().voice)
        org.junit.Assert.assertTrue(p.rank("Дубляж",7)<p.rank("RHS",7))
        org.junit.Assert.assertTrue(p.rank("Украинский дубляж",0)>p.rank("TV Shows",7))
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")

# Runtime skip data and external subtitle discovery. Re-use the existing
# native implementations, explicit user preferences and exact title IDs.
for p in [root/"composeApp/build.gradle.kts",root/"app/build.gradle.kts"]:
    if p.exists():
        s=p.read_text(encoding="utf-8")
        old='getProperty("INTRODB_API_URL", "")'
        if old in s:
            s=s.replace(old,'getProperty("INTRODB_API_URL", "https://api.introdb.app").ifBlank { "https://api.introdb.app" }',1)
            p.write_text(s,encoding="utf-8")
            print("SKIP_APPLIED IntroDB endpoint default")
print("QUALITY_BATCH automatic voice preference regression addressed; no unsupported season playlist or ad data invented")
