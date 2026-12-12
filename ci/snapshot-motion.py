from pathlib import Path
import sys
root=Path(sys.argv[1])
kind=sys.argv[2]
assert kind in ("mobile","tv")
mobile=kind=="mobile"
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
def edit(p,old,new):
    s=p.read_text(encoding="utf-8")
    n=s.count(old)
    if n!=1: raise RuntimeError(f"{p}: expected one anchor; got {n}: {old[:100]}")
    p.write_text(s.replace(old,new,1),encoding="utf-8")
def write(p,s):
    p.write_text(s,encoding="utf-8")

# Share the warmup job across screen lifetimes. Publish one merged snapshot, not one row per response.
if mobile:
    p=ui/"features/details/PersonSnapshotRepository.kt"
    write(p,'''package com.nuvio.app.features.details

import com.nuvio.app.features.tmdb.TmdbMetadataService
import com.nuvio.app.features.home.MetaPreview
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import kotlin.time.TimeSource

internal object PersonSnapshotRepository {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default + CoroutineExceptionHandler { _, _ -> })
    private val guard = Mutex()
    private val slots = Semaphore(3)
    private data class Entry(val value: PersonDetail, val saved: TimeSource.Monotonic.ValueTimeMark)
    private val cache = linkedMapOf<String, Entry>()
    private val pending = mutableMapOf<String, Deferred<PersonDetail?>>()

    private fun key(id: Int, name: String, wiki: String?) =
        if (id > 0) "tmdb:$id" else wiki?.let { "wiki:$it" } ?: "name:" + name.trim().lowercase()

    fun warm(person: MetaPerson) {
        scope.launch { load(person.tmdbId ?: 0, person.name, person.wikidataId, person.photo) }
    }

    suspend fun load(id: Int, name: String, wiki: String?, photo: String?, refresh: Boolean = false): PersonDetail? {
        val key = key(id, name, wiki)
        val deferred = guard.withLock {
            if (refresh) cache.remove(key)
            cache[key]?.takeIf { it.saved.elapsedNow().inWholeMinutes < 15 }?.let { return it.value }
            pending[key] ?: scope.async(start = CoroutineStart.LAZY) {
                try {
                    val result = try { slots.withPermit { fetch(id, name, wiki, photo) } }
                    catch (cancelled: CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                    if (result?.hasFilmography == true) guard.withLock {
                        cache.remove(key)
                        cache[key] = Entry(result, TimeSource.Monotonic.markNow())
                        while (cache.size > 24) cache.remove(cache.keys.first())
                    }
                    result
                } finally {
                    guard.withLock { pending.remove(key) }
                }
            }.also { pending[key] = it; it.start() }
        }
        return deferred.await()
    }

    private suspend fun <T> safeAwait(task: Deferred<T>): T? = try { task.await() }
        catch (cancelled: CancellationException) { if (!currentCoroutineContext().isActive) throw cancelled; null }
        catch (_: Exception) { null }

    private suspend fun fetch(id: Int, name: String, wiki: String?, photo: String?): PersonDetail? = supervisorScope {
        val tmdb = async {
            TmdbMetadataService.cachedPersonDetail(id) ?: withTimeoutOrNull(5_500) {
                TmdbMetadataService.fetchPersonDetail(id)
            }
        }
        val public = async {
            var merged = cachedPublicPersonDetail(id, name, wiki, photo)
            withTimeoutOrNull(5_500) {
                observePublicPersonDetail(id, name, wiki, photo).collect { incoming ->
                    merged = merged?.mergeCredits(incoming) ?: incoming
                }
            }
            merged
        }
        val primary = safeAwait(tmdb)
        val alternative = safeAwait(public)
        val combined = if (primary != null && alternative != null) primary.mergeCredits(alternative)
            else primary ?: alternative ?: return@supervisorScope null
        registerPersonCredits(combined)
        // Prepare the first visible batch ahead of the navigation animation.
        val first = mergePersonWorks(combined.filmography().values.flatten())
            .sortedWith(compareByDescending<MetaPreview> { it.releaseInfo }.thenByDescending { it.popularity ?: 0.0 })
            .take(12)
        val decorated = withTimeoutOrNull(1_500) {
            first.map { item -> async { enrichPersonCredit(item) } }.awaitAll()
        }.orEmpty().associateBy { it.type to it.id }
        fun restore(items: List<MetaPreview>) = items.map { decorated[it.type to it.id] ?: it }
        combined.copy(movieCredits = restore(combined.movieCredits), tvCredits = restore(combined.tvCredits),
            crewCredits = combined.crewCredits.mapValues { restore(it.value) })
    }
}
'''.replace("TimeSource.Monotonic.ValueTimeMark","kotlin.time.TimeMark"))
    p=ui/"features/details/PersonDetailScreen.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("        var merged: PersonDetail? = null",s.index("LaunchedEffect(personKey, retry)"))
    end=s.index("\n    }\n\n    Box(",start)
    s=s[:start]+'''        val person = PersonSnapshotRepository.load(personId, personName, wikidataId, initialProfilePhoto, refresh = retry > 0)
        uiState = if (person != null) PersonDetailUiState.Success(person.withCustomPosterUrls(posterPattern))
            else PersonDetailUiState.Error(getString(Res.string.person_load_failed, personName))
'''+s[end:]
    write(p,s)
    p=ui/"features/details/MetaDetailsScreen.kt"
    edit(p,'''        ?: MetaDetailsRepository.peek(type, id)
    val metaScreenSettingsUiState''','''        ?: MetaDetailsRepository.peek(type, id)
    LaunchedEffect(displayedMeta?.id, displayedMeta?.cast) {
        displayedMeta?.cast.orEmpty().take(3).forEach(PersonSnapshotRepository::warm)
    }
    val metaScreenSettingsUiState''')
    p=ui/"features/details/components/DetailCastSection.kt"
    edit(p,"import com.nuvio.app.features.details.preloadPersonCredits", "import com.nuvio.app.features.details.PersonSnapshotRepository")
    edit(p,"                            preloadPersonCredits(person)","                            PersonSnapshotRepository.warm(person)")
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=176","CURRENT_PROJECT_VERSION=177")
    edit(p,"MARKETING_VERSION=1.0.17","MARKETING_VERSION=1.0.18")
