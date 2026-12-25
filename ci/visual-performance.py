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
            extras[FALLBACK_URL_KEY], extras["pcore_poster_alternate_0"], identity?.metahub(),
            extras["pcore_poster_alternate_1"], extras["pcore_poster_alternate_2"],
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
            extras["pcore_poster_alternate_2"],
        ).distinct()
        for (url in known.take(3)) {
            if (url.isBlank() || !tried.add(url)) continue
            result = withTimeoutOrNull(1_000) { tryImage(url) } ?: result
            if (result !is ErrorResult) return result
        }
        if (identity == null) return result

        // Resolve only after direct artwork sources fail, with a strict budget.
        val candidates = withTimeoutOrNull(1_500) { resolve(identity) }.orEmpty()
        for (url in candidates.take(2)) {
            if (!tried.add(url)) continue
            result = withTimeoutOrNull(1_500) { tryImage(url) } ?: result
            if (result !is ErrorResult) return result
        }"""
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
        "    internal val catalogLoadSemaphore = Semaphore(MAX_CATALOG_LOAD_CONCURRENCY)",
        "    internal val catalogLoadSemaphore = Semaphore(MAX_CATALOG_LOAD_CONCURRENCY)\\n    internal val catalogPageLoadGenerations = ConcurrentHashMap<String, Long>()",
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
        """        delay(500)
        val sampleLimiter = kotlinx.coroutines.sync.Semaphore(if (com.nuvio.tv.ui.screens.settings.MemoryBudget.isLowRamTier) 2 else 4)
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
    catalogPageLoadGenerations[key] = generation
    updateCatalogRow(key) { it.copy(isLoading = true) }
    _loadingCatalogs.update { it + key }

    viewModelScope.launch {
        try {
            catalogLoadSemaphore.withPermit {
                if (generation != catalogLoadGeneration) return@withPermit
                val rowToLoad = readCatalogRow(key) ?: return@withPermit
                if (!rowToLoad.hasMore) return@withPermit
                val addon = addonsCache.find { it.id == addonId } ?: return@withPermit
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
                            Log.w(HomeViewModel.TAG, "Failed to load next catalog page: " + result)
                        }
                        NetworkResult.Loading -> Unit
                    }
                }
            }
        } finally {
            if (catalogPageLoadGenerations.remove(key, generation)) {
                _loadingCatalogs.update { it - key }
                if (generation == catalogLoadGeneration) {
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

    # Exceptional or empty initial catalog flows must not strand the global
    # pending count or leave skeleton rows on screen indefinitely.
    replace_once(
        pipeline,
        """        var hasCountedCompletion = False
        catalogLoadSemaphore.withPermit {""".replace("False", "false"),
        """        var hasCountedCompletion = false
        try {
        catalogLoadSemaphore.withPermit {"""
    )
    replace_once(
        pipeline,
        """        }
    }
    registerCatalogLoadJob(loadJob)""",
        """        } catch (cancelled: kotlinx.coroutines.CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            Log.w(HomeViewModel.TAG, "Home catalog request failed addonId=" + addon.id +
                " catalogId=" + catalog.id + ": " + error.message)
        } finally {
            if (!hasCountedCompletion && generation == catalogLoadGeneration) {
                pendingCatalogLoads = (pendingCatalogLoads - 1).coerceAtLeast(0)
                val failedKey = catalogKey(addonId = addon.id, type = catalog.apiType, catalogId = catalog.id)
                synchronized(catalogStateLock) {
                    placeholderDescriptors.removeAll { it.catalogKey == failedKey }
                }
                if (pendingCatalogLoads == 0) catalogsLoadInProgress = false
                scheduleUpdateCatalogRows()
            }
        }
    }
    registerCatalogLoadJob(loadJob)"""
    )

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

print(f"{variant}: bounded serial poster fallback; " +
      ("adaptive image cache and low-RAM request limits applied" if variant == "mobile" else "existing TV cache policy preserved"))
