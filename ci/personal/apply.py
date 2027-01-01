"""Install per-profile TV library navigation and the Android catalog additions."""
from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=='mobile'
here=Path(__file__).parent
base=root/('composeApp/src/androidMain/kotlin/com/nuvio/capsule' if mobile else 'app/src/main/java/com/nuvio/capsule')
ui=root/('composeApp/src/commonMain/kotlin/com/nuvio/app' if mobile else 'app/src/main/java/com/nuvio/tv')
folder=ui/('features/collection' if mobile else 'ui/screens/collection')
def sub(s,a,b,n=1):
    if s.count(a)!=n: raise ValueError(f"{a[:88]!r} expected {n}, found {s.count(a)}")
    return s.replace(a,b)
def edit(p,a,b,n=1):
    p.write_text(sub(p.read_text(),a,b,n))
def put(p,name):
    p.mkdir(parents=True,exist_ok=True)
    (p/name).write_text((here/name).read_text())

# Keep the home screen's previous feed order. Extra browse-only feeds use
# the real paged providers, including original-language evidence for anime.
p=base/'CapsuleSources.kt'
edit(p,'        Shelf("movie", "cub-search",','''        Shelf("series", "cub-animation", "Мультсериалы", 16),
        Shelf("movie", "cub-anime", "Аниме • Фильмы", 16),
        Shelf("series", "cub-anime", "Аниме • Сериалы", 16),
        Shelf("movie", "cub-comedy", "Комедии", 35),
        Shelf("movie", "cub-drama", "Драмы", 18),
        Shelf("movie", "cub-detective", "Детективы", 9648),
        Shelf("movie", "cub-documentary", "Документальные", 99),
        Shelf("movie", "cub-family", "Семейное кино", 10751),
        Shelf("movie", "cub-adventure", "Приключения", 12),
        Shelf("series", "cub-scifi", "Фантастика и фэнтези", 10765),
        Shelf("movie", "cub-search",''')
edit(p,'put("showInHome", shelf.id != "cub-search")','''put("showInHome", shelf.id !in setOf("cub-search","cub-anime","cub-detective","cub-documentary","cub-family","cub-adventure") &&
                        !(shelf.type=="movie" && shelf.id in setOf("cub-comedy","cub-drama")) &&
                        !(shelf.type=="series" && shelf.id in setOf("cub-animation","cub-scifi")))''')
edit(p,'                shelf.genre != null -> cub.genre(sourceType, shelf.genre, page)','''                id == "cub-anime" -> cub.anime(sourceType,page)
                shelf.genre != null -> cub.genre(sourceType, shelf.genre, page)''')
edit(p,'                shelf.genre != null -> "discover/$sourceType"','''                id == "cub-anime" -> "discover/$sourceType" to mapOf("with_genres" to "16","with_original_language" to "ja")
                shelf.genre != null -> "discover/$sourceType"''')
edit(p,'        val decorated = withTimeoutOrNull(2_000) { cub.withRegionalArtwork(items) } ?: items','''        val scoped = if (id == "cub-anime") items.filter {
            it.originalLanguage == "ja" && 16 in it.genreIds.orEmpty()
        } else items
        val decorated = withTimeoutOrNull(2_000) { cub.withRegionalArtwork(scoped) } ?: scoped''')
p=base/'CubCatalog.kt'
edit(p,'    suspend fun popularPage(','''    suspend fun anime(type: String, page: Int): List<AnimeDto> =
        read(type, "", mapOf("cat" to type,"sort" to "top","genre" to "16",
            "language" to "ja","page" to page.toString())).filter {
                it.originalLanguage == "ja" && 16 in it.genreIds.orEmpty()
            }

    suspend fun popularPage(''')
edit(p,'    12 to "Adventure",','    99 to "Documentary", 10762 to "Kids", 10764 to "Reality", 10767 to "Talk",\n    12 to "Adventure",')

p=folder/'ProviderCollections.kt'
edit(p,'    val load: suspend (Int) -> ProviderPage','    val catalogKey: String = "",\n    val load: suspend (Int) -> ProviderPage')
p=folder/'TmdbCollectionSourceResolver.kt' if mobile else ui/'core/tmdb/TmdbCollectionSourceResolver.kt'
edit(p,'genre = option\n                    ) { offset ->','genre = option, catalogKey = catalog.id\n                    ) { offset ->')
p=folder/'SmartCollectionsScreen.kt'
edit(p,'            if (offset == 0 && page.items.isEmpty() && next == null) failed = true','''            if (offset == 0 && page.items.isEmpty() && next == null) {
                failed = true
                next = 0
            }''')
edit(p,'        val offset = next ?: return@LaunchedEffect','''        val offset = next ?: return@LaunchedEffect
        if (offset == 0 && failed) previewPages.remove(shelf.key)''')
