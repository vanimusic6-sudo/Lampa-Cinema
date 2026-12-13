from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
base=root/"app/src/main/java/com/nuvio/capsule"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:100]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")

# Fix the geometry rather than attempting to animate competing widths.
p=ui/"ui/screens/home/HomeViewModelPresentationPipeline.kt"
edit(p,"focusedPosterBackdropExpandEnabled = prefs.focusedBackdropExpandEnabled,","focusedPosterBackdropExpandEnabled = false,")
edit(p,"focusedPosterBackdropTrailerEnabled = prefs.focusedBackdropTrailerEnabled,","focusedPosterBackdropTrailerEnabled = prefs.focusedBackdropTrailerEnabled && prefs.layout == HomeLayout.MODERN,")
edit(p,"focusedPosterBackdropTrailerPlaybackTarget = prefs.focusedBackdropTrailerPlaybackTarget,","focusedPosterBackdropTrailerPlaybackTarget = FocusedPosterTrailerPlaybackTarget.HERO_MEDIA,")
# Hide removed controls while preserving independent hero trailer settings.
p=ui/"ui/screens/settings/LayoutCardSettings.kt"
edit(p,"return selectedLayout != HomeLayout.GRID","return selectedLayout == HomeLayout.MODERN")
s=p.read_text(encoding="utf-8")
a=s.index("    val showAutoplayRow = AppFeaturePolicy.inAppTrailerPlaybackEnabled",s.index("internal fun LayoutFocusedPosterSection"))
b=s.index("    if (showAutoplayRow)",a)
s=s[:a]+"    val showAutoplayRow = AppFeaturePolicy.inAppTrailerPlaybackEnabled && isModern\n\n"+s[b:]
a=s.index("            if (isModern) {\n                ModernTrailerPlaybackTargetRow(",a)
b=s.index("\n            }",a)+len("\n            }")
s=s[:a]+s[b:]
p.write_text(s,encoding="utf-8")

# Existing Nuvio focus alignment stays intact; tune timing by layout and axis.
p=ui/"ui/screens/home/ClassicHomeContent.kt"
edit(p,"                defaultBringIntoViewSpec.scrollAnimationSpec","                androidx.compose.animation.core.tween(340, easing = androidx.compose.animation.core.FastOutSlowInEasing)")
p=ui/"ui/screens/home/ModernHomeContent.kt"
edit(p,"override val scrollAnimationSpec: AnimationSpec<Float> = defaultBringIntoViewSpec.scrollAnimationSpec",
       "override val scrollAnimationSpec: AnimationSpec<Float> = tween(330, easing = androidx.compose.animation.core.FastOutSlowInEasing)")
p=ui/"ui/screens/home/ModernHomeRows.kt"
edit(p,"                    defaultBringIntoViewSpec.scrollAnimationSpec","                    tween(210, easing = FastOutSlowInEasing)")
p=ui/"ui/screens/home/GridHomeContent.kt"
edit(p,"                .dpadRepeatThrottle(),","                .dpadRepeatThrottle(horizontalGateMs = 100L, verticalGateMs = 95L),")
# Classic rows: separate horizontal timing instead of inheriting the vertical row animation.
p=ui/"ui/components/CatalogRowSection.kt"
edit(p,"                    defaultBringIntoViewSpec.scrollAnimationSpec",
       "                    androidx.compose.animation.core.tween(250, easing = androidx.compose.animation.core.FastOutSlowInEasing)")

# Limit duplicate navigation caused by repeated OK while a full-screen detail opens.
p=ui/"ui/navigation/NuvioNavHost.kt"
old = '''                onNavigateToDetail = { itemId, itemType, addonBaseUrl ->
                    val heroBackdrop = HeroBackdropState.consumeAndClear()
                    navController.navigate(
                        Screen.Detail.createRoute(
                            itemId = itemId,
                            itemType = itemType,
                            addonBaseUrl = addonBaseUrl,
                            heroBackdropUrl = heroBackdrop
                        )
                    )
                },'''
