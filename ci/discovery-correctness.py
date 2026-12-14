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
