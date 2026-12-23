from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
base=root/"app/src/main/java/com/nuvio/capsule"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source: {p}: {old[:110]!r}, {s.count(old)} matches")
    p.write_text(s.replace(old,new),encoding="utf-8")

# A focused poster has a single width animation; do not fight it with a second scrolling job.
p=ui/"ui/components/FocusedBackdropReveal.kt"
edit(p,"FOCUSED_BACKDROP_OPEN_MS = 350","FOCUSED_BACKDROP_OPEN_MS = 360")
edit(p,"FOCUSED_BACKDROP_CLOSE_MS = 280","FOCUSED_BACKDROP_CLOSE_MS = 280")
edit(p,"(delaySeconds.coerceAtLeast(0) * 1_000L).coerceAtLeast(140L)","delaySeconds.coerceIn(2, 10) * 1_000L")
p=ui/"data/local/LayoutPreferenceDataStore.kt"
edit(p,"DEFAULT_FOCUSED_POSTER_BACKDROP_EXPAND_DELAY_SECONDS = 0","DEFAULT_FOCUSED_POSTER_BACKDROP_EXPAND_DELAY_SECONDS = 2")
edit(p,"MIN_FOCUSED_POSTER_BACKDROP_EXPAND_DELAY_SECONDS = 0","MIN_FOCUSED_POSTER_BACKDROP_EXPAND_DELAY_SECONDS = 2")
edit(p,".coerceAtLeast(MIN_FOCUSED_POSTER_BACKDROP_EXPAND_DELAY_SECONDS)",".coerceIn(MIN_FOCUSED_POSTER_BACKDROP_EXPAND_DELAY_SECONDS, 10)",2)
p=ui/"ui/screens/settings/LayoutSettingsViewModel.kt"
edit(p,"val focusedPosterBackdropExpandDelaySeconds: Int = 0,","val focusedPosterBackdropExpandDelaySeconds: Int = 2,")
p=ui/"ui/screens/settings/LayoutCardSettings.kt"
edit(p,"            minValue = 0,\n            maxValue = 10,\n            step = 1,\n            onValueChange = { seconds ->","            minValue = 2,\n            maxValue = 10,\n            step = 1,\n            onValueChange = { seconds ->")
p=ui/"ui/screens/home/ModernHomeRows.kt"
s=p.read_text(encoding="utf-8")
# Retain the upstream Nuvio focus alignment and expansion-aware scroll coordination.
# Changing the bring-into-view target to the viewport edge caused a D-pad regression.
# Remove continuous collection-card animated effects, keeping normal border/focus.
s=s.replace("        !payload.focusGifEnabled -> null","        !payload.focusGifEnabled -> null")
a=s.index("    val focusGifUrl = when {");b=s.index("\n    val imageContentScale",a)
s=s[:a]+'    val focusGifUrl: String? = null // TV: do not decode animated covers while navigating'+s[b:]
a=s.index("    val cardFocusGlow = when (payload)");b=s.index("\n    val titleStyle",a)
s=s[:a]+"    val effectiveFocusGlow = Glow.None\n"+s[b:]
# Stable backdrop URL; only adopt enrichment if the original has no art.
s=s.replace("if (!useLandscapeOverlayTreatment && !enrichedBackdropUrl.isNullOrBlank() && frozenBackdropUrl.value != enrichedBackdropUrl)","if (!enrichedBackdropUrl.isNullOrBlank() && frozenBackdropUrl.value.isNullOrBlank())")
s=s.replace(".crossfade(showExpandedPreview || previousArtworkKey[0] != null)",".crossfade(if (showExpandedPreview || previousArtworkKey[0] != null) 240 else 0)")
p.write_text(s,encoding="utf-8")
# Do not prefetch a trailer for every transient D-pad focus.
p=ui/"ui/screens/home/ModernHomeContent.kt"
edit(p,"    val fullScreenBackdrop = uiState.modernHeroFullScreenBackdropEnabled","    val fullScreenBackdrop = false // keep previews in the hero region on TV")
edit(p,"            delay(150)\n            if (focusedCatalogSelection.value?.focusKey != selection.focusKey)","            delay(focusedBackdropDelayMs(uiState.focusedPosterBackdropExpandDelaySeconds))\n            if (focusedCatalogSelection.value?.focusKey != selection.focusKey)")
# Slide an opaque panel instead of rendering a blurred duplicate of the whole screen.
p=ui/"MainActivity.kt"
edit(p,"animationSpec = tween(if (isSidebarExpanded) 350 else 280, easing = FastOutSlowInEasing),","animationSpec = tween(if (isSidebarExpanded) 320 else 260, easing = FastOutSlowInEasing),")
edit(p,"    val shouldApplySidebarHaze = showExpandedPanel && canBlurSidebar","    val shouldApplySidebarHaze = false // no offscreen screen capture on TV")
edit(p,'''                        alpha = progress
                        translationX = 32.dp.toPx() * (1f - progress) * if (isRtl) 1f else -1f
                        // Group opacity avoids individual rows fading through each other.
                        compositingStrategy = CompositingStrategy.Auto''','''                        alpha = progress
                        translationX = 28.dp.toPx() * (1f - progress) * if (isRtl) 1f else -1f
                        compositingStrategy = CompositingStrategy.Auto''')
