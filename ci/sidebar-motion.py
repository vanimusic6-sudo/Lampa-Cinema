"""Install the navigation shell after the archive-specific source migrations."""
from pathlib import Path
import sys

ui = Path(sys.argv[1]) / 'app/src/main/java/com/nuvio/tv'
p = ui / 'MainActivity.kt'
s = p.read_text()

def edit(old, new, count=1):
    global s
    if s.count(old) != count:
        raise RuntimeError(f"{p}: {s.count(old)} occurrences of {old[:80]!r}, expected {count}")
    s = s.replace(old, new)

def section(first, after, replacement):
    global s
    a = s.index(first)
    b = s.index(after, a)
    s = s[:a] + replacement + s[b:]

# A short layer translation keeps text readable throughout the reveal.
edit("tween(if (isSidebarExpanded) 360 else 280, easing = FastOutSlowInEasing)",
     "tween(if (isSidebarExpanded) 225 else 165, easing = FastOutSlowInEasing)")
edit('animationSpec = tween(120, easing = FastOutSlowInEasing),\n        label = "legacySidebarReveal"',
     'animationSpec = tween(180, easing = FastOutSlowInEasing),\n        label = "legacySidebarReveal"')
section('                    .drawWithCache {\n                        val revealPath =',
        '                    .selectableGroup()', '''                    .graphicsLayer {
                        val t = sidebarMotion.value
                        alpha = t
                        translationX = (if (isRtl) 20f else -20f) * density * (1f - t)
                    }
                    .focusGroup()
''')
edit('            val pillControlHeight = NuvioTheme.sizes.player.control\n', '')
edit('    val collapsedPillSize = remember { mutableStateOf(androidx.compose.ui.unit.IntSize.Zero) }\n','')
edit('                    .onSizeChanged { collapsedPillSize.value = it }\n','')
edit('val panelShape = RoundedCornerShape(sidebarTokens.panelRadius)', 'val panelShape = RoundedCornerShape(22.dp)')
edit('val pillColor = Color(0xFF1C1C1E).copy(alpha = 0.96f)', 'val pillColor = Color(0xEB202126)')

# One owner for each focus handoff. Remember the live leaf only while mounted.
section('@Composable\nprivate fun SidebarFocusRecoveryEffect(', '@OptIn(ExperimentalTvMaterial3Api::class)\n@Composable\nprivate fun LegacySidebarScaffold', '''internal class SidebarReturn {
    var current: FocusRequester? = null
    var saved: FocusRequester? = null
    val group = FocusRequester()
    fun save() {
        saved = current
        runCatching { group.saveFocusedChild() }
    }
    fun detach(item: FocusRequester) {
        if (current === item) current = null
        if (saved === item) saved = null
    }
    fun restore(content: FocusRequester): Boolean {
        val leaf = saved
        if (leaf != null && runCatching { leaf.requestFocus() }.getOrDefault(false)) return true
        if (runCatching { content.restoreFocusedChild() }.getOrDefault(false)) return true
        if (runCatching { group.restoreFocusedChild() }.getOrDefault(false)) return true
        return runCatching { content.requestFocus() }.getOrDefault(false) ||
            runCatching { group.requestFocus() }.getOrDefault(false)
    }
}

internal val LocalSidebarReturn = compositionLocalOf<SidebarReturn?> { null }
internal val LocalOpenSidebar = compositionLocalOf<(() -> Unit)?> { null }

@Composable
internal fun sidebarItem(requester: FocusRequester, atStart: Boolean): Modifier {
    val target = LocalSidebarReturn.current ?: return Modifier
    val open = LocalOpenSidebar.current
    val rtl = androidx.compose.ui.platform.LocalLayoutDirection.current == androidx.compose.ui.unit.LayoutDirection.Rtl
    androidx.compose.runtime.DisposableEffect(target, requester) {
        onDispose { target.detach(requester) }
    }
    return Modifier.onFocusChanged { focus ->
        if (focus.isFocused) target.current = requester
        else if (target.current === requester) target.current = null
    }.onPreviewKeyEvent { event ->
        if (open != null && atStart && event.type == KeyEventType.KeyDown &&
            event.key == (if (rtl) Key.DirectionRight else Key.DirectionLeft)) {
            open()
            true
        } else false
    }
}

''')
edit('    val contentFocusRequester = remember { FocusRequester() }', '''    val contentFocusRequester = remember { FocusRequester() }
    val returnTarget = remember(currentRoute) { SidebarReturn() }''',2)
