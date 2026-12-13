from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
res=root/("composeApp/src/commonMain/composeResources" if mobile else "app/src/main/res")
pkg="com.nuvio.app.features.collection" if mobile else "com.nuvio.tv.ui.screens.collection"
folder=ui/("features/collection" if mobile else "ui/screens/collection")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")
def imp(p,name):
    s=p.read_text(encoding="utf-8")
    if "import "+name+"\n" not in s:
        s=s.replace("\n\nimport ","\n\nimport "+name+"\nimport ",1)
        p.write_text(s,encoding="utf-8")
(folder/"DiscoveryPolicy.kt").write_text("package "+pkg+"\n\n"+"internal object DiscoveryPolicy {\n    data class Candidate(val aliases: Set<String>, val genres: List<String>, val watched: Boolean = false)\n    data class Result(val similar: List<Int>, val recommended: List<Int>)\n    fun toggleGenre(current: String?, value: String): String? {\n        if (value.toIntOrNull()?.let { it > 0 } != true) return current\n        val text = current.orEmpty().trim()\n        if (',' in text && '|' in text) return current\n        val separator = if ('|' in text) '|' else ','\n        val ids = text.split(separator).map(String::trim).filter(String::isNotEmpty).distinct().toMutableList()\n        if (!ids.remove(value)) ids.add(value)\n        return ids.joinToString(separator.toString()).ifBlank { null }\n    }\n    fun aliases(type: String, id: String, imdb: String?): Set<String> {\n        val kind = when (type.lowercase()) { \"tv\", \"series\", \"show\" -> \"series\"; else -> type.lowercase() }\n        return listOfNotNull(id.takeIf(String::isNotBlank), imdb?.takeIf(String::isNotBlank)).map { \"$kind:${it.lowercase()}\" }.toSet()\n    }\n    fun genre(value: String): String = when (val v = value.trim().lowercase().replace('ё','е')) {\n        \"боевик\", \"боевики\", \"action\" -> \"action\"\n        \"приключения\", \"adventure\" -> \"adventure\"\n        \"мультфильм\", \"мультфильмы\", \"анимация\", \"animation\" -> \"animation\"\n        \"комедия\", \"комедии\", \"comedy\" -> \"comedy\"\n        \"детектив\", \"детективы\", \"mystery\" -> \"mystery\"\n        \"криминал\", \"crime\" -> \"crime\"\n        \"ужасы\", \"horror\" -> \"horror\"\n        \"фэнтези\", \"fantasy\" -> \"fantasy\"\n        \"научная фантастика\", \"фантастика\", \"science fiction\", \"sci-fi\" -> \"science fiction\"\n        \"драма\", \"драмы\", \"drama\" -> \"drama\"\n        \"семейный\", \"семейные\", \"family\" -> \"family\"\n        \"триллер\", \"thriller\" -> \"thriller\"\n        else -> v\n    }\n    fun rank(current: Set<String>, currentGenres: List<String>, tasteGenres: List<String>, franchise: List<Candidate>, related: List<Candidate>): Result {\n        val target = currentGenres.map(::genre).filter(String::isNotBlank).toSet()\n        val taste = tasteGenres.map(::genre).filter(String::isNotBlank).groupingBy { it }.eachCount()\n        val tasteMax = (taste.values.maxOrNull() ?: 1).coerceAtLeast(1)\n        val all = franchise + related\n        // Resolve transitive identity links first. A watched IMDb alias and a\n        // TMDB-only preview may be connected by a third provider's metadata.\n        val parent = IntArray(all.size) { it }\n        fun root(index: Int): Int {\n            var node = index\n            while (parent[node] != node) {\n                parent[node] = parent[parent[node]]\n                node = parent[node]\n            }\n            return node\n        }\n        val byAlias = mutableMapOf<String, Int>()\n        all.forEachIndexed { index, candidate ->\n            candidate.aliases.forEach { alias ->\n                val prior = byAlias[alias]\n                if (prior == null) byAlias[alias] = index\n                if (prior != null) {\n                    val a = root(index)\n                    val b = root(prior)\n                    if (a != b) parent[maxOf(a,b)] = minOf(a,b)\n                }\n            }\n        }\n        val groups = all.indices.filter { all[it].aliases.isNotEmpty() }.groupBy(::root)\n        val currentGroups = groups.filterValues { members -> members.any { i -> all[i].aliases.any(current::contains) } }.keys\n        val unique = groups.keys.filterNot { it in currentGroups }\n        val genresByGroup = groups.mapValues { (_, members) ->\n            members.flatMap { all[it].genres }.map(::genre).filter(String::isNotBlank).toSet()\n        }\n        val franchiseGroups = groups.filterValues { members -> members.any { it < franchise.size } }.keys\n        val watchedGroups = groups.filterValues { members -> members.any { all[it].watched } }.keys\n        fun overlap(index: Int): Double {\n            val genres = genresByGroup[index].orEmpty()\n            if (target.isEmpty() || genres.isEmpty()) return 0.0\n            return target.intersect(genres).size.toDouble() / target.union(genres).size.coerceAtLeast(1)\n        }\n        fun affinity(index: Int): Double {\n            val genres = genresByGroup[index].orEmpty()\n            return if (genres.isEmpty()) 0.0 else genres.sumOf { (taste[it] ?: 0).toDouble() / tasteMax } / genres.size\n        }\n        val similar = unique.sortedWith(compareByDescending<Int> { it in franchiseGroups }.thenByDescending { overlap(it) }.thenBy { it })\n        val recommended = unique.filter { i ->\n            i !in franchiseGroups && i !in watchedGroups &&\n                (overlap(i) > 0 || target.isEmpty() && affinity(i) > 0)\n        }.sortedWith(compareByDescending<Int> { overlap(it) * 0.8 + affinity(it) * 0.2 }.thenBy { it })\n        return Result(similar.take(32), recommended.take(20))\n    }\n}\n",encoding="utf-8")
tests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/collection" if mobile else "app/src/test/java/com/nuvio/tv/ui/screens/collection")
tests.mkdir(parents=True,exist_ok=True)
(tests/"DiscoveryPolicyTest.kt").write_text("package "+pkg+"\n\n"+"class DiscoveryPolicyTest {\n    @org.junit.Test fun genreEditorPreservesExpressions() {\n        val p = DiscoveryPolicy\n        org.junit.Assert.assertEquals(\"16\",p.toggleGenre(null,\"16\"))\n        org.junit.Assert.assertEquals(\"16,35\",p.toggleGenre(\"16\",\"35\"))\n        org.junit.Assert.assertEquals(\"35\",p.toggleGenre(\"16,35\",\"16\"))\n        org.junit.Assert.assertNull(p.toggleGenre(\"35\",\"35\"))\n        org.junit.Assert.assertEquals(\"16|35|27\",p.toggleGenre(\"16|35\",\"27\"))\n        org.junit.Assert.assertEquals(\"16|35,27\",p.toggleGenre(\"16|35,27\",\"80\"))\n        org.junit.Assert.assertEquals(\"16\",p.toggleGenre(\"16\",\"bad\"))\n    }\n    @org.junit.Test fun franchiseAndWatchedAreNotSuggestedAgain() {\n        val p = DiscoveryPolicy\n        fun item(id: String, genres: List<String>, watched: Boolean = false, imdb: String? = null) =\n            DiscoveryPolicy.Candidate(p.aliases(\"movie\",id,imdb),genres,watched)\n        val franchise = listOf(item(\"a\",listOf(\"Fantasy\")),item(\"b\",listOf(\"Fantasy\"),true,\"tt2\"))\n        val related = listOf(item(\"x\",listOf(\"Horror\")),item(\"y\",listOf(\"Фэнтези\",\"Комедия\")),\n            item(\"z\",listOf(\"Fantasy\"),true),item(\"alias\",listOf(\"Fantasy\"),false,\"tt2\"),item(\"d\",listOf(\"Fantasy\",\"Adventure\")))\n        val r = p.rank(p.aliases(\"movie\",\"a\",null),listOf(\"фэнтези\"),listOf(\"Comedy\",\"Comedy\"),franchise,related)\n        org.junit.Assert.assertEquals(1,r.similar.first())\n        org.junit.Assert.assertFalse(0 in r.similar)\n        org.junit.Assert.assertFalse(5 in r.similar)\n        org.junit.Assert.assertEquals(listOf(3,6),r.recommended)\n        org.junit.Assert.assertTrue(p.rank(emptySet(),emptyList(),emptyList(),emptyList(),related).recommended.isEmpty())\n        org.junit.Assert.assertEquals(p.aliases(\"tv\",\"tmdb:1\",\"tt1\"),p.aliases(\"series\",\"tmdb:1\",\"tt1\"))\n    }\n\n    @org.junit.Test fun transitiveIdentityExcludesCurrentAndWatchedAcrossProviders() {\n        val p = DiscoveryPolicy\n        fun c(vararg ids: String, watched: Boolean = false) =\n            DiscoveryPolicy.Candidate(ids.toSet(), listOf(\"Fantasy\"), watched)\n        val list = listOf(c(\"tmdb:10\"), c(\"imdb:tt10\",\"tmdb:10\"),\n            c(\"imdb:tt10\",watched = true), c(\"tmdb:11\"), c(\"imdb:tt11\",\"tmdb:11\"),\n            c(\"tmdb:12\"))\n        val r = p.rank(setOf(\"imdb:tt11\"),listOf(\"Fantasy\"),emptyList(),emptyList(),list)\n        org.junit.Assert.assertEquals(listOf(0,5),r.similar)\n        org.junit.Assert.assertEquals(listOf(5),r.recommended)\n    }\n}\n",encoding="utf-8")
strings={
"pcore_starter_collections":("Add starter collections","Добавить готовые подборки"),
"pcore_starter_title":("Genre mixes","Сочетания жанров"),
"pcore_recipe_magic":("Animated fantasy adventures","Мультфильмы о волшебных приключениях"),
"pcore_recipe_horror":("Mystery and horror","Детективы и ужасы"),
"pcore_recipe_funny":("Animated mystery comedies","Рисованные детективные комедии"),
"pcore_recipe_space":("Science fiction thrillers","Фантастические триллеры"),
"pcore_recipe_family":("Family adventures","Семейные приключения"),
"pcore_recommended":("Recommended for you","Рекомендованное"),
"pcore_mystery":("Mystery","Детектив"),
"pcore_fantasy":("Fantasy","Фэнтези"),
"pcore_thriller":("Thriller","Триллер"),
"pcore_family":("Family","Семейные"),
}
for ix,lang in enumerate(["values","values-ru"]):
    p=res/lang/"strings.xml"
    edit(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v[ix]}</string>\n' for k,v in strings.items())+"</resources>")
    ET.parse(p)
