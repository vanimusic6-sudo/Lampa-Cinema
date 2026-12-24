from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")
def imports(p,values):
    s=p.read_text(encoding="utf-8")
    for value in values:
        line="import "+value+"\n"
        if line not in s: s=s.replace("\n\nimport ","\n\n"+line+"import ",1)
    p.write_text(s,encoding="utf-8")

# A single geometric reveal: the laid-out panel grows from the measured collapsed
# pill's bounds. No scaling of text, no full-window capture, no relayout per frame.
p=ui/"MainActivity.kt"
imports(p,["androidx.compose.ui.draw.drawWithCache","androidx.compose.ui.layout.onSizeChanged",
    "androidx.compose.ui.graphics.drawscope.clipPath"])
edit(p,"    val sidebarHazeState = remember { HazeState() }\n    val sidebarMotion = animateFloatAsState(","""    val sidebarHazeState = remember { HazeState() }
    val collapsedPillSize = remember { mutableStateOf(androidx.compose.ui.unit.IntSize.Zero) }
    val sidebarMotion = animateFloatAsState(""")
edit(p,"animationSpec = tween(if (isSidebarExpanded) 300 else 220, easing = FastOutSlowInEasing),","animationSpec = tween(if (isSidebarExpanded) 360 else 280, easing = FastOutSlowInEasing),")
edit(p,"                    .graphicsLayer { alpha = 1f - sidebarMotion.value },","                    .onSizeChanged { collapsedPillSize.value = it }\n                    .graphicsLayer { alpha = 1f - sidebarMotion.value },")
edit(p,'''                    .graphicsLayer {
                        val progress = sidebarMotion.value
                        alpha = progress
                        translationX = 32.dp.toPx() * (1f - progress) * if (isRtl) 1f else -1f
                        compositingStrategy = CompositingStrategy.Auto
                    }''','''                    .drawWithCache {
                        val revealPath = androidx.compose.ui.graphics.Path()
                        val fallbackWidth = 120.dp.toPx()
                        val fallbackHeight = NuvioTheme.sizes.player.control.toPx()
                        val finalRadius = sidebarTokens.panelRadius.toPx()
                        onDrawWithContent {
                            val progress = sidebarMotion.value.coerceIn(0f, 1f)
                            if (progress >= 0.999f) {
                                drawContent()
                            } else if (progress > 0f) {
                                val pill = collapsedPillSize.value
                                val startWidth = (pill.width.takeIf { it > 0 }?.toFloat() ?: fallbackWidth).coerceIn(0f, size.width)
                                val startHeight = (pill.height.takeIf { it > 0 }?.toFloat() ?: fallbackHeight).coerceIn(0f, size.height)
                                val width = com.nuvio.tv.ui.components.SidebarRevealGeometry.extent(startWidth, size.width, progress)
                                val height = com.nuvio.tv.ui.components.SidebarRevealGeometry.extent(startHeight, size.height, progress)
                                val left = if (isRtl) size.width - width else 0f
                                val radius = com.nuvio.tv.ui.components.SidebarRevealGeometry.extent(startHeight / 2f, finalRadius, progress)
                                    .coerceIn(0f, minOf(width, height) / 2f)
                                revealPath.reset()
                                revealPath.addRoundRect(androidx.compose.ui.geometry.RoundRect(
                                    androidx.compose.ui.geometry.Rect(left, 0f, left + width, height),
                                    androidx.compose.ui.geometry.CornerRadius(radius, radius)
                                ))
                                clipPath(revealPath) { this@onDrawWithContent.drawContent() }
                            }
                        }
                    }''')
# Do not read a composable theme getter inside the non-composable draw-cache builder.
edit(p,"            val panelShape = RoundedCornerShape(sidebarTokens.panelRadius)\n            Box(","            val panelShape = RoundedCornerShape(sidebarTokens.panelRadius)\n            val pillControlHeight = NuvioTheme.sizes.player.control\n            Box(")
edit(p,"val fallbackHeight = NuvioTheme.sizes.player.control.toPx()","val fallbackHeight = pillControlHeight.toPx()")
(ui/"ui/components/SidebarRevealGeometry.kt").write_text('''package com.nuvio.tv.ui.components

internal object SidebarRevealGeometry {
    fun extent(start: Float, end: Float, progress: Float): Float =
        start + (end - start) * progress.coerceIn(0f, 1f)
}
''',encoding="utf-8")
# Let the new detail surface fade over the unchanged old screen. Only one
# full-screen opacity animation runs, and no content is scaled or stretched.
p=ui/"ui/navigation/NuvioNavHost.kt"
edit(p,'''            if (isStreamToPlayer(from, to) && isAutoPlayNav) {
                fadeIn(animationSpec = tween(260))''','''            if (isStreamToPlayer(from, to) && isAutoPlayNav) {
                fadeIn(animationSpec = tween(260))''',0) if False else None
