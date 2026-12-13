from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
base=root/"app/src/main/java/com/nuvio/capsule"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:110]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")

# Preserve the original Nuvio scroll curves and D-pad handling in every layout.
p=ui/"ui/screens/home/ClassicHomeContent.kt"
edit(p,"                androidx.compose.animation.core.tween(340, easing = androidx.compose.animation.core.FastOutSlowInEasing)","                defaultBringIntoViewSpec.scrollAnimationSpec")
p=ui/"ui/screens/home/ModernHomeContent.kt"
edit(p,"override val scrollAnimationSpec: AnimationSpec<Float> = tween(330, easing = androidx.compose.animation.core.FastOutSlowInEasing)","override val scrollAnimationSpec: AnimationSpec<Float> = defaultBringIntoViewSpec.scrollAnimationSpec")
p=ui/"ui/screens/home/ModernHomeRows.kt"
edit(p,"                    tween(210, easing = FastOutSlowInEasing)","                    defaultBringIntoViewSpec.scrollAnimationSpec")
# Only speculative artwork work is deferred; visible requests and focus navigation are not delayed.
edit(p,"            fun enqueueIfNeeded(item: ModernCarouselItem, widthPx: Int, heightPx: Int) {","""            val scheduledArtwork = linkedSetOf<String>()
            fun enqueueIfNeeded(item: ModernCarouselItem, widthPx: Int, heightPx: Int) {
                if (!isActiveRow() || isVerticalRowsScrollingState.value || isRowScrollingState.value) return""")
edit(p,"                if (imageLoader.memoryCache?.get(MemoryCache.Key(cacheKey)) != null) return","""                if (imageLoader.memoryCache?.get(MemoryCache.Key(cacheKey)) != null) return
                if (!scheduledArtwork.add(cacheKey)) return
                if (scheduledArtwork.size > 24) scheduledArtwork.remove(scheduledArtwork.first())""")
edit(p,'''            snapshotFlow {
                rowListState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
            }
                .distinctUntilChanged()
                .collect { lastVisibleIndex ->''','''            snapshotFlow {
                val index = rowListState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
                val busy = isRowScrollingState.value || isVerticalRowsScrollingState.value || !isActiveRow()
                index to busy
            }
                .distinctUntilChanged()
                .collectLatest { (lastVisibleIndex, busy) ->
                    if (busy) return@collectLatest
                    delay(100)''')
p=ui/"ui/screens/home/GridHomeContent.kt"
edit(p,"                .dpadRepeatThrottle(horizontalGateMs = 100L, verticalGateMs = 95L),","                .dpadRepeatThrottle(),")
p=ui/"ui/components/CatalogRowSection.kt"
edit(p,"                    androidx.compose.animation.core.tween(250, easing = androidx.compose.animation.core.FastOutSlowInEasing)","                    defaultBringIntoViewSpec.scrollAnimationSpec")
# Do not change the original appearance or timing of the normal navigation fade.
# Keep the separate duplicate-navigation guard and omit the expensive sidebar haze.
p=ui/"ui/navigation/NuvioNavHost.kt"
edit(p,"            } else {\n                EnterTransition.None\n            }","            } else {\n                fadeIn(animationSpec = tween(260))\n            }",2)
edit(p,"            } else {\n                ExitTransition.None\n            }","            } else {\n                fadeOut(animationSpec = tween(220))\n            }",2)
edit(p,'''            enterTransition = { fadeIn(animationSpec = tween(180, easing = androidx.compose.animation.core.FastOutSlowInEasing)) },
            exitTransition = { ExitTransition.None },
            popEnterTransition = { fadeIn(animationSpec = tween(140)) },
            popExitTransition = { ExitTransition.None },
''',"")
p=ui/"MainActivity.kt"
edit(p,"animationSpec = tween(if (isSidebarExpanded) 320 else 260, easing = FastOutSlowInEasing),","animationSpec = tween(if (isSidebarExpanded) 300 else 220, easing = FastOutSlowInEasing),")
edit(p,"translationX = 28.dp.toPx() * (1f - progress)","translationX = 32.dp.toPx() * (1f - progress)")
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
edit(p,"animationSpec = tween(durationMillis = if (isScrolledPastHero) 220 else 360),","animationSpec = tween(durationMillis = if (isScrolledPastHero) 300 else 800),",3)
# Retain the original gradient and transition while limiting allocations.
# One cached image covers the viewport; ModulateAlpha and the clipped layer remain.
p=ui/"ui/screens/stream/StreamScreen.kt"
edit(p,'''            enter = fadeIn(animationSpec = tween(180)) +
                slideInHorizontally(
                    animationSpec = tween(220, easing = androidx.compose.animation.core.FastOutSlowInEasing),
                    initialOffsetX = { fullWidth -> (fullWidth * 0.025f).toInt() }
                ),
            exit = fadeOut(animationSpec = tween(100))''','''            enter = fadeIn(animationSpec = tween(260)) +
                slideInHorizontally(
                    animationSpec = tween(260),
                    initialOffsetX = { fullWidth -> (fullWidth * 0.06f).toInt() }
                ),
            exit = fadeOut(animationSpec = tween(120))''')