edit('    var pendingContentFocusTransfer by remember { mutableStateOf(false) }',
     '    var pendingContentFocusTransfer by remember(currentRoute) { mutableStateOf(false) }',2)
edit('    var pendingSidebarFocusRequest by remember { mutableStateOf(false) }',
     '    var pendingSidebarFocusRequest by remember(currentRoute) { mutableStateOf(false) }',2)
edit('runCatching { contentFocusRequester.saveFocusedChild() }',
     'returnTarget.save(); runCatching { contentFocusRequester.saveFocusedChild() }',7)
for modern in (False, True):
    opened = 'isSidebarExpanded' if modern else 'drawerState.currentValue == DrawerValue.Open'
    trigger = ('''isSidebarExpanded = true
                        sidebarCollapsePending = false''' if modern else 'drawerState.setValue(DrawerValue.Open)')
    start = '    LaunchedEffect(isSidebarExpanded, pendingSidebarFocusRequest,' if modern else '    LaunchedEffect(drawerState.currentValue, selectedDrawerRoute,'
    after = '    Box(\n        modifier = Modifier\n            .fillMaxSize()' if modern else '    val panelReveal = animateFloatAsState('
    section(start, after, '''    LaunchedEffect(OPEN, pendingSidebarFocusRequest, showSidebar, selectedDrawerRoute, drawerItemFocusRequesters) {
        if (!showSidebar || !pendingSidebarFocusRequest || !(OPEN)) return@LaunchedEffect
        pendingContentFocusTransfer = false
        val requester = selectedDrawerRoute?.let { drawerItemFocusRequesters[it] }
            ?: drawerItems.firstOrNull()?.let { drawerItemFocusRequesters[it.route] }
        if (requester != null) {
            repeat(5) {
                if (runCatching { requester.requestFocus() }.getOrDefault(false)) {
                    pendingSidebarFocusRequest = false
                    return@LaunchedEffect
                }
                withFrameNanos { }
            }
        }
        pendingSidebarFocusRequest = false
        pendingContentFocusTransfer = true
        CLOSE
    }

'''.replace('OPEN',opened).replace('CLOSE','sidebarCollapsePending = true' if modern else 'drawerState.setValue(DrawerValue.Closed)'))
    prefix = '                LocalSidebarExpanded provides ' + (opened if modern else '('+opened+')') + ','
    edit(prefix, prefix + '''
                LocalSidebarReturn provides returnTarget,
                LocalOpenSidebar provides if (showSidebar) ({
                    if (!(OPEN) && !pendingContentFocusTransfer) {
                        returnTarget.save()
                        runCatching { contentFocusRequester.saveFocusedChild() }
                        pendingSidebarFocusRequest = true
                        TRIGGER
                    }
                }) else null,'''.replace('OPEN',opened).replace('TRIGGER',trigger))
    attach = '                .then(\n                    if (shouldApplySidebarHaze)' if modern else '                .padding(start = contentStartPadding)'
    edit(attach, '''                .focusRequester(returnTarget.group)
                .focusGroup()
'''+attach)
    first = '        snapshotFlow { sidebarMotion.value }' if modern else '        snapshotFlow { panelReveal.value }'
    section(first,'        pendingContentFocusTransfer = false','''        // The panel has released its focus targets. Never wait for a
        // visual threshold and never request a second time after success.
        repeat(4) {
            if (returnTarget.restore(contentFocusRequester)) {
                pendingContentFocusTransfer = false
                return@LaunchedEffect
            }
            withFrameNanos { }
        }
''')
# Consume held D-pad repeats while focus passes to a different subtree.
edit('                    // Long-press Back on a root route directly opens the sidebar,', '''                    if (isBlockedContentKey(keyEvent.key) && (pendingSidebarFocusRequest ||
                        pendingContentFocusTransfer || (keyEvent.nativeKeyEvent.repeatCount > 0 &&
                            keyEvent.key == (if (isRtl) Key.DirectionLeft else Key.DirectionRight) &&
                            SIDEBAR_CLOSING))) return@onPreviewKeyEvent true
                    // Long-press Back on a root route directly opens the sidebar,''',2)
