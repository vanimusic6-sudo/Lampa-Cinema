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