# Avoid clearing successful pages on transient refresh, or skipping an empty
# first page on manual retry. A new profile is a separate navigation session.
if mobile:
    p=root/'iosApp/Configuration/Version.xcconfig'
    edit(p,'CURRENT_PROJECT_VERSION=193','CURRENT_PROJECT_VERSION=194')
    edit(p,'MARKETING_VERSION=1.0.34','MARKETING_VERSION=1.0.35')
else:
    p=root/'app/build.gradle.kts'
    edit(p,'versionCode = 1114','versionCode = 1115')
    edit(p,'versionName = "1.1.34"','versionName = "1.1.35"')
    p=ui/'MainActivity.kt'
    edit(p,'Screen.SmartCollections.route','Screen.Personal.route',2)
    edit(p,'val strNavCollections = stringResource(R.string.pcore_smart_collections)','val strNavCollections = stringResource(R.string.pcore_personal_home)')
    edit(p,'label = strNavCollections,\n                                    icon = Icons.Default.Folder','label = strNavCollections,\n                                    icon = Icons.Default.Favorite')
    edit(p,'import androidx.compose.material.icons.filled.Home\n','import androidx.compose.material.icons.filled.Home\nimport androidx.compose.material.icons.filled.Favorite\n')
    for lang,title in [('values','My space'),('values-ru','Моё')]:
        edit(root/('app/src/main/res/'+lang+'/strings.xml'),'</resources>',f'    <string name="pcore_personal_home">{title}</string>\n</resources>')
    uiRoot=ui/'ui/screens'
    for name in ['PersonalIndex.kt','PersonalData.kt','PersonalScreen.kt']: put(uiRoot/'personal',name)
    p=ui/'ui/navigation/Screen.kt'
    edit(p,'    data object SmartCollections :', '''    data object Personal : Screen("pcore_personal_home")
    data object SmartCollections :''')
    p=ui/'ui/navigation/NuvioNavHost.kt'
    s=p.read_text()
    start=s.index('        composable(Screen.Library.route) {')
    block=s[start:s.index('\n        }',start)+10]
    cloud=block.replace('Screen.Library.route','"pcore_cloud"').replace('LibraryScreen(','LibraryScreen(\n                startOnTorrents = true,')
    s=s[:start]+cloud+'\n\n'+s[start:]
    start=s.index('        composable(Screen.SmartCollections.route) {')
    end=s.index('        composable(Screen.Collections.route) {', start)
    catalog=s[start:end].replace('composable(Screen.SmartCollections.route) {','composable("pcore_catalog/{section}") { entry ->').replace('SmartCollectionsScreen(','SmartCollectionsScreen(\n                section = entry.arguments?.getString("section").orEmpty(),')
    s=s[:start]+'''        composable(Screen.Personal.route) {
            com.nuvio.tv.ui.screens.personal.PersonalHome(navigate = { target ->
                navController.navigate(target) { launchSingleTop = true }
            })
        }
        composable("pcore_personal/{section}") { entry ->
            val section = com.nuvio.tv.ui.screens.personal.Shelf.entries.firstOrNull {
                it.name == entry.arguments?.getString("section")
            } ?: com.nuvio.tv.ui.screens.personal.Shelf.HISTORY
            com.nuvio.tv.ui.screens.personal.PersonalList(section,
                navigate = { target -> navController.navigate(target) { launchSingleTop = true } },
                back = { navController.popBackStack() })
        }
'''+catalog+s[start:]
    p.write_text(s)
    p=uiRoot/'library/LibraryScreen.kt'
    edit(p,'fun LibraryScreen(\n','fun LibraryScreen(\n    startOnTorrents: Boolean = false,\n')
    edit(p,'var selectedViewMode by rememberSaveable { mutableStateOf(LibraryViewMode.Saved) }','''var selectedViewMode by rememberSaveable { mutableStateOf(if(startOnTorrents) LibraryViewMode.Cloud else LibraryViewMode.Saved) }
    var initialFilterApplied by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(startOnTorrents) {
        if(startOnTorrents && !initialFilterApplied) {
            viewModel.onSelectCloudType(CloudLibraryItemType.Torrent)
            initialFilterApplied=true
        }
    }''')
    p=uiRoot/'detail/HeroSection.kt'
    edit(p,'import androidx.compose.material.icons.filled.Check\n','import androidx.compose.material.icons.filled.Check\nimport androidx.compose.material.icons.filled.Favorite\nimport androidx.compose.material.icons.filled.FavoriteBorder\n')
    edit(p,'                        if (meta.apiType == "movie") {\n                            ActionIconButton(','''                        com.nuvio.tv.ui.screens.personal.TitleMarks(meta) { favorite, show ->
                            ActionIconButton(
                                icon = if(favorite) Icons.Default.Favorite else Icons.Default.FavoriteBorder,
                                contentDescription = stringResource(R.string.pcore_personal_home),
                                onClick = show, onFocused = onHeroActionFocused
                            )
                        }

                        if (meta.apiType == "movie") {
                            ActionIconButton(''')
    p=uiRoot/'cast/CastDetailScreen.kt'
    edit(p,'            // Personal Info Row','''            com.nuvio.tv.ui.screens.personal.PersonMark(person)
            // Personal Info Row''')
    p=folder/'SmartCollectionsScreen.kt'
    edit(p,'    viewModel: CollectionManagementViewModel = hiltViewModel()','    section: String = "",\n    viewModel: CollectionManagementViewModel = hiltViewModel()')
    edit(p,'    val active = shelves.firstOrNull { it.key == selected }','''    val active = shelves.firstOrNull { it.key == selected }
    val sectionName = com.nuvio.tv.ui.screens.personal.Shelf.entries.firstOrNull { it.name == section }?.let {
        if (androidx.compose.ui.platform.LocalConfiguration.current.locales[0].language == "ru") it.ru else it.en
    }''')
    edit(p,'            if (selected != null && shelves.none { it.key == selected }) selected = null','''            shelves = shelves.filter { row ->
                when(section) {
                    "MOVIES" -> row.type=="movie"
                    "SERIES" -> row.type=="tv" || row.type=="series"
                    "CARTOONS" -> row.catalogKey=="cub-animation" || row.genre?.lowercase() in setOf("animation","мультфильм","мультфильмы")
                    "ANIME" -> row.catalogKey=="cub-anime" || row.genre?.lowercase() in setOf("anime","аниме")
                    "NEW" -> row.catalogKey=="cub-new"
                    else -> true
                }
            }
            if (selected != null && shelves.none { it.key == selected }) selected = null''')
    edit(p,'active?.title ?: stringResource(R.string.pcore_curated_title)','active?.title ?: sectionName ?: stringResource(R.string.pcore_curated_title)')
    dst=root/'app/src/test/java/com/nuvio/tv/ui/screens/personal'
    put(dst,'PersonalIndexTest.kt')