new = '''                onNavigateToDetail = openDetail@{ itemId, itemType, addonBaseUrl ->
                    if (navController.currentDestination?.route != Screen.Home.route) return@openDetail
                    val heroBackdrop = HeroBackdropState.consumeAndClear()
                    navController.navigate(
                        Screen.Detail.createRoute(
                            itemId = itemId,
                            itemType = itemType,
                            addonBaseUrl = addonBaseUrl,
                            heroBackdropUrl = heroBackdrop
                        )
                    ) { launchSingleTop = true }
                },'''
s=p.read_text(encoding="utf-8")
start=s.index("            HomeScreen(\n")
end=s.index("                onContinueWatchingClick =",start)
part=s[start:end]
if part.count(old)!=1: raise RuntimeError("Unexpected HomeScreen navigation handler")
p.write_text(s[:start]+part.replace(old,new,1)+s[end:],encoding="utf-8")
edit(p,'''            route = Screen.Detail.route,
            arguments = listOf(''','''            route = Screen.Detail.route,
            enterTransition = { fadeIn(animationSpec = tween(180, easing = androidx.compose.animation.core.FastOutSlowInEasing)) },
            exitTransition = { ExitTransition.None },
            popEnterTransition = { fadeIn(animationSpec = tween(140)) },
            popExitTransition = { ExitTransition.None },
            arguments = listOf(''')

# Keep the atmospheric gradient, but cap the decoded background and avoid
# full-size offscreen alpha layers for single image draw commands.
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
edit(p,'''    val backdropWidthPx = remember(screenWidthDp, localDensity) {
        with(localDensity) { screenWidthDp.roundToPx() }
    }
    val backdropHeightPx = remember(screenHeightDp, localDensity) {
        with(localDensity) { screenHeightDp.roundToPx() }
    }''','''    val backdropWidthPx = remember(screenWidthDp, localDensity) {
        with(localDensity) { screenWidthDp.roundToPx() }.coerceIn(1, 1280)
    }
    val backdropHeightPx = remember(screenHeightDp, localDensity) {
        with(localDensity) { screenHeightDp.roundToPx() }.coerceIn(1, 720)
    }''')
edit(p,".graphicsLayer { alpha = backdropAlphaState.value }",
       ".graphicsLayer { alpha = backdropAlphaState.value; compositingStrategy = androidx.compose.ui.graphics.CompositingStrategy.ModulateAlpha }",2)
edit(p,"animationSpec = tween(durationMillis = if (isScrolledPastHero) 300 else 800),","animationSpec = tween(durationMillis = if (isScrolledPastHero) 220 else 360),",3)
# Retain exact group alpha while it is actually needed; clip the allocated layer
# to a valid on-screen range even if layout changes during a trailer transition.
edit(p,'''        val heroBottom = listState.layoutInfo.visibleItemsInfo
            .firstOrNull { it.key == "hero" }
            ?.let { (it.offset + it.size).toFloat() }
            ?: 0f
        clipRect(bottom = heroBottom) { this@onDrawWithContent.drawContent() }
        if (belowHeroAlpha > 0f) {''','''        val heroBottom = (listState.layoutInfo.visibleItemsInfo
            .firstOrNull { it.key == "hero" }
            ?.let { (it.offset + it.size).toFloat() }
            ?: 0f).coerceIn(0f, size.height)
        if (heroBottom > 0f) clipRect(bottom = heroBottom) { this@onDrawWithContent.drawContent() }
        if (belowHeroAlpha > 0f && heroBottom < size.height) {''')
