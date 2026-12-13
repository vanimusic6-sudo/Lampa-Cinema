from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:110]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")

# A same-item request must not invalidate the request already running. A
# completed negative lookup expires; the UI and all request state stay on Main.
p=ui/"ui/screens/home/HomeViewModel.kt"
edit(p,"    internal val trailerPreviewNegativeCache = mutableSetOf<String>()","    internal val trailerPreviewNegativeCache = mutableMapOf<String, Long>()\n    internal val trailerPreviewResolvedAt = mutableMapOf<String, Long>()")
p=ui/"ui/screens/home/HomeViewModelCatalogPipeline.kt"
edit(p,"    trailerPreviewLoadingIds.clear()\n    trailerPreviewNegativeCache.clear()","    trailerPreviewJob?.cancel()\n    trailerPreviewLoadingIds.clear()\n    trailerPreviewNegativeCache.clear()\n    trailerPreviewResolvedAt.clear()")
edit(p,"    trailerPreviewRequestVersion = 0L","    trailerPreviewRequestVersion++")
p=ui/"ui/screens/home/HomeViewModelPresentationPipeline.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    if (!AppFeaturePolicy.inAppTrailerPlaybackEnabled) return",s.index("internal fun HomeViewModel.requestTrailerPreviewPipeline(\n"))
b=s.index("\n}\n",a)
s=s[:a]+'''    if (!AppFeaturePolicy.inAppTrailerPlaybackEnabled || ServerItemRef.isServerId(itemId)) return
    val now = android.os.SystemClock.elapsedRealtime()
    val same = activeTrailerPreviewItemId == itemId
    val decision = TrailerPreviewPolicy.decide(same, trailerPreviewJob?.isActive == true,
        now, trailerPreviewResolvedAt[itemId], trailerPreviewNegativeCache[itemId],
        trailerPreviewUrlsState.containsKey(itemId))
    if (decision == TrailerPreviewPolicy.Decision.KEEP_RUNNING) return

    activeTrailerPreviewItemId = itemId
    val requestVersion = ++trailerPreviewRequestVersion
    trailerPreviewJob?.cancel()
    trailerPreviewLoadingIds.clear()
    if (decision == TrailerPreviewPolicy.Decision.CACHED) return
    trailerPreviewUrlsState.remove(itemId)
    trailerPreviewAudioUrlsState.remove(itemId)
    trailerPreviewResolvedAt.remove(itemId)
    trailerPreviewNegativeCache.remove(itemId)
    trailerPreviewLoadingIds.add(itemId)
    val resolvedFallbackYtId = fallbackYtId ?: findCatalogItemById(itemId)?.trailerYtIds?.firstOrNull()
    // viewModelScope uses Main.immediate; network services handle their own IO.
    trailerPreviewJob = viewModelScope.launch {
        try {
            delay(maxOf(180L, remainingStartupGraceMs()))
            if (trailerPreviewRequestVersion != requestVersion) return@launch
            val tmdbId = itemId.removePrefix("tmdb:").toIntOrNull()?.takeIf { it > 0 }?.toString()
                ?: kotlinx.coroutines.withTimeoutOrNull(900) {
                    try {
                        withContext(Dispatchers.IO) { tmdbService.ensureTmdbId(itemId, apiType) }
                    } catch (cancelled: CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                }
            val source = trailerService.getTrailerPlaybackSource(
                title = title, year = extractYear(releaseInfo), tmdbId = tmdbId, type = apiType
            ) ?: resolvedFallbackYtId?.let { ytId ->
                trailerService.getTrailerPlaybackSourceFromYouTubeUrl(
                    youtubeUrl = "https://www.youtube.com/watch?v=$ytId",
                    title = title, year = extractYear(releaseInfo)
                )
            }
            if (trailerPreviewRequestVersion != requestVersion) return@launch
            if (source != null && source.videoUrl.isNotBlank()) {
                trailerPreviewUrlsState[itemId] = source.videoUrl
                source.audioUrl?.takeIf(String::isNotBlank)?.let { trailerPreviewAudioUrlsState[itemId] = it }
                trailerPreviewResolvedAt[itemId] = android.os.SystemClock.elapsedRealtime()
                while (trailerPreviewResolvedAt.size > 24) {
                    val oldest = trailerPreviewResolvedAt.minByOrNull { it.value }?.key ?: break
                    trailerPreviewResolvedAt.remove(oldest)
                    trailerPreviewUrlsState.remove(oldest)
                    trailerPreviewAudioUrlsState.remove(oldest)
                }
                Log.d("PcoreTrailer", "Home preview resolved")
            } else {
                if (!trailerService.isRateLimited()) trailerPreviewNegativeCache[itemId] = android.os.SystemClock.elapsedRealtime()
                Log.d("PcoreTrailer", "Home preview unavailable")
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            Log.w("PcoreTrailer", "Home preview failed: " + error.javaClass.simpleName)
            if (trailerPreviewRequestVersion == requestVersion) {
                trailerPreviewNegativeCache[itemId] = android.os.SystemClock.elapsedRealtime()
            }
        } finally {
            if (trailerPreviewRequestVersion == requestVersion) trailerPreviewLoadingIds.remove(itemId)
            val finished = android.os.SystemClock.elapsedRealtime()
            trailerPreviewNegativeCache.entries.removeAll { !TrailerPreviewPolicy.fresh(it.value, finished, 15_000L) }
            while (trailerPreviewNegativeCache.size > 64) {
                val oldest = trailerPreviewNegativeCache.minByOrNull { it.value }?.key ?: break
                trailerPreviewNegativeCache.remove(oldest)
            }
        }
    }'''+s[b:]