if mobile:
    p=folder/'SmartCollectionsScreen.kt'
    edit(p,'import com.nuvio.app.features.home.MetaPreview','import com.nuvio.app.features.home.MetaPreview\nimport com.nuvio.app.features.library.toMetaPreview')
    edit(p,'    val goBack: () -> Unit = { if (selected != null) selected = null else onBack() }','''    var tab by rememberSaveable { mutableIntStateOf(0) }
    val goBack: () -> Unit = {
        if (selected != null) selected = null else if (tab != 0) tab = 0 else onBack()
    }''')
    edit(p,'PlatformBackHandler(enabled = selected != null,','PlatformBackHandler(enabled = selected != null || tab != 0,')
    edit(p,'        LazyColumn(state = listState, modifier = Modifier.fillMaxSize(),','''        if (selected == null) {
            val names = listOf(Res.string.pcore_personal_catalog,Res.string.pcore_personal_history,
                Res.string.pcore_personal_resume,Res.string.pcore_personal_saved)
            androidx.compose.foundation.lazy.LazyRow(contentPadding = PaddingValues(horizontal=12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(names.size) { i ->
                    androidx.compose.material3.FilterChip(selected=tab==i,onClick={ tab=i },
                        label={ Text(stringResource(names[i])) })
                }
            }
        }
        if(tab!=0 && selected==null) ProfileCatalog(tab,onOpenMeta)
        else LazyColumn(state = listState, modifier = Modifier.fillMaxSize(),''')
    p.write_text(p.read_text()+(here/'Handset.kt.inc').read_text())
    for lang,labels in [('values',['Catalog','History','Continue','Bookmarks','Nothing here yet']),
        ('values-ru',['Каталог','История','Продолжить','Закладки','Здесь пока пусто'])]:
        res=root/('composeApp/src/commonMain/composeResources/'+lang+'/strings.xml')
        keys=['catalog','history','resume','saved','empty']
        edit(res,'</resources>',''.join(f'    <string name="pcore_personal_{key}">{label}</string>\n' for key,label in zip(keys,labels))+'</resources>')

# Backport the v4 search policy without replacing the original catalog providers.
def once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"{p}: unexpected count for {old!r}: {text.count(old)}")
    return text.replace(old, new)

p = base / "CapsuleSources.kt"
s = p.read_text()
s = once(s, "val fullMatch = direct.any { hit ->", '''val titleWords = SearchQueryPlanner.words(clean)
    fun titleTier(item: AnimeDto): Int = listOfNotNull(item.name, item.originalName, item.originalTitle).maxOfOrNull {
        val candidate = SearchQueryPlanner.words(it)
        when {
            titleWords.isEmpty() -> 0
            candidate == titleWords -> 2
            titleWords.size >= 2 && candidate.take(titleWords.size) == titleWords -> 1
            else -> 0
        }
    } ?: 0
        val fullMatch = direct.any { titleTier(it) > 0 } || direct.any { hit ->''')
