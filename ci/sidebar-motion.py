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
s = replace_once(p.read_text(), "versionCode = 1138", "versionCode = 1144")
p.write_text(replace_once(s, 'versionName = "1.1.59"', 'versionName = "1.1.65"'))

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

test61.write_text(test61.read_text().replace('class TitleAndStreamRegressionTest {','''class TitleAndStreamRegressionTest {
    @Test fun searchInputs() {
        val index = PcoreTitleIndex
        for (q in listOf("слово поцана", "слово пацана", "Слово пацана. Кровь на асфальте")) {
            check(index.matches("tv",index.normalize(q)).single().id == 234763)
        }
        check(index.matches("tv","папины дочки ").map { it.id }==listOf(45909,234291))
        check(index.matches("tv","папины дочки новые").single().id==234291)
        check(index.matches("movie","новогодняя сказка 2021").isEmpty())
    }

    @Test fun firstSeasonAndShortMovie() = runBlocking {
        suspend fun resolve(tv:Boolean, menu:String, season:Int=1):List<VideoServer> {
            val fake = object : SkazMediaTransport {
                override suspend fun menu(url:HttpUrl,limit:Long):String {
                    if (url.encodedPath == "/lite/events") {
                        check(url.queryParameter("kinopoisk_id") == if(tv) "1100777" else "460617")
                        return """[{"name":"Alloha","url":"/lite/alloha"}]"""
                    }
                    return menu
                }
                override suspend fun probe(url:HttpUrl,headers:Map<String,String>):String = "application/x-mpegURL"
            }
            val identity = if(tv) MediaIdentity(99671,"tv",title="Триггер",season=season,episode=2)
                else MediaIdentity(440515,"movie",title="Новогодняя сказка",year=1972)
            return SkazPlayback.Resolver(fake,CapsuleSecrets.Account("test@example.org","testuid"),
                identity,kids=false,heightCap=1080,preferResolution=true,origins=SkazRules.mirrors.take(1)).find()
        }
        val menu = """{"type":"episode","season":1,"data":[{"id":1,"method":"play","url":"/wrong.m3u8"},{"id":2,"method":"play","url":"/right.m3u8"}]}"""
        check(resolve(true,menu).single().url.endsWith("/right.m3u8"))
        check(resolve(true,menu,2).isEmpty())
        val packed = """{"method":"play","file":"[480p]/short.m3u8,[360p]/low.m3u8"}"""
        check(resolve(false,packed).any { it.url.endsWith("/short.m3u8") })
    }
'''))


# One publication after all catalog tasks settle. No partial rows or placeholder rows in the final list.
root63 = Path(sys.argv[1])
for target in root63.rglob('SearchRepository.kt'):
    code=target.read_text()
    if 'results[result.index] = result' not in code or 'results.orderedSections(normalizedQuery)' not in code: continue
    start64 = code.index('results[result.index] = result') + len('results[result.index] = result')
    end64 = code.index('\n                }\n            } finally {',start64)
    if 'val sections = results.orderedSections' in code[start64:end64]:
        code=code[:start64]+code[end64:]
    code=code.replace('val outcome = searchLimiter.withPermit { runCatching { load() } }','''val outcome = runCatching {
                        kotlinx.coroutines.withTimeoutOrNull(12_000L) {
                            searchLimiter.withPermit { load() }
                        } ?: error("Источник не ответил вовремя")
                    }''')
    assert code.count('results.orderedSections(normalizedQuery)') == 1
    assert '_uiState' not in code.split('results[result.index] = result',1)[1].split('} finally {',1)[0]
    target.write_text(code)
for target in root63.rglob('SearchViewModel.kt'):
    code = target.read_text()
    if 'catalogsMap[key] = result.data' not in code: continue
    if 'private fun updateCatalogRowsNow() {' in code and 'pendingCatalogResponses = jobs.size' in code:
        # The older TV branch counted callbacks rather than completed catalog jobs.
        code=code.replace('private fun updateCatalogRowsNow() {','''private fun updateCatalogRowsNow(settled:Boolean = false) {
        if (!settled && uiState.value.isSearching) return''')
        code=code.replace('private fun scheduleCatalogRowsUpdate() {','''private fun scheduleCatalogRowsUpdate() {
        if (uiState.value.isSearching) return''')
        code=code.replace('lastCompletedRequestKey = requestKey\n                    _uiState.update { it.copy(isSearching = false) }','''pendingCatalogResponses = 0
                    lastCompletedRequestKey = requestKey.takeIf { catalogsMap.isNotEmpty() }
                    updateCatalogRowsNow(settled = true)''')
        code=code.replace('catalogRows = combinedSearchRows(filteredRows, state.submittedQuery)','''isSearching = if (settled) false else state.isSearching,
                error = if (filteredRows.any { it.items.isNotEmpty() }) null else state.error,
                catalogRows = combinedSearchRows(filteredRows.filterNot { it.isLoading }, state.submittedQuery)''')
        code=code.replace('                    loadCatalog(addon, catalog, query, generation)','''                    kotlinx.coroutines.withTimeoutOrNull(12_000L) {
                        loadCatalog(addon, catalog, query, generation)
                    }''')
        if 'updateCatalogRowsNow(settled = true)' not in code or 'isSearching = if (settled)' not in code:
            raise RuntimeError("Missing TV search completion")
    assert 'updateCatalogRowsNow(settled = false)' not in code
    target.write_text(code)

target=base/'CubCatalog.kt'
code=target.read_text()
change('if (terms.isNotEmpty() && hits.any { SearchQueryPlanner.words(it.name) == terms }) 300L else null','''when {
                    terms.isEmpty() -> null
                    hits.any { SearchQueryPlanner.words(it.name) == terms } -> 125L
                    terms.size >= 2 && hits.any { SearchQueryPlanner.words(it.name).take(terms.size) == terms } -> 220L
                    else -> null
                }''')
change('index * 550L','index * 230L')
# A regional feed is a useful hint. Only an explicitly language-tagged image can supersede it.
change('    fun remember(items: List<AnimeDto>)', '''    private val regional63 = object : LinkedHashMap<Pair<String,Int>, Pair<Boolean,String>>(128,0.75f,true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<Pair<String,Int>,Pair<Boolean,String>>) = size > 1800
    }

    fun ruPoster(kind:String, id:Int, path:String? = null, tagged:Boolean = true):String? = synchronized(regional63) {
        val key = kind to id
        val previous = regional63[key]
        if (!path.isNullOrBlank() && (tagged || previous?.first != true)) regional63[key] = tagged to path
        regional63[key]?.second
    }

    fun remember(items: List<AnimeDto>)''')
change('posterPath = previous?.posterPath?.takeIf(String::isNotBlank) ?: item.posterPath,','posterPath = ruPoster(type,item.id) ?: previous?.posterPath?.takeIf(String::isNotBlank) ?: item.posterPath,')
code=code.replace('posterPath = item.posterPath?.takeIf(String::isNotBlank) ?: match.posterPath,','posterPath = ruPoster(if (item.isMovie) "movie" else "tv",item.id) ?: item.posterPath ?: match.posterPath,')
change('item.copy(mediaType = mediaType,','''val localized = ruPoster(mediaType,item.id,item.posterPath?.takeIf { query["language"] == "ru" },false)
            val native = (if (mediaType == "movie") item.originalTitle else item.originalName)
                ?.takeIf { isRussian(item) && it.hasRussianLetters() }
            item.copy(mediaType = mediaType, posterPath = localized ?: item.posterPath,
                movieTitle = if (mediaType == "movie") native ?: item.movieTitle else item.movieTitle,
                tvName = if (mediaType == "tv") native ?: item.tvName else item.tvName,''')
target.write_text(code)

target=base/'CapsuleSources.kt'
code=target.read_text()
change('val fresh=withTimeoutOrNull(2700L)', '''val strong = verified.isNotEmpty() || offline.any { SearchQueryPlanner.keywords(it.name)==terms }
            val fresh=withTimeoutOrNull(if (strong) 320L else 860L)''')
code=code.replace('withTimeoutOrNull(450L) { actor.await() }','withTimeoutOrNull(90L) { actor.await() }')
code=code.replace('if (exact) emptyList() else try { actor.await() }','''if (exact) emptyList() else try {
            if (items.isEmpty()) actor.await() else withTimeoutOrNull(90L) { actor.await() }.orEmpty().also { actor.cancel() }
        }''')
code=code.replace('if (hits.any { titleTier(it) == 2 }) 450L else null','''when {
                    hits.any { titleTier(it) == 2 } -> 115L
                    hits.any { titleTier(it) == 1 } -> 240L
                    else -> null
                }''')
code=code.replace('if (fullMatch) 500L else 1800L','if (fullMatch) 90L else 580L')
code=code.replace('val people = personOrGenre.await()', '''val people = if (genre == null && direct.any { SearchQueryPlanner.words(it.name) == SearchQueryPlanner.words(clean) }) {
            personOrGenre.cancel()
            emptyList()
        } else personOrGenre.await()''')
code=code.replace('val direct = mergeTitleHits(directCub.await() + directTmdb.await())','''val direct = mergeTitleHits(PcoreCompletionRace.collectUntilDeadline(
            listOf(directCub,directTmdb), 6800L, 2,
            grace = { hits: List<AnimeDto> ->
                if (hits.any { SearchQueryPlanner.words(it.name) == SearchQueryPlanner.words(clean) }) 130L else null
            }) { it.await() })
        directCub.cancel()
        directTmdb.cancel()''')
code=code.replace('val decorated = withTimeoutOrNull(2_000) { cub.withRegionalArtwork(scoped) } ?: scoped','''val decorated = if (scoped.none { it.posterPath.isNullOrBlank() }) scoped else
            withTimeoutOrNull(if (id == "cub-search") 110L else 450L) { cub.withRegionalArtwork(scoped) } ?: scoped''')