if mobile:
    p=folder/"CollectionEditorScreen.kt"
    edit(p,"CollectionEditorRepository.updateTmdbFilters { it.copy(withGenres = value) }","CollectionEditorRepository.updateTmdbFilters { it.copy(withGenres = DiscoveryPolicy.toggleGenre(it.withGenres, value)) }")
    edit(p,"chips = tmdbGenreQuickChips(state.tmdbMediaType),","chips = tmdbGenreQuickChips(state.tmdbMediaType),\n                                selectedValues = state.tmdbFilters.withGenres.orEmpty().split(',', '|').map(String::trim).toSet(),")
    edit(p,"    chips: List<Pair<String, String>>,\n    onSelect: (String) -> Unit,","    chips: List<Pair<String, String>>,\n    selectedValues: Set<String> = emptySet(),\n    onSelect: (String) -> Unit,")
    a=p.read_text(encoding="utf-8")
    start=a.index("private fun TmdbQuickChips(");end=a.index("private fun tmdbGenreQuickChips",start)
    part=a[start:end].replace("selected = false,","selected = value in selectedValues,")
    p.write_text(a[:start]+part+a[end:],encoding="utf-8")
    edit(p,'            stringResource(Res.string.collections_editor_tmdb_genre_horror) to "27",','''            stringResource(Res.string.collections_editor_tmdb_genre_horror) to "27",
            stringResource(Res.string.pcore_mystery) to "9648",
            stringResource(Res.string.pcore_fantasy) to "14",
            stringResource(Res.string.pcore_thriller) to "53",
            stringResource(Res.string.pcore_family) to "10751",''')
    for name in ("pcore_mystery","pcore_fantasy","pcore_thriller","pcore_family"):
        if "import nuvio.composeapp.generated.resources.*" not in p.read_text(encoding="utf-8"): imp(p,"nuvio.composeapp.generated.resources."+name)
    p=folder/"CollectionManagementScreen.kt"
    edit(p,"    onNavigateToEditor: (String?) -> Unit,\n) {","    onNavigateToEditor: (String?) -> Unit,\n    onOpenFolder: (String, String, String) -> Unit = { _, _, _ -> },\n) {")
    edit(p,"    val collections by CollectionRepository.collections.collectAsState()","""    val collections by CollectionRepository.collections.collectAsState()
    val recipeTitles = listOf(stringResource(Res.string.pcore_recipe_magic), stringResource(Res.string.pcore_recipe_horror),
        stringResource(Res.string.pcore_recipe_funny), stringResource(Res.string.pcore_recipe_space), stringResource(Res.string.pcore_recipe_family))
    val starterTitle = stringResource(Res.string.pcore_starter_title)""")
    edit(p,"        if (collections.isNotEmpty()) {\n            item { NuvioSectionLabel","""        if (collections.none { it.id == "pcore-genre-mixes-v1" }) {
            item {
                NuvioPrimaryButton(text = stringResource(Res.string.pcore_starter_collections), onClick = {
                    CollectionRepository.initialize()
                    if (CollectionRepository.getCollection("pcore-genre-mixes-v1") == null) {
                        val genres = listOf("16,14,12", "9648,27", "9648,35,16", "878,53", "10751,12")
                        CollectionRepository.addCollection(Collection("pcore-genre-mixes-v1", starterTitle, folders =
                            genres.mapIndexed { i, genre ->
                                CollectionFolder(id = "mix-$i", title = recipeTitles[i], sources = listOf(
                                    CollectionSource(provider = "tmdb", tmdbSourceType = "DISCOVER",
                                        title = recipeTitles[i], mediaType = "movie", sortBy = "popularity.desc",
                                        filters = TmdbCollectionFilters(withGenres = genre, voteCountGte = 20))
                                ))
                            }))
                    }
                })
            }
        }
        collections.forEach { collection ->
            if (collection.folders.isNotEmpty()) item(key = "pcore-browse-"+collection.id) {
                NuvioSurfaceCard {
                    Text(collection.title, style = MaterialTheme.typography.titleMedium)
                    collection.folders.forEach { folder ->
                        androidx.compose.material3.TextButton(onClick = { onOpenFolder(collection.id, folder.id, folder.title) }) {
                            Text(folder.title)
                        }
                    }
                }
            }
        }
        if (collections.isNotEmpty()) {
            item { NuvioSectionLabel""")
    p=ui/"SettingsDestinations.kt"
    edit(p,"        onBack = onBack,\n        onNavigateToEditor = { collectionId ->","""        onBack = onBack,
        onOpenFolder = { collectionId, folderId, title ->
            navController.navigate(FolderDetailRoute(collectionId = collectionId, folderId = folderId, title = title))
        },
        onNavigateToEditor = { collectionId ->""")
    # Keep the existing More Like This provider and settings, add a second rail
    # calculated only from available candidates and active-profile library.
    p=ui/"features/details/MetaDetailsScreen.kt"
    imp(p,"com.nuvio.app.features.collection.DiscoveryPolicy")
    imp(p,"nuvio.composeapp.generated.resources.pcore_recommended")
    edit(p,"                    meta.moreLikeThis.isNotEmpty()\n                }","                    meta.moreLikeThis.isNotEmpty() || meta.collectionItems.isNotEmpty()\n                }")
    s=p.read_text(encoding="utf-8")
    start=s.index("            MetaScreenSectionKey.MORE_LIKE_THIS -> {",s.index("private fun ConfiguredMetaSections("))
    end=s.index("\n        }\n    }",start)
    s=s[:start]+'''            MetaScreenSectionKey.MORE_LIKE_THIS -> {
                if (hasMoreLikeThisSection) {
                    val library by LibraryRepository.uiState.collectAsStateWithLifecycle()
                    val rows = remember(meta, watchedKeys, fullyWatchedSeriesKeys, library.items) {
                        fun candidate(item: MetaPreview) = DiscoveryPolicy.Candidate(
                            DiscoveryPolicy.aliases(item.type, item.id, item.imdbId),
                            item.genres,
                            WatchingState.isPosterWatched(watchedKeys, item, fullyWatchedSeriesKeys) ||
                                (item.imdbId?.let { WatchingState.isPosterWatched(watchedKeys, item.copy(id = it), fullyWatchedSeriesKeys) } == true)
                        )
                        val all = meta.collectionItems + meta.moreLikeThis
                        val result = DiscoveryPolicy.rank(DiscoveryPolicy.aliases(meta.type, meta.id, meta.imdbId),
                            meta.genres, library.items.take(150).flatMap { it.genres },
                            meta.collectionItems.map(::candidate), meta.moreLikeThis.map(::candidate))
                        result.similar.map(all::get) to result.recommended.map(all::get)
                    }
                    if (rows.first.isNotEmpty()) DetailPosterRailSection(
                        title = stringResource(Res.string.details_more_like_this),
                        items = rows.first,
                        watchedKeys = watchedKeys,
                        fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                        showHeader = showHeader,
                        horizontalScrollPadding = horizontalScrollPadding,
                        onPosterClick = onOpenMeta,
                    )
                    if (rows.second.isNotEmpty()) DetailPosterRailSection(
                        title = stringResource(Res.string.pcore_recommended),
                        items = rows.second,
                        watchedKeys = watchedKeys,
                        fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                        showHeader = true,
                        horizontalScrollPadding = horizontalScrollPadding,
                        onPosterClick = onOpenMeta,
                    )
                }
            }'''+s[end:]
    p.write_text(s,encoding="utf-8")
    p=ui/"features/player/OpeningOverlay.kt"
    # Preserve the logo silhouette; only the progress overlay restores full color.
    edit(p,"                                model = logoUrl,\n                                contentDescription = null,","""                                model = logoUrl,
                                colorFilter = if (progressActive) androidx.compose.ui.graphics.ColorFilter.colorMatrix(
                                    remember { androidx.compose.ui.graphics.ColorMatrix().apply { setToSaturation(0f) } }
                                ) else null,
                                contentDescription = null,""")
    edit(p,"alpha = if (progressActive) 0.25f else contentAlpha","alpha = if (progressActive) 0.6f else contentAlpha")
    p=ui/"features/player/PlayerPlaybackOverlays.kt"
    edit(p,"            progress = p2pInitialLoadingProgress,","""            progress = p2pInitialLoadingProgress ?: ((playbackSnapshot.bufferedPositionMs - playbackSnapshot.positionMs)
                .coerceAtLeast(0L) / 5_000f).coerceIn(0f, 0.98f),""")
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=183","CURRENT_PROJECT_VERSION=184")
    edit(p,"MARKETING_VERSION=1.0.24","MARKETING_VERSION=1.0.25")