s = once(s, "val ranked = combined.sortedWith(compareByDescending<AnimeDto> { item ->",
         "val ranked = combined.sortedWith(compareByDescending<AnimeDto> { titleTier(it) }.thenByDescending { item ->")
s = once(s, "val publicMatches = publicTitles.await()", '''val publicMatches = if (direct.any { titleTier(it) == 2 } && !publicTitles.isCompleted) {
            publicTitles.cancel()
            emptyList()
        } else publicTitles.await()''')
p.write_text(s)

# Wait for a new provider if the first listing has no usable stream.
p = base / "SkazPlayback.kt"
s = p.read_text()
a = s.index("                if (!SkazRules.hasPrimary(sources.keys, series))")
b = s.index("\n            }\n            return emptyList()", a)
s = s[:a] + '''                val triedProviders = mutableSetOf<Source>()
                var pollsLeft = 3
                while (!denied.get()) {
                    val fresh = sources.entries.filter { it.value !in triedProviders }
                        .sortedBy { SkazRules.priority(it.key, series) }.map { it.value }
                    if (fresh.isNotEmpty()) {
                        triedProviders.addAll(fresh)
                        val playable = if (preferResolution) highestQuality(origin, fresh) else trySources(origin, fresh)
                        if (denied.get()) return emptyList()
                        if (playable.isNotEmpty()) return playable
                    }
                    if (!pending || pollsLeft-- <= 0) break
                    poll(2_600) { denied.get() || sources.values.any { it !in triedProviders } }
                }
                if (denied.get()) return emptyList()''' + s[b:]
p.write_text(s)

if mobile:
    p = root / "iosApp/Configuration/Version.xcconfig"
    p.write_text(once(once(p.read_text(), "CURRENT_PROJECT_VERSION=194", "CURRENT_PROJECT_VERSION=197"),
                      "MARKETING_VERSION=1.0.35", "MARKETING_VERSION=1.0.38"))
else:
    p = root / "app/build.gradle.kts"
    p.write_text(once(once(p.read_text(), "versionCode = 1115", "versionCode = 1118"),
                      'versionName = "1.1.35"', 'versionName = "1.1.38"'))

# 61: keep completed title hits, preserve provider identifiers and parse direct media menus.
def change(old,new):
    global code
    if code.count(old)!=1: raise RuntimeError(f"{target}: {old[:70]} ({code.count(old)})")
    code=code.replace(old,new)

target=base/'PublicContentClient.kt'
code=target.read_text()
change('sameHostRedirects: Boolean = false): String {','sameHostRedirects: Boolean = false, relayBudgetMs: Long = 3200L): String {')
change('withTimeoutOrNull(3_200) { readOnce(relay','withTimeoutOrNull(relayBudgetMs) { readOnce(relay')
target.write_text(code)

target=base/'CubCatalog.kt'
code=target.read_text()
a=code.index('        if (!CYRILLIC.containsMatchIn(query))')
b=code.index('\n    }',a)
code=code[:a]+'''        val localized = CYRILLIC.containsMatchIn(query)
        val terms = SearchQueryPlanner.words(query)
        val mirrors = (listOfNotNull(workingHost[hosts]) + hosts).distinct()
        val jobs = mirrors.take(3).flatMapIndexed { index, host ->
            val modes = if (localized && index == 0) listOf(true,false) else listOf(false)
            modes.map { Triple(host, it, index) }
        }
        return PcoreCompletionRace.collectUntilDeadline(jobs, 4200L, 4,
            grace = { hits: List<AnimeDto> ->
                if (terms.isNotEmpty() && hits.any { SearchQueryPlanner.words(it.name) == terms }) 300L else null
            }) { (host, regional, index) ->
            if (index > 0) kotlinx.coroutines.delay(index * 550L)
            val args = if (regional) params + ("language" to "ru") else params
            optional { read(type, "search/$type", args, listOf(host)) }
                .also { if (it.isNotEmpty()) workingHost[hosts] = host }
        }.distinctBy { it.id }'''+code[b:]
change('private suspend fun read(type: String?, path: String, query: Map<String, String>)','private suspend fun read(type: String?, path: String, query: Map<String, String>, endpoints: List<String> = hosts)')
change('readRows(hosts, path, query).mapNotNull { row ->','''readRows(endpoints, path, query).mapNotNull { original ->
            val row = if (path.startsWith("search/") && type != null) {
                val key = if (type == "tv") "name" else "title"
                val label = listOf(key, "name", "title", "original_name", "original_title")
                    .map { original.str(it) }.firstOrNull { it.isNotBlank() } ?: return@mapNotNull null
                if (original.str("media_type") in setOf("tv","movie") && original.str("media_type") != type)
                    return@mapNotNull null
                JsonObject(original + (key to JsonPrimitive(label)))
            } else original''')