code=code.replace('if (id == "cub-search") 180L else 420L','if (id == "cub-search") 110L else 420L')
change('    private fun preview(type: String, id: String, item: AnimeDetailsDto)', '''    private fun nativeRu63(item: AnimeDetailsDto) = item.nativeTitle?.takeIf {
        item.originalLanguage == "ru" && it.hasRussianLetters()
    }

    private fun taggedPoster63(kind:String,id:Int,row:JsonObject):String? {
        val best = row.obj("images")?.rows("posters").orEmpty().asSequence()
            .filter { it.str("iso_639_1") == "ru" && it.str("file_path").startsWith("/") }
            .maxByOrNull { it.str("width").toIntOrNull() ?: 0 }
        return cub.ruPoster(kind,id,best?.str("file_path"))
    }

    private fun preview(type: String, id: String, item: AnimeDetailsDto)''')
change('put("name", item.name)','put("name", nativeRu63(item) ?: item.name)')
change('TmdbImages.url("w342", item.posterPath)','TmdbImages.url("w342", cub.ruPoster(tmdbType(type),item.id) ?: item.posterPath)')
change('val localizedTitle = preferRussianText(titleFromSources, creditHint(type, id)?.name)','val localizedTitle = nativeRu63(details) ?: preferRussianText(titleFromSources, creditHint(type, id)?.name)')
change('mapOf("append_to_response" to "external_ids,videos,$creditsResource")','mapOf("append_to_response" to "external_ids,videos,$creditsResource,images", "include_image_language" to "ru,null")')
change('val name = preferRussianText(resolved.name, cached?.name)','val name = nativeRu63(resolved) ?: preferRussianText(resolved.name, cached?.name)')
for line in ['resolved.posterPath?.takeIf(String::isNotBlank) ?: cached?.posterPath','cached?.posterPath?.takeIf(String::isNotBlank) ?: resolved.posterPath']:
    code=code.replace('posterPath = '+line+',','posterPath = taggedPoster63(sourceType,numeric,response) ?: '+line+',')
code=code.replace('tmdb("$kind/$tmdbId", emptyMap())?.takeIf','tmdb("$kind/$tmdbId", mapOf("append_to_response" to "images","include_image_language" to "ru,null"))?.takeIf')
code=code.replace('row?.str("poster_path")?.let { TmdbImages.url("w342", it) }','''row?.let { image ->
                    val path = tmdbId?.let { taggedPoster63(kind,it,image) } ?: image.str("poster_path")
                    TmdbImages.url("w342",path)
                }''')
# No pre-flight metadata fetch if the local index already supplies both identifiers.
code=code.replace('val details = withTimeoutOrNull(if (knownTmdb == null) 3_500 else 950)', 'val details = knownTmdb?.let { fullTitleDetails.get(type to it) ?: cub.summary(tmdbType(type), it) } ?: withTimeoutOrNull(if (knownTmdb == null) 3_500 else 950)')
change('withTimeoutOrNull(if (knownTmdb == null) 3_500 else 950)', '''if (PcoreTitleIndex.byId(tmdbType(type),knownTmdb) != null ||
                PcoreTitleIndex.byImdb(tmdbType(type),coords.parent) != null) null
            else withTimeoutOrNull(if (knownTmdb == null) 3_500 else 360)''')

# Only an explicitly marked complete film. Never use text search, a trailer, a playlist or an embed.
change('        if (resolved62.isEmpty()) return failure62(reason62)','''        if (resolved62.isEmpty()) {
            if (!kids && !downloadOnly && type == "movie" && !reason62.startsWith("P04")) {
                val backup = withTimeoutOrNull(3900L) { optional { commons63(tmdb,identity.imdbId) } }
                if (backup != null) return listOf(backup)
            }
            return failure62(reason62)
        }''')
change('    private fun nativeRu63(','''    private suspend fun commons63(tmdb:Int,imdb:String?):JsonObject? {
        val entity = wikimedia.wikidataTitle("movie",imdb,tmdb) ?: return null
        val movies = entity.titleClaims("P4947").distinct()
        val titles = entity.titleClaims("P345").distinct()
        if (movies != listOf(tmdb.toString())) return null
        if (imdb != null && titles.isNotEmpty() && titles != listOf(imdb)) return null
        val names = entity.obj("claims")?.rows("P10").orEmpty().mapNotNull { claim ->
            if (claim.str("rank") == "deprecated" || claim.obj("qualifiers")?.rows("P3831").orEmpty().none {
                it.obj("datavalue")?.obj("value")?.str("id") == "Q89347362"
            }) return@mapNotNull null
            claim.obj("mainsnak")?.obj("datavalue")?.str("value")?.takeIf {
                it.endsWith(".webm", true) && it.length < 240 && '|' !in it &&
                    !Regex("trailer|teaser|excerpt|promo|трейлер|тизер|фрагмент|реклам",RegexOption.IGNORE_CASE).containsMatchIn(it)
            }
        }.distinct().sortedByDescending { it.hasRussianLetters() }.take(3)
        if (names.isEmpty()) return null
        val request = "https://commons.wikimedia.org/w/api.php".toHttpUrl().newBuilder()
            .addQueryParameter("action","query").addQueryParameter("format","json")
            .addQueryParameter("formatversion","2").addQueryParameter("prop","imageinfo")
            .addQueryParameter("iiprop","url|mime|size")
            .addQueryParameter("titles",names.joinToString("|") { "File:" + it }).build()
        val data = json.parseToJsonElement(http.read(Request.Builder().url(request))) as? JsonObject ?: return null
        val pages = data.obj("query")?.rows("pages").orEmpty()
        for (name in names) {
            val info = pages.firstOrNull { it.str("title").replace('_',' ') == "File:" + name.replace('_',' ') }
                ?.rows("imageinfo")?.firstOrNull() ?: continue
            if (info.str("mime") != "video/webm") continue
            val url = info.str("url").toHttpUrlOrNull() ?: continue
            if (!url.isHttps || url.host != "upload.wikimedia.org" || url.port != 443 ||
                url.username.isNotEmpty() || url.password.isNotEmpty() || url.query != null || url.fragment != null ||
                !url.encodedPath.startsWith("/wikipedia/commons/") ||
                url.pathSegments.last().replace('_',' ') != name.replace('_',' ')) continue
            if (withTimeoutOrNull(1250L) { optional { skazHttp.probe(url,emptyMap()) } } != "video/webm") continue
            return buildJsonObject {
                put("name","Wikimedia Commons")
                put("title",name.removeSuffix(".webm"))
                put("url",url.toString())
                put("type","video/webm")
            }
        }
        return null
    }

    private fun nativeRu63(''')
if 'kids: Boolean, downloadOnly: Boolean' not in code:
    code=code.replace('!kids && !downloadOnly && type == "movie"', '!kids && type == "movie"')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
if 'finished: suspend () -> Boolean' in code:
    change('finished: suspend () -> Boolean','finished: suspend (Int) -> Boolean')
    change('if (out.isNotEmpty() && finished()) break','if (out.isNotEmpty() && finished(queue.minOf { priority(it.voice) })) break')
    change('readMenus(origin, source, candidates, start) {','readMenus(origin, source, candidates, start) { nextVoice ->')
    change('''val top = candidates.firstOrNull {
                            !allSources && !source.ad && it.voiceRank == 0 &&
                            it.quality.selectionRank() >= targetRank && it.url !in checked &&''','''val top = candidates.asSequence().sortedWith(compareBy<Candidate> { it.voiceRank }
                            .thenByDescending { it.quality.selectionRank() }).firstOrNull {
                            !allSources && !source.ad && it.voiceRank <= 1 &&
                            ((it.voiceRank == 0 && it.quality.selectionRank() >= targetRank) ||
                                (!downloadOnly && it.voiceRank < nextVoice &&
                                    it.quality.selectionRank() >= targetRank)) &&
                            it.url !in checked &&''')
    code=code.replace('better -> first + 380L','better -> first + 250L').replace('listening && bestOrder > 0 -> first + 260L','listening && bestOrder > 0 -> first + 165L')
    code=code.replace('if (index > 0) delay(105L)','if (index > 0) delay(65L)').replace('delay(130L)','delay(75L)')
    code=code.replace('if (pending && !enough() && seenRows == before) delay(160)','if (pending && !enough() && seenRows == before) delay(100)')
else:
    code=code.replace('it.rank() >= targetRank } -> 250L','it.rank() >= targetRank } -> 130L')
    code=code.replace('it.rank() >= targetRank } -> 1250L','it.rank() >= targetRank } -> 720L\n                        entries.any { it.voiceOrder() <= 1 && it.rank() >= StreamQuality.Q720.rank } -> 410L')
    code=code.replace('''val playable = coroutineScope {
                        batch.map { candidate -> async {
                            val mimeType = withTimeoutOrNull(2400) { io { http.probe(candidate.url, candidate.headers) } }
                            mimeType?.takeIf { !downloadOnly || isDownloadableMime(it) }?.let { candidate to it }
                        } }.mapNotNull { it.await() }
                    }''','''val playable = PcoreCompletionRace.collectUntilDeadline(batch,2500L,4,
                        grace = { hits: List<Pair<Candidate,String>> ->
                            if (!allSources && !downloadOnly && hits.firstOrNull()?.first == batch.first()) 95L else null
                        }) { candidate ->
                        val mimeType = withTimeoutOrNull(2400) { io { http.probe(candidate.url,candidate.headers) } }
                        listOfNotNull(mimeType?.takeIf { !downloadOnly || isDownloadableMime(it) }?.let { candidate to it })
                    }''')
target.write_text(code)