edit(p,"autoCropLetterbox = isBackgroundTrailerPlaying,","autoCropLetterbox = false,")
# All four TV chip borders share the actual surface geometry.
p=ui/"ui/screens/cast/CastDetailScreen.kt"
edit(p,"                                shape = FilterChipDefaults.shape(shape = RoundedCornerShape(14.dp)),",'''                                shape = FilterChipDefaults.shape(shape = RoundedCornerShape(14.dp)),
                                border = FilterChipDefaults.border(
                                    border = Border(border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFF66636E)), shape = RoundedCornerShape(14.dp)),
                                    selectedBorder = Border(border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFC5C2CE)), shape = RoundedCornerShape(14.dp)),
                                    focusedBorder = Border(border = androidx.compose.foundation.BorderStroke(2.dp, Color(0xFFF0EFF2)), shape = RoundedCornerShape(14.dp)),
                                    focusedSelectedBorder = Border(border = androidx.compose.foundation.BorderStroke(2.dp, Color(0xFFF0EFF2)), shape = RoundedCornerShape(14.dp)),
                                ),''',2)
# Request a short verified public description when the full biography is absent.
p=base/"WikidataFilmography.kt"
edit(p,"    private suspend fun resolvePerson(personId: Int, name: String): String? {",'''    suspend fun personDescription(personId: Int, name: String): String? = withContext(Dispatchers.IO) {
        val id = identities.get(personId) ?: withTimeoutOrNull(2_500) { resolvePerson(personId, name) }
            ?: return@withContext null
        val data = wiki.request("www.wikidata.org", mapOf(
            "action" to "wbgetentities", "ids" to id, "props" to "descriptions",
            "languages" to "ru|en",
        )).obj("entities")?.obj(id)?.obj("descriptions")
        val value = data?.obj("ru")?.str("value")?.takeIf(String::isNotBlank)
            ?: data?.obj("en")?.str("value")?.takeIf(String::isNotBlank)
        value?.filterNot(Char::isISOControl)?.take(350)
    }

    private suspend fun resolvePerson(personId: Int, name: String): String? {''')
p=ui/"ui/screens/cast/PersonSnapshotRepository.kt"
edit(p,"        val reserve = Cinemeta.shared.person(id, name, photo)","        val reserveJob = async { withTimeoutOrNull(2_500) { Cinemeta.shared.person(id, name, photo) } }")
edit(p,"        val combined = listOfNotNull(primary, alternative, reserve).reduceOrNull { a, b -> a.mergeCredits(b) }","        val combined = listOfNotNull(primary, alternative, safeAwait(reserveJob)).reduceOrNull { a, b -> a.mergeCredits(b) }")
edit(p,"        combined.copy(filmographyPartial = primary?.hasFilmography != true &&",'''        val biography = combined.biography?.takeIf(String::isNotBlank)
            ?: withTimeoutOrNull(3_200) { WikidataFilmography.personDescription(id, name) }
        combined.copy(biography = biography, filmographyPartial = primary?.hasFilmography != true &&''')

# Player: focus after composition, not after a quarter-second sleep.
p=ui/"ui/screens/player/PlayerScreen.kt"
edit(p,"private const val PLAYER_CONTROLS_FADE_DURATION_MS = 200","private const val PLAYER_CONTROLS_FADE_DURATION_MS = 120")
edit(p,'''            // Wait for AnimatedVisibility animation to complete before focusing play/pause button
            kotlinx.coroutines.delay(250)
            try {
                playPauseFocusRequester.requestFocus()
            } catch (e: Exception) {
                // Focus requester may not be ready yet
            }''','''            // The controls enter the composition immediately; retry on frames until attached.
            for (attempt in 0 until 8) {
                androidx.compose.runtime.withFrameNanos { }
                if (runCatching { playPauseFocusRequester.requestFocus() }.getOrDefault(false)) break
            }''')
# Preserve genuine container labels. Use a language label instead of an uninformative
# stereo/channel placeholder only when language metadata is actually present.
p=ui/"ui/screens/player/PlayerRuntimeControllerTracks.kt"
edit(p,"val baseName = format.label ?: langDisplay ?: context.getString(com.nuvio.tv.R.string.player_track_audio_fallback, audioTracks.size + 1)",
       "val baseName = PcoreTrackLabels.name(format.label, langDisplay, context.getString(com.nuvio.tv.R.string.player_track_audio_fallback, audioTracks.size + 1))")