p=ui/"ModernSidebarBlurPanel.kt"
edit(p,"            else -> 0.97f","            else -> 1f")
edit(p,"        if (!blurEnabled && isAmoledBlack) borderBase.copy(alpha = 0.9f) else Color.Transparent","        borderBase.copy(alpha = if (isAmoledBlack) 0.85f else 0.55f)")
# Remove controls for effects disabled in the TV build; expansion remains a normal user setting.
p=ui/"ui/screens/settings/LayoutHomeSettings.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    if (uiState.selectedLayout == HomeLayout.MODERN) {\n        SettingsToggleRow(\n            title = stringResource(R.string.layout_fullscreen_hero_backdrop)")
b=s.index("\n    if (uiState.selectedLayout == HomeLayout.CLASSIC)",a)
s=s[:a]+s[b:]
a=s.index("        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.S) {\n            SettingsToggleRow(\n                title = stringResource(R.string.layout_modern_sidebar_blur)")
b=s.index("\n        SettingsToggleRow(",a)
s=s[:a]+s[b:]
p.write_text(s,encoding="utf-8")
# Do not overlap two full-resolution scenes when navigating.
p=ui/"ui/navigation/NuvioNavHost.kt"
edit(p,"fadeIn(animationSpec = tween(260))","EnterTransition.None",2)
edit(p,"fadeOut(animationSpec = tween(220))","ExitTransition.None",2)
p=ui/"ui/screens/stream/StreamScreen.kt"
edit(p,'''    val streamHazeState = remember {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) HazeState() else null
    }''',"    val streamHazeState: HazeState? = null")
# StreamScreen variants differ across upstream revisions. Apply the low-cost image alpha
# optimization only when the complete legacy anchor is present; never fail the build
# for an already-refactored stream screen.
stream_source = p.read_text(encoding="utf-8")
legacy_alpha = '''    val imageAlpha by animateFloatAsState(
        targetValue = if (isLoading) 0.7f else 0.5f,
        animationSpec = tween(320),
        label = "backdrop_image_alpha"
    )'''
if legacy_alpha in stream_source:
    stream_source = stream_source.replace(legacy_alpha, "    val imageAlpha = 0.40f", 1)
    stream_source = stream_source.replace("        .graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }\\n", "", 1)
    stream_source = stream_source.replace("                    .graphicsLayer { alpha = imageAlpha },", "                    ,".strip(), 1)
    stream_source = stream_source.replace("                contentScale = ContentScale.Crop,\\n                alignment = Alignment.TopEnd", "                alpha = imageAlpha,\\n                contentScale = ContentScale.Crop,\\n                alignment = Alignment.TopEnd", 1)
    p.write_text(stream_source, encoding="utf-8")

edit(p,'''            enter = fadeIn(animationSpec = tween(260)) +
                slideInHorizontally(
                    animationSpec = tween(260),
                    initialOffsetX = { fullWidth -> (fullWidth * 0.06f).toInt() }
                ),
            exit = fadeOut(animationSpec = tween(120))''','''            enter = fadeIn(animationSpec = tween(180)) +
                slideInHorizontally(
                    animationSpec = tween(220, easing = androidx.compose.animation.core.FastOutSlowInEasing),
                    initialOffsetX = { fullWidth -> (fullWidth * 0.025f).toInt() }
                ),
            exit = fadeOut(animationSpec = tween(100))''')