p.write_text(s,encoding="utf-8")
edit(p,"        trailerPreviewLoadingIds.remove(itemId)\n        // Bump version so any in-flight pipeline for this item treats itself as stale\n        // and won't overwrite the retry result with a negative cache entry.\n        trailerPreviewRequestVersion++","        // A running lookup remains authoritative; newly discovered metadata can\n        // trigger a fresh attempt after it finishes.")
p=ui/"ui/screens/home/TrailerPreviewPolicy.kt"
p.write_text('''package com.nuvio.tv.ui.screens.home

internal object TrailerPreviewPolicy {
    enum class Decision { KEEP_RUNNING, CACHED, START }
    fun fresh(saved: Long?, now: Long, ttl: Long): Boolean =
        saved != null && now >= saved && now - saved < ttl

    fun decide(same: Boolean, running: Boolean, now: Long, resolved: Long?, failed: Long?, hasUrl: Boolean): Decision {
        if (same && running) return Decision.KEEP_RUNNING
        if ((hasUrl && fresh(resolved, now, 90_000L)) || fresh(failed, now, 15_000L)) return Decision.CACHED
        return Decision.START
    }
}
''',encoding="utf-8")

# On the TV shared player, one owner has exactly one attached surface.
p=ui/"core/player/TrailerPlayerPool.kt"
edit(p,"    private var activeOwner: Any? = null","    private var activeOwner: Any? = null\n    private var boundView: androidx.media3.ui.PlayerView? = null")
edit(p,"        val player = _player ?: createPlayer().also {","        if (activeOwner !== owner) stop()\n        val player = _player ?: createPlayer().also {")
edit(p,"    fun owns(owner: Any): Boolean = activeOwner === owner","""    fun owns(owner: Any): Boolean = activeOwner === owner

    fun attach(owner: Any, view: androidx.media3.ui.PlayerView) {
        if (!owns(owner)) return
        val player = _player ?: return
        if (boundView === view && view.player === player) return
        androidx.media3.ui.PlayerView.switchTargetView(player, boundView, view)
        boundView = view
    }

    fun detach(view: androidx.media3.ui.PlayerView) {
        if (boundView === view) {
            view.player = null
            boundView = null
        }
    }

    private fun detachBoundView() {
        boundView?.player = null
        boundView = null
    }""")
edit(p,"        if (owner != null && !owns(owner)) return\n        _player?.let","        if (owner != null && !owns(owner)) return\n        activeOwner = null\n        detachBoundView()\n        _player?.let")
edit(p,"            activeOwner = null\n            _isTrailerPlaying.value = false","            activeOwner = null\n            detachBoundView()\n            _isTrailerPlaying.value = false",2)
edit(p,"private const val LOW_RAM_TRAILER_BUFFER_MB = 48","private const val LOW_RAM_TRAILER_BUFFER_MB = 24")
edit(p,"private const val TRAILER_BUFFER_MB = 100","private const val TRAILER_BUFFER_MB = 48")
# Native custom allocator isn't necessary for short preview playback; leave
# full-length playback settings unchanged.
s=p.read_text(encoding="utf-8")
a=s.index("        if (forceNative) {\n            val allocator = DefaultAllocator(")
b=s.index("        val loadControl = loadControlBuilder.build()",a)
s=s[:a]+s[b:]
p.write_text(s,encoding="utf-8")