# Same provider selection order, query timing and candidate diversity as Mobile.
# All provider host restrictions and media validation remain in resolve()/media().
p=base/"CapsuleTrailer.kt"
s=p.read_text(encoding="utf-8")
s=s.replace("import kotlinx.coroutines.channels.Channel\nimport kotlinx.coroutines.launch\n","import kotlinx.coroutines.async\nimport kotlinx.coroutines.awaitAll\n")
a=s.index("    suspend fun findPlayable(")
b=s.index("    private fun rank(",a)
s=s[:a]+'''    suspend fun findPlayable(details: AnimeDetailsDto): TrailerStream? = withContext(Dispatchers.Default) {
        coroutineScope {
            val queries = listOfNotNull(
                query(details.name, details.date, "трейлер"),
                details.nativeTitle?.let { query(it, details.date, "trailer") }
            )
            val matching = TrailerProvider.entries.map { provider -> async {
                val search: suspend (String) -> List<Candidate> = when (provider) {
                    TrailerProvider.OK -> ::okSearch
                    TrailerProvider.DZEN -> ::dzenSearch
                    TrailerProvider.VK -> ::vkSearch
                }
                val russian = withTimeoutOrNull(4_800) { safely { search(queries.first()) } }.orEmpty()
                    .mapNotNull { rank(it, details) }
                if (russian.isNotEmpty() || queries.size == 1) russian else {
                    withTimeoutOrNull(3_200) { safely { search(queries.last()) } }.orEmpty()
                        .mapNotNull { rank(it, details) }
                }
            } }.awaitAll().flatten().sortedByDescending { it.second }.map { it.first }
            val candidates = (matching.distinctBy { it.provider } + matching)
                .distinctBy { it.provider to it.id }.take(5)
            val streams = candidates.map { item ->
                async { withTimeoutOrNull(6_500) { safely { resolve(item) } }.orEmpty() }
            }.awaitAll().flatMap { it.take(2) }.distinctBy { it.url }
            android.util.Log.d("PcoreTrailer", "Candidates: " + candidates.size + "; resolved: " + streams.size)
            streams.firstOrNull()
        }
    }

'''+s[b:]
assert "fun playableFrom" not in s and "fun acceptsMedia" in s and "provider::acceptsMedia" in s
p.write_text(s,encoding="utf-8")
p=base/"CapsuleSources.kt"
edit(p,"val stream = withTimeoutOrNull(12_500) { trailers.findPlayable(details) }","val stream = withTimeoutOrNull(16_500) { trailers.findPlayable(details) }")
# Keep Capsule independent of the fallback TMDB cache, including on an explicit retry.
p=ui/"data/trailer/TrailerService.kt"
edit(p,"        capsuleCache.get(cacheKey)?.takeIf { it.expiresAt?.isAfter(now) == true }","        capsuleCache.get(cacheKey)?.takeIf { !ignoreUseTrailersGate && it.expiresAt?.isAfter(now) == true }")
edit(p,"        if (allowTmdb && !ignoreUseTrailersGate) cache[cacheKey]?.let { return@withContext it }\n","")
edit(p,"            if (!allowTmdb || (!ignoreUseTrailersGate && negativeCache.get(cacheKey)?.isAfter(now) == true)) return@withContext null","""            if (allowTmdb && !ignoreUseTrailersGate) cache[cacheKey]?.let { return@withContext it }
            if (!allowTmdb || (!ignoreUseTrailersGate && negativeCache.get(cacheKey)?.isAfter(now) == true)) return@withContext null""")