else:
    p=folder/"CollectionEditorTmdbPicker.kt"
    edit(p,"onSelect = { onFiltersChange(filters.copy(withGenres = it)) }","onSelect = { onFiltersChange(filters.copy(withGenres = DiscoveryPolicy.toggleGenre(filters.withGenres, it))) }")
    edit(p,"chips = tmdbGenreQuickChips(uiState.tmdbMediaType),","chips = tmdbGenreQuickChips(uiState.tmdbMediaType),\n            selectedValues = filters.withGenres.orEmpty().split(',', '|').map(String::trim).toSet(),")
    edit(p,"    chips: List<Pair<String, String>>,\n    onSelect: (String) -> Unit","    chips: List<Pair<String, String>>,\n    selectedValues: Set<String> = emptySet(),\n    onSelect: (String) -> Unit")
    a=p.read_text(encoding="utf-8")
    start=a.index("private fun TmdbQuickChips(");end=a.index("private fun tmdbGenreQuickChips",start)
    p.write_text(a[:start]+a[start:end].replace("selected = false,","selected = value in selectedValues,")+a[end:],encoding="utf-8")
    edit(p,'            stringResource(R.string.collections_editor_tmdb_genre_horror) to "27",','''            stringResource(R.string.collections_editor_tmdb_genre_horror) to "27",
            stringResource(R.string.pcore_mystery) to "9648",
            stringResource(R.string.pcore_fantasy) to "14",
            stringResource(R.string.pcore_thriller) to "53",
            stringResource(R.string.pcore_family) to "10751",''')
    p=folder/"CollectionManagementViewModel.kt"
    edit(p,"    fun deleteCollection(collectionId: String) {",'''    private var starterJob: kotlinx.coroutines.Job? = null

    fun addStarterCollections() {
        if (starterJob?.isActive == true) return
        starterJob = viewModelScope.launch {
            if (collectionsDataStore.getCurrentCollections().any { it.id == "pcore-genre-mixes-v1" }) return@launch
            val titles = listOf(R.string.pcore_recipe_magic, R.string.pcore_recipe_horror,
                R.string.pcore_recipe_funny, R.string.pcore_recipe_space, R.string.pcore_recipe_family).map(context::getString)
            val genres = listOf("16,14,12", "9648,27", "9648,35,16", "878,53", "10751,12")
            collectionsDataStore.addCollection(Collection(
                id = "pcore-genre-mixes-v1", title = context.getString(R.string.pcore_starter_title),
                folders = genres.mapIndexed { i, genre ->
                    com.nuvio.tv.domain.model.CollectionFolder(id = "mix-$i", title = titles[i],
                        sources = listOf(com.nuvio.tv.domain.model.TmdbCollectionSource(
                            sourceType = com.nuvio.tv.domain.model.TmdbCollectionSourceType.DISCOVER,
                            title = titles[i],
                            filters = com.nuvio.tv.domain.model.TmdbCollectionFilters(withGenres = genre, voteCountGte = 20)
                        )))
                }
            ))
            collectionSyncService.triggerPush()
        }
    }

    fun deleteCollection(collectionId: String) {''')
    p=folder/"CollectionManagementScreen.kt"
    edit(p,"    onBack: () -> Unit\n) {\n    val uiState by viewModel.uiState.collectAsStateWithLifecycle()","    onBack: () -> Unit,\n    onOpenFolder: (String, String) -> Unit = { _, _ -> }\n) {\n    val uiState by viewModel.uiState.collectAsStateWithLifecycle()")
    edit(p,"        Spacer(modifier = Modifier.height(NuvioTheme.spacing.xl))\n\n        if (uiState.collections.isEmpty())","""        if (uiState.collections.none { it.id == "pcore-genre-mixes-v1" }) {
            NuvioButton(onClick = viewModel::addStarterCollections) {
                Text(stringResource(R.string.pcore_starter_collections))
            }
        }
        Spacer(modifier = Modifier.height(NuvioTheme.spacing.xl))

        if (uiState.collections.isEmpty())""")
    edit(p,"                        onMoveDown = { viewModel.moveDown(index) }\n                    )","""                        onMoveDown = { viewModel.moveDown(index) }
                    )
                    if (collection.folders.isNotEmpty()) {
                        androidx.compose.foundation.lazy.LazyRow(
                            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 6.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            itemsIndexed(collection.folders, key = { _, folder -> folder.id }) { _, folder ->
                                NuvioButton(onClick = {
                                    lastFocusedId = collection.id
                                    onOpenFolder(collection.id, folder.id)
                                }) { Text(folder.title, maxLines = 1) }
                            }
                        }
                    }""")
    p=ui/"ui/navigation/NuvioNavHost.kt"
    edit(p,"            com.nuvio.tv.ui.screens.collection.CollectionManagementScreen(\n                onNavigateToEditor",'''            com.nuvio.tv.ui.screens.collection.CollectionManagementScreen(
                onOpenFolder = { collectionId, folderId ->
                    navController.navigate(Screen.FolderDetail.createRoute(collectionId, folderId))
                },
                onNavigateToEditor''')
    p=ui/"MainActivity.kt"
    imp(p,"androidx.compose.material.icons.filled.Folder")
    edit(p,"                            add(Screen.Library.route)\n                            add(Screen.Settings.route)","                            add(Screen.Library.route)\n                            add(Screen.Collections.route)\n                            add(Screen.Settings.route)")
    edit(p,"                    val strNavLibrary = stringResource(R.string.nav_library)","                    val strNavLibrary = stringResource(R.string.nav_library)\n                    val strNavCollections = stringResource(R.string.collections_header)")
    edit(p,"                        strNavLibrary,\n                        strNavSettings,","                        strNavLibrary,\n                        strNavCollections,\n                        strNavSettings,")
    edit(p,"                            add(\n                                DrawerItem(\n                                    route = Screen.Settings.route,","""                            add(
                                DrawerItem(
                                    route = Screen.Collections.route,
                                    label = strNavCollections,
                                    icon = Icons.Default.Folder
                                )
                            )
                            add(
                                DrawerItem(
                                    route = Screen.Settings.route,""")
    # Ensure panel content is not abruptly exposed by the animated clip.
    edit(p,"                    .graphicsLayer { alpha = 1f - sidebarMotion.value },","                    .graphicsLayer { alpha = (1f - sidebarMotion.value * 3f).coerceIn(0f, 1f) },")
    edit(p,"                    panelShape = panelShape,\n                    drawerItemFocusRequesters","                    panelShape = panelShape,\n                    revealProgress = sidebarMotion,\n                    drawerItemFocusRequesters")
    p=ui/"ModernSidebarBlurPanel.kt"
    edit(p,"    panelShape: RoundedCornerShape,\n    drawerItemFocusRequesters","    panelShape: RoundedCornerShape,\n    revealProgress: androidx.compose.runtime.State<Float>,\n    drawerItemFocusRequesters")
    edit(p,"                modifier = Modifier.offset(y = (-12).dp),","""                modifier = Modifier.offset(y = (-12).dp).graphicsLayer {
                    val progress = revealProgress.value
                    alpha = ((progress - 0.2f) / 0.65f).coerceIn(0f, 1f)
                    translationY = 10.dp.toPx() * (1f - progress)
                    compositingStrategy = androidx.compose.ui.graphics.CompositingStrategy.ModulateAlpha
                },""")
    # Use existing profile-scoped library and watched-state flows, no network fan-out.
    p=ui/"ui/screens/detail/MetaDetailsUiState.kt"
    edit(p,"    val relatedWatchedStatus: Map<String, Boolean> = emptyMap(),","    val relatedWatchedStatus: Map<String, Boolean> = emptyMap(),\n    val recommendationTasteGenres: List<String> = emptyList(),")
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    edit(p,"        observeRelatedWatchedStatus()","""        observeRelatedWatchedStatus()
        viewModelScope.launch {
            libraryRepository.libraryItems.collectLatest { items ->
                val genres = items.sortedByDescending { it.listedAt }.take(150).flatMap { it.genres }
                _uiState.update { if (it.recommendationTasteGenres == genres) it else it.copy(recommendationTasteGenres = genres) }
            }
        }""")
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    imp(p,"com.nuvio.tv.ui.screens.collection.DiscoveryPolicy")
    edit(p,"                    relatedWatchedStatus = uiState.relatedWatchedStatus,","                    relatedWatchedStatus = uiState.relatedWatchedStatus,\n                    recommendationTasteGenres = uiState.recommendationTasteGenres,")
    edit(p,"    relatedWatchedStatus: Map<String, Boolean> = emptyMap(),","    relatedWatchedStatus: Map<String, Boolean> = emptyMap(),\n    recommendationTasteGenres: List<String> = emptyList(),")
    edit(p,"    val hasMoreLikeThisSection = moreLikeThis.isNotEmpty()","""    val discoveryRows = remember(meta.id, meta.imdbId, meta.genres, collection, moreLikeThis, relatedWatchedStatus, recommendationTasteGenres) {
        fun candidate(item: MetaPreview) = DiscoveryPolicy.Candidate(
            DiscoveryPolicy.aliases(item.apiType, item.id, item.imdbId),
            item.genres,
            relatedWatchedStatus["${item.id}|${item.apiType}"] == true ||
                (item.imdbId?.let { relatedWatchedStatus["$it|${item.apiType}"] } == true)
        )
        val all = collection + moreLikeThis
        val ranked = DiscoveryPolicy.rank(DiscoveryPolicy.aliases(meta.apiType, meta.id, meta.imdbId),
            meta.genres, recommendationTasteGenres, collection.map(::candidate), moreLikeThis.map(::candidate))
        ranked.similar.map(all::get) to ranked.recommended.map(all::get)
    }
    val recommendedListState = rememberLazyListState(prefetchStrategy = nestedPrefetchStrategy)
    val recommendedSectionFocusRequester = remember { FocusRequester() }
    val hasMoreLikeThisSection = discoveryRows.first.isNotEmpty()""")
    edit(p,"                                    items = moreLikeThis,\n                                    listState = moreLikeThisListState,","                                    items = discoveryRows.first,\n                                    listState = moreLikeThisListState,")
    edit(p,"                    val hasItemsBelow = meta.networks.isNotEmpty()","                    val hasItemsBelow = discoveryRows.second.isNotEmpty() || meta.networks.isNotEmpty()")
    s=p.read_text(encoding="utf-8")
    a=s.index("                            PeopleSectionTab.CAST -> {\n                                CastSection(")
    b=s.index("                            PeopleSectionTab.TRAILER -> {",a)
    block=s[a:b].replace("downFocusRequester = if (shouldShowCommentsSection && canToggleEpisodeComments) commentsSelectedModeFocusRequester else null,",
       "downFocusRequester = if (discoveryRows.second.isNotEmpty()) recommendedSectionFocusRequester else if (shouldShowCommentsSection && canToggleEpisodeComments) commentsSelectedModeFocusRequester else null,")
    s=s[:a]+block+s[b:]
    needle="            // Collection as separate section when there are too many tabs"
    assert s.count(needle)==1
    s=s.replace(needle,'''            if (discoveryRows.second.isNotEmpty()) {
                item(key = "pcore_recommended", contentType = "horizontal_row") {
                    CollectionSection(
                        items = discoveryRows.second,
                        listState = recommendedListState,
                        title = stringResource(R.string.pcore_recommended),
                        posterCardCornerRadius = posterCardCornerRadiusDp.dp,
                        sectionFocusRequester = recommendedSectionFocusRequester,
                        windowResetKey = meta.id,
                        onItemClick = { item -> onNavigateToDetail(item.id, item.apiType, item.sourceAddonBaseUrl) },
                        onItemLongPress = { item -> onPosterLongPress(item) },
                        onItemFocused = { restorePinnedDetailPageIfNudge() }
                    )
                }
            }

'''+needle)
    p.write_text(s,encoding="utf-8")
    # Actual Media3 response code. No access-control evasion or forced retries
    # of 401/403/429; keep HTTP failure distinct from unavailable metadata.
    p=ui/"ui/components/TrailerPlayer.kt"
    edit(p,"                        val code = TrailerFailureCode.safe(error.errorCodeName)","""                        val response = generateSequence<Throwable>(error) { it.cause?.takeUnless { cause -> cause === it } }
                            .take(12).filterIsInstance<androidx.media3.datasource.HttpDataSource.InvalidResponseCodeException>()
                            .firstOrNull()?.responseCode
                        val code = if (response != null && response in 100..599) "HTTP_$response"
                            else TrailerFailureCode.safe(error.errorCodeName)""")
    # Use a distinct buffer-readiness estimate for non-P2P playback. Collect
    # high-frequency timeline data only in the loading overlay, not the player root.
    p=ui/"ui/screens/player/PlayerScreen.kt"
    edit(p,"        LoadingOverlay(\n            visible = uiState.showLoadingOverlay && uiState.error == null && !postPlayRecommendationState.isVisible,","""        if (uiState.showLoadingOverlay && uiState.error == null && !postPlayRecommendationState.isVisible) {
            val startupTimeline by viewModel.playbackTimeline.collectAsState()
            val startupFill = ((startupTimeline.bufferedPosition - startupTimeline.currentPosition).coerceAtLeast(0L) / 5_000f).coerceIn(0f, 0.98f)
            LoadingOverlay(
            visible = true,""")
    edit(p,"            progress = uiState.loadingProgress,\n            modifier = Modifier\n                .fillMaxSize()\n                .zIndex(2f)\n        )","            progress = uiState.loadingProgress ?: startupFill,\n            modifier = Modifier\n                .fillMaxSize()\n                .zIndex(2f)\n            )\n        }")
    # Keep the original visibility animation mounted; avoid an abrupt cut at
    # first frame by collecting progress only in the child.
    s=p.read_text(encoding="utf-8")
    a=s.index("        if (uiState.showLoadingOverlay && uiState.error == null && !postPlayRecommendationState.isVisible) {")
    b=s.index("\n\n        if (uiState.playbackIssueReportsEnabled",a)
    s=s[:a]+'''        PcoreLoadingOverlayHost(
            viewModel = viewModel,
            visible = uiState.showLoadingOverlay && uiState.error == null && !postPlayRecommendationState.isVisible,
            backdropUrl = uiState.backdrop, logoUrl = uiState.logo, title = uiState.title,
            message = uiState.loadingMessage.takeIf { uiState.showPlayerLoadingStatus || uiState.isTorrentStream },
            progress = uiState.loadingProgress,
            modifier = Modifier.fillMaxSize().zIndex(2f)
        )'''+s[b:]
    s+='''
@Composable
private fun PcoreLoadingOverlayHost(
    viewModel: PlayerViewModel, visible: Boolean, backdropUrl: String?, logoUrl: String?,
    title: String?, message: String?, progress: Float?, modifier: Modifier
) {
    val estimate = if (visible && progress == null) {
        val timeline by viewModel.playbackTimeline.collectAsState()
        ((timeline.bufferedPosition - timeline.currentPosition).coerceAtLeast(0L) / 5_000f).coerceIn(0f, 0.98f)
    } else if (visible) progress else 1f
    LoadingOverlay(visible, backdropUrl, logoUrl, title, message, estimate, modifier)
}
'''
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/player/LoadingOverlay.kt"
    edit(p,"                                model = logoRequest,\n                                contentDescription = stringResource(R.string.cd_loading_logo),","""                                model = logoRequest,
                                colorFilter = if (isLogoFillActive) androidx.compose.ui.graphics.ColorFilter.colorMatrix(
                                    remember { androidx.compose.ui.graphics.ColorMatrix().apply { setToSaturation(0f) } }
                                ) else null,
                                contentDescription = stringResource(R.string.cd_loading_logo),""")
    edit(p,"alpha = if (isLogoFillActive) 0.25f else logoAlpha","alpha = if (isLogoFillActive) 0.6f else logoAlpha")
    # Do not let a paused buffering player be spuriously seeked or an old
    # watchdog affect a replaced player instance.
    p=ui/"ui/screens/player/PlayerRuntimeControllerObservers.kt"
    edit(p,"    if (player.playbackState != Player.STATE_BUFFERING) return\n\n    stallWatchdogJob","    if (player.playbackState != Player.STATE_BUFFERING || !player.playWhenReady || userPausedManually) return\n\n    stallWatchdogJob")
    edit(p,"            if (livePlayer.playbackState != Player.STATE_BUFFERING) {","            if (livePlayer !== player || !livePlayer.playWhenReady || userPausedManually || livePlayer.playbackState != Player.STATE_BUFFERING) {")
    edit(p,"        if (hasRenderedFirstFrame) return@launch\n        if (livePlayer.playbackState != Player.STATE_READY)","        if (livePlayer !== player || userPausedManually || hasRenderedFirstFrame) return@launch\n        if (livePlayer.playbackState != Player.STATE_READY)")
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1104","versionCode = 1105")
    edit(p,'versionName = "1.1.24"','versionName = "1.1.25"')