s=s.replace('SIDEBAR_CLOSING','hasOutgoingPanel',1).replace('SIDEBAR_CLOSING','sidebarAnimatingOut')
edit('                        if (!isSidebarExpanded || keyEvent.type != KeyEventType.KeyDown) {',
     '''                        if (sidebarCollapsePending || pendingContentFocusTransfer || pendingSidebarFocusRequest) {
                            return@onPreviewKeyEvent isBlockedContentKey(keyEvent.key)
                        }
                        if (!isSidebarExpanded || keyEvent.type != KeyEventType.KeyDown) {''')
section('                            Key.DirectionUp -> {\n                                if (focusedDrawerIndex',
        '                            else -> false\n                        }', '''                            Key.DirectionUp, Key.DirectionDown -> {
                                val up = keyEvent.key == Key.DirectionUp
                                val from = focusedDrawerIndex
                                val dest = when {
                                    from < 0 -> -1
                                    from == drawerItems.size -> if (up) -1 else 0
                                    up -> from - 1
                                    else -> from + 1
                                }
                                if (up && from == 0 && hasSidebarProfileItem) {
                                    focusManager.moveFocus(FocusDirection.Up)
                                } else {
                                    drawerItems.getOrNull(dest)?.let { item ->
                                        drawerItemFocusRequesters[item.route]?.let { runCatching { it.requestFocus() } }
                                    }
                                }
                                true
                            }
                            Key.DirectionRight, Key.DirectionLeft -> {
                                if (keyEvent.key == (if (isRtl) Key.DirectionLeft else Key.DirectionRight)) {
                                    pendingContentFocusTransfer = true
                                    sidebarCollapsePending = true
                                }
                                true
                            }
''')
edit('    val sidebarTopBoundaryIndex = if (hasSidebarProfileItem) drawerItems.size else 0\n','')
edit('    BackHandler(enabled = currentRoute in rootRoutes && !isSidebarExpanded && !sidebarCollapsePending)',
     '    BackHandler(enabled = currentRoute in rootRoutes && !isSidebarExpanded && !sidebarCollapsePending && !pendingContentFocusTransfer)')
edit('                        val closeKey = if (isRtl) Key.DirectionLeft else Key.DirectionRight',
     '''                        if (pendingContentFocusTransfer || pendingSidebarFocusRequest) {
                            return@onPreviewKeyEvent isBlockedContentKey(keyEvent.key)
                        }
                        val closeKey = if (isRtl) Key.DirectionLeft else Key.DirectionRight''')
a=s.index('private fun LegacySidebarButton(')
b=s.index('    Card(',a)
s=s[:a]+s[a:b].replace('isFocused -> NuvioTheme.colors.FocusBackground','isFocused -> Color.White').replace('isFocused -> NuvioTheme.colors.TextPrimary','isFocused -> Color(0xFF141519)').replace('expanded && selected -> NuvioTheme.colors.Secondary','expanded && selected -> Color.White.copy(alpha = 0.12f)').replace('expanded && selected -> NuvioTheme.colors.OnSecondary','expanded && selected -> Color.White')+s[b:]
p.write_text(s)