quality=base/'PcoreQuality.kt'
if quality.exists():
    quality.write_text(quality.read_text().replace('withTimeoutOrNull(360L) { http.sample(file)', 'withTimeoutOrNull(220L) { http.sample(file)'))

if 'test61' in globals():
    test61.write_text(test61.read_text().replace('class TitleAndStreamRegressionTest {','''class TitleAndStreamRegressionTest {
    @Test fun ruPosterPriority() {
        val catalog = CubCatalog(PublicContentClient(),kotlinx.serialization.json.Json)
        check(catalog.ruPoster("movie",18,"/hint.jpg",false) == "/hint.jpg")
        check(catalog.ruPoster("movie",18,"/ru.jpg") == "/ru.jpg")
        check(catalog.ruPoster("movie",18,"/fallback.jpg",false) == "/ru.jpg")
        check(catalog.ruPoster("tv",18) == null)
    }
    @Test fun earlyTitleMatch() = runBlocking {
        val rows = PcoreCompletionRace.collectUntilDeadline(listOf(0,1),2000L,2,
            grace = { hits:List<String> -> if(hits.isNotEmpty()) 120L else null }) {
            if(it == 1) delay(1200)
            listOf(if(it == 0) "Триггер" else "slow")
        }
        check(rows == listOf("Триггер"))
    }'''))


# Pcore 64. Movie and series calls share only a strong-match signal, never results.
(base/'PcoreTitleWindow.kt').write_text('''package com.nuvio.capsule

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.selects.select
import kotlinx.coroutines.withTimeoutOrNull

internal class PcoreTitleWindow {
    private val ready = CompletableDeferred<Unit>()
    val matched get() = ready.isCompleted
    fun signal() { ready.complete(Unit) }

    suspend fun <T> collect(job:Deferred<List<T>>, grace:Long, snapshot:()->List<T>):List<T> {
        try {
            val completed = select<List<T>?> {
                job.onAwait { it }
                ready.onAwait { null }
            }
            if (completed != null) return completed
            return withTimeoutOrNull(grace) { job.await() } ?: snapshot()
        } finally {
            job.cancel()
        }
    }
}

internal class PcoreSearchWindows {
    private val active = LinkedHashMap<String,Pair<Long,PcoreTitleWindow>>()
    @Synchronized fun forQuery(query:String):PcoreTitleWindow {
        val now = System.nanoTime()
        val key = query.trim().lowercase().replace('ё','е')
        val existing = active[key]
        if (existing != null && now - existing.first in 0L..15_000_000_000L) return existing.second
        if (active.size >= 24) active.remove(active.keys.first())
        return PcoreTitleWindow().also { active[key] = now to it }
    }
}
''')
target=base/'CapsuleSources.kt'
code=target.read_text()
change('private val localTitles62 by lazy {','''private val windows64 = PcoreSearchWindows()
    private val localTitles62 by lazy {''')
change('private suspend fun unifiedTitleSearch(type: String, query: String): List<AnimeDto>', '''private suspend fun unifiedTitleSearch(type: String, query: String,
        onDirect64: (List<AnimeDto>)->Unit = {}): List<AnimeDto>''')
direct64 = code.index('val direct = mergeTitleHits(',code.index('private suspend fun unifiedTitleSearch('))
after64 = code.index('\n        val ',direct64)
code = code[:after64] + '\n        onDirect64(direct)' + code[after64:]
change('val remote = async { optional { unifiedTitleSearch(type,query) }.orEmpty() }','''val window = windows64.forQuery(query)
        fun strong64(item:AnimeDto):Boolean {
            val words = SearchQueryPlanner.keywords(item.name)
            return terms.isNotEmpty() && (words == terms || terms.size >= 2 && words.take(terms.size) == terms)
        }
        val snapshot = java.util.concurrent.atomic.AtomicReference<List<AnimeDto>>(emptyList())
        val remote = async {
            val result = optional { unifiedTitleSearch(type,query) { direct ->
                snapshot.set(direct)
                if (direct.any(::strong64)) window.signal()
            } }.orEmpty()
            if (result.any(::strong64)) window.signal()
            result
        }''')
start64=code.index('        val hits = if(local.isEmpty()) remote.await() else {')
end64=code.index('        val rows=mergeTitleHits(hits + local)',start64)
code=code[:start64]+'''        val strong = verified.isNotEmpty() || offline.any(::strong64)
        if (strong) window.signal()
        val hits = if (!strong && local.isNotEmpty()) {
            withTimeoutOrNull(860L) { window.collect(remote,480L) { snapshot.get() } } ?: snapshot.get()
        } else window.collect(remote,if (strong) 310L else 560L) {
            snapshot.get()
        }
'''+code[end64:]
# Avoid the multi-second actor tail in the other media type once a title is known.
code=code.replace('} else actor.await()', '''} else windows64.forQuery(query).collect(actor,85L) { emptyList() }''')
code=code.replace('if (items.isEmpty()) actor.await() else withTimeoutOrNull(90L)','if (items.isEmpty()) windows64.forQuery(query).collect(actor,85L) { emptyList() } else withTimeoutOrNull(90L)')
# Keep artwork fallback for cards which lack a usable path.
code=code.replace('if (id == "cub-search") 110L','if (id == "cub-search") 75L')
target.write_text(code)

if 'test61' in globals():
    test61.write_text(test61.read_text().replace('class TitleAndStreamRegressionTest {','''class TitleAndStreamRegressionTest {
    @Test fun oneBatchPerQuery() = runBlocking {
        val windows = PcoreSearchWindows()
        val a = windows.forQuery("Триггер ")
        val b = windows.forQuery("триггер")
        check(a === b && !a.matched)
        val slow = async { delay(3000); listOf("late") }
        launch { delay(15); a.signal() }
        check(b.collect(slow,60L) { listOf("direct") } == listOf("direct"))
        check(slow.isCancelled)
        val other = windows.forQuery("другое")
        check(!other.matched)
        check(other.collect(async { delay(90); listOf("rare") },10L) { emptyList() } == listOf("rare"))
        check(a.collect(async { listOf("film","series") },500L) { emptyList() }.size == 2)
    }'''))

# Full recordings and trailers use the same provider clients but separate match rules.
(base/'PcoreFullVideo.kt').write_text(r'''package com.nuvio.capsule

internal object PcoreFullVideo {
    private val split = Regex("""[^\p{L}\p{N}]+""")
    private val episodePatterns = listOf(
        Regex("""\bs\s*0*(\d{1,3})\s*e\s*0*(\d{1,4})\b"""),
        Regex("""\b0*(\d{1,3})\s*[xх]\s*0*(\d{1,4})\b"""),
        Regex("""\b0*(\d{1,3})\s*(?:сезон|season)\s*0*(\d{1,4})\s*(?:серия|серии|эпизод|episode)\b"""),
        Regex("""\b(?:сезон|season)\s*0*(\d{1,3})\s*(?:серия|эпизод|episode)\s*0*(\d{1,4})\b""")
    )
    private val reject = Regex("""\b(?:трейлер\w*|трейлер|тизер|анонс|обзор|реакция|разбор|пересказ|отрывок|нарезка|фрагмент|реклама|рекламный|промо|сборник|подборка|топ|все серии|trailer|shorts|teaser|review|promo|recap|preview|clip|highlight|reaction|ads?|preroll|казино|букмекер|ставки|1xbet|fonbet|casino|рекламная)\b""")
    private val labels = setOf("фильм","сериал","мультфильм","мультик","кино","полный","целиком","полностью",
        "полная","версия","качество","в","хорошем","качестве","на","русском","языке","озвучка","дубляж",
        "советский","русский","россия","ссср","драма","комедия","детектив","смотреть","онлайн","год","г",
        "союзмультфильм","мосфильм","официальный","канал","стс","нтв","full","hd","фулл","movie","film",
        "1080p","720p","480p","2160p","1080","720","4k","uhd","web","dl","fhd","bluray","hdr","16","12","18","6")
    private fun clean(value:String) = value.lowercase().replace('ё','е').replace(split," ").trim()

    fun matches(wanted:String,year:Int?,series:Boolean,season:Int,episode:Int,
                minutes:Int?,label:String,seconds:Int):Boolean {
        val title = clean(wanted)
        val text = clean(label)
        if (title.isBlank() || seconds !in 120..21600 || label.length > 320) return false
        val token = " $title "
        val padded = " $text "
        if (token !in padded) return false
        var rest = padded.replaceFirst(token," ").trim()
        if (reject.containsMatchIn(rest)) return false
        if (series) {
            if (season < 1 || episode < 1) return false
            val coord = episodePatterns.firstNotNullOfOrNull { it.find(rest) } ?: return false
            if (coord.groupValues[1].toIntOrNull() != season || coord.groupValues[2].toIntOrNull() != episode) return false
            rest = rest.replaceRange(coord.range," ")
        } else if (year == null || year.toString() !in rest.split(" ")) return false
        if (minutes != null && minutes in 2..360) {
            val expected = minutes * 60
            if (kotlin.math.abs(seconds-expected) > maxOf(65,expected / (if (series) 6 else 12))) return false
        } else if (series && seconds !in 480..6600 || !series && seconds < 300) return false
        return rest.split(" ").all { it.isBlank() || it == year?.toString() || it in labels }
    }

    fun direct(url:String,mime:String):Boolean {
        if (!url.startsWith("https://") || mime.substringBefore(';').lowercase() != "video/mp4") return false
        return !Regex("""(?i)(?:[./?&=_-])(?:ads?|adserver|adbreak|preroll|midroll|postroll|vast|vpaid|promo|sponsor|commercial|m3u8|mpd)(?:[./?&=_-]|$)""").containsMatchIn(url)
    }
}
''')
target=base/'CapsuleTrailer.kt'
code=target.read_text()
extra64=r'''    // Only called after ordinary playback returned no usable servers.
    suspend fun fullRecording64(media:MediaIdentity,minutes:Int?):TrailerStream? {
        val title = media.title.orEmpty().trim().take(140)
        val series = media.tmdbType == "tv"
        if (title.isBlank() || (!series && media.year == null)) return null
        val suffix = if (series) media.season.toString()+" сезон "+media.episode+" серия" else media.year.toString()
        val term = title + " " + suffix
        val results = PcoreCompletionRace.collectUntilDeadline(
            listOf(TrailerProvider.VK,TrailerProvider.OK,TrailerProvider.DZEN), 6200L, 3,
            grace = { hits:List<TrailerStream> -> if (hits.isNotEmpty()) 110L else null }
        ) { provider ->
            val items = withTimeoutOrNull(3150L) {
                when (provider) {
                    TrailerProvider.VK -> vkSearch(term)
                    TrailerProvider.OK -> okSearch(term)
                    TrailerProvider.DZEN -> dzenSearch(term)
                    else -> emptyList()
                }
            }.orEmpty()
            val matching = items.asSequence().filter { hit ->
                val length = hit.duration ?: 0
                val seconds = if (length >= 120000) length / 1000 else length
                PcoreFullVideo.matches(title,media.year,series,media.season ?: 0,media.episode ?: 0,minutes,hit.title.orEmpty(),seconds) &&
                    listOf("is_ad","is_ads","has_ads","advertising","is_promo","is_sponsored","is_live","is_private").none {
                        hit.details?.str(it) in setOf("1","true")
                    }
            }.distinctBy { it.id }.take(2).toList()
            android.util.Log.d("PcoreReserve", provider.name+" total="+items.size+" matched="+matching.size)
            for (hit in matching) {
                val variants = withTimeoutOrNull(2400L) { resolve(hit) }.orEmpty()
                for (stream in variants.filter { PcoreFullVideo.direct(it.url,it.mime) }.take(2)) {
                    var verified = stream
                    val decision = withTimeoutOrNull(1700L) { http.probeTrailerMedia(stream) { verified = it } }
                    if (decision == null || decision == TrailerHttpPolicy.Decision.STOP) return@collectUntilDeadline emptyList()
                    if (decision == TrailerHttpPolicy.Decision.ACCEPT && PcoreFullVideo.direct(verified.url,verified.mime)) {
                        return@collectUntilDeadline listOf(verified)
                    }
                }
            }
            emptyList()
        }
        return results.firstOrNull()
    }

'''
if 'onVerified' not in (base/'PublicContentClient.kt').read_text():
    extra64=extra64.replace('http.probeTrailerMedia(stream) { verified = it }','http.probeTrailerMedia(stream)')
