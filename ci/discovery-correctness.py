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
    a=s.index("                        val targetGenres = meta.genres.map(DiscoveryPolicy::genre).toSet()")
    b=s.index("                        result.similar.map(all::get)",a)
    block=s[a:b]
    assert "discoveryCandidates(home.sections.take(12))" in block
    s=s[:a]+'''                        val all = meta.collectionItems + meta.moreLikeThis
                        val result = DiscoveryPolicy.rank(DiscoveryPolicy.aliases(meta.type, meta.id, meta.imdbId),
                            meta.genres, library.items.take(150).flatMap { it.genres },
                            meta.collectionItems.map { candidate(it) },
                            meta.moreLikeThis.map { candidate(it, related = true) })
'''+s[b:]
    s=s.replace("                    val home by HomeRepository.uiState.collectAsStateWithLifecycle()\n","",1)
    s=s.replace("library.items, home.sections)","library.items)",1)
    p.write_text(s,encoding="utf-8")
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
    edit(p,"CURRENT_PROJECT_VERSION=188","CURRENT_PROJECT_VERSION=189")
    edit(p,"MARKETING_VERSION=1.0.29","MARKETING_VERSION=1.0.30")
else:
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1109","versionCode = 1110")
    edit(p,'versionName = "1.1.29"','versionName = "1.1.30"')
print("Disjoint franchise/recommendation rows; real smart catalog preview and refreshed saved sources")