change('http.read(Request.Builder().url(url))','http.read(Request.Builder().url(url), relayBudgetMs = if (path.startsWith("search/")) 650L else 3200L)')
target.write_text(code)

target=base/'CapsuleSources.kt'
code=target.read_text()

change('if (ranked.isNotEmpty()) if (ranked.isNotEmpty()) titleSearchCache.put','if (ranked.any { titleTier(it) > 0 }) titleSearchCache.put')
change('val clean = query.trim().take(180)',r'''val clean = query.trim().take(180).replace(Regex("""\s+"""), " ")''')
change('imdbId = details?.externalIds?.imdbId ?: coords.parent.takeIf(IMDB_TITLE::matches),','''imdbId = details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, coords.parent)?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, "tmdb:$tmdb")?.takeIf(IMDB_TITLE::matches),''')
change('if (knownTmdb == null) 3_500 else 650','if (knownTmdb == null) 3_500 else 950')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
change('val family = SkazRules.family(row.text("balanser").ifBlank { name })','''val family = sequenceOf(row.text("balanser","balancer"), name, path.pathSegments.getOrNull(1).orEmpty())
                            .map { SkazRules.family(it) }.minByOrNull { SkazRules.priority(it, series) } ?: continue''')
change('val name = SkazRules.label(row.text("name", "balanser"))','val name = SkazRules.label(row.text("name", "balanser", "balancer").ifBlank { path.pathSegments.getOrNull(1).orEmpty() })')
change('args.forEach { (key, value) -> if (value.isNotEmpty()) setQueryParameter(key, value) }','''args.forEach { (key, value) ->
                    if (value.isNotEmpty() && (route.queryParameter(key).isNullOrEmpty() || key == "cub_id"))
                        setQueryParameter(key, value)
                }''')
change('objectMenu.text("method") in setOf("play", "call", "link") -> listOf(objectMenu)','''objectMenu.text("method").lowercase() in setOf("play", "call", "link") -> listOf(objectMenu)
                    objectMenu.rows("data").isEmpty() && objectMenu.rows("results").isEmpty() ->
                        objectMenu.rows("streams").ifEmpty { listOf(objectMenu) }''')
change('val method = row.text("method")','''val method = row.text("method").lowercase().ifBlank {
                        when {
                            row["quality"] is JsonObject || row["qualitys"] is JsonObject ||
                                row.text("stream","file","src").isNotBlank() -> "play"
                            route != null -> "call"
                            row.text("url").isNotBlank() -> "play"
                            else -> ""
                        }
                    }''')
change('if (!series && (type in setOf("season", "episode") || episode != null)) continue','if (!series && (type in setOf("season", "episode") || episode != null && episode != 0)) continue')
change('for (key in listOf("stream", "url"))','for (key in listOf("stream", "url", "file", "src"))')
change('for (value in raw.split(" or ").take(3)) {','''for (value in raw.split(" or ").take(3)) {
                    if (value.isBlank()) continue''')
change('if (row.flag("ads") || row.flag("vast")) return','if (row.text("type").lowercase() in setOf("ad","ads","vast","preroll") || row.flag("ads") || row.flag("vast")) return')
target.write_text(code)

target=base/'SkazRules.kt'
code=target.read_text()
change('"alloha", "allohatv" -> "alloha"','"alloha", "allohatv", "аллоха", "аллохаtv" -> "alloha"')
change('"filmix", "filmixtv", "fxapi" -> "filmix"','"filmix", "filmixtv", "fxapi", "филмикс" -> "filmix"')
target.write_text(code)

# Limit redirects to the media policy already used by the player.
target=base/'SkazHttp.kt'
code=target.read_text()
change('''        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''','''        inspectTarget(url, headers, 0)

    private suspend fun inspectTarget(url: HttpUrl, headers: Map<String,String>, hops: Int): String? =
        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''')
change('''            is Reply.Redirect -> null
        }

    private sealed interface Reply''','''            is Reply.Redirect -> if (hops >= 3) null else
                SkazRules.redirect(url, response.location, media = true)?.takeIf { isPublicVideoUrl(it) }?.let { next ->
                    inspectTarget(next, if (next.host == url.host) headers else emptyMap(), hops + 1)
                }
        }

    private sealed interface Reply''')
target.write_text(code)