else:
    p=ui/"ui/screens/cast/PersonSnapshotRepository.kt"
    write(p,'''package com.nuvio.tv.ui.screens.cast

import com.nuvio.tv.core.tmdb.TmdbMetadataService
import com.nuvio.tv.domain.model.PersonDetail
import com.nuvio.tv.domain.model.MetaPreview
import com.nuvio.tv.domain.model.mergeCredits
import com.nuvio.tv.domain.model.mergePersonWorks
import com.nuvio.capsule.CapsuleSources
import com.nuvio.capsule.Cinemeta
import com.nuvio.capsule.WikidataFilmography
import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit

internal object PersonSnapshotRepository {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val guard = Mutex()
    private val slots = Semaphore(3)
    private data class Entry(val value: PersonDetail, val saved: Long)
    private val cache = linkedMapOf<String, Entry>()
    private val pending = mutableMapOf<String, Deferred<PersonDetail?>>()

    fun warm(service: TmdbMetadataService, id: Int, name: String, photo: String?) {
        scope.launch { load(service, id, name, photo) }
    }

    suspend fun load(service: TmdbMetadataService, id: Int, name: String, photo: String?, refresh: Boolean = false): PersonDetail? {
        val key = if (id > 0) "tmdb:$id" else "name:" + name.trim().lowercase()
        val deferred = guard.withLock {
            if (refresh) cache.remove(key)
            cache[key]?.takeIf { android.os.SystemClock.elapsedRealtime() - it.saved < 900_000L }?.let { return it.value }
            pending[key] ?: scope.async(start = CoroutineStart.LAZY) {
                try {
                    val result = try { slots.withPermit { fetch(service, id, name, photo) } }
                    catch (cancelled: CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                    if (result?.hasFilmography == true) guard.withLock {
                        cache.remove(key)
                        cache[key] = Entry(result, android.os.SystemClock.elapsedRealtime())
                        while (cache.size > 24) cache.remove(cache.keys.first())
                    }
                    result
                } finally {
                    guard.withLock { pending.remove(key) }
                }
            }.also { pending[key] = it; it.start() }
        }
        return deferred.await()
    }

    private suspend fun <T> safeAwait(task: Deferred<T>): T? = try { task.await() }
        catch (cancelled: CancellationException) { if (!currentCoroutineContext().isActive) throw cancelled; null }
        catch (_: Exception) { null }

    private suspend fun fetch(service: TmdbMetadataService, id: Int, name: String, photo: String?): PersonDetail? = supervisorScope {
        val tmdb = async {
            service.cachedPersonDetail(id) ?: withTimeoutOrNull(5_500) { service.fetchPersonDetail(id) }
        }
        val wiki = async {
            val cached = WikidataFilmography.cached(id)
            val entries = if (cached.isNotEmpty()) cached else withTimeoutOrNull(5_500) { WikidataFilmography.load(id, name) }.orEmpty()
            publicFilmography(id, name, photo, entries)
        }
        val reserve = Cinemeta.shared.person(id, name, photo)
        val combined = listOfNotNull(safeAwait(tmdb), safeAwait(wiki), reserve).reduceOrNull { a, b -> a.mergeCredits(b) }
            ?: return@supervisorScope null
        combined.filmography().values.flatten().forEach {
            CapsuleSources.rememberCredit(it.apiType, it.id, it.imdbId, it.name)
        }
        val first = mergePersonWorks(combined.filmography().values.flatten()).sortedByDescending { it.releaseInfo }.take(12)
        val decorated = withTimeoutOrNull(1_500) {
            first.map { item -> async {
                val result = CapsuleSources.enrichCredit(item.apiType, item.id, item.imdbId, item.name, item.poster)
                item.copy(name = result.name, poster = result.poster, imdbId = result.imdbId ?: item.imdbId)
            } }.awaitAll()
        }.orEmpty().associateBy { it.apiType to it.id }
        fun restore(items: List<MetaPreview>) = items.map { decorated[it.apiType to it.id] ?: it }
        combined.copy(movieCredits = restore(combined.movieCredits), tvCredits = restore(combined.tvCredits),
            crewCredits = combined.crewCredits.mapValues { restore(it.value) })
    }
}
''')
    p=ui/"ui/screens/cast/CastDetailViewModel.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("                var merged: PersonDetail? = null")
    end=s.index("\n            } catch (cancelled:",start)
    s=s[:start]+'''                val person = PersonSnapshotRepository.load(tmdbMetadataService, personId, personName, initialPhoto, refresh = reloadRequested)
                if (person == null) {
                    _uiState.value = CastDetailUiState.Error(context.getString(R.string.cast_error_load_details_for, personName))
                } else {
                    val displayed = person.copy(profilePhoto = person.profilePhoto ?: initialPhoto)
                    val withPosters = if (effectivePattern.isBlank()) displayed else displayed.copy(
                        movieCredits = displayed.movieCredits.withCustomPosterUrls(effectivePattern),
                        tvCredits = displayed.tvCredits.withCustomPosterUrls(effectivePattern),
                        crewCredits = displayed.crewCredits.mapValues { (_, entries) -> entries.withCustomPosterUrls(effectivePattern) },
                    )
                    _uiState.value = CastDetailUiState.Success(withPosters)
                }'''+s[end:]
    s=s.replace("private fun loadPersonDetail() {","private fun loadPersonDetail(reloadRequested: Boolean = false) {")
    s=s.replace("        _uiState.value = CastDetailUiState.Loading\n        loadPersonDetail()","        _uiState.value = CastDetailUiState.Loading\n        loadPersonDetail(reloadRequested = true)")
    write(p,s)
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("            viewModelScope.launch {\n                val id = person.tmdbId ?: 0",s.index("private fun prefetchActorCredits"))
    end=s.index("\n        }\n    }",start)
    s=s[:start]+'''            com.nuvio.tv.ui.screens.cast.PersonSnapshotRepository.warm(
                tmdbMetadataService, person.tmdbId ?: 0, person.name, person.photo,
            )'''+s[end:]
    s=s.replace("for (person in people.take(2))", "for (person in people.take(3))").replace("kotlinx.coroutines.delay(240)\n            prefetchActorCredits","kotlinx.coroutines.delay(90)\n            prefetchActorCredits")
    write(p,s)
    # Restore a light moving highlight without offscreen compositing.
    p=ui/"ui/components/Shimmer.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("@Composable\nfun Modifier.shimmer")
    write(p,s[:start]+'''@Composable
fun Modifier.shimmer(active: Boolean = true): Modifier {
    if (!active) return this
    val phase = rememberInfiniteTransition(label = "shimmer").animateFloat(
        initialValue = -1f, targetValue = 2f,
        animationSpec = infiniteRepeatable(tween(1900, easing = LinearEasing)),
        label = "sheen")
    return drawWithCache {
        val colors = listOf(Color.Transparent, Color.White.copy(alpha = 0.075f), Color.Transparent)
        onDrawWithContent {
            drawContent()
            val x = phase.value * size.width
            drawRect(Brush.linearGradient(colors, start = Offset(x, 0f),
                end = Offset(x + size.width * 0.72f, size.height * 0.22f)))
        }
    }
}
''')
    p=ui/"ui/components/PlaceholderShimmer.kt"
    edit(p,'''    return androidx.compose.runtime.remember(label) { androidx.compose.runtime.mutableFloatStateOf(0.15f) }''',
'''    val transition = rememberInfiniteTransition(label = label)
    return transition.animateFloat(initialValue = -1f, targetValue = 2f,
        animationSpec = infiniteRepeatable(tween(2100, easing = LinearEasing), repeatMode = RepeatMode.Restart),
        label = "placeholderSheen")''')
    p=ui/"ui/components/Skeletons.kt"
    edit(p,'''    return androidx.compose.runtime.remember(shimmerColors) { Brush.horizontalGradient(shimmerColors) }''',
'''    val transition = rememberInfiniteTransition(label = "shimmer")
    val phase by transition.animateFloat(initialValue = 0f, targetValue = 1000f,
        animationSpec = infiniteRepeatable(tween(1800, easing = LinearEasing)), label = "sheen")
    return Brush.linearGradient(shimmerColors, Offset(phase - 1000f, 0f), Offset(phase, 0f))''')
    p=ui/"ui/components/FocusedBackdropReveal.kt"
    edit(p,"internal const val FOCUSED_BACKDROP_OPEN_MS = 300","internal const val FOCUSED_BACKDROP_OPEN_MS = 350")
    edit(p,"internal const val FOCUSED_BACKDROP_CLOSE_MS = 220","internal const val FOCUSED_BACKDROP_CLOSE_MS = 280")
    p=ui/"MainActivity.kt"
    edit(p,"tween(if (isSidebarExpanded) 300 else 220, easing = FastOutSlowInEasing)","tween(if (isSidebarExpanded) 350 else 280, easing = FastOutSlowInEasing)")
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1094","versionCode = 1095")
    edit(p,'versionName = "1.1.14"','versionName = "1.1.15"')
print("Shared filmography snapshot, earlier warmup, motion recovery applied:",kind)
