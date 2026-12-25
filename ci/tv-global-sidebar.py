from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:100]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")

# A browsing route retains the same navigation shell. Root and nested Back
# behavior are intentionally separate, and playback/account setup stay immersive.
(ui/"ui/navigation/SidebarRoutePolicy.kt").write_text('''package com.nuvio.tv.ui.navigation

internal object SidebarRoutePolicy {
    private val immersive = setOf("player", "detail", "cast_detail", "person_detail",
        "profile_selection", "auth_sign_in", "auth_qr_sign_in", "sync_code_generate",
        "sync_code_claim", "experience_mode_selection", "layout_selection")
    fun visible(route: String?): Boolean =
        !route.isNullOrBlank() && route.substringBefore('/').substringBefore('?') !in immersive
}
''',encoding="utf-8")
p=ui/"MainActivity.kt"
edit(p,"import androidx.compose.runtime.withFrameNanos","import androidx.compose.runtime.withFrameNanos\nimport androidx.compose.runtime.snapshotFlow\nimport kotlinx.coroutines.flow.first")
edit(p,"    val showSidebar = currentRoute in rootRoutes","    val showSidebar = com.nuvio.tv.ui.navigation.SidebarRoutePolicy.visible(currentRoute)",2)
edit(p,'''    LaunchedEffect(drawerState.currentValue, pendingContentFocusTransfer) {
        if (!pendingContentFocusTransfer || drawerState.currentValue != DrawerValue.Closed) {
            return@LaunchedEffect
        }
        repeat(2) { withFrameNanos { } }
        runCatching { contentFocusRequester.requestFocus() }
        pendingContentFocusTransfer = false
    }''','')
edit(p,'''    val panelReveal = animateFloatAsState(
        targetValue = if (drawerState.currentValue == DrawerValue.Open) 1f else 0f,
        animationSpec = tween(120, easing = FastOutSlowInEasing),
        label = "legacySidebarReveal",
    )''','''    val panelReveal = animateFloatAsState(
        targetValue = if (drawerState.currentValue == DrawerValue.Open) 1f else 0f,
        animationSpec = tween(120, easing = FastOutSlowInEasing),
        label = "legacySidebarReveal",
    )
    LaunchedEffect(drawerState.currentValue, pendingContentFocusTransfer) {
        if (!pendingContentFocusTransfer || drawerState.currentValue != DrawerValue.Closed) {
            return@LaunchedEffect
        }
        snapshotFlow { panelReveal.value }.first { it <= 0.01f }
        repeat(2) { withFrameNanos { } }
        if (drawerState.currentValue == DrawerValue.Closed) {
            runCatching { contentFocusRequester.requestFocus() }
        }
        pendingContentFocusTransfer = false
    }''')
# Retain last selected root when displaying a nested page; no false Home highlight.
edit(p,'''                    val selectedDrawerRoute = drawerItems.firstOrNull { item ->
                        currentRoute == item.route || currentRoute?.startsWith("${item.route}/") == true
                    }?.route
                    val selectedDrawerItem = drawerItems.firstOrNull { it.route == selectedDrawerRoute } ?: drawerItems.first()''','''                    val directDrawerRoute = drawerItems.firstOrNull { item ->
                        currentRoute == item.route || currentRoute?.startsWith("${item.route}/") == true
                    }?.route
                    var lastDrawerRoute by remember { mutableStateOf(Screen.Home.route) }
                    LaunchedEffect(directDrawerRoute) {
                        directDrawerRoute?.let { lastDrawerRoute = it }
                    }
                    val selectedDrawerRoute = directDrawerRoute ?: lastDrawerRoute.takeIf { route -> drawerItems.any { it.route == route } }
                    val selectedDrawerItem = drawerItems.firstOrNull { it.route == selectedDrawerRoute } ?: drawerItems.first()''')
# Short Back on nested content keeps the original screen action. Hold Back to
# open the drawer on any browsing route. Closing the drawer never exits a detail.
edit(p,"                            currentRoute in rootRoutes &&\n                            keyEvent.nativeKeyEvent.isLongPress","                            keyEvent.nativeKeyEvent.isLongPress",2)
edit(p,'''    BackHandler(enabled = currentRoute in rootRoutes && drawerState.currentValue == DrawerValue.Open) {
        if (longPressBackHeld.value) return@BackHandler
        onExitApp()
    }''','''    BackHandler(enabled = showSidebar && drawerState.currentValue == DrawerValue.Open) {
        if (longPressBackHeld.value) return@BackHandler
        if (currentRoute in rootRoutes) onExitApp() else {
            pendingContentFocusTransfer = true
            drawerState.setValue(DrawerValue.Closed)
        }
    }''')