# 62. Resolve aliases before a network query and keep alternate series editions.
import json as json62
bundle = base / 'PcoreTitleIndex.kt'
bundle.write_text(r'''package com.nuvio.capsule

internal object PcoreTitleIndex {
    data class Entry(val kind:String, val id:Int, val imdb:String, val name:String, val year:Int,
                     val kp:String = "", val aka:String = "")
    private val known = listOf(
        Entry("tv",45909,"tt1796154","Папины дочки",2007),
        Entry("tv",234291,"tt28751684","Папины дочки. Новые",2023),
        Entry("tv",234763,"tt28429213","Слово пацана. Кровь на асфальте",2023,"5304403","Слово пацана"),
        Entry("tv",99671,"tt9011124","Триггер",2020,"1100777"),
        Entry("movie",440515,"tt4577456","Новогодняя сказка",1972,"460617")
    )
    fun byId(kind:String,id:Int?) = known.firstOrNull { it.kind == kind && it.id == id }
    fun byImdb(kind:String,imdb:String) = known.firstOrNull { it.kind == kind && it.imdb == imdb }
    private fun near(a:String,b:String):Boolean {
        if (a == b) return true
        if (minOf(a.length,b.length)<4 || kotlin.math.abs(a.length-b.length)>1) return false
        val (s,l) = if (a.length<=b.length) a to b else b to a
        val i = s.indices.firstOrNull { s[it] != l[it] } ?: return true
        return if (s.length!=l.length) s.substring(i)==l.substring(i+1)
            else s.substring(i+1)==l.substring(i+1) ||
                (i+1<s.length && s[i]==l[i+1] && s[i+1]==l[i] && s.substring(i+2)==l.substring(i+2))
    }
    fun rank(query:List<String>, candidate:List<String>):Int {
        if (query.isEmpty() || candidate.size < query.size) return 0
        var errors=0
        for(i in query.indices) {
            if(query[i]==candidate[i]) continue
            if(++errors>1 || !near(query[i],candidate[i])) return 0
        }
        if (errors>0 && query.size==1 && query.first().length<7) return 0
        return (if(query.size==candidate.size) 4 else if(query.size>=2) 2 else 0) - errors
    }
    fun matches(kind:String, raw:String): List<Entry> {
        val words=SearchQueryPlanner.keywords(raw)
        val year=words.lastOrNull()?.toIntOrNull()?.takeIf { it in 1900..2099 }
        val terms=if(year==null) words else words.dropLast(1)
        return known.filter { it.kind==kind && (year==null || it.year==year) &&
            rank(terms,SearchQueryPlanner.keywords(it.name))>0 }
    }
    fun normalize(raw:String):String {
        val words = SearchQueryPlanner.keywords(raw)
        if (words.size < 2) return raw
        for (title in known) for (label in listOf(title.aka,title.name)) {
            if (label.isNotEmpty() && rank(words,SearchQueryPlanner.keywords(label))==3) return label
        }
        return raw
    }
}
''')

# Build a compact title fallback from the existing studio pages, without a live API.
assets62 = next((parent/'assets' for parent in [Path(sys.argv[1])/'androidApp/src/main',Path(sys.argv[1])/'app/src/main']
                 if (parent/'assets/pcore_studios').is_dir()),None)
if assets62:
    rows62={}
    for f in sorted((assets62/'pcore_studios').glob('*/*.jsonl')):
        for line in f.read_text().splitlines():
            row=json62.loads(line)
            k=row.get('media_type')
            title=row.get('name') or row.get('title')
            if not title or k not in ('tv','movie') or row.get('adult') or not row.get('id'): continue
            compact={key:row[key] for key in ('media_type','id','title','name','poster_path','original_name','original_title','release_date','first_air_date','imdb_id','original_language') if row.get(key)}
            rows62[(k,row['id'])]=k+'\t'+title.replace('\t',' ').replace('\n',' ')+'\t'+json62.dumps(compact,ensure_ascii=False,separators=(',',':'))
    (assets62/'pcore_titles.tsv').write_text('\n'.join(rows62.values()))