p=ui/"ui/screens/player/NuvioMpvSurfaceView.kt"
edit(p,"name = title ?: language ?: context.getString(com.nuvio.tv.R.string.player_track_audio_fallback, id),",
       "name = PcoreTrackLabels.name(title, language?.takeUnless { it.equals(\"und\", true) }?.let { com.nuvio.tv.ui.util.languageCodeToName(it) }, context.getString(com.nuvio.tv.R.string.player_track_audio_fallback, id)),")
p=ui/"ui/screens/player/PcoreTrackLabels.kt"
p.write_text('''package com.nuvio.tv.ui.screens.player

internal object PcoreTrackLabels {
    private val generic = Regex("(?iu)^(stereo|mono|стерео|моно|audio|track|аудио|дорожка)([ _#-]*[0-9]+)?$")
    fun name(label: String?, language: String?, fallback: String): String {
        val clean = label?.trim()?.takeIf(String::isNotBlank)
        val lang = language?.trim()?.takeIf { it.isNotBlank() && !it.equals("und", true) }
        return if (clean != null && !generic.matches(clean)) clean else lang ?: clean ?: fallback
    }
}
''',encoding="utf-8")
# Resolve only public trailer candidates already returned by the existing adapters.
# The same domain restrictions and media validation are retained.
p=base/"CapsuleTrailer.kt"
edit(p,"withTimeoutOrNull(8_000) { safely { playableFrom(provider, details) } }","withTimeoutOrNull(12_000) { safely { playableFrom(provider, details) } }")
edit(p,'''        for (candidate in candidates.take(2)) {
            val stream = withTimeoutOrNull(2_900) { safely { resolve(candidate).firstOrNull() } }
            if (stream != null) return stream
        }
        return null''','''        return coroutineScope {
            val selected = candidates.take(2)
            val replies = Channel<TrailerStream?>(selected.size.coerceAtLeast(1))
            val jobs = selected.map { candidate ->
                launch { replies.send(withTimeoutOrNull(4_000) { safely { resolve(candidate).firstOrNull() } }) }
            }
            try {
                repeat(jobs.size) {
                    replies.receive()?.let { return@coroutineScope it }
                }
                null
            } finally {
                jobs.forEach { it.cancel() }
                replies.cancel()
            }
        }''')
p=base/"CapsuleSources.kt"
edit(p,"val stream = withTimeoutOrNull(8_500) { trailers.findPlayable(details) }",
       "val stream = withTimeoutOrNull(12_500) { trailers.findPlayable(details) }")
# Keep source metadata on the native Media3 path and catch synchronous player failures.
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,'''            player.setTrailerItem(trailerUrl, trailerAudioUrl)
            player.prepare()
            player.playWhenReady = !isPaused''','''            try {
                player.setTrailerItem(trailerUrl, trailerAudioUrl)
                player.prepare()
                player.playWhenReady = !isPaused
            } catch (error: RuntimeException) {
                android.util.Log.w("PcoreTrailer", "Player setup failed: " + error.javaClass.simpleName)
                resolvedPool?.stop(owner)
                currentOnError()
            }''')
# A new version code makes the update unambiguous.
p=root/"app/build.gradle.kts"
edit(p,"versionCode = 1098","versionCode = 1099")
edit(p,'versionName = "1.1.18"','versionName = "1.1.19"')
print("TV interaction, stable cards, reduced drawing cost, cast, player and public trailer changes applied")

