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
    old = "                                        callTimeout(10, java.util.concurrent.TimeUnit.SECONDS)"
    new = "                                        callTimeout(8, java.util.concurrent.TimeUnit.SECONDS)"
    if source.count(old) != 1:
        raise SystemExit(f"{app}: image call timeout anchor mismatch")
    source = source.replace(old, new, 1)
    app.write_text(source, encoding="utf-8")

    search = root / "composeApp/src/commonMain/kotlin/com/nuvio/app/features/search/SearchRepository.kt"
    replace_once(
        search,
        "import kotlinx.coroutines.launch\n",
        "import kotlinx.coroutines.launch\nimport kotlinx.coroutines.sync.Semaphore\nimport kotlinx.coroutines.sync.withPermit\n",
    )
    replace_once(
        search,
        """            val resultChannel = Channel<IndexedSearchResult>(Channel.UNLIMITED)
            val jobs = loaders.mapIndexed""",
        """            val resultChannel = Channel<IndexedSearchResult>(Channel.UNLIMITED)
            val searchLimiter = Semaphore(4)
            val jobs = loaders.mapIndexed""",
    )
    replace_once(
        search,
        """                launch {
                    runCatching { load() }
                        .fold(""",
        """                launch {
                    val outcome = searchLimiter.withPermit { runCatching { load() } }
                    outcome.fold("""
    )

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