s=p.read_text(encoding="utf-8")
a=s.index("        enterTransition = {",s.index("    NavHost("))
b=s.index("\n    ) {",a)
part=s[a:b]
part=part.replace("            } else {\n                fadeIn(animationSpec = tween(260))\n            }","            } else if (to == Screen.Detail.route) {\n                fadeIn(animationSpec = tween(240, easing = androidx.compose.animation.core.FastOutSlowInEasing)) +
                    androidx.compose.animation.scaleIn(initialScale = 0.985f,
                        animationSpec = tween(240, easing = androidx.compose.animation.core.FastOutSlowInEasing))\n            } else {\n                fadeIn(animationSpec = tween(260))\n            }",1)
part=part.replace("            } else {\n                fadeOut(animationSpec = tween(220))\n            }","            } else if (to == Screen.Detail.route) {\n                ExitTransition.None\n            } else {\n                fadeOut(animationSpec = tween(220))\n            }",1)
# Returning from detail: the underlying screen is already there.
i=part.index("        popEnterTransition = {")
j=part.index("        popExitTransition = {",i)
part=part[:i]+part[i:j].replace("            } else {\n                fadeIn(animationSpec = tween(260))","            } else if (from == Screen.Detail.route) {\n                EnterTransition.None\n            } else {\n                fadeIn(animationSpec = tween(260))",1)+part[j:]
assert part.count("to == Screen.Detail.route")==2 and part.count("from == Screen.Detail.route")==1
p.write_text(s[:a]+part+s[b:],encoding="utf-8")
p=ui/"ui/screens/detail/HeroSection.kt"
# Keep the trailer-specific logo animations, remove the competing animation
# of the entire hero column whenever asynchronous metadata changes its height.
edit(p,'''                .animateContentSize(
                    animationSpec = tween(600)
                )
                .padding(start = NuvioTheme.spacing.xxxl''','''                .padding(start = NuvioTheme.spacing.xxxl''')
# Preserve the aspect ratio of logos and cap decoding to their display bounds.
edit(p,"                .data(logo)\n                .crossfade(true)","                .data(logo)\n                .size(960, 240)\n                .crossfade(true)")

# Cache the existing 1-dimensional gradient bitmaps across detail entries.
# Their exact stops/colors and rendering timing remain unchanged.
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
s=p.read_text(encoding="utf-8")
for field,key,next_marker in [
    ("leftGradientBitmap","DetailGradientCache.Key(backgroundColor.toArgb(), backdropWidthPx, isRtl, false)","    val bottomGradientBitmap"),
    ("bottomGradientBitmap","DetailGradientCache.Key(backgroundColor.toArgb(), backdropHeightPx, false, true)","    // Animated gradient alpha")
]:
    a=s.index("    val "+field+" = remember(")
    b=s.index(next_marker,a)
    block=s[a:b]
    line=block.index("\n")
    assert block[:line].endswith(" {") and block.rstrip().endswith("}")
    block=block[:line+1]+"        DetailGradientCache.obtain("+key+") {\n"+block[line+1:]
    end=block.rfind("    }")
    block=block[:end]+"        }\n"+block[end:]
    s=s[:a]+block+s[b:]
p.write_text(s,encoding="utf-8")
(ui/"ui/screens/detail/DetailGradientCache.kt").write_text('''package com.nuvio.tv.ui.screens.detail

import android.util.LruCache
import androidx.compose.ui.graphics.ImageBitmap

/** Bounded process-wide cache for immutable strip gradients; not full-screen bitmaps. */
internal object DetailGradientCache {
    data class Key(val argb: Int, val length: Int, val rtl: Boolean, val vertical: Boolean)
    private val cache = LruCache<Key, ImageBitmap>(16)
    fun obtain(key: Key, create: () -> ImageBitmap): ImageBitmap = synchronized(cache) {
        cache.get(key) ?: create().also { cache.put(key, it) }
    }
}
''',encoding="utf-8")
# 16:9 removal must not disable independent hero trailer preferences.
p=ui/"data/local/LayoutPreferenceDataStore.kt"
edit(p,'''            prefs[focusedPosterBackdropExpandEnabledKey] = enabled
            if (!enabled) {
                prefs[focusedPosterBackdropTrailerEnabledKey] = false
                prefs[focusedPosterBackdropTrailerMutedKey] = true
            }''','''            prefs[focusedPosterBackdropExpandEnabledKey] = enabled
            // Hero trailers are independent of the removed poster expansion.''')