p=ui/"ui/components/TrailerPlayer.kt"
edit(p,"    val currentIsPlaying by rememberUpdatedState(isPlaying)","""    // During NavHost crossfades the outgoing destination is still composed.
    // It may not reclaim the surface from the new resumed destination.
    var destinationResumed by remember(lifecycleOwner) {
        mutableStateOf(lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED))
    }
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, _ ->
            destinationResumed = lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }
    val canPlay = isPlaying && destinationResumed
    val currentIsPlaying by rememberUpdatedState(canPlay)""")
edit(p,"    val owner = remember(resolvedPool) { Any() }\n    var trailerPlayer by remember(resolvedPool)","    val owner = remember(resolvedPool, trailerUrl, trailerAudioUrl) { Any() }\n    var trailerPlayer by remember(owner)")
edit(p,"    LaunchedEffect(isPlaying, trailerUrl, trailerAudioUrl, resolvedPool) {\n        if (isPlaying && trailerUrl != null) {\n            val player = resolvedPool?.acquire(owner) ?: return@LaunchedEffect\n            trailerPlayer = player\n            hasRenderedFirstFrame = false\n            try {","""    LaunchedEffect(canPlay, owner) {
        if (canPlay && !trailerUrl.isNullOrBlank()) {
            try {
                val player = resolvedPool?.acquire(owner)
                if (player == null) {
                    currentOnError()
                    return@LaunchedEffect
                }
                trailerPlayer = player
                hasRenderedFirstFrame = false""")
edit(p,"    LaunchedEffect(isPaused, trailerPlayer) {","""    LaunchedEffect(canPlay, isPaused, owner, hasRenderedFirstFrame) {
        if (!canPlay || isPaused || hasRenderedFirstFrame) return@LaunchedEffect
        delay(18_000)
        if (!hasRenderedFirstFrame && ownsPlayer() && currentIsPlaying) {
            android.util.Log.w("PcoreTrailer", "Timed out waiting for first frame")
            resolvedPool?.stop(owner)
            currentOnError()
        }
    }

    LaunchedEffect(isPaused, trailerPlayer) {""")
edit(p,"    DisposableEffect(activityLifecycleOwner, trailerPlayer) {","    DisposableEffect(activityLifecycleOwner, trailerPlayer, owner) {")
edit(p,"            visible = isPlaying,","            visible = canPlay,")
edit(p,"                        player = trailerPlayer\n                        isFocusable = false","                        resolvedPool?.attach(owner, this)\n                        isFocusable = false")
edit(p,"                    if (view.player !== trailerPlayer) {\n                        view.player = trailerPlayer\n                    }","                    if (canPlay && ownsPlayer()) resolvedPool?.attach(owner, view)")
edit(p,"                    view.player = null\n                    view.keepScreenOn = false","                    resolvedPool?.detach(view)\n                    view.keepScreenOn = false")
# Surface changes must not restart progress polling for hidden previews.
edit(p,"    LaunchedEffect(trailerPlayer, isPlaying) {","    LaunchedEffect(trailerPlayer, canPlay) {")
edit(p,"        while (isPlaying && ownsPlayer()) {","        while (canPlay && ownsPlayer()) {")

# Same original hero crossfade curves; a single image does not need a full
# intermediate framebuffer. Binary gradient visibility requires no layer.
p=ui/"ui/screens/home/ModernHomeHero.kt"
edit(p,"                        compositingStrategy = CompositingStrategy.Offscreen\n                        alpha = 1f - transitionProgressState.value","                        compositingStrategy = CompositingStrategy.ModulateAlpha\n                        alpha = 1f - transitionProgressState.value")
edit(p,"            .graphicsLayer {\n                compositingStrategy = CompositingStrategy.Offscreen\n                alpha = if (isTrailerPlayingFullScreen()) 0f else 1f\n            }\n            .drawWithCache {","            .drawWithCache {")
edit(p,"                onDrawBehind {\n                    // 1. Horizontal fade","                onDrawBehind {\n                    if (isTrailerPlayingFullScreen()) return@onDrawBehind\n                    // 1. Horizontal fade")
edit(p,"                    onEnded = onTrailerEnded,\n                    onFirstFrameRendered = onFirstFrameRendered,","                    onEnded = onTrailerEnded,\n                    onError = onTrailerEnded,\n                    onFirstFrameRendered = onFirstFrameRendered,")
# Terminate the current catalog preview once (including playback failure).
p=ui/"ui/screens/home/ModernHomeContent.kt"
edit(p,"            val shouldPlayCatalogHeroTrailerState = remember(","            var endedCatalogPreviewKey by remember { mutableStateOf<String?>(null) }\n            LaunchedEffect(focusedCatalogSelection.value?.focusKey) { endedCatalogPreviewKey = null }\n            val shouldPlayCatalogHeroTrailerState = remember(")
edit(p,"                        trailerPlaybackTarget == FocusedPosterTrailerPlaybackTarget.HERO_MEDIA &&\n                        !heroTrailerUrlsState.value.first.isNullOrBlank()","                        trailerPlaybackTarget == FocusedPosterTrailerPlaybackTarget.HERO_MEDIA &&\n                        focusedCatalogSelection.value?.focusKey != endedCatalogPreviewKey &&\n                        !heroTrailerUrlsState.value.first.isNullOrBlank()")
edit(p,"                        expandedCatalogFocusKey.value = null\n                    }\n                }\n            }\n            val onFirstFrameRenderedLambda","                        endedCatalogPreviewKey = focusedCatalogSelection.value?.focusKey\n                        expandedCatalogFocusKey.value = null\n                    }\n                }\n            }\n            val onFirstFrameRenderedLambda")