target=base/'CapsuleSources.kt'
code=target.read_text()
change('val query = filters["search"].orEmpty().trim().take(200)','''val query = PcoreTitleIndex.normalize(filters["search"].orEmpty().trim().take(200))''')
change('private suspend fun catalog(type: String, id: String, args: String): JsonObject {','''private val playbackContext = context.applicationContext
    private fun failure62(reason:String):List<JsonObject> {
        android.os.Handler(android.os.Looper.getMainLooper()).post {
            android.widget.Toast.makeText(playbackContext, reason, android.widget.Toast.LENGTH_LONG).show()
        }
        return emptyList()
    }
    private val localTitles62 by lazy {
        try {
            playbackContext.assets.open("pcore_titles.tsv").bufferedReader().useLines { lines ->
                lines.mapNotNull { line ->
                    val row=line.split('\\t',limit=3)
                    if(row.size==3) Triple(row[0], SearchQueryPlanner.keywords(row[1]), row[2]) else null
                }.toList()
            }
        } catch (_: IOException) { emptyList() }
    }
    private suspend fun search62(type:String,query:String):List<AnimeDto> = supervisorScope {
        val terms = SearchQueryPlanner.keywords(query)
        val remote = async { optional { unifiedTitleSearch(type,query) }.orEmpty() }
        val verified = PcoreTitleIndex.matches(type,query).flatMap { hit ->
            rememberCredit(if(type=="tv") "series" else "movie","tmdb:"+hit.id,hit.imdb,hit.name)
            titleHits(type,listOf(buildJsonObject {
                put("id",hit.id)
                put(if(type=="tv") "name" else "title",hit.name)
                put(if(type=="tv") "first_air_date" else "release_date",hit.year.toString())
                put("imdb_id",hit.imdb)
                put("media_type",type)
                put("adult",false)
            }))
        }
        val offline = withContext(Dispatchers.IO) {
            if (terms.isEmpty() || terms.first().length<2) emptyList() else localTitles62.asSequence()
                .filter { it.first==type && PcoreTitleIndex.rank(terms,it.second)>0 }
                .take(24).mapNotNull { optional { json.decodeFromString(AnimeDto.serializer(),it.third) } }.toList()
        }
        val local = verified + offline
        val hits = if(local.isEmpty()) remote.await() else {
            val fresh=withTimeoutOrNull(2700L) { remote.await() }
            if (fresh==null) remote.cancel()
            fresh.orEmpty()
        }
        val rows=mergeTitleHits(hits + local).sortedByDescending {
            PcoreTitleIndex.rank(terms, SearchQueryPlanner.keywords(it.name))
        }
        cub.remember(rows)
        rows
    }

    private suspend fun catalog(type: String, id: String, args: String): JsonObject {''')
change('query.isNotBlank()) unifiedTitleSearch(sourceType, query)','query.isNotBlank()) search62(sourceType, query)')
change('TmdbImages.url("w342", item.posterPath)?.let { put("poster", it) }','''(TmdbImages.url("w342", item.posterPath) ?: knownImdbId(type,id)?.takeIf(IMDB_TITLE::matches)
            ?.let { "https://images.metahub.space/poster/medium/$it/img" })?.let { put("poster", it) }''')
change('if (withContext(Dispatchers.IO) { secrets.account() } == null) return emptyList()', 'if (withContext(Dispatchers.IO) { secrets.account() } == null) return failure62("P01 · Проверьте вход в аккаунт источника")')
change('val coords = parseVideoId(type, id) ?: return emptyList()','''val coords = parseVideoId(type, id) ?: parseVideoId(type,rawId) ?: return failure62("P02 · Не распознан номер сезона или серии")''')
change('val tmdb = details?.id ?: knownTmdb\n            ?: return emptyList()','''val tmdb = details?.id ?: knownTmdb ?: PcoreTitleIndex.byImdb(tmdbType(type),coords.parent)?.id
            ?: return failure62("P03 · Не найден идентификатор в каталоге")
        val knownEntry = PcoreTitleIndex.byId(tmdbType(type),tmdb)''')
change('title = details?.name.orEmpty(), originalTitle = details?.nativeTitle,','title = details?.name?.takeIf { it.isNotBlank() } ?: knownEntry?.name.orEmpty(), originalTitle = details?.nativeTitle,')
change('imdbId = details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)','imdbId = knownEntry?.imdb ?: details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)')
change('year = details?.date?.take(4)?.toIntOrNull(), originalLanguage = details?.originalLanguage,','year = details?.date?.take(4)?.toIntOrNull() ?: knownEntry?.year, originalLanguage = details?.originalLanguage ?: knownEntry?.let { "ru" },')
change('return optional { online.resolve(identity, kids,','var reason62 = "P09 · Источник не вернул видео"\n        val resolved62 = optional { online.resolve(identity, kids,')
change('PcoreSeasonAffinity.key(id,kids) else null) }.orEmpty().map { stream ->','''PcoreSeasonAffinity.key(id,kids) else null, report = { reason62=it }) }
            ?: return failure62("P10 · Не удалось обработать ответ источника")
        if (resolved62.isEmpty()) return failure62(reason62)
        return resolved62.map { stream ->''')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
change('seasonKey: String? = null): List<VideoServer> {','seasonKey: String? = null, report: (String) -> Unit = {}): List<VideoServer> {')
change('return if (!isCurrentAccount(account)) emptyList() else servers','''if (servers.isEmpty()) report(request.explainEmpty())
        return if (!isCurrentAccount(account)) emptyList() else servers''')