edit(p,"NuvioTheme.colors.BackgroundCard.copy(alpha = 0.5f)","NuvioTheme.colors.BackgroundCard.copy(alpha = 0.95f)")
# Compact cast layout with contrast-safe controls, consistent poster sizes, and two-line labels.
p=ui/"ui/screens/cast/CastDetailScreen.kt"
edit(p,"import androidx.tv.material3.FilterChip\n","import androidx.tv.material3.FilterChip\nimport androidx.tv.material3.FilterChipDefaults\n")
s=p.read_text(encoding="utf-8")
a=s.index("        // Left accent gradient overlay")
b=s.index("            Column(modifier = Modifier.fillMaxSize())",a)
s=s[:a]+'''        // One surface, no full-screen fade or accent layer.
        Box(Modifier.fillMaxSize()) {
'''+s[b:]
# Keep the biography affordance and focus restoration intact.
s=s.replace(".width(112.dp)\n                .height(160.dp)",".width(84.dp)\n                .height(120.dp)",1)
s=s.replace("112.dp.roundToPx()","84.dp.roundToPx()",1).replace("160.dp.roundToPx()","120.dp.roundToPx()",1)
s=s.replace("top = NuvioTheme.spacing.xxl, bottom = NuvioTheme.spacing.sm","top = NuvioTheme.spacing.lg, bottom = NuvioTheme.spacing.xs",2)
s=s.replace("            Spacer(modifier = Modifier.height(10.dp))","            Spacer(modifier = Modifier.height(2.dp))",1)
s=s.replace("                    LazyRow(\n                        modifier = Modifier.fillMaxWidth().focusGroup(),","                    LazyRow(\n                        modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp).focusGroup(),",1)
# The default selected content color was illegible on a white focused chip.
chip='''                                colors = FilterChipDefaults.colors(
                                    containerColor = NuvioTheme.colors.BackgroundCard,
                                    selectedContainerColor = Color(0xFF393940),
                                    focusedContainerColor = Color(0xFFF0EFF2),
                                    focusedSelectedContainerColor = Color(0xFFF0EFF2),
                                    contentColor = Color(0xFFE5E3E8),
                                    selectedContentColor = Color.White,
                                    focusedContentColor = Color(0xFF17171C),
                                    focusedSelectedContentColor = Color(0xFF17171C),
                                ),
                                shape = FilterChipDefaults.shape(shape = RoundedCornerShape(14.dp)),
'''
assert s.count("                            FilterChip(\n")==2
s=s.replace("                            FilterChip(\n","                            FilterChip(\n"+chip)
a=s.index("        val columns = ((maxWidth")
b=s.index("        LazyVerticalGrid(",a)
s=s[:a]+'''        val edge = NuvioTheme.spacing.xxxl
        val gap = NuvioTheme.spacing.md
        val columns = ((maxWidth - edge * 2) / if (landscape) 204.dp else 144.dp).toInt().coerceIn(2, 8)
        val cell = ((maxWidth - edge * 2 - gap * (columns - 1)) / columns).coerceAtLeast(64.dp)
        val cardStyle = if (landscape) posterCardStyle.copy(width = cell, height = cell, focusedScale = 1.025f)
            else posterCardStyle.copy(width = cell, height = cell * 1.45f, focusedScale = 1.025f)
'''+s[b:]
s=s.replace("                    posterCardStyle = posterCardStyle,\n                    showLabel = true,","                    posterCardStyle = cardStyle,\n                    showLabel = true,\n                    showReleaseInfo = true,\n                    multilineLabel = true,",1)
# Skeleton matches compact portrait dimensions instead of jumping from a 240dp header.
s=s.replace(".width(160.dp)\n                        .height(240.dp)",".width(84.dp)\n                        .height(120.dp)",1)
a=s.index("        val accentGradient = remember(accentColor, backgroundColor)",s.index("private fun CastDetailSkeleton"))
b=s.index("        Column(modifier = Modifier.fillMaxSize())",a)
s=s[:a]+s[b:]
p.write_text(s,encoding="utf-8")
p=ui/"ui/components/GridContentCard.kt"
edit(p,"    onFocused: () -> Unit = {}\n)","    onFocused: () -> Unit = {},\n    multilineLabel: Boolean = false\n)")
s=p.read_text(encoding="utf-8")
a=s.index("            FocusMarqueeText(\n                text = item.name,",s.index("        if (showLabel"))
b=s.index("            item.releaseInfo?",a)
old=s[a:b]
s=s[:a]+'''            if (multilineLabel) {
                Text(
                    text = item.name,
                    maxLines = 2, minLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    style = MaterialTheme.typography.bodyMedium,
                    color = NuvioTheme.colors.TextPrimary,
                    modifier = Modifier.fillMaxWidth().padding(top = 5.dp, start = 2.dp, end = 2.dp)
                )
            } else {
'''+ "".join("    "+line if line.strip() else line for line in old.splitlines(keepends=True))+'''            }
'''+s[b:]
p.write_text(s,encoding="utf-8")
# Trailer cache misses from the TMDB fallback must not suppress the independent trailer route.
p=ui/"data/trailer/TrailerService.kt"
edit(p,"        if (!ignoreUseTrailersGate && negativeCache.get(cacheKey)?.isAfter(now) == true) return@withContext null\n","")
edit(p,"            capsuleTrailer(type, tmdbId, title, year)?.let { url ->",'''            val capsuleUrl = try {
                capsuleTrailer(type, tmdbId, title, year)
            } catch (cancelled: kotlinx.coroutines.CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                Log.w(TAG, "Capsule trailer unavailable; trying standard metadata fallback", error)
                null
            }
            capsuleUrl?.let { url ->''')