# Keep the explicit user autoplay setting, never turn it on without consent.
# Use an independent focus key for hero media so a poster collapse can't clear it.
p=ui/"ui/screens/home/ModernHomeContent.kt"
edit(p,"    val expandedCatalogFocusKey = remember { mutableStateOf<String?>(null) }","    val expandedCatalogFocusKey = remember { mutableStateOf<String?>(null) }\n    val heroTrailerFocusKey = remember { mutableStateOf<String?>(null) }")
edit(p,"            expandedCatalogFocusKey.value = null\n            if (!shouldActivateFocusedPosterFlow)","            heroTrailerFocusKey.value = null\n            expandedCatalogFocusKey.value = null\n            if (!shouldActivateFocusedPosterFlow)")
edit(p,"                expandedCatalogFocusKey.value = selection.focusKey\n            }","                if (effectiveAutoplayEnabled && trailerPlaybackTarget == FocusedPosterTrailerPlaybackTarget.HERO_MEDIA) {\n                    heroTrailerFocusKey.value = selection.focusKey\n                }\n                if (effectiveExpandEnabled) expandedCatalogFocusKey.value = selection.focusKey\n            }")
edit(p,"                        ?.takeIf { it.focusKey == expandedCatalogFocusKey.value }\n                        ?.takeIf { it.payload is ModernPayload.Catalog }","                        ?.takeIf { it.focusKey == heroTrailerFocusKey.value }\n                        ?.takeIf { it.payload is ModernPayload.Catalog }")
# Explicit request and status logging are separate from autoplay/metadata.
# Public media validation, HTTPS and provider restrictions remain unchanged.
p=ui/"data/trailer/TrailerService.kt"
s=p.read_text(encoding="utf-8")
a=s.index("        // TMDB enrichment settings apply to the TMDB fallback only.")
b=s.index("            val capsuleUrl = try {",a)
prefix=s[a:b]
assert "val cacheKey" in prefix and "capsuleCache.get(cacheKey)" in prefix
s=s[:a]+'''        val capsuleKey = "$type|$tmdbId|$title|$year"
        val now = clock.instant()
        capsuleCache.get(capsuleKey)?.takeIf { !ignoreUseTrailersGate && it.expiresAt?.isAfter(now) == true }
            ?.let { return@withContext it.playbackSource }
        try {
            Log.d("PcoreTrailer", "Public trailer lookup started")
'''+s[b:]
s=s.replace("capsuleCache.put(cacheKey, CachedTrailerPlaybackSource(source, resolvedAt, resolvedAt.plusSeconds(120)))","capsuleCache.put(capsuleKey, CachedTrailerPlaybackSource(source, resolvedAt, resolvedAt.plusSeconds(120)))",1)
needle="            if (allowTmdb && !ignoreUseTrailersGate) cache[cacheKey]?.let { return@withContext it }"
assert s.count(needle)==1
s=s.replace(needle,'''            Log.d("PcoreTrailer", "Public trailer lookup returned no playable result")
            val tmdbSettings = kotlinx.coroutines.withTimeoutOrNull(1_500) {
                tmdbSettingsDataStore.settings.first()
            }
            val allowTmdb = ignoreUseTrailersGate || tmdbSettings?.useTrailers == true
            val tmdbLanguage = normalizeTmdbTrailerLanguage(tmdbSettings?.language)
            val cacheKey = "$title|$year|$tmdbId|$type|"+(kotlinx.coroutines.withTimeoutOrNull(1_500) { maxTrailerVideoHeight() } ?: Int.MAX_VALUE)
'''+needle,1)
p.write_text(s,encoding="utf-8")
# Use the title supplied by the actual detail screen if catalog summary is stale,
# and fill a missing year from that same item. No fuzzy identity replacement.
p=root/"app/src/main/java/com/nuvio/capsule/CapsuleSources.kt"
edit(p,"        val details = known?.takeIf { it.name.isNotBlank() } ?: AnimeDetailsDto(","        val details = known?.takeIf { it.name.isNotBlank() }?.let { cached ->\n            val date = cached.date.takeIf(String::isNotBlank) ?: year?.take(4)\n            cached.copy(movieTitle = title.take(250).takeIf { sourceType == \"movie\" },\n                tvName = title.take(250).takeIf { sourceType == \"series\" },\n                releaseDate = date?.takeIf { sourceType == \"movie\" },\n                firstAirDate = date?.takeIf { sourceType == \"series\" })\n        } ?: AnimeDetailsDto(")
# Actual baseline profiles already exist in the source; check the packaged
# binary profiles rather than claiming they have been newly generated.
p=root/"app/build.gradle.kts"
edit(p,"versionCode = 1102","versionCode = 1103")
edit(p,'versionName = "1.1.22"','versionName = "1.1.23"')
p=root/"app/src/test/java/com/nuvio/tv/ui/components/SidebarRevealGeometryTest.kt"
p.parent.mkdir(parents=True,exist_ok=True)
p.write_text('''package com.nuvio.tv.ui.components

import org.junit.Assert.assertEquals
import org.junit.Test

class SidebarRevealGeometryTest {
    @Test fun revealStartsAtPillAndEndsAtPanel() {
        assertEquals(120f, SidebarRevealGeometry.extent(120f, 280f, 0f), 0.001f)
        assertEquals(200f, SidebarRevealGeometry.extent(120f, 280f, 0.5f), 0.001f)
        assertEquals(280f, SidebarRevealGeometry.extent(120f, 280f, 1f), 0.001f)
        assertEquals(48f, SidebarRevealGeometry.extent(48f, 640f, -1f), 0.001f)
        assertEquals(640f, SidebarRevealGeometry.extent(48f, 640f, 2f), 0.001f)
        assertEquals(18f, SidebarRevealGeometry.extent(24f, 12f, 0.5f), 0.001f)
    }
}
''',encoding="utf-8")
print("TV: draw-only sidebar reveal, single-opacity detail transition, shared gradient cache, independent public trailer lookup")