edit(p,'''    BackHandler(enabled = currentRoute in rootRoutes && isSidebarExpanded && !sidebarCollapsePending) {
        if (longPressBackHeld.value) return@BackHandler
        onExitApp()
    }''','''    BackHandler(enabled = showSidebar && isSidebarExpanded && !sidebarCollapsePending) {
        if (longPressBackHeld.value) return@BackHandler
        if (currentRoute in rootRoutes) onExitApp() else {
            pendingContentFocusTransfer = true
            sidebarCollapsePending = true
        }
    }''')
# A nested screen can own a child BackHandler. Capture Back on the panel
# itself, while its focus is held, before that handler can pop the screen.
edit(p,'''                        val closeKey = if (isRtl) Key.DirectionLeft else Key.DirectionRight
                        if (isDrawerOpen && keyEvent.key == closeKey''','''                        if (isDrawerOpen && currentRoute !in rootRoutes && keyEvent.key == Key.Back) {
                            if (keyEvent.type == KeyEventType.KeyUp) {
                                pendingContentFocusTransfer = true
                                drawerState.setValue(DrawerValue.Closed)
                            }
                            return@onPreviewKeyEvent true
                        }
                        val closeKey = if (isRtl) Key.DirectionLeft else Key.DirectionRight
                        if (isDrawerOpen && keyEvent.key == closeKey''')
edit(p,'''                        if (!isSidebarExpanded || keyEvent.type != KeyEventType.KeyDown) {
                            return@onPreviewKeyEvent false
                        }''','''                        if (isSidebarExpanded && currentRoute !in rootRoutes && keyEvent.key == Key.Back) {
                            if (keyEvent.type == KeyEventType.KeyUp) {
                                pendingContentFocusTransfer = true
                                sidebarCollapsePending = true
                            }
                            return@onPreviewKeyEvent true
                        }
                        if (!isSidebarExpanded || keyEvent.type != KeyEventType.KeyDown) {
                            return@onPreviewKeyEvent false
                        }''')
# The root shell owns the key-up after a long Back. Legacy drawer used to
# catch it only while the content still owned focus.
edit(p,'''    Box(Modifier.fillMaxSize()) {
        val contentStartPadding = if (showSidebar && !sidebarCollapsed)''','''    Box(Modifier.fillMaxSize().onPreviewKeyEvent { keyEvent ->
        if (longPressBackHeld.value && keyEvent.key == Key.Back) {
            if (keyEvent.type == KeyEventType.KeyUp) longPressBackHeld.value = false
            true
        } else false
    }) {
        val contentStartPadding = if (showSidebar && !sidebarCollapsed)''')
# Keep the film layout full-width when the classic drawer is configured to
# auto-hide. The modern floating pill continues to reserve no layout space.

edit(p,'''        repeat(2) { withFrameNanos { } }
        if (!isSidebarExpanded && showSidebar) runCatching { contentFocusRequester.requestFocus() }
        pendingContentFocusTransfer = false''','''        snapshotFlow { sidebarMotion.value }.first { it <= 0.01f }
        repeat(2) { withFrameNanos { } }
        if (!isSidebarExpanded && showSidebar) runCatching { contentFocusRequester.requestFocus() }
        pendingContentFocusTransfer = false''')
# Re-use the existing hero focus node as a return target, without replacing
# the detail screen's own focus requester or forcing focus on initial load.
# Keep the detail screen's play-button requester local. The global requester belongs
# to the home content focus-restorer; sharing it steals focus and can move the row.
# Deliberately do not replace heroPlayButtonFocusRequester here.
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
# Keep the user-controlled background and manual trailer modes separate from
# the sidebar. Stop an active preview when the global navigation takes focus.
edit(p,"    val currentIsTrailerPlaying by rememberUpdatedState(uiState.isTrailerPlaying)","""    val sidebarOpen = com.nuvio.tv.LocalSidebarExpanded.current
    LaunchedEffect(sidebarOpen) {
        if (sidebarOpen && (uiState.isTrailerPlaying || uiState.isBackgroundTrailerPlaying)) {
            viewModel.onEvent(MetaDetailsEvent.OnTrailerEnded)
        }
    }
    val currentIsTrailerPlaying by rememberUpdatedState(uiState.isTrailerPlaying)""")