edit(p,"            if (!allowTmdb) return@withContext null","            if (!allowTmdb || (!ignoreUseTrailersGate && negativeCache.get(cacheKey)?.isAfter(now) == true)) return@withContext null")
# Keep cached title data only when it has a title; preserve caller's release year.
p=base/"CapsuleSources.kt"
edit(p,"        val details = known ?: AnimeDetailsDto(\n            id = numericId, movieTitle = title.take(250)","        val details = known?.takeIf { it.name.isNotBlank() } ?: AnimeDetailsDto(\n            id = numericId, movieTitle = title.take(250)")
edit(p,"            releaseDate = year?.take(4), overview = \"\", posterPath = null, backdropPath = null,","            releaseDate = year?.take(4)?.takeIf { sourceType == \"movie\" },\n            firstAirDate = year?.take(4)?.takeIf { sourceType == \"series\" }, overview = \"\", posterPath = null, backdropPath = null,")
p=base/"CapsuleTrailer.kt"
# An exception in one public trailer provider cannot cancel the other providers.
edit(p,"                    results.send(withTimeoutOrNull(8_000) { playableFrom(provider, details) })","                    results.send(withTimeoutOrNull(8_000) { safely { playableFrom(provider, details) } })")
# Don't play mislabeled URLs as YouTube IDs; use existing typed trailer source when present.
p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
edit(p,"            val source = trailerService.getTrailerPlaybackSourceFromYouTubeUrl(\n                youtubeUrl = \"https://www.youtube.com/watch?v=$ytId\",\n                title = meta?.name,\n                year = year\n            )",'''            val source = trailerService.getTrailerPlaybackSourceFromYouTubeUrl(
                youtubeUrl = "https://www.youtube.com/watch?v=$ytId",
                title = meta?.name,
                year = year
            ) ?: meta?.let { current ->
                trailerService.getTrailerPlaybackSource(
                    title = current.name, year = year, type = current.apiType,
                    tmdbId = current.id.removePrefix("tmdb:").toIntOrNull()?.toString(),
                    ignoreUseTrailersGate = true,
                )
            }''')
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,"enter: EnterTransition = fadeIn(animationSpec = tween(800)),","enter: EnterTransition = EnterTransition.None,")
edit(p,"exit: ExitTransition = fadeOut(animationSpec = tween(500)),","exit: ExitTransition = ExitTransition.None,")
# Recheck affected layout values before Gradle.
p=root/"app/src/main/res/values-ru/strings.xml"
edit(p,"Разворачивать карточки (16:9)","Раскрывать постеры в 16:9")
edit(p,"Разворачивать постер в фокусе после задержки.","Можно отключить. Раскрытие только после паузы на постере.")
p=root/"app/build.gradle.kts"
edit(p,"versionCode = 1097","versionCode = 1098")
edit(p,'versionName = "1.1.17"','versionName = "1.1.18"')
print("TV: single focus motion, low-overdraw sidebar, compact cast UI, trailer fallback and settings")