p=ui/'ui/screens/home/ModernHomeRows.kt'
s=p.read_text()
edit('                                isTargetItem = isTargetItem,','''                                isTargetItem = isTargetItem,
                                modifier = com.nuvio.tv.sidebarItem(requester, index == 0),''',2)
# Do not include the drawer as a launch key: closing it must not cause
# another automatic claim from an item that was active before navigation.
edit('    LaunchedEffect(isTargetItem) {\n        if (isTargetItem && !isCardFocused) {',
     '''    val panelOwnsKeys = LocalSidebarExpanded.current
    LaunchedEffect(isTargetItem) {
        if (isTargetItem && !isCardFocused && !panelOwnsKeys) {''',2)
p.write_text(s)

import subprocess
changes = Path(__file__).with_name("pcore50.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=Path(sys.argv[1]), check=True)

changes = Path(__file__).with_name("pcore51.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=Path(sys.argv[1]), check=True)
subprocess.run([sys.executable, str(changes.with_name("brand51.py")), str(Path(sys.argv[1]))],check=True)

changes = Path(__file__).with_name("pcore52.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=Path(sys.argv[1]), check=True)

changes = Path(__file__).with_name("pcore53.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=Path(sys.argv[1]), check=True)

import zipfile
with zipfile.ZipFile(Path(__file__).with_name("avatars56.zip")) as art:
    for i in range(16):
        name = f"p{i:02d}.webp"
        (Path(sys.argv[1]) / "app/src/main/assets/pcore_avatars" / name).write_bytes(art.read(name))

import hashlib, io
changes = Path(__file__).with_name("pcore57.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=Path(sys.argv[1]), check=True)
payload = b"".join(changes.with_name(f"catalog57.zip.part{i:02d}").read_bytes() for i in range(6))
if hashlib.sha256(payload).hexdigest() != "89f91bba4251110c8f077340ba38579c337a7fd51a424637fd6c9cca93a814d3":
    raise RuntimeError("Incomplete Pcore studio assets")
with zipfile.ZipFile(io.BytesIO(payload)) as art:
    for asset in art.namelist():
        if not asset.startswith(("pcore_shelves/", "pcore_studios/")) or ".." in asset:
            raise ValueError("Unexpected studio asset")
        art.extract(asset, Path(sys.argv[1]) / "app/src/main/assets")

payload = b"".join(changes.with_name(f"banners58.zip.part{i:02d}").read_bytes() for i in range(2))
if hashlib.sha256(payload).hexdigest() != "1a6e79eefb585139313331d00b131bae0b876941f1b2151e26f074006db8924a":
    raise RuntimeError("Incomplete Pcore banner assets")
assets = Path(sys.argv[1]) / "app/src/main/assets"
with zipfile.ZipFile(io.BytesIO(payload)) as art:
    for asset in art.namelist():
        if not asset.startswith("pcore_shelves/") or ".." in asset:
            raise ValueError(asset)
        art.extract(asset, assets)
shelves = assets / "pcore_shelves"
if len(list(shelves.glob("*.webp"))) != 40 or any(not (shelves / "preview" / p.name).is_file() for p in shelves.glob("*.webp")):
    raise RuntimeError("Incomplete shelf previews")

payload = b"".join(changes.with_name(f"studios59.zip.part{i:02d}").read_bytes() for i in range(2))
if hashlib.sha256(payload).hexdigest() != "2b054087eceffa8c9c55c74174b9852613b3fc8072cab63b0517495bf559dc35":
    raise RuntimeError("Incomplete studio catalogue")
with zipfile.ZipFile(io.BytesIO(payload)) as expansion:
    for asset in expansion.namelist():
        if not asset.startswith("pcore_studios/") or ".." in asset:
            raise ValueError(asset)
        expansion.extract(asset, assets)
if sum(len(p.read_bytes().splitlines()) for p in (assets / "pcore_studios").glob("*/*.jsonl")) != 8421:
    raise RuntimeError("Studio catalogue page count mismatch")

# Apply the shared playback and search policy after the TV migrations.
def replace_once(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError(f"{p}: expected one occurrence of {old!r}, got {s.count(old)}")
    return s.replace(old,new)

base = ui.parent / "capsule"
p = base / "SkazPlayback.kt"
s = p.read_text()
assert "return mime?.takeIf { !downloadOnly || isDownloadableMime(it) }" in s
# A primary listing is not proof that it has a working URL.
s = replace_once(s, 'denied.get() || SkazRules.hasPrimary(sources.keys,series)',
         'denied.get() || listOf("alloha","filmix","hdrezka","kinopub").all { it in sources }')
s = replace_once(s, 'poll(1_650) { SkazRules.hasPrimary(sources.keys, series) }',
         'poll(3_500) { denied.get() }')
p.write_text(s)

p = base / "CapsuleSources.kt"
s = replace_once(p.read_text(), 'val knownExact = localMatches.any(::exact)', '''val titleWords = SearchQueryPlanner.words(clean)
    fun titleTier(item: AnimeDto): Int = listOfNotNull(item.name, item.originalName, item.originalTitle).maxOfOrNull {
        val candidate = SearchQueryPlanner.words(it)
        when {
            titleWords.isEmpty() -> 0
            candidate == titleWords -> 2
            titleWords.size >= 2 && candidate.take(titleWords.size) == titleWords -> 1
            else -> 0
        }
    } ?: 0
    val knownExact = localMatches.any { titleTier(it) == 2 }''')
s = replace_once(s, 'if (hits.any(::exact)) 95L else null', 'if (hits.any { titleTier(it) == 2 }) 450L else null')
s = replace_once(s, 'val fullMatch = direct.any(::exact) || freeGuy',
         'val fullMatch = direct.any { titleTier(it) > 0 } || (type == "movie" && freeGuy)')
s = replace_once(s, 'val fallback = if (!fullMatch && keywords.isNotEmpty() && extended.isEmpty())',
         'val fallback = if (!fullMatch && keywords.isNotEmpty())')
s = replace_once(s, 'if (fullMatch) null else withTimeoutOrNull(350L)',
         'if (direct.any { titleTier(it) == 2 }) null else withTimeoutOrNull(if (fullMatch) 500L else 1800L)')
s = replace_once(s, 'compareByDescending<Pair<Int, AnimeDto>> { it.first }',
         'compareByDescending<Pair<Int, AnimeDto>> { titleTier(it.second) }.thenByDescending { it.first }')
p.write_text(s)

p = Path(sys.argv[1]) / "app/build.gradle.kts"
s = replace_once(p.read_text(), "versionCode = 1138", "versionCode = 1140")
p.write_text(replace_once(s, 'versionName = "1.1.59"', 'versionName = "1.1.61"'))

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
change('if (knownExact) 580L else 3_300L','if (knownExact) 900L else 4_650L')
change('if (ranked.isNotEmpty()) titleSearchCache.put','if (ranked.any { titleTier(it) > 0 }) titleSearchCache.put')
change('val clean = if (freeGuy) "Главный герой" else query.trim().take(180)',r'''val clean = if (freeGuy) "Главный герой" else query.trim().take(180).replace(Regex("""\s+"""), " ")''')
change('imdbId = details?.externalIds?.imdbId ?: coords.parent.takeIf(IMDB_TITLE::matches),','''imdbId = details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, coords.parent)?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, "tmdb:$tmdb")?.takeIf(IMDB_TITLE::matches),''')
change('if (knownTmdb == null) 3_500 else 130','if (knownTmdb == null) 3_500 else 950')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
change('val rawFamily = SkazRules.family(row.text("balanser").ifBlank { name })','''val rawFamily = sequenceOf(row.text("balanser","balancer"), name, path.pathSegments.getOrNull(1).orEmpty())
                            .map { SkazRules.family(it) }
                            .firstOrNull { SkazRules.allowed(it) || it in setOf("kpuapi","kinopubtv","kinopubapi","kinopabtv") } ?: continue''')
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
change('if (row.flag("ads") || row.flag("vast")) {','if (row.text("type").lowercase() in setOf("ad","ads","vast","preroll") || row.flag("ads") || row.flag("vast")) {')
target.write_text(code)

target=base/'SkazRules.kt'
code=target.read_text()
change('"alloha", "allohatv" -> "alloha"','"alloha", "allohatv", "аллоха", "аллохаtv" -> "alloha"')
change('"filmix", "filmixtv", "fxapi" -> "filmix"','"filmix", "filmixtv", "fxapi", "филмикс" -> "filmix"')
target.write_text(code)

# Limit redirects to the media policy already used by the player.
target=base/'SkazHttp.kt'
code=target.read_text()
change('''        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''','''        inspectTarget(url, headers, onAd, 0)

    private suspend fun inspectTarget(url: HttpUrl, headers: Map<String,String>, onAd: () -> Unit, hops: Int): String? =
        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''')
change('''            is Reply.Redirect -> null
        }

    private sealed interface Reply''','''            is Reply.Redirect -> if (hops >= 3) null else
                SkazRules.redirect(url, response.location, media = true)?.takeIf { isPublicVideoUrl(it) }?.let { next ->
                    inspectTarget(next, if (next.host == url.host) headers else emptyMap(), onAd, hops + 1)
                }
        }

    private sealed interface Reply''')
target.write_text(code)

test61 = Path(sys.argv[1]) / "app/src/test/java/com/nuvio/capsule/TitleAndStreamRegressionTest.kt"
test61.write_text('''package com.nuvio.capsule

import kotlinx.coroutines.*
import okhttp3.HttpUrl
import org.junit.Test

class TitleAndStreamRegressionTest {
    @Test fun providerMenuAndMovieId() = runBlocking {
        for (manual in listOf(false,true)) for (provider in listOf("Alloha","Filmix")) {
            val transport = object : SkazMediaTransport {
                override suspend fun menu(url:HttpUrl,limit:Long):String {
                    if (url.encodedPath == "/lite/events")
                        return """[{"name":"$provider","url":"/lite/$provider?id=7654"}]"""
                    check(url.queryParameter("id") == "7654")
                    check(url.queryParameter("tmdb_id") == "634649")
                    return if (provider == "Alloha") """{"quality":{"1080p":"/movie.m3u8"},"e":0,"voice_name":"Дубляж"}"""
                        else """{"streams":[{"file":"/movie.mp4","quality_label":"720p","voice_name":"Дубляж"}]}"""
                }
                override suspend fun probe(url:HttpUrl,headers:Map<String,String>):String? =
                    when(url.encodedPath) {
                        "/movie.m3u8" -> "application/x-mpegURL"
                        "/movie.mp4" -> "video/mp4"
                        else -> null
                    }
            }
            val result = SkazPlayback.Resolver(transport,CapsuleSecrets.Account("test@example.org","testuid"),
                MediaIdentity(634649,"movie",title="Человек-паук: Нет пути домой"),kids=false,heightCap=1080,
                preferResolution=true,allSources=manual,origins=SkazRules.mirrors.take(1)).find()
            check(result.any { it.name.startsWith(provider) }) { "$provider manual=$manual" }
        }
    }

    @Test fun slowCatalogDoesNotDiscardHits() = runBlocking {
        for (name in listOf("Папины дочки","Слово пацана. Кровь на асфальте")) {
            val hits = PcoreCompletionRace.collectUntilDeadline(listOf(0,1),500L,2) { index ->
                if(index==1) delay(2000L)
                listOf(name)
            }
            check(hits == listOf(name))
        }
    }
}
''')