edit(p,"    fun isRateLimited(): Boolean = inAppYouTubeExtractor.isRateLimited()","""    fun isRateLimited(): Boolean = inAppYouTubeExtractor.isRateLimited()

    fun forgetFailedPlayback(url: String?) {
        if (url.isNullOrBlank()) return
        capsuleCache.snapshot().forEach { (key, entry) ->
            if (entry.playbackSource.videoUrl == url) capsuleCache.remove(key)
        }
        cache.entries.forEach { entry ->
            if (entry.value.videoUrl == url) cache.remove(entry.key, entry.value)
        }
    }""")
# The original TV player forced the largest bitrate from the first packet and
# used a 5-second start buffer. Keep adaptive track selection and decoder fallback.
p=ui/"core/player/TrailerPlayerPool.kt"
edit(p,"/* minBufferMs = */ 30_000,\n                /* maxBufferMs = */ 120_000,\n                /* bufferForPlaybackMs = */ 5_000,\n                /* bufferForPlaybackAfterRebufferMs = */ 10_000","/* minBufferMs = */ 12_000,\n                /* maxBufferMs = */ 35_000,\n                /* bufferForPlaybackMs = */ 1_000,\n                /* bufferForPlaybackAfterRebufferMs = */ 2_500")
edit(p,".setForceHighestSupportedBitrate(true)",".setForceHighestSupportedBitrate(false)")
edit(p,".setInitialBitrateEstimate(50_000_000L) // 50 Mbps – force highest HLS variant from start",".setInitialBitrateEstimate(5_000_000L)")
edit(p,"return ExoPlayer.Builder(context)\n            .setLoadControl(loadControl)","return ExoPlayer.Builder(context)\n            .setRenderersFactory(androidx.media3.exoplayer.DefaultRenderersFactory(context).setEnableDecoderFallback(true))\n            .setLoadControl(loadControl)")
# Mobile uses 15s HTTP timeouts for these same public URLs. Keep TLS verification
# and existing approved provider headers; never copy insecure playback TLS settings.
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,"    val dataSource = DefaultHttpDataSource.Factory()\n        .setDefaultRequestProperties", "    val dataSource = DefaultHttpDataSource.Factory()\n        .setConnectTimeoutMs(15_000)\n        .setReadTimeoutMs(15_000)\n        .setAllowCrossProtocolRedirects(false)\n        .setDefaultRequestProperties")
# Restore a first-frame fade using the original 300ms animation already in this composable.
# No additional full-screen fade layer around the Android player.
# Separate a genuine playback error from a completed trailer.
p=ui/"ui/screens/detail/MetaDetailsUiState.kt"
edit(p,"    data object OnTrailerEnded : MetaDetailsEvent()","    data object OnTrailerEnded : MetaDetailsEvent()\n    data object OnTrailerError : MetaDetailsEvent()")
p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
edit(p,"            MetaDetailsEvent.OnTrailerEnded -> handleTrailerEnded()","            MetaDetailsEvent.OnTrailerEnded -> handleTrailerEnded()\n            MetaDetailsEvent.OnTrailerError -> handleTrailerError()")
edit(p,"    private fun fetchTrailerUrl(playWhenReady: Boolean = false) {","""    private var trailerLookupIdentity: Pair<String, String>? = null
    private var trailerLookupManual = false

    private fun fetchTrailerUrl(playWhenReady: Boolean = false) {""")
edit(p,'''        val meta = _uiState.value.meta ?: return

        trailerFetchJob?.cancel()
        trailerFetchJob = viewModelScope.launch {''','''        val meta = _uiState.value.meta ?: return
        val identity = meta.apiType to meta.id
        if (trailerFetchJob?.isActive == true && trailerLookupIdentity == identity &&
            (!playWhenReady || trailerLookupManual)) return
        trailerLookupIdentity = identity
        trailerLookupManual = playWhenReady

        trailerFetchJob?.cancel()
        trailerFetchJob = viewModelScope.launch {''')