# A provider/data-store failure must not escape the screen ViewModel coroutine.
# Retrying metadata cancels the previous job rather than rendering two responses.
p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
edit(p,"    private fun loadMeta() {\n        viewModelScope.launch {\n            cancelCommentsRequests()","    private var metaLoadJob: Job? = null\n\n    private fun loadMeta() {\n        metaLoadJob?.cancel()\n        metaLoadJob = viewModelScope.launch {\n            try {\n            cancelCommentsRequests()")
s=p.read_text(encoding="utf-8")
a=s.index("    private var metaLoadJob:")
b=s.index("\n    private suspend fun tryApplyTmdbFallbackMeta()",a)
part=s[a:b]
tail="\n        }\n    }\n"
assert part.endswith(tail)
part=part[:-len(tail)]+'''
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                Log.w("PcoreDetails", "Metadata load failed: " + error.javaClass.simpleName)
                _uiState.update { it.copy(isLoading = false,
                    error = buildMetaLoadErrorMessage(null, itemId)) }
            }
        }
    }
'''
p.write_text(s[:a]+part+s[b:],encoding="utf-8")
# A late idle timer must not open video on a replaced or paused screen.
edit(p,"            delay(trailerDelayMs)\n            setTrailerPlaybackState(","            delay(trailerDelayMs)\n            if (!isPlayButtonFocused || _uiState.value.trailerUrl.isNullOrBlank()) return@launch\n            setTrailerPlaybackState(")
# Guard dialog focus until the actual focus node exists.
for name in ["MetaDetailsScreen.kt","EpisodesSection.kt","CommentsSection.kt"]:
    p=ui/"ui/screens/detail"/name
    s=p.read_text(encoding="utf-8")
    s=s.replace("        primaryFocusRequester.requestFocus()\n","        primaryFocusRequester.requestFocusAfterFrames()\n")
    s=s.replace("            selectedEpisodeFocusRequester.requestFocus()\n","            selectedEpisodeFocusRequester.requestFocusAfterFrames()\n")
    s=s.replace("        mainContentFocusRequester.requestFocus()\n","        mainContentFocusRequester.requestFocusAfterFrames()\n")
    p.write_text(s,encoding="utf-8")
# Restore the original visual timing in the home scroll code; no new
# focus/scroll animations are introduced.
for name in ["ClassicHomeContent.kt","ModernHomeContent.kt","ModernHomeRows.kt"]:
    assert "defaultBringIntoViewSpec.scrollAnimationSpec" in (ui/"ui/screens/home"/name).read_text(encoding="utf-8")
