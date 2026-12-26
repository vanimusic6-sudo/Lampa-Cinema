from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
variant = sys.argv[2]
if variant not in {"mobile", "tv"}:
    raise SystemExit("Expected variant: mobile or tv")

def replace_once(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{path}: expected one anchor, found {count}: {old[:120]!r}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

# Android Mobile: make image cache capacity explicit and tune the image-only
# OkHttp dispatcher by the device's low-RAM classification. API/player clients
# are deliberately untouched.
if variant == "mobile":
    app = root / "composeApp/src/androidMain/kotlin/com/nuvio/app/NuvioApplication.kt"
    source = app.read_text(encoding="utf-8")
    imports = [
        ("import android.app.Application\n", "import android.app.ActivityManager\nimport android.app.Application\n"),
        ("import coil3.ImageLoader\n", "import coil3.ImageLoader\nimport coil3.disk.DiskCache\nimport coil3.memory.MemoryCache\nimport coil3.bitmapFactoryMaxParallelism\n"),
        ("import io.ktor.client.engine.okhttp.OkHttp\n", "import io.ktor.client.engine.okhttp.OkHttp\nimport okio.Path.Companion.toOkioPath\n"),
    ]
    for old, new in imports:
        if old not in source:
            raise SystemExit(f"{app}: missing import anchor {old!r}")
        source = source.replace(old, new, 1)
    old = """        MediaNetworkSettings.initialize(context)
        return ImageLoader.Builder(context)"""
    new = """        MediaNetworkSettings.initialize(context)
        val activityManager = context.getSystemService(android.content.Context.ACTIVITY_SERVICE) as ActivityManager
        val lowRam = activityManager.isLowRamDevice
        return ImageLoader.Builder(context)
            .memoryCache {
                MemoryCache.Builder()
                    .maxSizePercent(context, if (lowRam) 0.12 else 0.20)
                    .build()
            }
            .diskCache {
                DiskCache.Builder()
                    .directory(context.cacheDir.resolve("image_cache").toOkioPath())
                    .maxSizeBytes(200L * 1024L * 1024L)
                    .build()
            }
            .bitmapFactoryMaxParallelism(if (lowRam) 2 else 4)"""
    if source.count(old) != 1:
        raise SystemExit(f"{app}: ImageLoader initialization anchor mismatch")
    source = source.replace(old, new, 1)
    old = """                                        dispatcher(okhttp3.Dispatcher().apply {
                                            maxRequests = 16
                                            maxRequestsPerHost = 6
                                        })"""
    new = """                                        dispatcher(okhttp3.Dispatcher().apply {
                                            maxRequests = if (lowRam) 12 else 24
                                            maxRequestsPerHost = if (lowRam) 4 else 8
                                        })"""
    if source.count(old) != 1:
        raise SystemExit(f"{app}: image dispatcher anchor mismatch")
    source = source.replace(old, new, 1)
    app.write_text(source, encoding="utf-8")

# Both platforms: keep the primary image request unchanged, but bound the
# secondary fallback chain so one bad CDN URL cannot hold a poster slot open
# for a long sequence of serial requests.
fallback = (
    root / "composeApp/src/commonMain/kotlin/com/nuvio/app/core/poster/CustomPosterFallbackInterceptor.kt"
    if variant == "mobile"
    else root / "app/src/main/java/com/nuvio/tv/core/image/CustomPosterFallbackInterceptor.kt"
)
old = """        val known = listOfNotNull(
            extras[FALLBACK_URL_KEY], extras["pcore_poster_alternate_0"], extras["pcore_poster_alternate_1"],
            extras["pcore_poster_alternate_2"], identity?.metahub(),
        )
        for (url in known) {
            if (url.isBlank() || !tried.add(url)) continue
            result = tryImage(url)
            if (result !is ErrorResult) return result
        }
        if (identity == null) return result

        val candidates = withTimeoutOrNull(6_500) { resolve(identity) }.orEmpty()
        for (url in candidates.take(4)) {
            if (!tried.add(url)) continue
            result = tryImage(url)
            if (result !is ErrorResult) return result
        }"""
new = """        val known = listOfNotNull(
            extras[FALLBACK_URL_KEY], extras["pcore_poster_alternate_0"],
            extras["pcore_poster_alternate_1"], identity?.metahub(),
            extras["pcore_poster_alternate_2"]
        )
        suspend fun recover(urls: List<String>, limit: Long): ImageResult? {
            for (url in urls) {
                if (url.isBlank() || !tried.add(url)) continue
                val next = withTimeoutOrNull(limit) { tryImage(url) } ?: continue
                if (next !is ErrorResult) return next
                result = next
            }
            return null
        }
        withTimeoutOrNull(1_650L) { recover(known, 950L) }?.let { return it }
        if (identity == null) return result
        val candidates = withTimeoutOrNull(2_000L) { resolve(identity) }.orEmpty()
        withTimeoutOrNull(1_800L) { recover(candidates, 1_150L) }?.let { return it }"""
# Bound the primary only for posters with a recovery route. Do not affect
# avatars, local resources, full-resolution backdrops or other requests.
replace_once(fallback, "        var result = chain.proceed()", """        val hasBackup = identity != null || extras[FALLBACK_URL_KEY] != null ||
            extras["pcore_poster_alternate_0"] != null
        if (!hasBackup) return chain.proceed()
        var result: ImageResult = withTimeoutOrNull(2_200L) { chain.proceed() }
            ?: ErrorResult(image = null, request = request, throwable = IllegalStateException("Poster deadline"))""")
replace_once(fallback, old, new)


if variant == "tv":
    home_vm = root / "app/src/main/java/com/nuvio/tv/ui/screens/home/HomeViewModel.kt"
    replace_once(
        home_vm,
        "private const val MAX_CATALOG_LOAD_CONCURRENCY = 2",
        "private val MAX_CATALOG_LOAD_CONCURRENCY = if (com.nuvio.tv.ui.screens.settings.MemoryBudget.isLowRamTier) 2 else 3",
    )
    replace_once(
        home_vm,
        """    internal val catalogLoadSemaphore = Semaphore(MAX_CATALOG_LOAD_CONCURRENCY)""",
        """    internal val catalogLoadSemaphore = Semaphore(MAX_CATALOG_LOAD_CONCURRENCY)
    internal val catalogPageLoadTokens = ConcurrentHashMap<String, Any>()""",
    )
    modern_rows = root / "app/src/main/java/com/nuvio/tv/ui/screens/home/ModernHomeRows.kt"
    replace_once(
        modern_rows,
        "private const val POSTER_PREFETCH_DISTANCE = 1",
        "private val POSTER_PREFETCH_DISTANCE = if (com.nuvio.tv.ui.screens.settings.MemoryBudget.isLowRamTier) 1 else 2",
    )


if variant == "tv":
    app = root / "app/src/main/java/com/nuvio/tv/NuvioApplication.kt"
    replace_once(app, ".bitmapFactoryMaxParallelism(4)", ".bitmapFactoryMaxParallelism(if (MemoryBudget.isLowRamTier) 2 else 4)")

    pipeline = root / "app/src/main/java/com/nuvio/tv/ui/screens/home/HomeViewModelCatalogPipeline.kt"
    replace_once(
        pipeline,
        """        delay(1_200)
        for (batch in ids.chunked(2)) {
            kotlinx.coroutines.coroutineScope {
                batch.map { (type, id) ->
                    async { withTimeoutOrNull(3_200) { source.loadTitleCast(type, id) } }
                }.forEach { it.await() }
            }
        }""",
        """        delay(1_600)
        val sampleLimiter = kotlinx.coroutines.sync.Semaphore(if (com.nuvio.tv.ui.screens.settings.MemoryBudget.isLowRamTier) 1 else 2)
        kotlinx.coroutines.coroutineScope {
            ids.map { (type, id) ->
                async {
                    sampleLimiter.withPermit {
                        withTimeoutOrNull(2_800) {
                            try {
                                source.loadTitleCast(type, id)
                            } catch (cancelled: kotlinx.coroutines.CancellationException) {
                                throw cancelled
                            } catch (_: Exception) {
                                null
                            }
                        }
                    }
                }
            }.forEach { it.await() }
        }"""
    )

    old_pagination = """internal fun HomeViewModel.loadMoreCatalogItemsPipeline(catalogId: String, addonId: String, type: String) {
    val key = catalogKey(addonId = addonId, type = type, catalogId = catalogId)
    val currentRow = readCatalogRow(key)

    if (currentRow == null) {
        return
    }

    if (currentRow.isLoading || !currentRow.hasMore) {
        return
    }
    if (key in _loadingCatalogs.value) {
        return
    }

    updateCatalogRow(key) { it.copy(isLoading = true) }
    _loadingCatalogs.update { it + key }

    viewModelScope.launch {
        val addon = addonsCache.find { it.id == addonId }
        if (addon == null) {
            return@launch
        }

        val nextSkip = currentRow.nextCatalogSkip()
        catalogRepository.getCatalog(
            addonBaseUrl = addon.baseUrl,
            addonId = addon.id,
            addonName = addon.displayName,
            catalogId = catalogId,
            catalogName = currentRow.catalogName,
            type = currentRow.apiType,
            skip = nextSkip,
            skipStep = currentRow.skipStep,
            supportsSkip = currentRow.supportsSkip
        ).collect { result ->
            when (result) {
                is NetworkResult.Success -> {
                    updateCatalogRow(key) { latestRow ->
                        val mergedRow = latestRow.mergeCatalogPage(result.data)
                        mergedRow
                    }
                    _loadingCatalogs.update { it - key }
                    scheduleUpdateCatalogRows()
                    onCatalogRowItemsChanged(key)
                }
                is NetworkResult.Error -> {
                    updateCatalogRow(key) { it.copy(isLoading = false) }
                    _loadingCatalogs.update { it - key }
                    scheduleUpdateCatalogRows()
                }
                NetworkResult.Loading -> { }
            }
        }
    }
}"""
    new_pagination = """internal fun HomeViewModel.loadMoreCatalogItemsPipeline(catalogId: String, addonId: String, type: String) {
    val key = catalogKey(addonId = addonId, type = type, catalogId = catalogId)
    val currentRow = readCatalogRow(key) ?: return
    if (currentRow.isLoading || !currentRow.hasMore || key in _loadingCatalogs.value) return

    val generation = catalogLoadGeneration
    val requestToken = Any()
    catalogPageLoadTokens[key] = requestToken
    updateCatalogRow(key) { it.copy(isLoading = true) }
    _loadingCatalogs.update { it + key }

    viewModelScope.launch {
        try {
            catalogLoadSemaphore.withPermit {
                if (generation != catalogLoadGeneration) return@withPermit
                val rowToLoad = readCatalogRow(key) ?: return@withPermit
                if (!rowToLoad.hasMore) return@withPermit
                val addon = addonsCache.find { it.id == addonId } ?: return@withPermit
                withTimeoutOrNull(12_000L) {
                    catalogRepository.getCatalog(
                        addonBaseUrl = addon.baseUrl,
                        addonId = addon.id,
                        addonName = addon.displayName,
                        catalogId = catalogId,
                        catalogName = rowToLoad.catalogName,
                        type = rowToLoad.apiType,
                        skip = rowToLoad.nextCatalogSkip(),
                        skipStep = rowToLoad.skipStep,
                        supportsSkip = rowToLoad.supportsSkip
                    ).collect { result ->
                        if (generation != catalogLoadGeneration) return@collect
                        when (result) {
                            is NetworkResult.Success -> {
                                updateCatalogRow(key) { latestRow -> latestRow.mergeCatalogPage(result.data) }
                                scheduleUpdateCatalogRows()
                                onCatalogRowItemsChanged(key)
                            }
                            is NetworkResult.Error -> {
                                Log.w(HomeViewModel.TAG, "Failed to load next catalog page")
                            }
                            NetworkResult.Loading -> Unit
                        }
                    }
                }
            }
        } finally {
            if (catalogPageLoadTokens.remove(key, requestToken)) {
                if (generation == catalogLoadGeneration) {
                    _loadingCatalogs.update { it - key }
                    updateCatalogRow(key) { row ->
                        if (row.isLoading) row.copy(isLoading = false) else row
                    }
                    scheduleUpdateCatalogRows()
                }
            }
        }
    }
}"""
    replace_once(pipeline, old_pagination, new_pagination)

    details = root / "app/src/main/java/com/nuvio/tv/ui/screens/detail/MetaDetailsViewModel.kt"
    helper_anchor = "    private fun loadMoreLikeThisAsync(meta: Meta) {"
    helper = """    private suspend fun <T> loadRelatedWithBudget(
        meta: Meta,
        provider: String,
        timeoutMs: Long,
        request: suspend () -> T
    ): T? {
        return try {
            withTimeoutOrNull(timeoutMs) { request() }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            Log.w(TAG, "Failed to load " + provider + " recommendations for " + meta.id + ": " + error.message)
            null
        }
    }

"""
    replace_once(details, helper_anchor, helper + helper_anchor)
    replace_once(
        details,
        """                    runCatching {
                        traktRelatedService.getRelated(
                            meta = meta,
                            fallbackItemId = itemId,
                            fallbackItemType = itemType
                        )
                    }.getOrElse {
                        Log.w(TAG, "Failed to load Trakt related titles for @@{meta.id}: @@{it.message}")
                        emptyList()
                    }""".replace("@@", chr(36)),
        """                    loadRelatedWithBudget(meta, "Trakt", 4_500L) {
                        traktRelatedService.getRelated(
                            meta = meta,
                            fallbackItemId = itemId,
                            fallbackItemType = itemType
                        )
                    }.orEmpty()"""
    )
    replace_once(
        details,
        """                    runCatching {
                        simklRelatedService.getRelated(
                            meta = meta,
                            fallbackItemId = itemId,
                            fallbackItemType = itemType
                        )
                    }.getOrElse {
                        Log.w(TAG, "Failed to load Simkl related titles for @@{meta.id}: @@{it.message}")
                        emptyList()
                    }""".replace("@@", chr(36)),
        """                    loadRelatedWithBudget(meta, "Simkl", 4_500L) {
                        simklRelatedService.getRelated(
                            meta = meta,
                            fallbackItemId = itemId,
                            fallbackItemType = itemType
                        )
                    }.orEmpty()"""
    )
    replace_once(
        details,
        """                    val tmdbId = tmdbService.ensureTmdbId(meta.id, tmdbLookupType, fallbackImdbId = meta.imdbId)
                        ?: tmdbService.ensureTmdbId(itemId, itemType, fallbackImdbId = meta.imdbId)""",
        """                    val tmdbId = withTimeoutOrNull(2_500L) {
                        tmdbService.ensureTmdbId(meta.id, tmdbLookupType, fallbackImdbId = meta.imdbId)
                    } ?: withTimeoutOrNull(1_800L) {
                        tmdbService.ensureTmdbId(itemId, itemType, fallbackImdbId = meta.imdbId)
                    }"""
    )
    replace_once(
        details,
        """                    runCatching {
                        tmdbMetadataService.fetchMoreLikeThis(
                            tmdbId = tmdbId,
                            contentType = tmdbContentType,
                            language = settings.language
                        )
                    }.getOrElse {
                        Log.w(TAG, "Failed to load More like this for @@{meta.id}: @@{it.message}")
                        emptyList()
                    }""".replace("@@", chr(36)),
        """                    loadRelatedWithBudget(meta, "TMDB", 4_500L) {
                        tmdbMetadataService.fetchMoreLikeThis(
                            tmdbId = tmdbId,
                            contentType = tmdbContentType,
                            language = settings.language
                        )
                    }.orEmpty()"""
    )
    replace_once(
        details,
        """                if (state.meta == null || state.meta.id == meta.id) {""",
        """                if (state.meta?.let { it.id == meta.id && it.apiType == meta.apiType } == true) {"""
    )


if variant == "tv":
    # Do not make ExoPlayer wait for the full AFR network-probe deadline.
    # Keep AFR alive in the background so frame-rate matching is still applied
    # when detection completes, but cap its contribution to startup latency.
    afr_preflight = root / "app/src/main/java/com/nuvio/tv/ui/screens/player/PlayerRuntimeControllerAfrPreflight.kt"
    replace_once(
        afr_preflight,
        "internal const val AFR_PREFLIGHT_TOTAL_TIMEOUT_MS = 18_000L",
        """internal const val AFR_PREFLIGHT_TOTAL_TIMEOUT_MS = 18_000L
internal const val AFR_PREFLIGHT_EXOPLAYER_STARTUP_WAIT_MS = 240L"""
    )


    afr_policy_test = root / "app/src/test/java/com/nuvio/tv/ui/screens/player/AfrPreflightPolicyTest.kt"
    replace_once(
        afr_policy_test,
        "        assertEquals(18_000L, AFR_PREFLIGHT_TOTAL_TIMEOUT_MS)",
        """        assertEquals(18_000L, AFR_PREFLIGHT_TOTAL_TIMEOUT_MS)
        assertEquals(240L, AFR_PREFLIGHT_EXOPLAYER_STARTUP_WAIT_MS)
        assertTrue(AFR_PREFLIGHT_EXOPLAYER_STARTUP_WAIT_MS < AFR_PREFLIGHT_TOTAL_TIMEOUT_MS)"""
    )

    initialization = root / "app/src/main/java/com/nuvio/tv/ui/screens/player/PlayerRuntimeControllerInitialization.kt"
    replace_once(
        initialization,
        """            val afrJob = async {
                runAfrPreflightIfEnabled(
                    url = url,
                    headers = headers,
                    frameRateMatchingMode = playerSettings.frameRateMatchingMode,
                    resolutionMatchingEnabled = playerSettings.resolutionMatchingEnabled,
                    mimeType = currentStreamMimeType,
                    preflightToken = afrPreflightToken
                )
            }""",
        """            val afrJob = async {
                try {
                    runAfrPreflightIfEnabled(
                        url = url,
                        headers = headers,
                        frameRateMatchingMode = playerSettings.frameRateMatchingMode,
                        resolutionMatchingEnabled = playerSettings.resolutionMatchingEnabled,
                        mimeType = currentStreamMimeType,
                        preflightToken = afrPreflightToken
                    )
                } catch (cancelled: kotlinx.coroutines.CancellationException) {
                    throw cancelled
                } catch (error: Exception) {
                    Log.w(PlayerRuntimeController.TAG, "AFR background preflight failed: " + error.message)
                }
            }"""
    )
    replace_once(
        initialization,
        """            val awaitedAfr = withTimeoutOrNull(AFR_PREFLIGHT_TOTAL_TIMEOUT_MS) {
                afrJob.await()
            }
            if (awaitedAfr == null) {
                Log.w(PlayerRuntimeController.TAG, "AFR preflight await timed out in ExoPlayer branch; cancelling afrJob")
                afrJob.cancel()
            }""",
        """            val afrReadyForStartup = withTimeoutOrNull(AFR_PREFLIGHT_EXOPLAYER_STARTUP_WAIT_MS) {
                afrJob.join()
                true
            } ?: false
            if (!afrReadyForStartup) {
                Log.i(PlayerRuntimeController.TAG, "Starting ExoPlayer while AFR preflight continues in background")
            }"""
    )

    # Switching to another HTTP source reuses an existing ExoPlayer. Start the
    # media source immediately and run AFR against a token-bound background job.
    streams = root / "app/src/main/java/com/nuvio/tv/ui/screens/player/PlayerRuntimeControllerStreams.kt"
    replace_once(
        streams,
        """    val playbackUrl = currentStreamUrl
    val playbackHeaders = currentHeaders
    persistSelectedStreamForReuse(stream = stream, url = playbackUrl, headers = playbackHeaders)""",
        """    val playbackUrl = currentStreamUrl
    val playbackHeaders = currentHeaders
    val afrPreflightToken = afrPreflightGate.token()
    persistSelectedStreamForReuse(stream = stream, url = playbackUrl, headers = playbackHeaders)"""
    )
    replace_once(
        streams,
        """                val playerSettings = playerSettingsDataStore.playerSettings.first()
                runAfrPreflightIfEnabled(
                    url = playbackUrl,
                    headers = playbackHeaders,
                    frameRateMatchingMode = playerSettings.frameRateMatchingMode,
                    resolutionMatchingEnabled = playerSettings.resolutionMatchingEnabled,
                    mimeType = currentStreamMimeType
                )
                player.setMediaSource(""",
        """                scope.launch {
                    try {
                        val playerSettings = playerSettingsDataStore.playerSettings.first()
                        runAfrPreflightIfEnabled(
                            url = playbackUrl,
                            headers = playbackHeaders,
                            frameRateMatchingMode = playerSettings.frameRateMatchingMode,
                            resolutionMatchingEnabled = playerSettings.resolutionMatchingEnabled,
                            mimeType = currentStreamMimeType,
                            preflightToken = afrPreflightToken
                        )
                    } catch (cancelled: kotlinx.coroutines.CancellationException) {
                        throw cancelled
                    } catch (error: Exception) {
                        Log.w(PlayerRuntimeController.TAG, "AFR preflight failed during source switch: " + error.message)
                    }
                }
                player.setMediaSource("""
    )

print(f"{variant}: bounded serial poster fallback; " +
      ("adaptive image cache and low-RAM request limits applied" if variant == "mobile" else "existing TV cache policy preserved"))

# Replace the complete query plan after the archive-specific migrators.
capsule = root / ("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if variant == "mobile"
                  else "app/src/main/java/com/nuvio/capsule")
p = capsule / "CapsuleSources.kt"
s = p.read_text()
a = s.index("        val words = searchWords(query)", s.index("private suspend fun unifiedTitleSearch("))
b = s.index("        val publicTitles=async {", a)
s = s[:a] + """        // Use structured children. Cancelling a query cancels every request,
        // including those waiting for a network permit.
        val clean = query.trim().take(180)
        val words = searchWords(clean)
        val keywords = SearchQueryPlanner.keywords(clean)
        val key = type to clean.lowercase().replace('ё', 'е')
        titleSearchCache.get(key)?.takeIf { android.os.SystemClock.elapsedRealtime() - it.time < 90_000L }
            ?.let { return@supervisorScope it.items }

        fun exact(item: AnimeDto): Boolean =
            listOfNotNull(item.name, item.originalName, item.originalTitle).any { title ->
                val tokens = searchWords(title)
                tokens.isNotEmpty() && (tokens == words || tokens == keywords)
            }
        suspend fun lookup(term: String, provider: Int): List<AnimeDto> =
            searchLimiter.withPermit {
                if (provider == 0) optional { cub.search(type, term, 1) }.orEmpty()
                else titleHits(type, tmdb("search/$type", mapOf("query" to term))?.rows("results").orEmpty())
            }
        val directRequests = async {
            PcoreCompletionRace.collectUntilDeadline(
                listOf(0, 1), 3_300L, 2,
                grace = { rows: List<AnimeDto> -> if (rows.any(::exact)) 140L else null }
            ) { provider -> lookup(clean, provider) }
        }
""" + s[b:]
a = s.index("        val directCub = async {", a)
b = s.index("        val genres = mapOf(", a)
s = s[:a] + s[b:]
s = s.replace("        val keywords = SearchQueryPlanner.keywords(query)\n        val genre =", "        val genre =", 1)
a = s.index("        val direct = mergeTitleHits(directCub.await() + directTmdb.await())")
b = s.index("        val verified = if (type ==", a)
s = s[:a] + """        val direct = mergeTitleHits(directRequests.await())
        val fullMatch = direct.any(::exact)
        val local = localCharacterHits(type, keywords)
        suspend fun finish(job: kotlinx.coroutines.Deferred<List<AnimeDto>>, budget: Long): List<AnimeDto> {
            if (job.isCompleted) return optional { job.await() }.orEmpty()
            val rows = withTimeoutOrNull(budget) { optional { job.await() } }
            if (rows == null) job.cancel()
            return rows.orEmpty()
        }
        if (fullMatch) {
            publicTitles.cancel()
            if (genre == null) personOrGenre.cancel()
        }
        val people = when {
            genre != null -> finish(personOrGenre, 3_000L)
            fullMatch -> emptyList()
            direct.isNotEmpty() -> finish(personOrGenre, 380L)
            else -> finish(personOrGenre, 1_600L)
        }
        val extended = mergeTitleHits(people + local)
        val fallback = if (!fullMatch && keywords.isNotEmpty() && extended.isEmpty()) {
            val variants = (PcoreTitleQuery.variants(clean,keywords) + SearchQueryPlanner.variants(clean))
                .filterNot { it.equals(clean, ignoreCase = true) }.distinct().take(4)
            val inputs = variants.flatMap { listOf(it to 0, it to 1) }
            PcoreCompletionRace.collectUntilDeadline(
                inputs, if (direct.isEmpty()) 2_200L else 550L, 4,
                grace = { rows: List<AnimeDto> -> if (rows.any(::exact)) 100L else null }
            ) { (term, provider) -> withTimeoutOrNull(1_100L) { lookup(term, provider) }.orEmpty() }
                .filter { hit ->
                    val names = searchWords(listOfNotNull(hit.name,hit.originalName,hit.originalTitle).joinToString(" "))
                    keywords.count { token -> names.any { it == token || token.length >= 4 && it.startsWith(token) } } >=
                        (keywords.size-1).coerceAtLeast(1)
                }
        } else emptyList()
        val keywordTitles = if (direct.isEmpty() && extended.isEmpty() && fallback.isEmpty()) {
            withTimeoutOrNull(1_350L) {
                searchLimiter.withPermit { optional { characterKeywordHits(type, keywords) } }
            }.orEmpty()
        } else emptyList()
        val publicMatches = if (fullMatch) emptyList()
            else finish(publicTitles, if (direct.isEmpty() && fallback.isEmpty()) 1_500L else 120L)
""" + s[b:]
s = s.replace("verified + direct + extended + fallback + publicMatches",
              "verified + direct + extended + fallback + keywordTitles + publicMatches")
s = s.replace("if (knownTmdb == null) 3_500 else 650", "if (knownTmdb == null) 3_500 else 220")
# The interceptor has a total lookup budget. Each underlying provider
# needs its own shorter timeout so a single slow provider cannot erase hits.
a = s.index("private suspend fun findPosterAlternatives(")
b = s.index("private suspend fun details(", a)
s = s[:a] + s[a:b].replace("2_900", "1_500").replace("3_200", "1_500").replace("2_700", "1_500") + s[b:]
p.write_text(s)
if variant == "tv":
    replace_once(root / "app/src/main/java/com/nuvio/tv/ui/screens/search/SearchViewModel.kt",
                 "const val LIVE_SEARCH_DEBOUNCE_MS = 350L", "const val LIVE_SEARCH_DEBOUNCE_MS = 240L")
else:
    replace_once(root / "composeApp/src/commonMain/kotlin/com/nuvio/app/features/search/SearchScreen.kt",
                 "delay(350)", "delay(240)")

if variant == "tv":
    # Track the actual active/scrolling values. Stable function references in
    # LaunchedEffect used to leave the old row fetching after focus moved.
    s = modern_rows.read_text()
    a = s.index("        val rowItemCount = row.items.list.size")
    b = s.index("        val layoutDirection = LocalLayoutDirection.current", a)
    block = s[a:b].replace("            isActiveRow,\n            isVerticalRowsScrollingState,",
        """            isActiveRow(),
            isVerticalRowsScrollingState.value,
            useLandscapePosters,
            alwaysShowLandscapeClearlogo,""")
    a1 = block.index("            fun imageUrlAndKey(")
    b1 = block.index("                    is ModernPayload.ContinueWatching ->", a1)
    block = block[:a1] + """            fun imageUrlAndKey(item: ModernCarouselItem, widthPx: Int, heightPx: Int): Pair<String, String>? {
                return when (val payload = item.payload) {
                    is ModernPayload.Catalog, is ModernPayload.CollectionFolder -> {
                        val model = if (payload is ModernPayload.Catalog && useLandscapePosters) {
                            val backdrop = item.heroPreview.frozenBackdropUrl?.takeUnless { it.isPlaceholder() }
                                ?: item.heroPreview.backdrop
                            item.metaPreview?.landscapePoster?.takeUnless { alwaysShowLandscapeClearlogo }
                                ?: backdrop ?: item.heroPreview.poster
                        } else item.imageUrl ?: item.heroPreview.poster ?: item.heroPreview.backdrop
                        val url = model?.takeUnless { it.isPlaceholder() } ?: return null
                        // Only warm the first revision. A later revalidation
                        // must invalidate this entry just as it does on screen.
                        url to "${url}_${widthPx}x${heightPx}_v0"
                    }
""" + block[b1:]
    block = block.replace("imageUrlAndKey(item) ?: return","imageUrlAndKey(item, widthPx, heightPx) ?: return")
    a1 = block.index("            // Prefetch initial visible")
    b1 = block.index("                    val currentItems =",a1)
    block = block[:a1] + """            // Visible items already have an active Coil request.
            snapshotFlow {
                if (isRowScrollingState.value) null
                else rowListState.layoutInfo.visibleItemsInfo.lastOrNull()?.index
            }
                .distinctUntilChanged()
                .collectLatest { lastVisibleIndex ->
                    if (lastVisibleIndex == null) return@collectLatest
                    delay(65)
                    if (!isActiveRow() || isVerticalRowsScrollingState.value) return@collectLatest
""" + block[b1:]
    if "isActiveRow()," not in block or "imageUrlAndKey(item) ?: return" in block:
        raise RuntimeError("Unexpected prefetch implementation")
    modern_rows.write_text(s[:a]+block+s[b:])