print("Editable genre mixes, profile-aware related rows, measured loading-logo fill and TV navigation refinements")

# Add starter collection only once, inside the active profile's atomic edit.
if not mobile:
    p=ui/"data/local/CollectionsDataStore.kt"
    edit(p,"    suspend fun updateCollection(collection: Collection) {",'''    suspend fun addCollectionIfAbsent(collection: Collection) {
        val profileId = profileManager.activeProfileId.value
        store(profileId).edit { prefs ->
            val current = parseCollections(prefs[collectionsKey])
            if (current.none { it.id == collection.id }) {
                prefs[collectionsKey] = gson.toJson((current + collection).map { it.toSerializable() })
            }
        }
    }

    suspend fun updateCollection(collection: Collection) {''')
    p=folder/"CollectionManagementViewModel.kt"
    edit(p,'            if (collectionsDataStore.getCurrentCollections().any { it.id == "pcore-genre-mixes-v1" }) return@launch\n',"")
    edit(p,"            collectionsDataStore.addCollection(Collection(","            collectionsDataStore.addCollectionIfAbsent(Collection(")
    # Choose the profile on launch unless the existing, explicitly enabled
    # remember-last-profile setting already selected it.
    p=ui/"MainActivity.kt"
    edit(p,"!hasSelectedProfileThisSession && (profiles.size > 1 || activeProfileHasPin)","!hasSelectedProfileThisSession && (profiles.isNotEmpty() || activeProfileHasPin)")
    # Guard the delayed decoder rebuild against stale player references and
    # preserve the user's pause intent. Do not trigger a restart for inactivity.
    p=ui/"ui/screens/player/PlayerRuntimeControllerObservers.kt"
    edit(p,'''    scope.launch {
        yield()
        runCatching {
            releasePlayer(flushPlaybackState = true, keepTorrentStream = true)
            reinitializeCurrentStream()
        }.onFailure { e ->''','''    val expectedPlayer = _exoPlayer
    val expectedUrl = currentStreamUrl
    scope.launch {
        yield()
        if (_exoPlayer !== expectedPlayer || currentStreamUrl != expectedUrl || isReleasingPlayer) return@launch
        val paused = userPausedManually
        try {
            releasePlayer(flushPlaybackState = true, keepTorrentStream = true)
            reinitializeCurrentStream(startPaused = paused)
        } catch (cancelled: kotlinx.coroutines.CancellationException) {
            throw cancelled
        } catch (e: Exception) {''')