p=root/"app/src/test/java/com/nuvio/tv/ui/screens/settings/SettingsStructureTest.kt"
edit(p,"assertTrue(LayoutSettingsUiState(selectedLayout = com.nuvio.tv.domain.model.HomeLayout.CLASSIC).focusedPosterHasOptions())",
       "assertFalse(LayoutSettingsUiState(selectedLayout = com.nuvio.tv.domain.model.HomeLayout.CLASSIC).focusedPosterHasOptions())")
p=root/"app/src/test/java/com/nuvio/tv/ui/screens/player/PcoreTrackLabelsTest.kt"
p.parent.mkdir(parents=True,exist_ok=True)
p.write_text('''package com.nuvio.tv.ui.screens.player

import org.junit.Assert.assertEquals
import org.junit.Test

class PcoreTrackLabelsTest {
    @Test fun preservesRealNames() {
        assertEquals("LostFilm", PcoreTrackLabels.name("LostFilm", "Русский", "Дорожка 1"))
        assertEquals("RHS — Дубляж", PcoreTrackLabels.name(" RHS — Дубляж ", "Русский", "Дорожка 2"))
        assertEquals("Original", PcoreTrackLabels.name("Original", "English", "Audio 1"))
    }
    @Test fun usesRealLanguageForGenericLabels() {
        assertEquals("Русский", PcoreTrackLabels.name("Стерео 1", "Русский", "Дорожка 1"))
        assertEquals("English", PcoreTrackLabels.name("Stereo 2", "English", "Audio 2"))
        assertEquals("Русский", PcoreTrackLabels.name(null, "Русский", "Дорожка 1"))
    }
    @Test fun doesNotInventMetadata() {
        assertEquals("Stereo 2", PcoreTrackLabels.name("Stereo 2", "und", "Audio 2"))
        assertEquals("Audio 3", PcoreTrackLabels.name(" ", null, "Audio 3"))
        assertEquals("Audio 4", PcoreTrackLabels.name(null, "", "Audio 4"))
    }
}
''',encoding="utf-8")

# Reject blank URL candidates and tolerate valid user patterns whose extracted
# negative-lookahead fragments cannot be compiled independently.
p=ui/"core/player/StreamAutoPlaySelector.kt"
edit(p,"        if (stream.getStreamUrl() != null) return true",
       "        if (!stream.getStreamUrl().isNullOrBlank()) return true")
edit(p,'''                    Regex("\\\\b(${exclusionWords.joinToString("|")})\\\\b", RegexOption.IGNORE_CASE)''',
       '''                    runCatching { Regex("\\\\b(${exclusionWords.joinToString("|")})\\\\b", RegexOption.IGNORE_CASE) }.getOrNull()''')
# Keep empty URL fields out of all playback selection paths, including binge reuse.
p=ui/"domain/model/Stream.kt"
edit(p,"            .firstOrNull { !it.isMagnetLink() && !it.isTorrentUrl() }",
       "            .firstOrNull { it.isNotBlank() && !it.isMagnetLink() && !it.isTorrentUrl() }")

# Reuse existing validated server results in quality order; a list's first
# entry should never incorrectly lower the measured best quality.
p=base/"SkazPlayback.kt"
edit(p,"                        val (index, videos) = candidate\n                        pending.remove(index)",
       "                        val (index, rawVideos) = candidate\n                        val videos = rawVideos.sortedByDescending { it.quality.selectionRank() }\n                        pending.remove(index)")
# Keep the earlier batch's provider on an equal-rank tie.
edit(p,"                    var winnerIndex = Int.MAX_VALUE",
       "                    var winnerIndex = if (best.isEmpty()) Int.MAX_VALUE else -1")

# If the first player error occurred before this listener was attached, surface
# it instead of leaving the trailer UI waiting for its first frame indefinitely.
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,"        player.addListener(listener)\n        activityLifecycleOwner.lifecycle.addObserver(observer)",
       "        player.addListener(listener)\n        if (currentIsPlaying && ownsPlayer()) player.playerError?.let(listener::onPlayerError)\n        activityLifecycleOwner.lifecycle.addObserver(observer)")
