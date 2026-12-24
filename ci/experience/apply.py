"""Apply Pcore catalog and player work to the restored 1.x.33 source."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
mobile=sys.argv[2]=="mobile"
here=Path(__file__).parent
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
folder=ui/("features/collection" if mobile else "ui/screens/collection")
details=ui/("features/details" if mobile else "ui/screens/detail")
def sub(s,a,b,n=1):
    if s.count(a)!=n: raise ValueError(f"{a[:95]} expected {n}, saw {s.count(a)}")
    return s.replace(a,b)
def edit(p,a,b):
    p.write_text(sub(p.read_text(),a,b))
def splice(s,a,b,body):
    start=s.index(a)
    return s[:start]+body+s[s.index(b,start):]
if mobile:
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,'CURRENT_PROJECT_VERSION=192','CURRENT_PROJECT_VERSION=193')
    edit(p,'MARKETING_VERSION=1.0.33','MARKETING_VERSION=1.0.34')
else:
    p=root/"app/build.gradle.kts"
    edit(p,'versionCode = 1113','versionCode = 1114')
    edit(p,'versionName = "1.1.33"','versionName = "1.1.34"')

# The Mobile YouTube transport appends a query parameter to every segment.
# Never change the query of a provider's signed URL.
if mobile:
    native=root/'composeApp/src/androidMain/kotlin/com/nuvio/app/features'
    full=root/'composeApp/src/androidFull/kotlin/com/nuvio/app/features'
    edit(ui/'features/trailer/TrailerPlaybackSource.kt','    val mimeType: String? = null,','''    val mimeType: String? = null,
    val publicTrailer: Boolean = false,''')
    edit(ui/'features/trailer/TrailerPlayer.kt','useYoutubeChunkedPlayback = true,','useYoutubeChunkedPlayback = !source.publicTrailer,')
    p=full/'details/components/HeroTrailerPlayerSurface.android.kt'
    edit(p,'val dataSourceFactory = remember(context) {','val dataSourceFactory = remember(context, sourceUrl) {')
    edit(p,'useYoutubeChunkedPlayback = true,','''useYoutubeChunkedPlayback = android.net.Uri.parse(sourceUrl).host?.lowercase()?.let {
                it == "googlevideo.com" || it.endsWith(".googlevideo.com")
            } == true,''')
    for p in [details/'BuiltinTrailer.kt',native/'details/BuiltinTrailer.android.kt',root/'composeApp/src/iosMain/kotlin/com/nuvio/app/features/details/BuiltinTrailer.ios.kt']:
        edit(p,'resolveBuiltinTrailer(meta: MetaDetails)','resolveBuiltinTrailer(meta: MetaDetails, excluded: Set<String>'+(' = emptySet()' if p.name=='BuiltinTrailer.kt' else '')+')')
    p=native/'details/BuiltinTrailer.android.kt'
    edit(p,'meta.imdbId ?: meta.id, meta.name, meta.releaseInfo)','meta.id.takeIf { it.startsWith("tmdb:") } ?: meta.imdbId ?: meta.id, meta.name, meta.releaseInfo, excluded)')
    edit(p,'mimeType = it.mime)','mimeType = it.mime, publicTrailer = true)')
    p=native/'addons/AddonPlatform.android.kt'
    edit(p,'capsuleTrailer(type: String, id: String, title: String, year: String?)','capsuleTrailer(type: String, id: String, title: String, year: String?, excluded: Set<String>)')
    edit(p,'capsuleSources?.trailer(type, id, title, year)','capsuleSources?.trailer(type, id, title, year, excluded)')
    p=base/'CapsuleSources.kt'
    edit(p,'suspend fun trailer(type: String?, id: String?, title: String, year: String?)','suspend fun trailer(type: String?, id: String?, title: String, year: String?, excluded: Set<String>)')
    edit(p,'trailers.findPlayable(details)','trailers.findPlayable(details, excluded)')
    p=details/'components/TrailerPlayerPopup.kt'
    edit(p,'    onRetry: (() -> Unit)? = null,','''    onRetry: (() -> Unit)? = null,
    onInvalidLink: ((String) -> Unit)? = null,''')
    edit(p,'    var fullscreen by remember { mutableStateOf(false) }','''    androidx.compose.runtime.LaunchedEffect(playbackSource, playbackState.error) {
        val problem = playbackState.error.orEmpty()
        if (playbackSource?.publicTrailer == true &&
            listOf("HTTP 400", "HTTP 404", "HTTP 410").any { problem.contains(it, true) }) {
            onInvalidLink?.invoke(playbackSource.videoUrl)
        }
    }
    var fullscreen by remember { mutableStateOf(false) }''')
    edit(p,'val headerType = trailerType.trim().ifBlank { stringResource(Res.string.detail_tab_trailer) }','''val headerType = if (trailerType.isBlank() || trailerType.equals("Trailer", true))
        stringResource(Res.string.detail_tab_trailer) else trailerType.trim()''')
    p=details/'MetaDetailsScreen.kt'
    edit(p,'                val resolveTrailer: (MetaTrailer) -> Unit = remember(','''                val invalidTrailerLinks = remember(meta.id) { mutableSetOf<String>() }
                val resolveTrailer: (MetaTrailer) -> Unit = remember(''')
    edit(p,'resolveBuiltinTrailer(meta) ?: selectHeroTrailer(meta.trailers)?.let','resolveBuiltinTrailer(meta, invalidTrailerLinks.toSet()) ?: selectHeroTrailer(meta.trailers)?.takeUnless { it.site == "Capsule" }?.let')
    edit(p,'                                onRetry = selectedTrailer?.let { trailer ->','''                                onInvalidLink = { failedUrl ->
                                    val current = selectedTrailer
                                    if (current?.site == "Capsule" && trailerPlaybackSource?.videoUrl == failedUrl &&
                                        invalidTrailerLinks.size < 2 && invalidTrailerLinks.add(failedUrl)) {
                                        resolveTrailer(current)
                                    }
                                },
                                onRetry = selectedTrailer?.let { trailer ->''')
    edit(p,'                                    selectedTrailer = null\n                                },\n                                onInvalidLink', '''                                    selectedTrailer = null
                                    invalidTrailerLinks.clear()
                                },
                                onInvalidLink''')
    edit(p,'                                    { resolveTrailer(trailer) }','                                    { invalidTrailerLinks.clear(); resolveTrailer(trailer) }')
    p=base/'CapsuleTrailer.kt'
    edit(p,'fun findPlayable(details: AnimeDetailsDto)', 'fun findPlayable(details: AnimeDetailsDto, excluded: Set<String> = emptySet())')
    edit(p,'filter { seen.add(it.url) }.take(4)','filter { it.url !in excluded && seen.add(it.url) }.take(4)')
else:
    # Match the public validation GET and the TV player. Remember just failed
    # public links in a small in-memory window; no access-denied retries.
    edit(ui/'ui/components/TrailerPlayer.kt','        .setDefaultRequestProperties(mapOf("Referer" to capsule.provider.home))','        .setUserAgent("Pcore-Trailer/1.0")')
    p=base/'CapsuleSources.kt'
    edit(p,'    internal fun trailerMedia(url: String): TrailerStream? = trailerMedia.get(url)','''    internal fun trailerMedia(url: String): TrailerStream? = trailerMedia.get(url)
    private val brokenTrailers = android.util.LruCache<String,Long>(12)
    internal fun markInvalidTrailer(url: String): Boolean {
        if (trailerMedia.get(url) == null) return false
        brokenTrailers.put(url, android.os.SystemClock.elapsedRealtime())
        return true
    }''')
    edit(p,'trailers.findPlayable(details)','''trailers.findPlayable(details, brokenTrailers.snapshot().filterValues {
            android.os.SystemClock.elapsedRealtime() - it < 90_000L
        }.keys)''')
    p=base/'CapsuleTrailer.kt'
    edit(p,'fun findPlayable(details: AnimeDetailsDto)', 'fun findPlayable(details: AnimeDetailsDto, excluded: Set<String> = emptySet())')
    edit(p,'filter { seen.add(it.url) }.take(4)','filter { it.url !in excluded && seen.add(it.url) }.take(4)')
    p=details/'MetaDetailsViewModel.kt'
    edit(p,'    private fun handleTrailerButtonClick() {','''    private var manualTrailerRetry = false
    private fun handleTrailerButtonClick() {
        manualTrailerRetry = false''')
    edit(p,'        if (state.showTrailerControls) showMessage(localizedContext.getString(R.string.pcore_trailer_playback_failure','''        if (state.showTrailerControls && !manualTrailerRetry && state.trailerUrl != null &&
            listOf("400","404","410").any { code.contains(it) } &&
            com.nuvio.capsule.CapsuleSources.existing()?.markInvalidTrailer(state.trailerUrl) == true) {
            manualTrailerRetry = true
            fetchTrailerUrl(playWhenReady = true)
            return
        }
        if (state.showTrailerControls) showMessage(localizedContext.getString(R.string.pcore_trailer_playback_failure''')
    edit(base/'PublicContentClient.kt','probeTrailerOnce(Request.Builder().url(url).get().build())','probeTrailerOnce(Request.Builder().url(url).header("User-Agent","Pcore-Trailer/1.0").get().build())')

# Keep CUB page numbers independent of filtered / merged row counts.
p=base/'CubCatalog.kt'
s=p.read_text()
s=sub(s,'fun highRated(type: String)','fun highRated(type: String, page: Int = 1)')
s=sub(s,'"vote" to "8"))','"vote" to "8", "page" to page.toString()))')
s=sub(s,'suspend fun shows():','suspend fun shows(page: Int = 1):')
s=sub(s,'"genre" to genre.toString(), "language" to "ru"))','"genre" to genre.toString(), "language" to "ru", "page" to page.toString()))')
s=sub(s,'fun russian(type: String):','fun russian(type: String, page: Int = 1):')
s=sub(s,'russianFeed(type, if (type == "tv") "airing" else "latest")','russianFeed(type, if (type == "tv") "airing" else "latest", page)')
s=sub(s,'russianFeed(type, "top")','russianFeed(type, "top", page)')
s=sub(s,'russianFeed(type: String, sort: String)','russianFeed(type: String, sort: String, page: Int)')
s=sub(s,'"sort" to sort, "language" to "ru"))','"sort" to sort, "language" to "ru", "page" to page.toString()))')
s=sub(s,'    suspend fun chart(type:', '''    suspend fun popularPage(type: String, page: Int): List<AnimeDto> =
        read(type, "", mapOf("cat" to type, "sort" to "top", "page" to page.toString()))

    suspend fun chart(type:''')
p.write_text(s)
p=base/'CapsuleSources.kt'
s=p.read_text()
s=sub(s,'shelf.genre != null || shelf.id == "cub-new" -> listOf(extra("skip"))\n                        else -> emptyList()', 'else -> listOf(extra("skip"))')
s=sub(s,'if (shelf.genre != null || shelf.id == "cub-new") put("pageSize", PAGE_SIZE)','if (shelf.id != "cub-search") put("pageSize", PAGE_SIZE)')
s=sub(s,'filters["skip"]?.toIntOrNull()?.coerceIn(0, 1000) ?: 0','''filters["skip"]?.toIntOrNull()?.coerceAtLeast(0) ?: 0
        if (skip >= 500 * PAGE_SIZE) return jsonList("metas", emptyList())''')
s=sub(s,'                skip > 0 -> emptyList()','''                id == "cub-popular" && page > 1 -> cub.popularPage(sourceType, page - 1)''')
s=sub(s,'cub.genre(sourceType, shelf.genre, page).take(PAGE_SIZE)','cub.genre(sourceType, shelf.genre, page)')
for a,b in [('cub.highRated(sourceType)','cub.highRated(sourceType, page)'),('cub.shows()','cub.shows(page)'),('cub.russian(sourceType)','cub.russian(sourceType, page)')]:
    s=sub(s,a,b)
p.write_text(s)
resolver=folder/'TmdbCollectionSourceResolver.kt' if mobile else ui/'core/tmdb/TmdbCollectionSourceResolver.kt'
p=resolver
s=p.read_text()
s=sub(s,'                val skipSupported = catalog.extra.any { it.name == "skip" }','''                val builtin = '''+('manifest' if mobile else 'addon')+'''.id == "com.nuvio.capsule.builtin" && catalog.id.startsWith("cub-")
                val skipSupported = builtin || catalog.extra.any { it.name == "skip" }''')
if mobile:
    s=sub(s,"                            maxItems = 60","                            maxItems = null")
    s=sub(s,'ProviderPage(page.items, if (skipSupported && page.items.isNotEmpty()) page.nextSkip?.takeIf { it > offset } ?: (offset + page.items.size) else null)','''ProviderPage(page.items,
                            providerCursor(builtin,skipSupported,offset,page.rawItemCount,page.nextSkip), page.rawItemCount)''')
else:
    s=sub(s,'''                            if (skipSupported && items.isNotEmpty())
                                result.data.nextSkip.takeIf { it > offset } ?: (offset + items.size)
                            else null)''','''                            com.nuvio.tv.ui.screens.collection.providerCursor(builtin,skipSupported,offset,
                                items.size,result.data.nextSkip))''')
p.write_text(s)
p=folder/'ProviderCollections.kt'
edit(p,'val items: List<MetaPreview>, val next: Int?)','''val items: List<MetaPreview>, val next: Int?, val rawCount: Int = items.size)

// CUB merges multiple lists and removes entries. Its cursor represents a
// numbered page. Other providers use the number of raw records as skip.
internal fun providerCursor(builtin: Boolean, supported: Boolean, offset: Int, raw: Int, reported: Int?): Int? {
    if (!supported || raw <= 0 || offset < 0) return null
    return if (builtin) (offset + 20).takeIf { it > offset && it < 10_000 }
    else reported?.takeIf { it > offset } ?: (offset + raw).takeIf { it > offset }
}''')

# Show the local rail at once. Collect the independent network results as
# they arrive, then rerank when metadata, library or watched status changes.
p=details/'MetaDetailsScreen.kt'
s=p.read_text()
prefix='com.nuvio.app.features.collection.' if mobile else 'com.nuvio.tv.ui.screens.collection.'
kind='meta.type' if mobile else 'meta.apiType'
start='    val rows = androidx.compose.runtime.produceState<Pair<' if mobile else '    val preparedRows by androidx.compose.runtime.produceState<Pair<'
a=s.index(start)
b=s.index('        val providerSimilar = prepared.candidates',a)
before=s[a:b]
fetch=before[before.index('        val resolver = ' if mobile else '        val prepared = '):]
fetch=fetch.replace('        val prepared = ','        value = ').replace('        )\n','''            , onPartial = { partial -> value = partial }
        )
''').replace(' }\n            , onPartial',' },\n            onPartial')
inputs='meta.moreLikeThis, meta.collectionItems, watchedKeys, fullyWatchedSeriesKeys, home.sections, library.items' if mobile else 'moreLikeThis, collection, relatedWatchedStatus, recommendationTasteGenres'
s=s[:a]+'''    val remoteDetails by androidx.compose.runtime.key(meta.id, '''+kind+''', meta.imdbId, meta.genres) {
        androidx.compose.runtime.produceState<'''+prefix+'''DetailDiscoveryPreparation.Sources<MetaPreview>?>(null, meta.id) {
'''+fetch+'''        }
    }
    '''+('val rows = ' if mobile else 'val preparedRows by ')+'''androidx.compose.runtime.key(meta.id, '''+kind+''') {
    androidx.compose.runtime.produceState<Pair<List<MetaPreview>, List<MetaPreview>>?>(
        null, remoteDetails, meta.genres, meta.runtime, meta.cast, '''+inputs+'''
    ) {
        val prepared = remoteDetails ?: '''+prefix+'''DetailDiscoveryPreparation.Sources<MetaPreview>(emptyList(),emptyList(),emptyList())
'''+s[b:]
s=sub(s, '        val pool = explicit + provider\n' + s[s.index("        val chosen = DiscoveryPolicy.closest",a):s.index('        val all = near + remainder',a)],'''        // Only verified parts belong to the franchise. In particular a
        // one-item recommendation list must not lose its only candidate.
        val near = explicit
        val remainder = provider
''')
s=sub(s,'        nearItems to '+('result' if mobile else 'ranked')+'.recommended.map(all::get).filter { item ->','        val recommendations = '+('result' if mobile else 'ranked')+'.recommended.map(all::get).filter { item ->')
a=s.index('        val recommendations = ',a)
b=s.index('        }\n        }\n    }',a)
s=s[:b]+'''        }
        if (nearItems.isEmpty() && recommendations.isEmpty() && remoteDetails == null) null
        else nearItems to recommendations
        }
    }
'''+s[b+len('        }\n        }\n'):]
if mobile:
    s=sub(s,'val details = kotlinx.coroutines.supervisorScope {\n            val candidates = (meta.moreLikeThis','val details = if (remoteDetails == null) emptyMap() else kotlinx.coroutines.supervisorScope {\n            val candidates = (meta.moreLikeThis')
    s=sub(s,'meta.moreLikeThis.size >= 8 || targetGenres.isEmpty()', 'targetGenres.isEmpty() || providerSimilar.size + meta.moreLikeThis.size >= 40')
    s=sub(s,'if (rows.second.isEmpty()) {\n                            Text(stringResource(Res.string.pcore_recommended)', 'if (rows.second.isEmpty() && discoveryRows.value != null) {\n                            Text(stringResource(Res.string.pcore_recommended)')
else:
    s=sub(s,'val profiles = kotlinx.coroutines.withTimeoutOrNull(700) {\n            discoveryProfiles','val profiles = if (remoteDetails == null) emptyMap() else kotlinx.coroutines.withTimeoutOrNull(700) {\n            discoveryProfiles')
p.write_text(s)
p=folder/'DetailDiscoveryPreparation.kt'
edit(p,'tags: suspend () -> List<String>','''tags: suspend () -> List<String>, onPartial: (Sources<T>) -> Unit = {}''')
edit(p,'        Sources(first.await(),second.await(),third.await())','''        val matches = second.await()
        if (matches.isNotEmpty() && (!first.isCompleted || !third.isCompleted)) {
            onPartial(Sources(emptyList(),matches,emptyList()))
        }
        Sources(first.await(),matches,third.await())''')
edit(folder/'DiscoveryPolicy.kt','return Result(similar.take(32), recommended.take(20))','return Result(similar.take(32), recommended.take(64))')
p=resolver
s=p.read_text()
s=sub(s,'similarPreload.get(discoveryKey(type,id,imdb))','similarPreload.get(discoveryKey(type,id,imdb) + "|" + genres.sorted().joinToString(","))')
s=sub(s,'genreExpression: String? = null, offset: Int = 0): List<MetaPreview> = kotlinx.coroutines.supervisorScope {','''genreExpression: String? = null, offset: Int = 0, relatedOnly: Boolean = false): List<MetaPreview> = kotlinx.coroutines.supervisorScope {''')
s=sub(s,'withTimeoutOrNull(if (query == null) 4500 else 3400)', 'withTimeoutOrNull(if (relatedOnly) 2550L else if (query == null) 4500L else 3400L)')
s=sub(s,'(if (genre != null) 4 else 0) + (if ((','''(if (genre != null) 4 else 0) + (if (relatedOnly && when (catalog.id) {
                "cub-action" -> "action" in wanted
                "cub-animation" -> "animation" in wanted
                "cub-scifi" -> "science fiction" in wanted
                "cub-horror" -> "horror" in wanted
                "cub-drama" -> "drama" in wanted
                "cub-comedy" -> "comedy" in wanted
                "cub-crime" -> "crime" in wanted
                "cub-mystery" -> "mystery" in wanted
                else -> false
            }) 8 else 0) + (if ((''')
a=s.index('    private suspend fun fetchSimilar(')
b=s.index('    private suspend fun enrichSmartCandidates',a)
block=s[a:b]
pol='DiscoveryPolicy' if mobile else 'policy'
block=sub(block,'            val remote = if (key.isBlank())','''            val expression = '''+pol+'''.genreExpression(genres,type)
            val catalog = async {
                if (expression == null) emptyList() else try {
                    discoveryCatalogs(type,genreExpression = expression, relatedOnly = true)
                } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                catch (_: Exception) { emptyList() }
            }
            val remote = try { if (key.isBlank())''')
block=sub(block,'            val direct = remote.filter','''            } catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
            catch (_: Exception) { emptyList() }
            val direct = remote.filter''')
a1=block.index('            if (direct.isNotEmpty())')
b1=block.index('            SmartFallbackPolicy.related' if mobile else '            fallbackPolicy.related',a1)
block=block[:a1]+'''            if (direct.size >= 32) {
                catalog.cancel()
                return@withContext direct
            }
            val fallback = catalog.await()
            val supplemental = '''+block[b1:].lstrip()
block=sub(block,'            }.take(32)','''            }
            (direct + supplemental).distinctBy { it.id }.take(96)''')
s=s[:a]+block+s[b:]
p.write_text(s)

# One themed cover, one text column. Keep the existing poster composables
# on the actual results grid. TV uses a small cached bitmap for the blur.
p=folder/'SmartCollectionsScreen.kt'
s=p.read_text()
s=sub(s,'import androidx.compose.foundation.layout.*','''import androidx.compose.foundation.layout.*
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.unit.sp''')
s=sub(s,'    val active = shelves.firstOrNull { it.key == selected }','''    val active = shelves.firstOrNull { it.key == selected }
    val collectionBackground = MaterialTheme.colorScheme.background''')
s=sub(s,'\n    Column(Modifier.fillMaxSize().','\n    Column(Modifier.fillMaxSize().background(collectionBackground).')
s=sub(s,'            next = providerNext(offset, page.next, fresh.size, page.items.size, duplicatePages)','''            next = providerNext(offset, page.next, fresh.size, page.rawCount, duplicatePages)
            if (offset == 0 && page.items.isEmpty() && next == null) failed = true''')
s=sub(s,'kotlinx.coroutines.delay(450)','kotlinx.coroutines.delay(145)')
s=sub(s,'withTimeoutOrNull(5000L) { entry.load(0) }','withTimeoutOrNull(8100L) { entry.load(0) }')
s=sub(s,'if (previewPages.size >= 24)','if (previewPages.size >= 16)')
s=sub(s,'val overviewListState = rememberLazyListState()', '''val overviewListState = rememberLazyListState()
    val columns = '''+('1' if mobile else '3'))
a=s.index('                        items(entries.chunked(')
b=s.index('                item { Text(listOfNotNull(active.provider',a)
s=s[:a]+s[a:b].replace('entries.chunked('+('2' if mobile else '3')+')','entries.chunked(columns)').replace('repeat('+('2' if mobile else '3')+' - row.size)','repeat(columns - row.size)')+s[b:]
a=s.index('                                    '+('TextButton' if mobile else 'Button')+'(onClick = { selected = entry.key }')
b=s.index('                                repeat(columns - row.size)',a)
s=s[:a]+'''                                    ShelfArt(entry,previewPages[entry.key],Modifier.weight(1f)) {
                                        selected = entry.key
                                    }
                                }
'''+s[b:]
s=sub(s,'                item { Text(listOfNotNull(active.provider,active.genre).joinToString(" · "), style = MaterialTheme.typography.bodySmall) }','''                item(key = "pcore:collection:heading") {
                    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp),
                        verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(active.title,
                            modifier = Modifier.weight(1f), style = MaterialTheme.typography.titleMedium,
                            maxLines = 2, color = Color.White, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                        if (hits.isNotEmpty()) Text(hits.size.toString() + if (next != null) "+" else "",
                            style = MaterialTheme.typography.labelLarge, color = Color.White.copy(alpha = 0.82f))
                    }
                }''')
s=sub(s,'Text(provider, style = MaterialTheme.typography.titleLarge)','Text(provider, color = Color.White, style = MaterialTheme.typography.titleLarge)')
s=sub(s,'style = MaterialTheme.typography.bodySmall)\n                            }','style = MaterialTheme.typography.bodySmall, color = Color.White.copy(alpha = 0.72f))\n                            }')
s=sub(s,'key = { it.first().id }','key = { "result:" + it.first().id }')
if mobile:
    s=sub(s,'    val columns = 1','    val columns = if (androidx.compose.ui.platform.LocalWindowInfo.current.containerSize.width > with(androidx.compose.ui.platform.LocalDensity.current) { 680.dp.roundToPx() }) 2 else 1')
else:
    s=sub(s,'        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {','        Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {')
    s=sub(s,'style = MaterialTheme.typography.headlineMedium)','style = MaterialTheme.typography.headlineMedium, color = Color.White, maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)')
art=(here/'ShelfArt.kt.inc').read_text()
for k,v in {
'RESOURCE': 'Res' if mobile else 'R',
'ART_FIELDS':'card.banner, card.landscapePoster, card.poster, card.rawPosterUrl' if mobile else 'card.background, card.poster',
'ART_MODEL':'url',
'ART_CONTEXT':'',
'RADIUS':20 if mobile else 14,'HEIGHT':146 if mobile else 124,'PAD':18 if mobile else 14,
'ICON':22 if mobile else 18,'TITLE':22 if mobile else 18,'LINE':25 if mobile else 21,'GAP':23 if mobile else 16,'ART_START':65 if mobile else 40
}.items(): art=art.replace(k,str(v))
p.write_text(s+'\n'+art)

if mobile:
    # Give detail cards a restrained shared-element-like arrival without
    # scaling the whole page aggressively or animating the poster bitmap itself.
    p=ui/"ui/navigation/NuvioNavHost.kt"
    s=p.read_text(encoding="utf-8")
    marker=s.find("composable(Screen.Detail.route")
    if marker < 0:
        marker=s.find("composable(route = Screen.Detail.route")
    if marker < 0:
        raise RuntimeError("Detail destination not found for mobile transition")
    opening=s.find("(", marker)
    depth=0
    closing=-1
    quoted=False
    escaped=False
    for i in range(opening, len(s)):
        ch=s[i]
        if quoted:
            if escaped: escaped=False
            elif ch=="\\\\": escaped=True
            elif ch=='"': quoted=False
            continue
        if ch=='"': quoted=True
        elif ch=="(": depth+=1
        elif ch==")":
            depth-=1
            if depth==0:
                closing=i
                break
    if closing < 0:
        raise RuntimeError("Unbalanced detail destination call")
    args=s[opening+1:closing]
    if "enterTransition" not in args:
        motion=""",
            enterTransition = {
                androidx.compose.animation.fadeIn(
                    animationSpec = androidx.compose.animation.core.tween(
                        220, easing = androidx.compose.animation.core.FastOutSlowInEasing))
                + androidx.compose.animation.scaleIn(
                    initialScale = 0.985f,
                    animationSpec = androidx.compose.animation.core.tween(
                        220, easing = androidx.compose.animation.core.FastOutSlowInEasing))
            },
            exitTransition = {
                androidx.compose.animation.fadeOut(
                    animationSpec = androidx.compose.animation.core.tween(160))
                + androidx.compose.animation.scaleOut(
                    targetScale = 0.99f,
                    animationSpec = androidx.compose.animation.core.tween(160))
            },
            popEnterTransition = {
                androidx.compose.animation.fadeIn(
                    animationSpec = androidx.compose.animation.core.tween(170))
                + androidx.compose.animation.scaleIn(
                    initialScale = 0.99f,
                    animationSpec = androidx.compose.animation.core.tween(170))
            },
            popExitTransition = {
                androidx.compose.animation.fadeOut(
                    animationSpec = androidx.compose.animation.core.tween(150))
                + androidx.compose.animation.scaleOut(
                    targetScale = 0.99f,
                    animationSpec = androidx.compose.animation.core.tween(150))
            }"""
        s=s[:closing]+motion+s[closing:]
    p.write_text(s,encoding="utf-8")
    p=details/'components/DetailTrailersSection.kt'
    edit(p,'val grouped = remember(trailers) {','val grouped = remember(trailers,trailerLabel) {')
    edit(p,'val category = trailer.type.ifBlank { trailerLabel }','val category = if (trailer.type.isBlank() || trailer.type.equals("Trailer",true)) trailerLabel else trailer.type')
    edit(p,'                Box {\n                    Surface(','                if (grouped.size > 1) Box {\n                    Surface(')
    edit(p,'            AsyncImage(\n                model = if (trailer.site == "Capsule") trailer.thumbnailUrl','''            val fallback = trailersFallback
            var failed by remember(trailer.id, trailer.key) { mutableStateOf(false) }
            AsyncImage(
                onError = { if (!failed) failed = true },
                model = if (failed) fallback else if (trailer.site == "Capsule") trailer.thumbnailUrl''')
    edit(p,'                        trailer = trailer,','''                        trailer = trailer,
                        trailersFallback = trailers.firstOrNull { it.site == "Capsule" }?.thumbnailUrl,''')
    edit(p,'    trailer: MetaTrailer,\n    cardWidth:', '    trailer: MetaTrailer,\n    trailersFallback: String?,\n    cardWidth:')
    edit(p,'                    .background(MaterialTheme.colorScheme.scrim.copy(alpha = 0.2f))\n            )','''                    .background(MaterialTheme.colorScheme.scrim.copy(alpha = 0.2f))
            )
            Text("▶", color = androidx.compose.ui.graphics.Color.White, modifier = Modifier
                .align(Alignment.Center).clip(androidx.compose.foundation.shape.CircleShape)
                .background(androidx.compose.ui.graphics.Color.Black.copy(alpha = 0.54f)).padding(12.dp))''')
    p=folder/'SmartCollectionsScreen.kt'
    edit(p,'import androidx.compose.ui.draw.blur','''import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.graphics.graphicsLayer''')
    edit(p,'modifier = Modifier.matchParentSize().padding(start = 65.dp),','''modifier = Modifier.matchParentSize().graphicsLayer {
                        compositingStrategy = androidx.compose.ui.graphics.CompositingStrategy.Offscreen
                    }.drawWithCache {
                        val mask = Brush.horizontalGradient(0.30f to Color.Transparent, 0.68f to Color.Black)
                        onDrawWithContent {
                            drawContent()
                            drawRect(mask, blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
                        }
                    },''')
else:
    p=folder/'SmartCollectionsScreen.kt'
    edit(p,'padding(start = 40.dp)','fillMaxSize().padding(start = 92.dp)')
tests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/collection" if mobile else "app/src/test/java/com/nuvio/tv/ui/screens/collection")
p=tests/'DiscoveryPolicyTest.kt'
s=p.read_text()
s=s[:s.rindex('}')]+'''
    @org.junit.Test fun numberedAndOffsetCatalogsAreDistinct() {
        org.junit.Assert.assertEquals(20, providerCursor(true,true,0,39,39))
        org.junit.Assert.assertEquals(40, providerCursor(true,true,20,4,24))
        org.junit.Assert.assertEquals(160, providerCursor(false,true,60,100,160))
        org.junit.Assert.assertNull(providerCursor(true,true,9980,5,9985))
        org.junit.Assert.assertNull(providerCursor(false,false,0,17,null))
        org.junit.Assert.assertNull(providerCursor(true,true,40,0,40))
    }
    @org.junit.Test fun recommendationArrivesBeforeSlowFranchise() = kotlinx.coroutines.runBlocking {
        val gate = kotlinx.coroutines.CompletableDeferred<Unit>()
        var partial = emptyList<String>()
        val result = DetailDiscoveryPreparation.load(
            franchise = { gate.await(); listOf("part") },
            candidates = { listOf("pick") }, tags = { emptyList() },
            onPartial = { partial = it.candidates; gate.complete(Unit) }
        )
        org.junit.Assert.assertEquals(listOf("pick"),partial)
        org.junit.Assert.assertEquals(listOf("part"),result.franchise)
    }
    @org.junit.Test fun longRailKeepsDistinctUnwatchedCandidates() {
        val items = (1..60).map { DiscoveryPolicy.Candidate(setOf("item-$it"), listOf("Drama"), watched = it == 1, providerRelated = true) }
        val result = DiscoveryPolicy.rank(emptySet(),listOf("Drama"), emptyList(), emptyList(), items)
        org.junit.Assert.assertEquals(59,result.recommended.size)
        org.junit.Assert.assertFalse(0 in result.recommended)
        org.junit.Assert.assertTrue(result.similar.isEmpty())
    }
}
'''
p.write_text(s)
print("Pcore 34: public trailer transport, progressive recommendations and paged shelves applied",sys.argv[2])