change('    private fun rank(',extra64+'    private fun rank(')
target.write_text(code)
target=base/'CapsuleSources.kt'
code=target.read_text()
guard64 = '!kids && !reason62.startsWith("P04")'
if 'kids: Boolean, downloadOnly: Boolean' in code: guard64+=' && !downloadOnly'
headers64 = 'video.headers' if 'val headers get()' in (base/'CapsuleTrailer.kt').read_text() else 'mapOf("Referer" to video.provider.home, "Accept" to "*/*")'
change('?: return failure62("P10 · Не удалось обработать ответ источника")','?: run { reason62 = "P10 · Не удалось обработать ответ источника"; emptyList() }')
start64=code.index('        if (resolved62.isEmpty()) {')
end64=code.index('        return resolved62.map { stream ->',start64)
code=code[:start64]+'''        if (resolved62.isEmpty()) {
            if ('''+guard64+''') {
                val reserve = kotlinx.coroutines.supervisorScope {
                    val archive = async {
                        if (type != "movie") null else withTimeoutOrNull(3900L) { optional { commons63(tmdb,identity.imdbId) } }
                    }
                    val recording = async {
                        val video = withTimeoutOrNull(6500L) {
                            optional { trailers.fullRecording64(identity,details?.typicalRuntime) }
                        } ?: return@async null
                        buildJsonObject {
                            put("name","Резерв · " + video.provider.name)
                            put("title",video.title)
                            put("type",video.mime)
                            put("url",video.url)
                            put("behaviorHints",buildJsonObject {
                                put("notWebReady",true)
                                put("proxyHeaders",buildJsonObject {
                                    put("request",buildJsonObject {
                                        '''+headers64+'''.forEach { (key,value) -> put(key,value) }
                                    })
                                })
                            })
                        }
                    }
                    try {
                        kotlinx.coroutines.selects.select<JsonObject?> {
                            archive.onAwait { it ?: recording.await() }
                            recording.onAwait { it ?: archive.await() }
                        }
                    } finally {
                        archive.cancel()
                        recording.cancel()
                    }
                }
                if (reserve != null) return listOf(reserve)
            }
            return failure62(reason62)
        }
'''+code[end64:]
target.write_text(code)
if 'test61' in globals():
    test61.write_text(test61.read_text().replace('class TitleAndStreamRegressionTest {','''class TitleAndStreamRegressionTest {
    @Test fun fullRecordingSelection() {
        fun series(label:String) = PcoreFullVideo.matches("Триггер",2020,true,1,1,50,label,3000)
        check(series("Триггер 1 сезон 1 серия"))
        check(series("Триггер S01E01 HD"))
        check(!series("Триггер 1 сезон 11 серия"))
        check(!series("Триггер 2 сезон 1 серия"))
        check(!series("Триггер S01E01 обзор"))
        check(!series("Триггер 1 серия"))
        fun movie(label:String,length:Int) = PcoreFullVideo.matches("Новогодняя сказка",1972,false,0,0,16,label,length)
        check(movie("Новогодняя сказка (1972) Союзмультфильм",960))
        check(!movie("Новогодняя сказка (2021)",960))
        check(!movie("Новогодняя сказка (1972) трейлер",960))
        check(!movie("Новогодняя сказка (1972)",125))
        check(!PcoreFullVideo.direct("https://example.org/ad/film.mp4","video/mp4"))
        check(!PcoreFullVideo.direct("https://example.org/film.m3u8","video/mp4"))
        check(PcoreFullVideo.direct("https://example.org/film.mp4","video/mp4"))
    }'''))

# No self-declared "ad-free" flag or filename counts as approval.
(base/'PcoreReview.kt').write_text(r'''package com.nuvio.capsule

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import java.lang.ref.WeakReference

internal class PcoreReview(context:Context,media:MediaIdentity,private val manual:Boolean) {
    private val prefs = context.getSharedPreferences("pcore_reviewed_v1",Context.MODE_PRIVATE)
    private val prefix = listOf(media.tmdbType,media.tmdbId,media.season,media.episode).joinToString(":")+":"
    private val pending = java.util.concurrent.ConcurrentHashMap<String,Pair<String,String>>()
    private fun current(date:Long) = date > 0 && System.currentTimeMillis()-date in 0L..2592000000L
    fun shouldCheck() = manual || prefs.all.any { it.key.startsWith(prefix) && current(it.value as? Long ?: 0L) }

    fun accepts(provider:String,id:String,title:String,length:Int):Boolean {
        val page = when (provider) {
            "OK" -> if (id.matches(Regex("[0-9]{1,20}"))) "https://ok.ru/video/"+id else return false
            "VK" -> if (id.matches(Regex("-?[0-9]{1,20}_[0-9]{1,20}"))) "https://vkvideo.ru/video"+id else return false
            "DZEN" -> if (id.matches(Regex("[a-zA-Z0-9_-]{1,64}"))) "https://dzen.ru/video/watch/"+id else return false
            "Commons" -> if (id.matches(Regex("[a-fA-F0-9]{40}"))) "https://commons.wikimedia.org/wiki/File:"+Uri.encode(title) else return false
            else -> return false
        }
        val key = prefix + provider + ":" + id + ":" + length + ":" + title
        if (current(prefs.getLong(key,0L))) return true
        if (manual) pending[key] = ("$provider · $title" to page)
        return false
    }

    fun prompt():Boolean {
        if (!manual || pending.isEmpty()) return false
        val owner = host?.get() ?: return false
        val entries = pending.entries.sortedBy { it.key }
        owner.runOnUiThread {
            if (owner.isFinishing || owner.isDestroyed || active?.get()?.isShowing == true) return@runOnUiThread
            val list = AlertDialog.Builder(owner)
                .setTitle("Нет проверенной версии")
                .setItems(entries.map { it.value.first }.toTypedArray()) { _, pos ->
                    val entry = entries[pos]
                    val info = entry.value
                    active = WeakReference(AlertDialog.Builder(owner)
                        .setTitle("Проверка записи")
                        .setMessage(info.first + "\n" + info.second +
                            "\n\nПодтверди только если уже проверил всю запись и в ней нет рекламы. На сайте источника возможна реклама.")
                        .setNegativeButton("Отмена",null)
                        .setNeutralButton("Страница записи") { _,_ ->
                            try { owner.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(info.second))) }
                            catch (_: android.content.ActivityNotFoundException) {
                                Toast.makeText(owner,"Браузер недоступен",Toast.LENGTH_SHORT).show()
                            }
                        }
                        .setPositiveButton("Проверил, без рекламы") { _,_ ->
                            prefs.edit().putLong(entry.key,System.currentTimeMillis()).apply()
                            Toast.makeText(owner,"Запись подтверждена на 30 дней. Повтори запуск.",Toast.LENGTH_LONG).show()
                        }.show())
                }.setNegativeButton("Закрыть",null).show()
            active = WeakReference(list)
        }
        return true
    }
    companion object {
        @Volatile private var host: WeakReference<Activity>? = null
        private var active: WeakReference<AlertDialog>? = null
        fun attach(activity:Activity) { host = WeakReference(activity) }
    }
}
''')
import re as re64
bound64=False
for main64 in Path(sys.argv[1]).rglob('MainActivity.kt'):
    content64=main64.read_text()
    if not re64.search(r'^package com\.nuvio\.(tv|app)\s*$',content64,re64.M): continue
    content64,n64=re64.subn(r'(?m)^([ \t]*)super\.onCreate\((\w+)\)[ \t]*$',r'\g<0>\n\1com.nuvio.capsule.PcoreReview.attach(this)',content64,count=1)
    if n64:
        main64.write_text(content64)
        bound64=True