# Make the focused-poster toggle available in the simplified layout settings, too.
p=ui/"ui/screens/settings/LayoutSettingsModel.kt"
edit(p,"        listOf(LayoutSection.HOME_LAYOUT)\n    } else {","        if (focusedPosterHasOptions) listOf(LayoutSection.HOME_LAYOUT, LayoutSection.FOCUSED_POSTER)\n        else listOf(LayoutSection.HOME_LAYOUT)\n    } else {")
p=root/"app/src/test/java/com/nuvio/tv/ui/screens/settings/SettingsStructureTest.kt"
edit(p,"fun \u0060essential layout only offers the home layout\u0060()","fun \u0060essential layout also offers the focused poster controls when relevant\u0060()")
edit(p,"            listOf(LayoutSection.HOME_LAYOUT),\n            visibleLayoutSections(essentialMode = true, focusedPosterHasOptions = true)","            listOf(LayoutSection.HOME_LAYOUT, LayoutSection.FOCUSED_POSTER),\n            visibleLayoutSections(essentialMode = true, focusedPosterHasOptions = true)")
# Keep the normal shared poster shimmer, but remove a separate running composition
# animation for full-page skeletons, which otherwise redraw the entire screen.
p=ui/"ui/components/Skeletons.kt"
edit(p,'''    val transition = rememberInfiniteTransition(label = "shimmer")
    val phase by transition.animateFloat(initialValue = 0f, targetValue = 1000f,
        animationSpec = infiniteRepeatable(tween(1800, easing = LinearEasing)), label = "sheen")
    return Brush.linearGradient(shimmerColors, Offset(phase - 1000f, 0f), Offset(phase, 0f))''',
'''    return androidx.compose.runtime.remember(shimmerColors) { Brush.horizontalGradient(shimmerColors) }''')
print("Focused poster control is visible in essential mode; static page skeletons")

# A failed background search must not hide the only way to retry trailers.
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
edit(p,"trailerAvailable = trailerButtonEnabled && !trailerUrl.isNullOrBlank(),",
       "trailerAvailable = trailerButtonEnabled && (!trailerUrl.isNullOrBlank() || com.nuvio.tv.core.build.AppFeaturePolicy.inAppTrailerPlaybackEnabled),")
p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
edit(p,"    private fun fetchTrailerUrl() {","    private fun fetchTrailerUrl(playWhenReady: Boolean = false) {")
edit(p,'''                    tmdbId = tmdbId,
                    type = meta.apiType
                ) ?: meta.trailerYtIds.firstOrNull()''','''                    tmdbId = tmdbId,
                    type = meta.apiType,
                    ignoreUseTrailersGate = playWhenReady
                ) ?: meta.trailerYtIds.firstOrNull()''')
edit(p,'''            if (url != null && isPlayButtonFocused && AppFeaturePolicy.inAppTrailerPlaybackEnabled) {
                startIdleTimer()
            }''','''            if (playWhenReady) {
                if (url != null) handleTrailerButtonClick()
                else showMessage(localizedContext.getString(R.string.detail_trailer_error), isError = true)
            } else if (url != null && isPlayButtonFocused && AppFeaturePolicy.inAppTrailerPlaybackEnabled) {
                startIdleTimer()
            }''')
edit(p,'''        if (state.trailerUrl.isNullOrBlank()) return
        if (!AppFeaturePolicy.inAppTrailerPlaybackEnabled) {''','''        if (state.trailerUrl.isNullOrBlank()) {
            if (AppFeaturePolicy.inAppTrailerPlaybackEnabled) {
                idleTimerJob?.cancel()
                isPlayButtonFocused = false
                fetchTrailerUrl(playWhenReady = true)
            }
            return
        }
        if (!AppFeaturePolicy.inAppTrailerPlaybackEnabled) {''')
p=ui/"data/trailer/TrailerService.kt"
edit(p,"        if (allowTmdb) cache[cacheKey]?.let { return@withContext it }",
       "        if (allowTmdb && !ignoreUseTrailersGate) cache[cacheKey]?.let { return@withContext it }")
# Error codes only: do not log signed media URLs, tokens or headers.
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,'''            override fun onPlayerError(error: PlaybackException) {
                if (currentIsPlaying && ownsPlayer()) {
                    currentOnError()''','''            override fun onPlayerError(error: PlaybackException) {
                if (currentIsPlaying && ownsPlayer()) {
                    android.util.Log.w("PcoreTrailer", "Playback failed: " + error.errorCodeName)
                    currentOnError()''')
# Let the normal title metadata path run first and keep public provider lookup bounded.
p=base/"CapsuleSources.kt"
edit(p,"        val stream = withTimeoutOrNull(8_500) { trailers.findPlayable(details) } ?: return null",
'''        val stream = withTimeoutOrNull(8_500) { trailers.findPlayable(details) }
        if (stream == null) {
            android.util.Log.d("PcoreTrailer", "No public trailer candidate")
            return null
        }
        android.util.Log.d("PcoreTrailer", "Resolved provider: " + stream.provider.name)''')
print("Restored native TV focus navigation, local motion and manual trailer retry")
