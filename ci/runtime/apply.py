"""Apply the final playback and discovery changes to both restored source trees."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
mobile = sys.argv[2] == "mobile"
base = root / ("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui = root / ("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
here = Path(__file__).resolve().parent

def sub(s, old, new, count=1):
    if s.count(old) != count:
        raise ValueError(f"Unexpected source variant: {old[:85]!r} found {s.count(old)}")
    return s.replace(old, new)

def snippet(name):
    return (here / name).read_text(encoding="utf-8").rstrip()

def write(p, s):
    p.write_text(s, encoding="utf-8")

p = base / "SkazPlayback.kt"
s = p.read_text()
s = sub(s, "        private val series = identity.tmdbType", snippet("season.kt.inc") + "\n\n        private val series = identity.tmdbType")
s = sub(s, "            val raw = findUncached()", """            val fast = fromSeason()
            if (denied.get()) return emptyList()
            val raw = fast ?: findUncached()
            if (denied.get()) return emptyList()""")
s = sub(s,"                PcoreSeasonAffinity.put(seasonKey,provider,seasonNow())","""                PcoreSeasonAffinity.put(seasonKey,provider,seasonNow())
                val best = result.firstOrNull()
                if (fast == null && provider != null && best != null && best.voiceOrder() <= 5) {
                    val index = menus[provider]
                    if (index != null && index.size > 1) {
                        Playlists.save(playlistKey(), Playlist(index, best.voiceOrder(), best.quality.selectionRank(), seasonNow()))
                    }
                }""")
# The previous shortcut only ran with preferResolution=false, meaning downloads.
a=s.index("                // If the previously successful provider")
b=s.index("                if (!SkazRules.hasPrimary",a)
s=s[:a]+s[b:]
s=sub(s,"if (!preferResolution || !pending || videos.first().rank() >= targetRank) return videos",
      "if (!preferResolution || !pending || videos.any { it.voiceOrder() == 0 && it.rank() >= targetRank }) return videos")

# For resolution-first playback, compare the reserve tier when it can improve
# the selected voice/quality pair. A same-voice 4K stream in the reserve tier
# must beat a primary-tier 1080p stream, while a higher-priority voice still wins.
s = sub(s, """                val mainVideos = resolveTier(true)
                if (denied.get()) return emptyList()
                if (mainVideos.isNotEmpty()) return mainVideos
                val reserveVideos = resolveTier(false)
                if (denied.get()) return emptyList()
                if (reserveVideos.isNotEmpty()) return reserveVideos""", """                val mainVideos = resolveTier(true)
                if (denied.get()) return emptyList()
                val reserveVideos = resolveTier(false)
                if (denied.get()) return emptyList()
                if (preferResolution) {
                    val combined = orderAutomatic(mainVideos + reserveVideos)
                    val bestVoice = combined.firstOrNull()?.voiceOrder()
                    if (bestVoice != null) return combined.filter { it.voiceOrder() == bestVoice }
                }
                if (mainVideos.isNotEmpty()) return mainVideos
                if (reserveVideos.isNotEmpty()) return reserveVideos""")
s=sub(s,"private suspend fun sourceVideos(origin: HttpUrl, source: Source, timeout: Long): List<VideoServer> {",
      "private suspend fun sourceVideos(origin: HttpUrl, source: Source, timeout: Long, start: List<Task>? = null): List<VideoServer> {")
s=sub(s,"withTimeoutOrNull(timeout - 2800) { readMenus(origin, source, candidates) }",
      "withTimeoutOrNull(if (start == null) timeout - 2800 else 2700L) { readMenus(origin, source, candidates, start) }")
a=s.index("                val order = if (preferResolution)")
b=s.index("                val ranked = candidates",a)
s=s[:a]+"""                // Rank before both the probe budget and batch slicing.
                val order = compareBy<Candidate> { it.voiceRank }.thenByDescending { it.quality.selectionRank() }