if not bound64: raise RuntimeError("No Android host for manual source review")

target=base/'CapsuleTrailer.kt'
code=target.read_text()
change('suspend fun fullRecording64(media:MediaIdentity,minutes:Int?)','suspend fun fullRecording64(media:MediaIdentity,minutes:Int?,review:PcoreReview)')
change('return@collectUntilDeadline listOf(verified)','''if (review.accepts(provider.name,hit.id,hit.title.orEmpty(),hit.duration ?: 0))
                            return@collectUntilDeadline listOf(verified)
                        break''')
target.write_text(code)
target=base/'CapsuleSources.kt'
code=target.read_text()
change('val reserve = kotlinx.coroutines.supervisorScope {','''val review = PcoreReview(playbackContext,identity,allSources)
                if (!review.shouldCheck()) return failure62(reason62+" · Резерв требует проверки в ручном выборе")
                val reserve = kotlinx.coroutines.supervisorScope {''')
change('if (reserve != null) return listOf(reserve)','''if (reserve != null) return listOf(reserve)
                if (review.prompt()) return emptyList()''')
change('trailers.fullRecording64(identity,details?.typicalRuntime)','trailers.fullRecording64(identity,details?.typicalRuntime,review)')
change('commons63(tmdb,identity.imdbId)','commons63(tmdb,identity.imdbId,review)')
change('fun commons63(tmdb:Int,imdb:String?)','fun commons63(tmdb:Int,imdb:String?,review:PcoreReview)')
change('addQueryParameter("iiprop","url|mime|size")','addQueryParameter("iiprop","url|mime|size|sha1")')
change('''            return buildJsonObject {
                put("name","Wikimedia Commons")''','''            if (!review.accepts("Commons",info.str("sha1"),name,0)) continue
            return buildJsonObject {
                put("name","Wikimedia Commons")''')
target.write_text(code)

# 65: keep probe completion order separate from automatic edition preference.
playback65 = base / 'SkazPlayback.kt'
src65 = playback65.read_text()
def update65(old, new):
    global src65
    if src65.count(old) != 1:
        raise RuntimeError("Unexpected playback source: " + old[:75])
    src65 = src65.replace(old, new)

update65('(it.quality.selectionRank() >= saved.quality || it.quality.selectionRank() >= StreamQuality.Q720.rank)',
         'it.quality.selectionRank() >= saved.quality')

update65('.thenBy { it.preference >= 4 }', '''.thenBy { !allSources && !downloadOnly && it.voice > 1 && it.voice < 50 }
                    .thenByDescending { pack ->
                        if (allSources || downloadOnly) 0 else pack.files.maxOf { it.quality.selectionRank() }
                    }
                    .thenBy { it.preference >= 4 }''')
update65('var bestOrder = Int.MAX_VALUE', '''var bestOrder = Int.MAX_VALUE
            var waitingForQuality = !allSources && !downloadOnly''')
update65('bait && bestOrder > -4 && (better || listening) -> first + 2350L',
         '''waitingForQuality && (running.isNotEmpty() || listening) -> first + 2000L
                            bait && bestOrder > -4 && (better || listening) -> first + 2350L''')
update65('bestOrder = minOf(bestOrder, usable.minOf { it.order() })',
         '''bestOrder = minOf(bestOrder, usable.minOf { it.order() })
                    if (usable.any { it.quality == StreamQuality.Q2160 }) waitingForQuality = false''')
update65('val checked = mutableMapOf<HttpUrl, String?>()', '''val checked = mutableMapOf<HttpUrl, String?>()
                // Local to this lookup. A cancelled check is not a negative cache entry.
                val deferredUrls = mutableSetOf<HttpUrl>()
                var fallbackDeadline = Long.MAX_VALUE''')
update65('listOf(top, backup), 3950L, 2,', '''(listOf(top, backup) + candidates.filter {
                                        it.voice == top.voice && it.url !in checked &&
                                            it.quality.selectionRank() > backup.quality.selectionRank() &&
                                            serverId(source,it) !in excludedServerIds
                                    }.sortedByDescending { it.quality.selectionRank() })
                                        .distinctBy { it.url }.take(4), 3950L, 4,''')
update65('hit.first == top -> 75L', '''hits.any { it.first == top && it.second != null && it.first.url.toString() !in adUrls } -> 1L
                                            !allSources && !downloadOnly -> 2000L''')
start65 = src65.index('// Do not restart a cancelled slow probe')
end65 = src65.index('\n                                ready', start65)
src65 = src65[:start65] + '''if (ready) {
                                    if (top.url !in checked) {
                                        deferredUrls.add(top.url)
                                        fallbackDeadline = seasonNow()
                                    }
                                    if (backup.url !in checked) deferredUrls.add(backup.url)
                                }''' + src65[end65:]
update65('val leader = ranked.firstOrNull()', '''val remaining = ranked.filterNot { it.url in deferredUrls }
                val leader = remaining.firstOrNull()''')
update65('safe == leader) ranked','safe == leader) remaining')
update65('listOf(leader, safe) + ranked.filter', 'listOf(leader, safe) + remaining.filter')
update65('4200L, if (allSources) 3 else 2', '4200L, if (allSources) 3 else if (downloadOnly) 2 else 4')
update65('bestCandidate == batch.first() -> 75L', '''!downloadOnly && hits.any { it.first == batch.first() && it.first.url.toString() !in adUrls } -> 1L
                                !downloadOnly -> minOf(2000L, (fallbackDeadline - seasonNow()).coerceAtLeast(1L))
                                bestCandidate == batch.first() -> 75L''')
playback65.write_text(src65)