# Diagnostic codes stay in memory and never include URLs, headers, tokens,
# title strings, device identifiers or account information.
(ui/"ui/components/TrailerFailureCode.kt").write_text('''package com.nuvio.tv.ui.components

internal object TrailerFailureCode {
    fun safe(value: String): String = value.takeIf { it.length in 1..96 &&
        it.all { c -> c in 'A'..'Z' || c in '0'..'9' || c == '_' } } ?: "PLAYER_ERROR"
}
''',encoding="utf-8")
p=ui/"ui/components/TrailerPlayer.kt"
edit(p,"    trailerPlayerPool: TrailerPlayerPool? = null\n) {","    trailerPlayerPool: TrailerPlayerPool? = null,\n    onFailureReason: (String) -> Unit = {}\n) {")
edit(p,"    val currentOnError by rememberUpdatedState(onError)","    val currentOnError by rememberUpdatedState(onError)\n    val currentOnFailureReason by rememberUpdatedState(onFailureReason)")
edit(p,"                if (session.finish(TrailerSessionState.Terminal.FAILED)) currentOnError()","                if (session.finish(TrailerSessionState.Terminal.FAILED)) {\n                    currentOnFailureReason(\"POOL_UNAVAILABLE\")\n                    currentOnError()\n                }")
edit(p,'''                        android.util.Log.w("PcoreTrailer", "Media3 error: " + error.errorCodeName)
                        currentOnError()''','''                        val code = TrailerFailureCode.safe(error.errorCodeName)
                        android.util.Log.w("PcoreTrailer", "Media3 error: " + code)
                        currentOnFailureReason(code)
                        currentOnError()''')
edit(p,'''                    android.util.Log.w("PcoreTrailer", "First-frame deadline expired")
                    currentOnError()''','''                    android.util.Log.w("PcoreTrailer", "First-frame deadline expired")
                    currentOnFailureReason("FIRST_FRAME_TIMEOUT")
                    currentOnError()''')
edit(p,'''            if ((acquired == null || pool?.owns(owner) == true) && session.finish(TrailerSessionState.Terminal.FAILED)) currentOnError()''','''            if ((acquired == null || pool?.owns(owner) == true) && session.finish(TrailerSessionState.Terminal.FAILED)) {
                currentOnFailureReason("SESSION_SETUP_FAILED")
                currentOnError()
            }''')