"""+s[b:]
s=sub(s,"PcoreVoicePriority.rank(it.first.voice,SkazRules.voiceRank(it.first.voice))","it.first.voiceRank",2)
s=sub(s,"pcoreVoiceRanks[video.url.toString()] = PcoreVoicePriority.rank(video.voice,SkazRules.voiceRank(video.voice))",
      "pcoreVoiceRanks[serverId(source,video)] = video.voiceRank")
s=sub(s,"pcoreVoiceRanks[url] ?: 50","pcoreVoiceRanks[id] ?: 50")
s=sub(s,"videos.distinctBy { it.url }.sortedWith(","videos.sortedWith(")
s=sub(s,".thenByDescending { it.quality.selectionRank() }\n            )", ".thenByDescending { it.quality.selectionRank() }\n            ).distinctBy { it.url }")
s=sub(s,"seasonCandidateProviders[it.url]", "seasonCandidateProviders[it.id]",2)
s=sub(s,"val headers: Map<String, String>\n    )","""val headers: Map<String, String>
    ) {
        val voiceRank = PcoreVoicePriority.rank(voice, SkazRules.voiceRank(voice))
    }""")
s=sub(s,"source: Source, out: MutableList<Candidate>) {\n            val queue = ArrayDeque(listOf(Task(source.path, fields)))",
"""source: Source, out: MutableList<Candidate>, start: List<Task>?) {
            val queue = ArrayDeque(start ?: listOf(Task(source.path, fields)))
            val directory = if (canIndex && start == null) MenuIndex(source, origin) else null""")
s=sub(s,"                for (row in rows.take(250)) {","""                for (row in rows.take(if (directory == null) 250 else 600)) {""")
s=sub(s,'                    if (series && (season != null && season != identity.season || episode != null && episode != identity.episode)) continue',
'''                    // Only provider-supplied, sanitized menu calls with exact coordinates.
                    // No media URLs, response bodies or headers are stored between episodes.
                    if (directory != null && !task.matched && method == "play" &&
                        (season ?: task.season) == identity.season && episode != null && episode in 1..10000 &&
                        task.url.toString().length <= 1536 && task.url.encodedPath.startsWith("/lite/")
                    ) {
                        // Some providers return the entire season as direct play rows.
                        // Reopen this authenticated menu, without saving media URLs.
                        directory.addMenu(episode, task)
                    }
                    if (directory != null && !task.matched && route != null &&
                        (method == "call" || method == "link") &&
                        (season ?: task.season) == identity.season && episode != null && episode in 1..10000 &&
                        route.encodedPath.startsWith("/lite/") && route.toString().length <= 1536 &&
                        !route.toString().contains(account.email, true) &&
                        (0 until route.querySize).none { route.queryParameterValue(it) in setOf(account.uid,account.email) }
                    ) {
                        directory.add(episode, Task(route, season = identity.season, matched = true,
                            voice = voice, file = method == "call"))
                    }
                    if (series && (season != null && season != identity.season || episode != null && episode != identity.episode)) continue''')
s=sub(s,"            }\n        }\n\n        private fun addMedia", """            }
            if (directory != null && !denied.get() && directory.size > 1) menus[source.name] = directory
        }

        private fun addMedia""")
s=sub(s,'if (seasonKey != null && !allSources) result.forEach','if (canIndex) result.forEach')
s=sub(s,"private fun seasonNow() = android.os.SystemClock.elapsedRealtime()", "private fun seasonNow() = System.nanoTime() / 1_000_000L")
s=sub(s,"val found = PcoreCompletionRace.collectUntilDeadline(sources,22_000L,4) { source ->",
"""val found = PcoreCompletionRace.collectUntilDeadline(sources,22_000L,4,
                grace = { entries: List<VideoServer> ->
                    when {
                        denied.get() -> 0L
                        entries.any { it.voiceOrder() == 0 && it.rank() >= targetRank } -> 250L
                        // Unlabelled full-quality streams are common in single-language
                        // catalogues. Give named alternatives time to arrive first.
                        entries.any { it.voiceOrder() == 50 && it.rank() >= targetRank } -> 1250L
                        else -> null
                    }
                }) { source ->""")
s=sub(s,"return result.distinctBy { Triple(it.name, it.quality, it.url) }",
"""return result.distinctBy { Triple(it.name, it.quality, it.url) }.sortedWith(
                        compareBy<VideoServer> { it.voiceOrder() }.thenByDescending { it.quality.selectionRank() }
                    )""")
s=sub(s,"val voice = playable.minByOrNull {\n                        it.first.voiceRank\n                    }?.first?.voice ?: continue",
"""val voice = playable.minByOrNull { it.first.voiceRank }?.first?.voice ?: continue""")
s=sub(s,"if (!allSources && entries.any { it.voiceOrder() == 0 })", "if (!allSources && entries.any { it.voiceOrder() == 0 && it.rank() >= targetRank })")
write(p,s)
p=base/"PcoreCompletionRace.kt"
s=sub(p.read_text(),"parallelism: Int, work:", "parallelism: Int, grace: (List<T>) -> Long? = { null }, work:")
s=sub(s,"""                repeat(inputs.size) {
                    val (index,result) = completions.receive()
                    completed[index] = result
                }""","""                while (completed.size < inputs.size) {
                    val (index,result) = completions.receive()
                    completed[index] = result
                    val remaining = grace(result)
                    if (remaining != null) {
                        // Brief tie window for earlier providers. Manual listing
                        // always uses the full deadline and never takes this path.
                        withTimeoutOrNull(remaining) {
                            while (completed.size < inputs.size) {
                                val (other, entries) = completions.receive()
                                completed[other] = entries
                            }
                        }
                        break
                    }
                }""")
write(p,s)
p=base/"PcoreVoicePriority.kt"
s=sub(p.read_text(),'setOf("uk","ukr"', 'setOf("ua","укр","uk","ukr"')
s=sub(s,'        return when {','''        val russian = words.any { it in setOf("ru","rus","russian") } || text.contains("русск")
        if (!russian && (words.any { it in setOf("en","eng","english","original") } ||
                text.contains("английск") || text.contains("оригинал"))) return 90
        return when {''')
s=sub(s,'nativeRank in 0..6 -> nativeRank','''nativeRank == 0 -> 1
            nativeRank == 1 -> 0
            nativeRank in 2..6 -> nativeRank''')
write(p,s)

# A successful status and an opaque MIME alone cannot distinguish a media
# playlist from a JSON error page. Inspect only a bounded public prefix.
p = base/"TrailerHttpPolicy.kt"
s = sub(p.read_text(),"    fun classify(",'''    fun detect(prefix: ByteArray, advertised: String?): String? {
        val text = prefix.toString(Charsets.UTF_8).trimStart().removePrefix("\\uFEFF").trimStart()
        return when {
            text.startsWith("#EXTM3U") -> "application/vnd.apple.mpegurl"
            text.startsWith("<MPD") || (text.startsWith("<?xml") && "<MPD" in text) -> "application/dash+xml"
            prefix.size >= 8 && String(prefix,4,4,Charsets.US_ASCII) == "ftyp" -> "video/mp4"
            prefix.size < 8 || text.startsWith("<") || text.startsWith("{") || text.startsWith("[") -> null
            advertised?.substringBefore(';')?.trim().equals("application/octet-stream",true) -> null
            else -> advertised
        }
    }

    fun classify(''')
write(p,s)
p=base/"PublicContentClient.kt"
s=sub(p.read_text(),'''                    val value = response.use {
                        TrailerResponse(it.code, it.header("Content-Type"), it.header("Location"))
                    }''','''                    val value = try {
                        response.use {
                            val type = it.header("Content-Type")
                            val detected = if (it.code == 200 || it.code == 206) {
                                TrailerHttpPolicy.detect(it.peekBody(512L).bytes(), type)
                            } else type
                            TrailerResponse(it.code, detected, it.header("Location"))
                        }
                    } catch (_: IOException) { null }''')
write(p,s)
p=base/"CapsuleTrailer.kt"
s=p.read_text()
a=s.index('    suspend fun findPlayable(')
b=s.index('    private suspend fun selectHttpAccepted(',a)
block=s[a:b]
block=sub(block,'details.nativeTitle?.let { query(it, details.date, "trailer") }','''details.nativeTitle?.takeIf { it.isNotBlank() }?.let { query(it, details.date, "trailer") },
            query(details.name, "", "трейлер")''')
block=sub(block,'var winner: TrailerStream? = null','''val attempted = mutableSetOf<String>()
            var winner: Pair<TrailerStream,Int>? = null''')
block=sub(block,'for (candidate in ranked.take(3)) {','''for (candidate in ranked.asSequence().filter { attempted.add(it.first.id) }.take(3)) {''')
block=sub(block,'for (stream in resolved.filter { seen.add(it.url) }.take(3)) {','''// Try each available transport before spending all attempts on MP4 variants.
                        val distinct = (resolved.distinctBy { it.mime } + resolved).distinctBy { it.url }
                        for (stream in distinct.asSequence().filter { seen.add(it.url) }.take(4)) {''')
block=sub(block,'winner = stream; break','winner = stream to candidate.second; break')
block=sub(block,'results.firstOrNull()', 'results.maxByOrNull { it.second }?.first')
s=s[:a]+block+s[b:]
s=sub(s,'val raw = (video["streams"] as? kotlinx.serialization.json.JsonArray).orEmpty().mapNotNull { (it as? JsonPrimitive)?.contentOrNull?.let { url -> url to 0 } }',
'''val raw = (video["streams"] as? kotlinx.serialization.json.JsonArray).orEmpty().take(24).mapNotNull { entry ->
                    when (entry) {
                        is JsonPrimitive -> entry.contentOrNull?.let { it to 0 }
                        is JsonObject -> entry.str("url").ifBlank { entry.str("src") }
                            .takeIf { it.isNotBlank() }?.let { it to quality(entry.str("quality")) }
                        else -> null
                    }
                }''')
s=sub(s,'val id = link.pathSegments.last().takeIf(videoId::matches)', 'val id = link.pathSegments.lastOrNull { it.isNotBlank() }?.takeIf(videoId::matches)')
s=sub(s,'url.encodedPath.endsWith(".m3u8")','url.encodedPath.endsWith(".m3u8",true)')
s=sub(s,'url.encodedPath.endsWith(".mpd")','url.encodedPath.endsWith(".mpd",true)')
write(p,s)
p=base/"CapsuleSources.kt"
s=sub(p.read_text(),'val known = cub.summary(tmdbType(sourceType), numericId)','''val known = if (numericId > 0) withTimeoutOrNull(700L) {
            optional { cub.summary(tmdbType(sourceType), numericId) }
        } else null''')
if mobile:
    s=sub(s,'val details = known ?: AnimeDetailsDto(','''val details = known?.takeIf { it.name.isNotBlank() } ?: AnimeDetailsDto(''')
    s=sub(s,'releaseDate = year?.take(4), overview = "", posterPath = null, backdropPath = null,','''releaseDate = year?.take(4)?.takeIf { sourceType == "movie" },
            firstAirDate = year?.take(4)?.takeIf { sourceType == "series" }, overview = "", posterPath = null, backdropPath = null,''')
write(p,s)

if mobile:
    p=ui/"features/details/MetaDetailsScreen.kt"
    s=sub(p.read_text(),'var trailerRequestToken by remember(meta.id) { mutableIntStateOf(0) }','''var trailerRequestToken by remember(meta.id) { mutableIntStateOf(0) }
                var trailerLookup by remember(meta.id) { mutableStateOf<kotlinx.coroutines.Job?>(null) }
                androidx.compose.runtime.DisposableEffect(meta.id) {
                    onDispose { trailerLookup?.cancel() }
                }''')
    s=sub(s,'                            trailerScope.launch {','''                            trailerLookup?.cancel()
                            trailerLookup = trailerScope.launch {''')
    s=sub(s,'                                    trailerRequestToken += 1','''                                    trailerLookup?.cancel()
                                    trailerRequestToken += 1''')
    s=sub(s,'                                if (currentRequestToken != trailerRequestToken)', '                                if (kotlinx.coroutines.currentCoroutineContext()[kotlinx.coroutines.Job]?.isActive != true || currentRequestToken != trailerRequestToken)')
    s=sub(s,'                    if (resolvedSource == null) {\n                        heroTrailerFinished','''                    if (kotlinx.coroutines.currentCoroutineContext()[kotlinx.coroutines.Job]?.isActive != true) return@LaunchedEffect
                    if (resolvedSource == null) {
                        heroTrailerFinished''')
    write(p,s)

# No first-page sentinel for text queries. Page N consumes the next three
# discover pages and the corresponding keyword page, preserving the filters.
p=ui/("features/collection/TmdbCollectionSourceResolver.kt" if mobile else "core/tmdb/TmdbCollectionSourceResolver.kt")
s=p.read_text()
a=s.index('    private suspend fun resolveSmartWords(')
b=s.index('    private suspend fun resolveDiscover(',a)
block=s[a:b]
stop='return CatalogPage(items = emptyList(), rawItemCount = 0, nextSkip = null)' if mobile else 'return row(source, page, false, emptyList())'
block=sub(block,'if (page > 1) '+stop,'''if (page !in 1..500) '''+stop+'''
        var moreBase = false
        var moreKeywords = false
        var moreLocal = false
        val startPage = (page - 1) * 3 + 1''')
args='apiKey, language' if mobile else 'language'
more='it.nextSkip != null' if mobile else 'it.hasMore'
a1=block.index('                (1..3).map { pageNumber -> async {')
b1=block.index('            val keywordHits =',a1)
block=block[:a1]+'''                val pages = (startPage..minOf(500,startPage + 2)).map { pageNumber -> async {
                    try { resolveDiscover(base, '''+args+''', pageNumber) }
                    catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                    catch (_: Exception) { null }
                } }.awaitAll()
                moreBase = pages.lastOrNull()?.let { '''+more+''' } == true
                pages.filterNotNull().flatMap { it.items }.distinctBy { it.id }
            }
'''+block[b1:]
block=sub(block,'batches.take(7).map { (evidence, expression)', 'val hitsByKeyword = batches.take(7).map { (evidence, expression)')
a1=block.index('                    val pageNumber = 1')
b1=block.index('            val local = extra.await()',a1)
block=block[:a1]+'''                    val hits = try { resolveDiscover(keywordSource, '''+args+''', page) }
                        catch (cancelled: kotlinx.coroutines.CancellationException) { throw cancelled }
                        catch (_: Exception) { null }
                    hits?.items.orEmpty().map { it to evidence } to (hits?.let { '''+more+''' } == true)
                } } }.awaitAll()
                moreKeywords = hitsByKeyword.any { it.second }
                hitsByKeyword.flatMap { it.first }
            }
            val extra = async {
                val rows = if (page == 1) smartCatalogPool(type, filters.withGenres) else
                    discoveryCatalogs(type, genreExpression = filters.withGenres, offset = 80 + (page - 2) * 20)
                moreLocal = rows.size >= 20
                rows
            }
'''+block[b1:]
old='return CatalogPage(items = ranked, rawItemCount = ranked.size, nextSkip = null)' if mobile else 'return row(source, page, false, ranked)'
end='return CatalogPage(items = ranked, rawItemCount = candidates.size, nextSkip = if (more) page + 1 else null)' if mobile else 'return row(source, page, more, ranked)'
block=sub(block,old,'''val more = page < 500 && (moreBase || moreKeywords || moreLocal)
        '''+end)
write(p,s[:a]+block+s[b:])

# Cancel stale source recovery when an episode or a manually selected stream changes.
if mobile:
    p=ui/"features/player/PlayerScreenRuntimeSourceFallback.kt"
    s=sub(p.read_text(),'    sourceFallbackJob = scope.launch {','''    fun stillCurrent() = activeVideoId == videoId && activeSourceUrl == failedUrl &&
        activeSeasonNumber == season && activeEpisodeNumber == episode
    sourceFallbackJob = scope.launch {''')
    s=sub(s,'                val state = PlayerStreamsRepository.sourceState.value','''                if (!stillCurrent()) return@launch
                val state = PlayerStreamsRepository.sourceState.value''')
    s=sub(s,'                val url = playable?.playableDirectUrl','''                if (!stillCurrent()) return@launch
                val url = playable?.playableDirectUrl''')
    s=sub(s,'            PlayerStreamsRepository.stopSourcesLoading()','''            if (activeVideoId == videoId && activeSeasonNumber == season && activeEpisodeNumber == episode) {
                PlayerStreamsRepository.stopSourcesLoading()
            }''')
    s=sub(s,'        // The last source that failed','''        if (!stillCurrent()) return@launch
        // The last source that failed''')
    write(p,s)
else:
    p=ui/"MainActivity.kt"
    s=p.read_text()
    # Right/left must follow the same content restoration path as Back.
    import re
    s,n=re.subn(r'(if \(keyEvent.key == collapseKey\) \{\s*)pendingContentFocusTransfer = (?:true|false)(\s*sidebarCollapsePending = true)',
        r'\1pendingContentFocusTransfer = true\2',s)
    if not n: print("TV uses a distinct collapse path")
    marker="LaunchedEffect(isSidebarExpanded, sidebarCollapsePending, pendingContentFocusTransfer, showSidebar)"
    if marker in s:
        a=s.index(marker)
        b=s.index("        pendingContentFocusTransfer = false",a)
        part=s[a:b]
        if 'restoreFocusedChild()' in part:
            part=part.replace('repeat(2) { withFrameNanos { } }','''// During collapse the panel still owns focus. Restore only once it
        // has left the focus tree, before falling back to the default row.
        androidx.compose.runtime.snapshotFlow { sidebarMotion.value <= 0.01f }.first { it }
        withFrameNanos { }''')
            if 'snapshotFlow' in part and 'import kotlinx.coroutines.flow.first\n' not in s:
                s=s[:a]+part+s[b:]
                s=s.replace('\nimport ', '\nimport kotlinx.coroutines.flow.first\nimport ',1)
            else: s=s[:a]+part+s[b:]
    s=s.replace('''                        isSidebarExpanded &&
                        !sidebarCollapsePending &&
                        sidebarBlocksContentKeys &&''','''                        (sidebarCollapsePending || pendingContentFocusTransfer ||
                            (isSidebarExpanded && sidebarBlocksContentKeys)) &&''')
    write(p,s)
    p=ui/"ui/screens/player/PlayerRuntimeControllerStreams.kt"
    s=sub(p.read_text(),'HTTP 403 — Capsule Online: no alternative source','HTTP 403 — Capsule Online не нашёл другой доступный источник')
    write(p,s)

testDir=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/capsule" if mobile else "app/src/test/java/com/nuvio/capsule")
write(testDir/"SeasonPlaybackTest.kt",snippet("SeasonPlaybackTest.kt")+"\n")
if mobile:
    p=root/"iosApp/Configuration/Version.xcconfig"
    write(p,sub(sub(p.read_text(),"CURRENT_PROJECT_VERSION=190","CURRENT_PROJECT_VERSION=192"),"MARKETING_VERSION=1.0.31","MARKETING_VERSION=1.0.33"))
else:
    p=root/"app/build.gradle.kts"
    write(p,sub(sub(p.read_text(),"versionCode = 1111","versionCode = 1113"),'versionName = "1.1.31"','versionName = "1.1.33"'))
print("Season directory, voice ordering, trailer checks, smart pagination and playback lifecycle applied",sys.argv[2])

# Retain the original priority regression and explicitly cover both policies.
if not mobile:
    p=testDir/"SkazPlaybackTest.kt"
    s=p.read_text()
    a=s.index('    @Test fun `4K can win from a lower priority source and voice`')
    b=s.index('    @Test fun ',a+10)
    example=s[a:b]
    priority=example.replace('4K can win from a lower priority source and voice','higher priority voice wins even against 4K').replace('assertEquals(StreamQuality.Q2160','assertEquals(StreamQuality.Q1080').replace('https://online3.skaz.tv/four-k.m3u8','https://online3.skaz.tv/fullhd.m3u8')
    quality=example.replace('4K can win from a lower priority source and voice','4K wins from a lower priority provider for the same voice').replace('LostFilm','RHS')
    s=s[:a]+priority+quality+s[b:]
    s=sub(s,'val first = SkazPlayback.Resolver(fixture, account, title, kids = false, heightCap = 1080).find().single()',
          '''val options = SkazPlayback.Resolver(fixture, account, title, kids = false, heightCap = 1080).find()
        assertEquals(listOf("Alloha", "Rezka"), options.map { it.name })
        val first = options.first()''')
    write(p,s)