change('private val denied = AtomicBoolean()', '''private val menusSeen = AtomicBoolean()
        private val playableRow = AtomicBoolean()
        private val httpFailure = java.util.concurrent.atomic.AtomicInteger(0)
        fun explainEmpty():String = when {
            denied.get() -> "P04 · Источник отклонил доступ к аккаунту"
            foundLink.get() -> "P08 · Ссылки получены, но проверка видео не прошла"
            playableRow.get() -> "P07 · Нет подходящей ссылки или качества"
            bridge.get() -> "P06 · Источник требует дополнительное подключение"
            menusSeen.get() && series -> "P12 · Нет совпадения для сезона " + identity.season + ", серии " + identity.episode
            menusSeen.get() -> "P11 · Меню получено без ссылки на фильм"
            httpFailure.get() != 0 -> "P05 · Источник ответил HTTP " + httpFailure.get()
            gotCatalog -> "P13 · Каталог получен, источники не ответили"
            else -> "P14 · Каталог источников не ответил"
        }

        private val denied = AtomicBoolean()''')
change('private val fields = mapOf(','''private val titleInfo = PcoreTitleIndex.byId(identity.tmdbType,identity.tmdbId)
        private val fields = mapOf(''')
change('"imdb_id" to identity.imdbId.orEmpty(),','''"kinopoisk_id" to titleInfo?.kp.orEmpty(),
            "imdb_id" to (identity.imdbId ?: titleInfo?.imdb).orEmpty(),''')
change('val objectMenu = menu as? JsonObject','''menusSeen.set(true)
                val objectMenu = menu as? JsonObject''')
change('''if (objectMenu?.blocked() == true) {
                    denied.set(true)
                    continue
                }''','''if (objectMenu?.blocked() == true) {
                    // A single menu may forbid this video while another provider is playable.
                    if (objectMenu.text("code") == "403" && !objectMenu.flag("accsdb") &&
                        !objectMenu.flag("blocked")) httpFailure.set(403)
                    else denied.set(true)
                    continue
                }''')
change('if (error.status == 401) denied.set(true)','''httpFailure.set(error.status)
                    if (error.status == 401) denied.set(true)''')
change('val type = objectMenu?.text("type").orEmpty()', '''val type = objectMenu?.text("type").orEmpty().lowercase()
                val menuSeason = if (!series) null else
                    SkazRules.coordinate(objectMenu ?: JsonObject(emptyMap()), task.url, season = true)
                        ?: task.season
                if (series && menuSeason != null && menuSeason != identity.season) continue''')
change('objectMenu == null -> emptyList()', '''objectMenu == null -> emptyList()
                    series && objectMenu.rows("episodes").isNotEmpty() -> objectMenu.rows("episodes")
                    series && objectMenu.rows("seasons").isNotEmpty() -> objectMenu.rows("seasons")''')
change('val season = SkazRules.coordinate(row, route, season = true) ?: row.text("id").toIntOrNull().takeIf { type == "season" }','''val season = SkazRules.coordinate(row, route, season = true)
                        ?: row.text("number","id").toIntOrNull()?.takeIf { type in setOf("season","seasons") && it in 1..100 }
                        ?: menuSeason''')
change('val episode = SkazRules.coordinate(row, route, season = false)','''val episode = SkazRules.coordinate(row, route, season = false)
                        ?: row.text("number","id").toIntOrNull()?.takeIf {
                            series && (type in setOf("episode","episodes") || objectMenu?.get("episodes") is JsonArray) && it in 1..500
                        }''')
change('if (method == "play" && matched) addMedia(task.url, row, voice, out)','''if (method == "play" && matched) addMedia(task.url, row, voice, out)
                    if (series && season == identity.season) {
                        for (child in row.rows("episodes").take(500)) {
                            val number = SkazRules.coordinate(child,null,false) ?: child.text("number","id").toIntOrNull()
                            if (number != identity.episode || SkazRules.coordinate(child,null,true)?.let { it != season } == true) continue
                            val label = SkazRules.label(child.text("voice_name","translate").ifBlank { voice })
                            if (kids && SkazRules.adultVoice(label)) continue
                            val sub = SkazRules.route(task.url,child.text("url","stream"))
                            if (sub!=null && queue.size<25) queue += Task(sub, season=season,matched=true,voice=label,file=true)
                            else if (sub==null) addMedia(task.url,child,label,out)
                        }
                    }''')
change('queue += Task(route, season = task.season, matched = task.matched, voice = voice)','queue += Task(route, season = menuSeason, matched = task.matched, voice = voice)')
change('val headers = SkazRules.streamHeaders(row)','''playableRow.set(true)
            val headers = SkazRules.streamHeaders(row)''')
change('for (key in listOf("stream", "url", "file", "src")) {',r'''for (key in listOf("stream", "url", "file", "src")) {
                val raw = row.text(key)
                if (raw.startsWith("[")) {
                    val packed = Regex("""\[([^\]]{1,32})\]\s*([^,\[]+)""")
                    for (match in packed.findAll(raw).take(12)) {
                        add(match.groupValues[2].trim(),match.groupValues[1],match.groupValues[1])
                    }
                    continue
                }''')
target.write_text(code)