else:
    p=ui/"AppGate.kt"
    edit(p,'''        autoSkipProfileSelection = true
        if (profiles.size == 1) {
            val onlyProfile = profiles.first()
            if (onlyProfile.pinEnabled) {
                gateScreen = AppGateScreen.ProfileSelection.name
                return
            }
            selectProfile(onlyProfile, sync = syncOnEnter)
            gateScreen = AppGateScreen.Main.name
            autoSkipProfileSelection = false
        } else {
            gateScreen = AppGateScreen.ProfileSelection.name
        }''','''        autoSkipProfileSelection = false
        gateScreen = AppGateScreen.ProfileSelection.name''')
    edit(p,'''            if (profileState.profiles.size != 1) return@LaunchedEffect

            val onlyProfile = profileState.profiles.first()
            if (onlyProfile.pinEnabled) return@LaunchedEffect

            selectProfile(onlyProfile, sync = true)
            gateScreen = AppGateScreen.Main.name
            autoSkipProfileSelection = false''','''            if (profileState.profiles.isNotEmpty()) autoSkipProfileSelection = false''')
# Existing profile-aware collection storage and synchronization remain intact.
# The editor now exposes mystery, family and action/adventure for TV series too.
p=folder/("CollectionEditorScreen.kt" if mobile else "CollectionEditorTmdbPicker.kt")
prefix="Res.string." if mobile else "R.string."
needle='            stringResource('+prefix+'collections_editor_tmdb_genre_reality) to "10764"'
edit(p,needle,'''            stringResource('''+prefix+'''pcore_mystery) to "9648",
            stringResource('''+prefix+'''pcore_family) to "10751",
            stringResource('''+prefix+'''collections_editor_tmdb_genre_adventure) to "10759",
'''+needle)
print("Compile corrections, atomic starter collections, more genre combinations, profile gate and stale player guard")