# 66: finish the quality race and remove unreliable pre-playback downranking.
from pathlib import Path
import sys
def q66_replace(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError("Unexpected quality66 source: " + old[:100] + " (" + str(s.count(old)) + ")")
    return s.replace(old, new)
q66_root = Path(sys.argv[1])
q66_p = next(q66_root.rglob("PcoreCompletionRace.kt"))
q66_s = q66_p.read_text()
q66_s = q66_replace(q66_s, "parallelism: Int, grace: (List<T>) -> Long? = { null }, work: suspend (I) -> List<T>)", "parallelism: Int, grace: (List<T>) -> Long? = { null },\n        stopAfter: (List<T>) -> Boolean = { false }, work: suspend (I) -> List<T>)")
q66_s = q66_replace(q66_s, "                    val remaining = grace(result)", "                    if (stopAfter(result)) break\n                    val remaining = grace(result)")
q66_s = q66_replace(q66_s, "                                completed[other] = entries", "                                completed[other] = entries\n                                if (stopAfter(entries)) break")
q66_p.write_text(q66_s)
q66_p = next(q66_root.rglob("SkazPlayback.kt"))
q66_s = q66_p.read_text()
# Respect previously approved ad, language and source tiers before comparing quality.
q66_s = q66_replace(q66_s, """                    .thenByDescending { pack ->
                        if (allSources || downloadOnly) 0 else pack.files.maxOf { it.quality.selectionRank() }
                    }
                    .thenBy { it.preference >= 4 }
                    .thenBy { it.preference != -4 }""", """                    .thenBy { it.preference >= 4 }
                    .thenBy { it.preference != -4 }
                    .thenByDescending { pack ->
                        if (allSources || downloadOnly) 0 else pack.files.maxOf { it.quality.selectionRank() }
                    }""")
q66_s = q66_replace(q66_s, "                    if (usable.any { it.quality == StreamQuality.Q2160 }) waitingForQuality = false", """                    // An unrelated UHD result must not close the search while the
                    // selected (trusted, preferred-language) edition is still HD.
                    val current = orderAutomatic(answers.values.flatten()).firstOrNull()
                    waitingForQuality = !allSources && !downloadOnly &&
                        (current == null || current.rank() < targetRank)""")
q66_s = q66_replace(q66_s, """                                    grace = { hits: List<Pair<Candidate,String?>> ->""", """                                    stopAfter = { hits: List<Pair<Candidate,String?>> ->
                                        !allSources && !downloadOnly && hits.any {
                                            it.first == top && it.second != null && it.first.url.toString() !in adUrls
                                        }
                                    },
                                    grace = { hits: List<Pair<Candidate,String?>> ->""")
q66_s = q66_replace(q66_s, "else ranked.firstOrNull {\n                    it.voice == leader.voice", "else remaining.firstOrNull {\n                    it.voice == leader.voice")
q66_s = q66_replace(q66_s, """                        grace = { hits: List<Pair<Candidate,String>> ->""", """                        stopAfter = { hits: List<Pair<Candidate,String>> ->
                            !allSources && !downloadOnly && hits.any {
                                it.first == batch.first() && it.first.url.toString() !in adUrls
                            }
                        },
                        grace = { hits: List<Pair<Candidate,String>> ->""")
q66_p.write_text(q66_s)

q66_p = next(q66_root.rglob("PcoreQuality.kt"))
q66_s = q66_p.read_text()
# This is a separate decision from adaptation during playback. No extra network probe
# before start; preserve the current user-selected max and the mobile thermal cap.
q66_s = q66_replace(q66_s, "    fun select(available: List<Int>, bps: Long?): Int {", """    fun startup(available: List<Int>, cap: Int): Int =
        available.filter { it in 1..cap }.maxOrNull()
            ?: available.filter { it > 0 }.minOrNull() ?: 0

    fun select(available: List<Int>, bps: Long?): Int {""")
begin = q66_s.index("            val rate = if (manual || files.size < 2 || selected !in batch) null")
end = q66_s.index("            val edition = Edition",begin)
q66_s = q66_s[:begin] + """            val rate = if (manual || files.size < 2 || selected !in batch) null
                else recentRate(files.first())
""" + q66_s[end:]
if "val eligible = heights.filter { it in 1..PcoreThermal.cap.value }" in q66_s:
    q66_s=q66_replace(q66_s, """                val heights = files.map { it.height() }
                val eligible = heights.filter { it in 1..PcoreThermal.cap.value }
                val target = PcoreRates.select(eligible.ifEmpty { heights },rate)""", """                val target = PcoreRates.startup(files.map { it.height() },
                    minOf(MediaNetworkSettings.preferredHeight, PcoreThermal.cap.value))""")
else:
    q66_s=q66_replace(q66_s, "                val target = PcoreRates.select(files.map { it.height() },rate)", """                val target = PcoreRates.startup(files.map { it.height() }, MediaNetworkSettings.preferredHeight)""")
q66_p.write_text(q66_s)

q66_p = next(q66_root.rglob("PcoreCompletionRaceTest.kt"))
q66_s=q66_p.read_text()
q66_pos=q66_s.rfind("}")
q66_s=q66_s[:q66_pos]+"""
    @Test fun lateUhdWinsAndStopsWithoutWaitingForStraggler() = runBlocking {
        val stopped = CompletableDeferred<Unit>()
        val result = withTimeout(1_500L) {
            PcoreCompletionRace.collectUntilDeadline(listOf(2160,720,1440), 5_000L, 3,
                grace = { if (it.isNotEmpty()) 2_000L else null },
                stopAfter = { 2160 in it }) { height ->
                when (height) {
                    2160 -> { delay(240); listOf(height) }
                    720 -> { delay(10); listOf(height) }
                    else -> try { awaitCancellation() } finally { stopped.complete(Unit) }
                }
            }
        }
        assertEquals(listOf(2160,720),result)
        assertTrue(stopped.isCompleted)
    }

    @Test fun failedUhdLeavesPlayableFallback() = runBlocking {
        val result = PcoreCompletionRace.collectUntilDeadline(listOf(2160,720,1080), 1_000L, 3,
            grace = { if (it.isNotEmpty()) 500L else null },
            stopAfter = { 2160 in it }) { height ->
            if (height == 2160) { delay(30); emptyList() }
            else { delay(if (height == 720) 10 else 150); listOf(height) }
        }
        assertEquals(listOf(720,1080),result)
    }

    @Test fun noExtraDelayWhenUhdRespondsFirst() = runBlocking {
        val result = withTimeout(800L) {
            PcoreCompletionRace.collectUntilDeadline(listOf(2160,720), 5_000L, 2,
                grace = { if (it.isNotEmpty()) 2_000L else null },
                stopAfter = { 2160 in it }) { height ->
                if (height == 2160) listOf(height) else awaitCancellation()
            }
        }
        assertEquals(listOf(2160),result)
    }

    @Test fun manualListingStillCollectsAllResults() = runBlocking {
        val result = PcoreCompletionRace.collectUntilDeadline(listOf(2160,720), 1_000L, 2) { height ->
            delay(if (height == 2160) 10 else 150)
            listOf(height)
        }
        assertEquals(listOf(2160,720),result)
    }

    @Test fun startupPrefersMaximumWithoutBandwidthGuess() {
        assertEquals(2160, PcoreRates.startup(listOf(720,2160,1080,1440),2160))
        assertEquals(1440, PcoreRates.startup(listOf(720,2160,1080,1440),1440))
        assertEquals(1080, PcoreRates.startup(listOf(720,2160,1080,1440),1080))
        assertEquals(720, PcoreRates.startup(listOf(720),2160))
        assertEquals(0, PcoreRates.startup(listOf(0),2160))
        assertEquals(720, PcoreRates.select(listOf(720,1080,2160),5_000_000L))
    }
""" + q66_s[q66_pos:]
q66_p.write_text(q66_s)

q66_p = next(q66_root.rglob("SeasonPlaybackTest.kt"))
q66_s = q66_p.read_text()
q66_pos = q66_s.rfind("}")
q66_s = q66_s[:q66_pos] + '\n    @Test fun lateUhdVariantWinsOverEarly720() = runBlocking {\n        val transport = object : SkazMediaTransport {\n            override suspend fun menu(url: HttpUrl, limit: Long): String =\n                if (url.encodedPath == "/lite/events")\n                    """[{"name":"Alloha","url":"/lite/quality"}]"""\n                else """[{"method":"play","voice_name":"Дубляж","url":"https://media.example.com/720.mp4","quality_label":"720p"},{"method":"play","voice_name":"Дубляж","url":"https://media.example.com/2160.mp4","quality_label":"2160p"}]"""\n            override suspend fun probe(url: HttpUrl, headers: Map<String,String>): String {\n                kotlinx.coroutines.delay(if (url.encodedPath == "/2160.mp4") 600L else 20L)\n                return "video/mp4"\n            }\n        }\n        val selected = SkazPlayback.Resolver(transport, CapsuleSecrets.Account("demo@example.com","qualityfixture"),\n            MediaIdentity(tmdbId=7937,tmdbType="movie",title="Demo"),false,2160,\n            origins=SkazRules.mirrors.take(1),preferResolution=true).find()\n        assertEquals(StreamQuality.Q2160,selected.first().quality)\n    }\n\n    @Test fun lateTrustedUhdProviderWinsOverEarly720() = runBlocking {\n        val transport = object : SkazMediaTransport {\n            override suspend fun menu(url: HttpUrl, limit: Long): String =\n                when (url.encodedPath) {\n                    "/lite/events" -> """[{"name":"Alloha","url":"/lite/sd"},{"name":"Filmix","url":"/lite/uhd"}]"""\n                    "/lite/sd" -> """{"method":"play","voice_name":"Дубляж","url":"https://media.example.com/720.mp4","quality_label":"720p"}"""\n                    else -> """{"method":"play","voice_name":"Дубляж","url":"https://media.example.com/2160.mp4","quality_label":"2160p"}"""\n                }\n            override suspend fun probe(url: HttpUrl, headers: Map<String,String>): String {\n                kotlinx.coroutines.delay(if (url.encodedPath == "/2160.mp4") 600L else 20L)\n                return "video/mp4"\n            }\n        }\n        val selected = SkazPlayback.Resolver(transport, CapsuleSecrets.Account("demo@example.com","qualityfixture"),\n            MediaIdentity(tmdbId=7938,tmdbType="movie",title="Demo"),false,2160,\n            origins=SkazRules.mirrors.take(1),preferResolution=true).find()\n        assertEquals(StreamQuality.Q2160,selected.first().quality)\n    }\n' + q66_s[q66_pos:]
q66_p.write_text(q66_s)
# Update package version without changing signing or the existing CI workflow.
q66_tv = q66_root / "app/build.gradle.kts"
if q66_tv.exists():
    q66_tv.write_text(q66_replace(q66_replace(q66_tv.read_text(), "versionCode = 1144", "versionCode = 1146"), 'versionName = "1.1.65"', 'versionName = "1.1.67"'))
else:
    q66_v = q66_root / "iosApp/Configuration/Version.xcconfig"
    q66_v.write_text(q66_replace(q66_replace(q66_v.read_text(), "CURRENT_PROJECT_VERSION=224", "CURRENT_PROJECT_VERSION=226"), "MARKETING_VERSION=1.0.65", "MARKETING_VERSION=1.0.67"))
print("Pcore 67: full-quality winner never waits for unrelated unlabeled source; retained bounded voice grace")


# TV-only quality and recovery policy (68)
from pathlib import Path
import sys
root68=Path(sys.argv[1])
def replace68(p, old, new):
    t=p.read_text()
    assert t.count(old)==1,(str(p),old[:100],t.count(old))
    p.write_text(t.replace(old,new))
p68=next(root68.rglob("SkazPlayback.kt"))
replace68(p68, 'PcoreQuality.prepare(found, http, allSources)', 'PcoreQuality.prepare(found, http, allSources, request.tvBackup)')
replace68(p68, 'private val series = identity.tmdbType == "tv"', '''private val series = identity.tmdbType == "tv"
        private val tvUhd = preferResolution && !allSources && !downloadOnly && heightCap >= 2160
        private var filmixListed = false
        var tvBackup: VideoServer? = null
            private set''')
# Clean, language-compatible, trusted UHD first. Preserve the special ad mitigation
# and reserve tier, then distinguish Alloha before Filmix even if Filmix responds sooner.
replace68(p68, '''                    .thenBy { !bait && it.voice >= 50 }
                    .thenBy { !allSources && !downloadOnly && it.voice > 1 && it.voice < 50 }
                    .thenBy { it.preference >= 4 }
                    .thenBy { it.preference != -4 }''', '''                    .thenBy { it.preference >= 4 }
                    .thenBy { it.preference != -4 }
                    .thenBy { pack ->
                        if (!tvUhd || pack.files.none { it.quality == StreamQuality.Q2160 }) 2
                        else when (pack.key.family) {
                            "alloha" -> 0
                            "filmix" -> 1
                            else -> 2
                        }
                    }
                    .thenBy { !bait && it.voice >= 50 }
                    .thenBy { !allSources && !downloadOnly && it.voice > 1 && it.voice < 50 }''')
# For ordinary results retain previous tier order (ad and language before provider reserve).
# Above moves reserve before unknown for all result types: instead keep original tiers
# and add the pair-specific UHD criterion immediately before the voice buckets.
replace68(p68, '''                    .thenBy { it.preference >= 4 }
                    .thenBy { it.preference != -4 }
                    .thenBy { pack ->
                        if (!tvUhd || pack.files.none { it.quality == StreamQuality.Q2160 }) 2
                        else when (pack.key.family) {
                            "alloha" -> 0
                            "filmix" -> 1
                            else -> 2
                        }
                    }
                    .thenBy { !bait && it.voice >= 50 }
                    .thenBy { !allSources && !downloadOnly && it.voice > 1 && it.voice < 50 }''', '''                    .thenBy { pack ->
                        if (!tvUhd || bait || pack.files.none { it.quality == StreamQuality.Q2160 }) 2
                        else when (pack.key.family) {
                            "alloha" -> 0
                            "filmix" -> 1
                            else -> 2
                        }
                    }
                    .thenBy { !bait && it.voice >= 50 }
                    .thenBy { !allSources && !downloadOnly && it.voice > 1 && it.voice < 50 }
                    .thenBy { it.preference >= 4 }
                    .thenBy { it.preference != -4 }''')
replace68(p68, '''            if (!allSources && !denied.get()) {
                val provider''', '''            if (tvUhd && result.firstOrNull()?.let {
                    it.family() == "filmix" && it.quality == StreamQuality.Q2160 && !it.hasAds()
                } == true) {
                tvBackup = ranked.filter { it.family() == "alloha" && !it.hasAds() && it.voiceOrder() < 90 }
                    .maxWithOrNull(compareBy<VideoServer> { it.quality.selectionRank() }.thenByDescending { it.voiceOrder() })
            }
            if (!allSources && !denied.get()) {
                val provider''')
replace68(p68, 'if (canIndex && fast == null && provider != null && best != null && best.voiceOrder() <= 7) {', '''if (canIndex && fast == null && provider != null && best != null && best.voiceOrder() <= 7 &&
                    (!tvUhd || best.family() != "filmix" && (!filmixListed || best.rank() >= targetRank))) {''')
replace68(p68, 'if (SkazRules.allowed(family) && name.isNotEmpty()) sources[family] = Source(name, path, family, row.adSignal())', '''if (SkazRules.allowed(family) && name.isNotEmpty()) {
                            if (family == "filmix") filmixListed = true
                            sources[family] = Source(name, path, family, row.adSignal())
                        }''')
replace68(p68, '''                        when {
                            waitingForQuality && (running.isNotEmpty() || listening) -> first + 2000L''', '''                        val winner = orderAutomatic(answers.values.flatten()).firstOrNull()
                        val waitingForAlloha = tvUhd && winner?.family() == "filmix" &&
                            winner.quality == StreamQuality.Q2160 &&
                            (running.any { it.family == "alloha" && !it.ad && !avoid(it.family) } ||
                                listening && answers.keys.none { it.family == "alloha" })
                        when {
                            waitingForAlloha -> first + 2000L
                            waitingForQuality && (running.isNotEmpty() || listening) -> first + 2000L''')
# If full UHD was not found in both providers, re-check after a bounded cache lifetime.
# Never keep Filmix season-only fast path; Alloha must be reconsidered for each episode.
replace68(p68, '''            if (avoid(saved.indexes.first().source.family)) return null''', '''            if (avoid(saved.indexes.first().source.family)) return null
            if (tvUhd && (saved.indexes.first().source.family == "filmix" ||
                    saved.quality < targetRank && (saved.indexes.size > 1 || seasonNow() - saved.savedAt > 60_000L))) {
                Playlists.discard(key,saved)
                return null
            }''')
# Ensure returning lower-quality Alloha while Filmix is still running does not trim the wait.
# existing 2-second progressive grace already handles this.
p68=next(root68.rglob("PcoreQuality.kt"))
replace68(p68, 'private data class Edition(val files: List<VideoServer>,val http: SkazHttp,val bps: Long?,val at: Long)', '''private data class Edition(val files: List<VideoServer>,val http: SkazHttp,val bps: Long?,val at: Long,
        val tvBackup: VideoServer? = null)''')
replace68(p68, 'suspend fun prepare(found: List<VideoServer>, http: SkazHttp, manual: Boolean): List<VideoServer> {', '''suspend fun prepare(found: List<VideoServer>, http: SkazHttp, manual: Boolean, tvBackup: VideoServer? = null): List<VideoServer> {''')
replace68(p68, 'val edition = Edition(files,http,rate,SystemClock.elapsedRealtime())', '''val edition = Edition(files,http,rate,SystemClock.elapsedRealtime(), if (!manual && selected in batch) tvBackup else null)''')
replace68(p68, '''        return if (manual) found else listOf(selected)
    }

    fun isMir''', '''        if (tvBackup != null && !manual) {
            catalog.put(tvBackup.url, Edition(listOf(tvBackup),http,null,SystemClock.elapsedRealtime()))
        }
        return if (manual) found else listOf(selected)
    }

    private fun fresh(url: String): Edition? = catalog.get(url)?.takeIf {
        SystemClock.elapsedRealtime() - it.at in 0L..1_800_000L
    }
    fun isFilmixUhd(url: String): Boolean = fresh(url)?.files?.any {
        it.url == url && it.quality == StreamQuality.Q2160 &&
            SkazRules.family(it.name.substringBefore(" · ")) == "filmix" && !it.advertised
    } == true
    fun verifiedAlloha(url: String): VideoServer? = fresh(url)?.files?.firstOrNull {
        it.url == url && SkazRules.family(it.name.substringBefore(" · ")) == "alloha" &&
            !it.advertised && PcoreVoicePriority.rank(it.name.substringAfter(" · ", "").removeSuffix(" · HDR"),
                SkazRules.voiceRank(it.name.substringAfter(" · ", "").removeSuffix(" · HDR"))) < 90 &&
            it.height() in 1..MediaNetworkSettings.preferredHeight
    }
    fun backup(url: String): VideoServer? = fresh(url)?.tvBackup?.let { verifiedAlloha(it.url) }

    fun isMir''')
replace68(p68, 'fun bind(player: ExoPlayer, url: String, switch: (VideoServer,Long)->Unit): ()->Unit {', '''fun bind(player: ExoPlayer, url: String, unstableFilmix: (String)->Boolean = { false },
        switch: (VideoServer,Long)->Unit): ()->Unit {''')
replace68(p68, 'val session = Session(player, url, group, fixed, switch)', 'val session = Session(player, url, group, fixed, unstableFilmix, switch)')
replace68(p68, 'initialQuality: Int, val switch: (VideoServer, Long) -> Unit)', 'initialQuality: Int, val unstableFilmix: (String)->Boolean, val switch: (VideoServer, Long) -> Unit)')
replace68(p68, '''                if (files.size <= 1) return@launch
                // A rebuffer invalidates''', '''                // A single brief rebuffer is normal. Switch providers only after
                // the UHD player has remained buffering for five seconds.
                if (isFilmixUhd(current.url)) {
                    delay( (5_000L - (if (played) maxOf(1300L, 5000L - (now()-since)) else 3400L)).coerceIn(0L, 5_000L) )
                    if (!live() || ticket!=generation || manual!=0 || !player.playWhenReady ||
                        player.playbackState!=Player.STATE_BUFFERING) return@launch
                    if (unstableFilmix(current.url)) return@launch
                }
                if (files.size <= 1) return@launch
                // A rebuffer invalidates''')
# Main player owns source changes, preserving position/settings and not misreporting source.
p68=next(root68.rglob("PlayerRuntimeControllerInitialization.kt"))
replace68(p68, 'com.nuvio.capsule.PcoreQuality.bind(this,url) { option, position ->', '''com.nuvio.capsule.PcoreQuality.bind(this,url,
                    unstableFilmix = { failed ->
                        _exoPlayer === this && currentStreamUrl == failed && tryPcoreTvFilmixRecovery(buffering = true)
                    }) { option, position ->''')
replace68(p68, '                        val timeoutError = error.findCause<SocketTimeoutException>()', '''                        if (error.errorCode in 2000..2999 && tryPcoreTvFilmixRecovery(buffering = false)) return
                        val timeoutError = error.findCause<SocketTimeoutException>()''')
p68=next(root68.rglob("PlayerRuntimeControllerStreams.kt"))
# Reuse source loading and the real switchToSourceStream path; use only independently verified
# Alloha backups, never a different unverified provider, and don't interrupt a recovered player.
p68.write_text(p68.read_text()+'''
internal fun PlayerRuntimeController.tryPcoreTvFilmixRecovery(buffering: Boolean): Boolean {
    val failed = currentStreamUrl
    val quality = com.nuvio.capsule.PcoreQuality
    if (!quality.isFilmixUhd(failed)) return false
    if (pcoreRecoveryJob?.isActive == true) return true
    val identity = currentVideoId ?: contentId ?: return false
    if (pcoreRecoveryVideo != identity) {
        pcoreRecoveryVideo = identity
        pcoreFailedSourceUrls.clear()
    }
    if (pcoreFailedSourceUrls.size >= 4 || !pcoreFailedSourceUrls.add(failed)) return false
    fun stillCurrent() = currentStreamUrl == failed && (currentVideoId ?: contentId) == identity &&
        (!buffering || _exoPlayer?.let { it.playWhenReady && it.playbackState == androidx.media3.common.Player.STATE_BUFFERING } == true)
    pcoreRecoveryJob = scope.launch {
        // Yield out of Media3's listener dispatch before releasing its player.
        kotlinx.coroutines.yield()
        try {
            if (!stillCurrent()) return@launch
            var backup = quality.backup(failed)
            if (backup == null) {
                loadSourceStreams(forceRefresh = true, manualSelection = true)
                repeat(36) {
                    if (!stillCurrent()) return@launch
                    val available = _uiState.value.sourceAllStreams.mapNotNull {
                        it.getStreamUrl()?.let(quality::verifiedAlloha)
                    }.filterNot { it.url in pcoreFailedSourceUrls }
                    backup = available.maxByOrNull { it.quality.rank }
                    if (backup != null) return@repeat
                    if (!_uiState.value.isLoadingSourceStreams) return@repeat
                    delay(350L)
                }
            }
            if (!stillCurrent()) return@launch
            val next = backup?.takeUnless { it.url in pcoreFailedSourceUrls }
            if (next != null) {
                pcoreRecoveryJob = null
                switchToSourceStream(Stream(name = "Capsule Online · " + next.quality.label,
                    title = next.name, description = next.name, url = next.url,
                    ytId = null, infoHash = null, fileIdx = null, externalUrl = null,
                    behaviorHints = com.nuvio.tv.domain.model.StreamBehaviorHints(
                        notWebReady = next.headers.isNotEmpty(), bingeGroup = next.name, countryWhitelist = null,
                        proxyHeaders = com.nuvio.tv.domain.model.ProxyHeaders(request = next.headers, response = null)),
                    addonName = "Capsule Online", addonLogo = null))
            } else if (!buffering) {
                _uiState.update { it.copy(error = "Filmix: не найден проверенный резерв Alloha", isBuffering = false, showLoadingOverlay = false) }
            }
        } finally {
            if (pcoreRecoveryJob === kotlin.coroutines.coroutineContext[kotlinx.coroutines.Job]) pcoreRecoveryJob = null
        }
    }
    return true
}
'''.replace('repeat(36) {','for (attempt in 0 until 36) {').replace('return@repeat','break'))
p68=next(root68.rglob("SkazPlaybackTest.kt"))
# Test actual provider selection and fallback through Resolver, not a separate comparator.
replace68(p68, '    private inner class Fixture(', '''    @Test fun tvUhdFilmixBeatsAlloha1080EvenWithDifferentVoiceLabels() = runBlocking {
        val fixture = Fixture(mapOf(
            "/lite/events" to """[{"name":"Alloha","url":"/lite/alloha"},{"name":"Filmix","url":"/lite/filmix"}]""",
            "/lite/alloha" to """{"method":"play","voice_name":"Дубляж","quality":{"1080p":"/alloha.m3u8"}}""",
            "/lite/filmix" to """{"method":"play","voice_name":"LostFilm","quality":{"2160p":"/filmix.m3u8"}}"""
        ), delays = mapOf("/lite/filmix" to 600L))
        val resolver = SkazPlayback.Resolver(fixture, account, MediaIdentity(16801,"movie",title="Film"),
            false,2160,preferResolution=true,origins=SkazRules.mirrors.take(1))
        assertEquals("Filmix · LostFilm",resolver.find().first().name)
        assertEquals("Alloha · Дубляж",resolver.tvBackup?.name)
        assertEquals(StreamQuality.Q1080,resolver.tvBackup?.quality)
    }

    @Test fun tvAllohaUhdWinsEvenIfFilmixRepliesFirst() = runBlocking {
        val fixture = Fixture(mapOf(
            "/lite/events" to """[{"name":"Alloha","url":"/lite/alloha"},{"name":"Filmix","url":"/lite/filmix"}]""",
            "/lite/alloha" to """{"method":"play","voice_name":"LostFilm","quality":{"2160p":"/alloha.m3u8"}}""",
            "/lite/filmix" to """{"method":"play","voice_name":"Дубляж","quality":{"2160p":"/filmix.m3u8"}}"""
        ), delays = mapOf("/lite/alloha" to 700L))
        val resolver = SkazPlayback.Resolver(fixture, account, MediaIdentity(16802,"movie",title="Film"),
            false,2160,preferResolution=true,origins=SkazRules.mirrors.take(1))
        assertEquals("Alloha · LostFilm",resolver.find().first().name)
        assertEquals(null,resolver.tvBackup)
    }

    @Test fun tvDeadOrForeignFilmixUhdNeverDisplacesPlayableAlloha() = runBlocking {
        for (filmix in listOf(
            """{"method":"play","voice_name":"Дубляж","quality":{"2160p":"/dead.m3u8"}}""",
            """{"method":"play","voice_name":"English","quality":{"2160p":"/filmix.m3u8"}}""",
            """{"method":"play","voice_name":"Дубляж","preroll":true,"quality":{"2160p":"/filmix.m3u8"}}"""
        )) {
            val fixture = Fixture(mapOf(
                "/lite/events" to """[{"name":"Alloha","url":"/lite/alloha"},{"name":"Filmix","url":"/lite/filmix"}]""",
                "/lite/alloha" to """{"method":"play","voice_name":"Дубляж","quality":{"1080p":"/alloha.m3u8"}}""",
                "/lite/filmix" to filmix
            ))
            val result = SkazPlayback.Resolver(fixture, account, MediaIdentity(16803,"movie",title="Film"),
                false,2160,preferResolution=true,origins=SkazRules.mirrors.take(1)).find()
            assertEquals("Alloha · Дубляж",result.first().name)
        }
    }
    private inner class Fixture(''')
p68=root68/"app/build.gradle.kts"
replace68(p68,"versionCode = 1146","versionCode = 1147")
replace68(p68,'versionName = "1.1.67"','versionName = "1.1.68"')
print("Pcore TV 68: quality-first Alloha/Filmix, validated Alloha recovery, bounded fallback")
p68=next(root68.rglob("SkazPlayback.kt"))
replace68(p68, '''            val candidates = mutableListOf<Candidate>()
            val manualResults''','''            val candidates = mutableListOf<Candidate>()
            val providerUhd = tvUhd && !bait && source.family in setOf("alloha","filmix")
            fun uhd(candidate: Candidate): Boolean =
                providerUhd && candidate.voiceRank < 90 && candidate.quality == StreamQuality.Q2160
            val manualResults''')
replace68(p68, '''                val order = compareBy<Candidate> { it.url.toString() in adUrls }.thenBy { it.voiceRank }.thenByDescending { it.quality.selectionRank() }''','''                val order = compareBy<Candidate> { it.url.toString() in adUrls }
                    .thenBy { it.voiceRank >= 90 }.thenBy { !uhd(it) }
                    .thenBy { it.voiceRank }.thenByDescending { it.quality.selectionRank() }''')
replace68(p68, '''                        if (best.url !in adUrls && (next.voiceRank > best.voiceOrder() ||
                            (next.voiceRank == best.voiceOrder() && next.quality.selectionRank() <= best.rank()))) break''','''                        if (best.url !in adUrls && (!uhd(next) || best.quality == StreamQuality.Q2160) &&
                            (next.voiceRank > best.voiceOrder() ||
                                (next.voiceRank == best.voiceOrder() && next.quality.selectionRank() <= best.rank()))) break''')
replace68(p68, '''                    }.thenBy { it.first.url.toString() in adUrls }.thenBy { it.first.voiceRank })?.first?.voice ?: continue''','''                    }.thenBy { it.first.url.toString() in adUrls }.thenBy { !uhd(it.first) }
                        .thenBy { it.first.voiceRank })?.first?.voice ?: continue''')
p68=next(root68.rglob("PcoreQuality.kt"))
replace68(p68, '''                delay(if (played) maxOf(1300L, 5000L - (now()-since)) else 3400L)''','''                delay(if (file?.let { isFilmixUhd(it.url) } == true) 5000L
                    else if (played) maxOf(1300L, 5000L - (now()-since)) else 3400L)''')
replace68(p68, '''                    delay( (5_000L - (if (played) maxOf(1300L, 5000L - (now()-since)) else 3400L)).coerceIn(0L, 5_000L) )
                    if (!live() || ticket!=generation || manual!=0 || !player.playWhenReady ||
                        player.playbackState!=Player.STATE_BUFFERING) return@launch
''','')
p68=next(root68.rglob("SkazPlaybackTest.kt"))
replace68(p68, '    @Test fun tvDeadOrForeignFilmixUhdNeverDisplacesPlayableAlloha()', '''    @Test fun tvAllohaUhdInAnotherRussianVoiceStillBeatsFilmix() = runBlocking {
        val fixture = Fixture(mapOf(
            "/lite/events" to """[{"name":"Alloha","url":"/lite/alloha"},{"name":"Filmix","url":"/lite/filmix"}]""",
            "/lite/alloha" to """{"type":"movie","data":[{"method":"play","voice_name":"Дубляж","quality":{"1080p":"/dub.m3u8"}},{"method":"play","voice_name":"LostFilm","quality":{"2160p":"/alloha.m3u8"}}]}""",
            "/lite/filmix" to """{"method":"play","voice_name":"Дубляж","quality":{"2160p":"/filmix.m3u8"}}"""
        ), delays = mapOf("/lite/alloha" to 400L))
        val result = SkazPlayback.Resolver(fixture, account, MediaIdentity(16804,"movie",title="Film"),
            false,2160,preferResolution=true,origins=SkazRules.mirrors.take(1)).find()
        assertEquals("Alloha · LostFilm",result.first().name)
        assertEquals(StreamQuality.Q2160,result.first().quality)
    }
    @Test fun tvDeadOrForeignFilmixUhdNeverDisplacesPlayableAlloha()''')
p68=next(root68.rglob("SkazPlayback.kt"))
replace68(p68,'Playlists.save(key, Playlist(reordered, saved.voice, saved.quality, seasonNow()))','Playlists.save(key, Playlist(reordered, saved.voice, saved.quality, saved.savedAt))')
p68=next(root68.rglob("PcoreQuality.kt"))
replace68(p68,'fun isFilmixUhd(url: String): Boolean = fresh(url)?.files?.any {','fun isFilmixUhd(url: String): Boolean = catalog.get(url)?.files?.any {')