p=ui/"ui/screens/detail/MetaDetailsUiState.kt"
edit(p,"    data object OnTrailerError : MetaDetailsEvent()","    data class OnTrailerError(val code: String) : MetaDetailsEvent()")
p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
edit(p,"                    onTrailerError = {\n                        restorePlayFocusAfterTrailerBackToken += 1","                    onTrailerError = { code ->\n                        restorePlayFocusAfterTrailerBackToken += 1")
edit(p,"viewModel.onEvent(MetaDetailsEvent.OnTrailerError)","viewModel.onEvent(MetaDetailsEvent.OnTrailerError(code))")
edit(p,"    onTrailerError: () -> Unit,","    onTrailerError: (String) -> Unit,",2)
edit(p,"            onError = onTrailerError,","            onFailureReason = onTrailerError,")
p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
edit(p,"            MetaDetailsEvent.OnTrailerError -> handleTrailerError()","            is MetaDetailsEvent.OnTrailerError -> handleTrailerError(event.code)")
edit(p,"    private fun handleTrailerError() {","    private fun handleTrailerError(code: String) {")
edit(p,"        if (state.showTrailerControls) showMessage(localizedContext.getString(R.string.detail_trailer_error), isError = true)","        if (state.showTrailerControls) showMessage(localizedContext.getString(R.string.pcore_trailer_playback_failure, com.nuvio.tv.ui.components.TrailerFailureCode.safe(code)), isError = true)")
edit(p,"                else showMessage(localizedContext.getString(R.string.detail_trailer_error), isError = true)","                else showMessage(localizedContext.getString(R.string.pcore_trailer_no_result), isError = true)")
edit(p,"                    if (playWhenReady) showMessage(localizedContext.getString(R.string.detail_trailer_error), isError = true)","                    if (playWhenReady) showMessage(localizedContext.getString(R.string.pcore_trailer_lookup_failure), isError = true)")
# Keep ordinary provider failures recoverable. A second click while a manual
# search is still running explains the pending state instead of hiding it.
edit(p,"                fetchTrailerUrl(playWhenReady = true)\n            }\n            return","                if (trailerFetchJob?.isActive == true && trailerLookupManual) {\n                    showMessage(localizedContext.getString(R.string.pcore_trailer_pending))\n                } else fetchTrailerUrl(playWhenReady = true)\n            }\n            return")
for folder,values in [
    ("values",["No playable trailer returned (LOOKUP_EMPTY)","Trailer lookup failed (LOOKUP_FAILED)","Trailer playback failed (%1$s)","Looking for a trailer…"]),
    ("values-ru",["Не найден доступный трейлер (LOOKUP_EMPTY)","Ошибка поиска трейлера (LOOKUP_FAILED)","Ошибка воспроизведения трейлера (%1$s)","Ищем трейлер…"])
]:
    p=root/"app/src/main/res"/folder/"strings.xml"
    names=["pcore_trailer_no_result","pcore_trailer_lookup_failure","pcore_trailer_playback_failure","pcore_trailer_pending"]
    edit(p,"</resources>","\n"+"".join(f'    <string name="{name}">{value}</string>\n' for name,value in zip(names,values))+"</resources>")
    ET.parse(p)
p=root/"app/src/test/java/com/nuvio/tv/ui/navigation/SidebarRoutePolicyTest.kt"
p.parent.mkdir(parents=True,exist_ok=True)
p.write_text('''package com.nuvio.tv.ui.navigation

import org.junit.Assert.*
import org.junit.Test

class SidebarRoutePolicyTest {
    @Test fun detailCardsHideTheGlobalSidebar() {
        for (route in listOf("detail/{itemId}/{itemType}?poster={poster}",
            "cast_detail/{personId}/{personName}", "person_detail/{id}")) {
            assertFalse(route, SidebarRoutePolicy.visible(route))
        }
    }
    @Test fun browsingRoutesKeepNavigation() {
        for (route in listOf("home", "stream/{videoId}", "catalog_see_all/{id}",
            "library", "settings", "tmdb_settings", "folder_detail/{id}")) {
            assertTrue(route, SidebarRoutePolicy.visible(route))
        }
    }
    @Test fun immersiveRoutesRemainImmersive() {
        for (route in listOf(null, "", "player/{url}/{title}", "profile_selection",
            "auth_qr_sign_in", "sync_code_claim?code={code}", "layout_selection")) {
            assertFalse(route ?: "null", SidebarRoutePolicy.visible(route))
        }
    }
}
''',encoding="utf-8")
p=root/"app/src/test/java/com/nuvio/tv/ui/components/TrailerFailureCodeTest.kt"
p.parent.mkdir(parents=True,exist_ok=True)
p.write_text('''package com.nuvio.tv.ui.components

import org.junit.Assert.*
import org.junit.Test

class TrailerFailureCodeTest {
    @Test fun onlySafeDiagnosticCodes() {
        assertEquals("ERROR_CODE_DECODING_FAILED", TrailerFailureCode.safe("ERROR_CODE_DECODING_FAILED"))
        assertEquals("FIRST_FRAME_TIMEOUT", TrailerFailureCode.safe("FIRST_FRAME_TIMEOUT"))
        assertEquals("PLAYER_ERROR", TrailerFailureCode.safe("https://example.com/token"))
        assertEquals("PLAYER_ERROR", TrailerFailureCode.safe("A".repeat(97)))
        assertEquals("PLAYER_ERROR", TrailerFailureCode.safe(""))
        assertEquals("PLAYER_ERROR", TrailerFailureCode.safe("token=secret"))
    }
}
''',encoding="utf-8")
p=root/"app/build.gradle.kts"
edit(p,"versionCode = 1103","versionCode = 1104")
edit(p,'versionName = "1.1.23"','versionName = "1.1.24"')
print("Browsing-wide sidebar, nested focus recovery and actionable trailer failure codes")