edit(p,'''            val url = source?.videoUrl
            val audioUrl = source?.audioUrl

            _uiState.update { state ->''','''            val current = _uiState.value.meta
            if (current?.id != meta.id || current.apiType != meta.apiType) return@launch
            val url = source?.videoUrl
            val audioUrl = source?.audioUrl

            _uiState.update { state ->''')
edit(p,"    private fun handleTrailerEnded() {","""    private fun handleTrailerError() {
        val state = _uiState.value
        if (!state.isTrailerPlaying && !state.isBackgroundTrailerPlaying) return
        trailerService.forgetFailedPlayback(state.trailerUrl)
        handleTrailerEnded()
        _uiState.update { it.copy(trailerUrl = null, trailerAudioUrl = null, isTrailerLoading = false) }
        if (state.showTrailerControls) showMessage(localizedContext.getString(R.string.detail_trailer_error), isError = true)
    }

    private fun handleTrailerEnded() {""")
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
edit(p,"                    onTrailerButtonClick = { viewModel.onEvent(MetaDetailsEvent.OnTrailerButtonClick) },","""                    onTrailerError = {
                        restorePlayFocusAfterTrailerBackToken += 1
                        isTrailerPaused = false
                        viewModel.onEvent(MetaDetailsEvent.OnTrailerError)
                    },
                    onTrailerButtonClick = { viewModel.onEvent(MetaDetailsEvent.OnTrailerButtonClick) },""")
edit(p,"    onTrailerEnded: () -> Unit,","    onTrailerEnded: () -> Unit,\n    onTrailerError: () -> Unit,",2)
edit(p,"            onTrailerEnded = onTrailerEnded,\n            isScrolledPastHero","            onTrailerEnded = onTrailerEnded,\n            onTrailerError = onTrailerError,\n            isScrolledPastHero")
edit(p,"            onError = onTrailerEnded,","            onError = onTrailerError,")
# A complete TMDB response is cached only after combined credits return. Avoid
# waiting for a slow reserve when it succeeded, but don't treat a summary as complete.
p=ui/"ui/screens/cast/PersonSnapshotRepository.kt"
edit(p,"        val primary = safeAwait(tmdb)\n        val alternative = if (primary?.hasFilmography == true) {","        val primary = safeAwait(tmdb)\n        val primaryComplete = primary?.hasFilmography == true && service.cachedPersonDetail(id) != null\n        val alternative = if (primaryComplete) {")
edit(p,"        val combined = listOfNotNull(primary, alternative, safeAwait(reserveJob)).reduceOrNull { a, b -> a.mergeCredits(b) }","""        val reserve = if (primaryComplete) {
            val ready = withTimeoutOrNull(400) { safeAwait(reserveJob) }
            if (!reserveJob.isCompleted) reserveJob.cancel()
            ready
        } else safeAwait(reserveJob)
        val combined = listOfNotNull(primary, alternative, reserve).reduceOrNull { a, b -> a.mergeCredits(b) }""")
edit(p,"filmographyPartial = primary?.hasFilmography != true &&","filmographyPartial = !primaryComplete &&")
# Version code and display version remain consistent with one universal release APK.
p=root/"app/build.gradle.kts"
edit(p,"versionCode = 1099","versionCode = 1100")
edit(p,'versionName = "1.1.19"','versionName = "1.1.20"')
# Fail before Gradle if a prior patch reintroduces altered scroll curves.
for filename in ["ClassicHomeContent.kt","ModernHomeContent.kt","ModernHomeRows.kt"]:
    assert "defaultBringIntoViewSpec.scrollAnimationSpec" in (ui/"ui/screens/home"/filename).read_text(encoding="utf-8")
assert ".dpadRepeatThrottle()," in (ui/"ui/screens/home/GridHomeContent.kt").read_text(encoding="utf-8")
assert "focusedPosterBackdropExpandEnabled = false," in (ui/"ui/screens/home/HomeViewModelPresentationPipeline.kt").read_text(encoding="utf-8")
print("Restored original motion and isolated speculative loading; aligned TV public trailer lookup with Mobile")
