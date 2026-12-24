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
            extras[FALLBACK_URL_KEY], identity?.metahub(),
            extras["pcore_poster_alternate_0"], extras["pcore_poster_alternate_1"],
            extras["pcore_poster_alternate_2"],
        ).distinct()
        for (url in known.take(2)) {
            if (url.isBlank() || !tried.add(url)) continue
            result = withTimeoutOrNull(1_500) { tryImage(url) } ?: result
            if (result !is ErrorResult) return result
        }
        if (identity == null) return result

        // Resolve only after direct artwork sources fail, with a strict budget.
        val candidates = withTimeoutOrNull(1_800) { resolve(identity) }.orEmpty()
        for (url in candidates.take(1)) {
            if (!tried.add(url)) continue
            result = withTimeoutOrNull(1_500) { tryImage(url) } ?: result
            if (result !is ErrorResult) return result
        }"""
replace_once(fallback, old, new)


if variant == "mobile":
    home = root / "composeApp/src/commonMain/kotlin/com/nuvio/app/features/home/HomeRepository.kt"
    source = home.read_text(encoding="utf-8")
    replace_once(
        home,
        "import kotlinx.coroutines.awaitAll\n",
        "import kotlinx.coroutines.awaitAll\nimport kotlinx.coroutines.channels.Channel\nimport kotlinx.coroutines.sync.Semaphore\nimport kotlinx.coroutines.sync.withPermit\n",
    )
    old = """            var heroSourcesPublished = false
            var firstErrorMessage: String? = null
            var batchIndex = 0

            prioritizedRequests.chunked(HOME_CATALOG_FETCH_BATCH_SIZE).forEach { batch ->
                if (activeRequestKey != requestKey) return@launch
                val results = batch.map { request ->
                    async {
                        request to runCatching {
                            request.toSection(forceRefresh = force)
                        }
                    }
                }.awaitAll()

                if (activeRequestKey != requestKey) return@launch

                results.mapNotNull { (request, result) ->
                    result.getOrNull()?.let { section -> request.cacheKey to section }
                }.forEach { (cacheKey, section) ->
                    loadedSections[cacheKey] = section
                }
                if (firstErrorMessage == null) {
                    firstErrorMessage = results.firstNotNullOfOrNull { (_, result) ->
                        result.exceptionOrNull()?.message
                    }
                }
                batch.mapTo(attemptedKeys, HomeCatalogDefinition::cacheKey)
                val heroSourcesResolved = attemptedKeys.containsAll(heroSourceKeys)
                cachedSections = loadedSections.toMap()
                lastErrorMessage = firstErrorMessage
                if (
                    batchIndex == 0 ||
                    (batchIndex + 1) % HOME_CATALOG_PUBLISH_INTERVAL == 0 ||
                    (heroSourcesResolved && !heroSourcesPublished)
                ) {
                    publishCurrentState(
                        isLoading = true,
                        requestKey = requestKey,
                        heroSourcesResolved = heroSourcesResolved,
                    )
                    heroSourcesPublished = heroSourcesResolved
                }
                batchIndex++
            }"""
    new = """            var heroSourcesPublished = false
            var firstErrorMessage: String? = null
            var completedCount = 0
            val completions = Channel<Pair<HomeCatalogDefinition, Result<HomeCatalogSection>>>(Channel.UNLIMITED)
            val fetchSlots = Semaphore(HOME_CATALOG_FETCH_BATCH_SIZE)
            val workers = prioritizedRequests.map { request ->
                launch {
                    val result = try {
                        fetchSlots.withPermit {
                            Result.success(request.toSection(forceRefresh = force))
                        }
                    } catch (cancelled: CancellationException) {
                        throw cancelled
                    } catch (error: Exception) {
                        Result.failure(error)
                    }
                    completions.send(request to result)
                }
            }

            // Publish as soon as a catalog completes. A slow addon must not hold
            // already-loaded rows behind awaitAll() for its whole batch.
            repeat(prioritizedRequests.size) {
                if (activeRequestKey != requestKey) {
                    workers.forEach { it.cancel() }
                    completions.close()
                    return@launch
                }
                val (request, result) = completions.receive()
                result.getOrNull()?.let { section ->
                    loadedSections[request.cacheKey] = section
                }
                if (firstErrorMessage == null) firstErrorMessage = result.exceptionOrNull()?.message
                attemptedKeys += request.cacheKey
                val heroSourcesResolved = attemptedKeys.containsAll(heroSourceKeys)
                cachedSections = loadedSections.toMap()
                lastErrorMessage = firstErrorMessage
                if (
                    completedCount == 0 ||
                    (completedCount + 1) % HOME_CATALOG_PUBLISH_INTERVAL == 0 ||
                    (heroSourcesResolved && !heroSourcesPublished)
                ) {
                    publishCurrentState(
                        isLoading = true,
                        requestKey = requestKey,
                        heroSourcesResolved = heroSourcesResolved,
                    )
                    heroSourcesPublished = heroSourcesResolved
                }
                completedCount++
            }
            completions.close()"""
    replace_once(home, old, new)


print(f"{variant}: bounded serial poster fallback; " +
      ("adaptive image cache and low-RAM request limits applied" if variant == "mobile" else "existing TV cache policy preserved"))