p=root/"app/build.gradle.kts"
edit(p,"versionCode = 1100","versionCode = 1101")
edit(p,'versionName = "1.1.20"','versionName = "1.1.21"')
p=root/"app/src/test/java/com/nuvio/tv/ui/screens/home/TrailerPreviewPolicyTest.kt"
p.parent.mkdir(parents=True,exist_ok=True)
p.write_text('''package com.nuvio.tv.ui.screens.home

import org.junit.Assert.assertEquals
import org.junit.Test
import com.nuvio.tv.ui.screens.home.TrailerPreviewPolicy.Decision

class TrailerPreviewPolicyTest {
    @Test fun duplicateDoesNotInvalidateActiveRequest() {
        assertEquals(Decision.KEEP_RUNNING, TrailerPreviewPolicy.decide(true,true,100,null,null,false))
        assertEquals(Decision.START, TrailerPreviewPolicy.decide(false,true,100,null,null,false))
    }
    @Test fun retryAfterFiniteMiss() {
        assertEquals(Decision.CACHED, TrailerPreviewPolicy.decide(true,false,14999,null,0,false))
        assertEquals(Decision.START, TrailerPreviewPolicy.decide(true,false,15000,null,0,false))
        assertEquals(Decision.START, TrailerPreviewPolicy.decide(true,false,100,null,200,false))
    }
    @Test fun expiredOrMissingUrlIsRefetched() {
        assertEquals(Decision.CACHED, TrailerPreviewPolicy.decide(true,false,89999,0,null,true))
        assertEquals(Decision.START, TrailerPreviewPolicy.decide(true,false,90000,0,null,true))
        assertEquals(Decision.START, TrailerPreviewPolicy.decide(true,false,100,0,null,false))
    }
}
''',encoding="utf-8")
print("Request lifetime, bounded caches, resumed-screen surface ownership, original motion and metadata failure handling")

# Initialize the job field before the init block invokes loadMeta().
p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
edit(p,"    private var metaLoadJob: Job? = null\n\n    private fun loadMeta()","    private fun loadMeta()")
edit(p,"    private var trailerFetchJob: Job? = null","    private var trailerFetchJob: Job? = null\n    private var metaLoadJob: Job? = null")
# Trailer metadata exceptions are recoverable independently of detail metadata.
s=p.read_text(encoding="utf-8")
a=s.index("    private fun fetchTrailerUrl(playWhenReady: Boolean = false) {")
b=s.index("\n    private fun startIdleTimer()",a)
part=s[a:b]
needle="        trailerFetchJob = viewModelScope.launch {\n"
assert part.count(needle)==1
part=part.replace(needle,needle+"            try {\n",1)
tail="\n        }\n    }\n"
assert part.endswith(tail)
part=part[:-len(tail)]+'''
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                Log.w("PcoreTrailer", "Detail lookup failed: " + error.javaClass.simpleName)
                val current = _uiState.value.meta
                if (current?.id == meta.id && current.apiType == meta.apiType) {
                    _uiState.update { it.copy(isTrailerLoading = false) }
                    if (playWhenReady) showMessage(localizedContext.getString(R.string.detail_trailer_error), isError = true)
                }
            }
        }
    }
'''
p.write_text(s[:a]+part+s[b:],encoding="utf-8")
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,"    LaunchedEffect(isPaused, trailerPlayer) {","    LaunchedEffect(isPaused, trailerPlayer, canPlay) {")
edit(p,"        if (!isPlaying || !ownsPlayer()) return@LaunchedEffect","        if (!canPlay || !ownsPlayer()) return@LaunchedEffect")
# A reused PlayerView must not retain an old player reference after pool stop.
p=ui/"core/player/TrailerPlayerPool.kt"
edit(p,"        boundView?.player = null\n        boundView = null","        val oldView = boundView\n        boundView = null\n        oldView?.let { runCatching { it.player = null } }")
# Remembered end callback observes the current collection media identity,
# not the null/old key captured by the first composition.
p=ui/"ui/screens/home/ModernHomeContent.kt"
edit(p,"            val onTrailerEndedLambda = remember {","            val currentCollectionPlaybackKey by rememberUpdatedState(collectionHeroVideoPlaybackKey)\n            val onTrailerEndedLambda = remember {")
edit(p,"if (shouldPlayCollectionHeroVideoState.value && collectionHeroVideoPlaybackKey != null) {\n                        endedCollectionHeroVideoPlaybackKey = collectionHeroVideoPlaybackKey","if (shouldPlayCollectionHeroVideoUpdated && currentCollectionPlaybackKey != null) {\n                        endedCollectionHeroVideoPlaybackKey = currentCollectionPlaybackKey")
# Keep failure diagnostics free of stream URLs and authorization headers.
p=ui/"data/trailer/TrailerService.kt"
edit(p,'Log.w(TAG, "Capsule trailer unavailable; trying standard metadata fallback", error)','Log.w("PcoreTrailer", "Public lookup failed: " + error.javaClass.simpleName)')
edit(p,'Log.e(TAG, "Error fetching trailer for $title: ${e.message}", e)','Log.w("PcoreTrailer", "Trailer lookup failed: " + e.javaClass.simpleName)')
print("Additional lifecycle and exception review completed")
