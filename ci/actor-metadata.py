from pathlib import Path
import sys
root = Path(sys.argv[1])
kind = sys.argv[2]
assert kind in ("mobile", "tv")
mobile = kind == "mobile"
base = root / ("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
common = root / "composeApp/src/commonMain/kotlin/com/nuvio/app"
tv = root / "app/src/main/java/com/nuvio/tv"

def replace(path, old, new):
    s = path.read_text(encoding="utf-8")
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{path}: expected one anchor, found {n}: {old[:110]!r}")
    path.write_text(s.replace(old, new, 1), encoding="utf-8")

p = base / "CapsuleSources.kt"
# Keep trusted source identity separate from presentation metadata.
replace(p, '    private suspend fun metadata(type: String, id: String): JsonObject? = supervisorScope {',
'''    private suspend fun exactCreditEntity(type: String, id: String): JsonObject? {
        val imdb = knownImdbId(type, id)
        val numeric = cachedTitleId(type, id)
        return withTimeoutOrNull(2_000) {
            optional { wikimedia.wikidataTitle(type, imdb, numeric) }
        }?.also { entity ->
            val linkedImdb = entity.titleClaims("P345").singleOrNull()?.takeIf(IMDB_TITLE::matches)
            if (numeric != null && linkedImdb != null) rememberId(type, numeric, linkedImdb)
        }
    }

    private val creditRequests = Semaphore(2)
    private data class CachedCredit(val value: CreditDecoration, val expiresAt: Long)
    private val creditPresentations = android.util.LruCache<Triple<String, String, String>, CachedCredit>(384)
    private val creditLocks = Array(16) { kotlinx.coroutines.sync.Mutex() }

    private suspend fun decorateCredit(type: String, id: String, imdb: String?, name: String, poster: String?): CreditDecoration {
        val original = CreditDecoration(name, poster, imdb)
        val needsPoster = poster.isNullOrBlank() || poster.startsWith("https://images.metahub.space/")
        if (!needsPoster && name.hasRussianLetters()) return original
        val key = Triple(type, id, name)
        return creditLocks[Math.floorMod(key.hashCode(), creditLocks.size)].withLock {
            creditPresentations.get(key)?.takeIf { it.expiresAt > System.currentTimeMillis() }?.let {
                return@withLock it.value.copy(
                    name = preferRussianText(name, it.value.name) ?: name,
                    poster = if (needsPoster) it.value.poster ?: poster else poster,
                    imdbId = imdb ?: it.value.imdbId,
                )
            }
            val result = creditRequests.withPermit {
                withTimeoutOrNull(4_800) {
                    val numeric = cachedTitleId(type, id)
                    val regional = numeric?.let { withTimeoutOrNull(1_850) { cub.findRegional(tmdbType(type), it, name) } }
                    val regionalName = preferRussianText(name, regional?.name) ?: name
                    val entity = if (!regionalName.hasRussianLetters() || (imdb == null && needsPoster)) {
                        exactCreditEntity(type, id)
                    } else null
                    val linkedImdb = imdb?.takeIf(IMDB_TITLE::matches)
                        ?: regional?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)
                        ?: entity?.titleClaims("P345")?.singleOrNull()?.takeIf(IMDB_TITLE::matches)
                        ?: knownImdbId(type, id)
                    val localized = preferRussianText(regionalName, entity?.obj("labels")?.obj("ru")?.str("value")) ?: regionalName
                    val image = if (needsPoster) TmdbImages.url("w342", regional?.posterPath)
                        ?: poster?.takeIf(String::isNotBlank) ?: metahubPoster(linkedImdb) else poster
                    rememberCredit(type, id, linkedImdb, localized)
                    CreditDecoration(localized, image, linkedImdb)
                } ?: original
            }
            creditPresentations.put(key, CachedCredit(result, System.currentTimeMillis() + if (result == original) 90_000L else 1_800_000L))
            result
        }
    }

    private suspend fun metadata(type: String, id: String): JsonObject? = supervisorScope {''')
replace(p, '            val imdb = requestedImdb ?: return@supervisorScope null',
'''            val entity = if (requestedImdb == null || creditHint(type, id)?.name?.hasRussianLetters() == false) {
                exactCreditEntity(type, id)
            } else null
            val imdb = requestedImdb ?: entity?.titleClaims("P345")?.singleOrNull()?.takeIf(IMDB_TITLE::matches)
                ?: return@supervisorScope null''')
replace(p, '            combined["id"] = JsonPrimitive(id)',
'''            combined["id"] = JsonPrimitive(id)
            combined["imdb_id"] = JsonPrimitive(imdb)
            val localized = preferRussianText(creditHint(type, id)?.name, entity?.obj("labels")?.obj("ru")?.str("value"))
            if (localized?.hasRussianLetters() == true) {
                combined["name"] = JsonPrimitive(preferRussianText(combined["name"]?.let { (it as? JsonPrimitive)?.content }, localized) ?: localized)
            }''')
replace(p, '''            ?: if (type == "series") withTimeoutOrNull(900) { wiki.imdbId(tmdbType(type), details) } else null''',
'''            ?: requestedImdb
            ?: exactCreditEntity(type, id)?.titleClaims("P345")?.singleOrNull()?.takeIf(IMDB_TITLE::matches)''')
replace(p, '''            if (imdb == null || (type == "movie" && details.name.isNotBlank() &&
                    details.overview.isNotBlank() && !details.posterPath.isNullOrBlank() &&''',
'''            if (imdb == null || (type == "movie" && details.name.hasRussianLetters() &&
                    details.overview.isNotBlank() && !details.posterPath.isNullOrBlank() &&''')
replace(p, '''        val localizedTitle = preferRussianText(details.name, preferRussianText(fallback.str("name"), backup.str("name")))''',
'''        val titleFromSources = preferRussianText(details.name, preferRussianText(fallback.str("name"), backup.str("name")))
        val localizedTitle = preferRussianText(titleFromSources, creditHint(type, id)?.name)''')
replace(p, '''        val imdb = identity.imdb
        val tmdbId = identity.id.removePrefix("tmdb:").toIntOrNull()
            ?: imdb?.let { synchronized(ids) { ids[identity.type to it] } }''',
'''        val imdb = identity.imdb ?: knownImdbId(identity.type, identity.id)
            ?: exactCreditEntity(identity.type, identity.id)?.titleClaims("P345")?.singleOrNull()?.takeIf(IMDB_TITLE::matches)
        val tmdbId = cachedTitleId(identity.type, identity.id)''')
replace(p, '''                val title = known?.name
                val fromCub = if (tmdbId != null && !title.isNullOrBlank() && known?.posterPath.isNullOrBlank()) {
                    cub.findRegional(kind, tmdbId, title)?.posterPath
                } else null
                listOfNotNull(TmdbImages.url("w342", fromCub), metahubPoster(imdb))''',
'''                val title = known?.name?.takeIf(String::isNotBlank) ?: creditHint(identity.type, identity.id)?.name
                val fromCub = if (tmdbId != null && !title.isNullOrBlank() && known?.posterPath.isNullOrBlank()) {
                    withTimeoutOrNull(1_600) { cub.findRegional(kind, tmdbId, title)?.posterPath }
                } else null
                val fromCinemeta = imdb?.let { key ->
                    withTimeoutOrNull(1_500) { Cinemeta.shared.metadata(identity.type, key)?.str("poster")?.takeIf(String::isNotBlank) }
                }
                listOfNotNull(TmdbImages.url("w342", fromCub), fromCinemeta, metahubPoster(imdb))''')
replace(p, '''        val cached = cub.summary(sourceType, numeric) ?: withContext(Dispatchers.IO) {''',
'''        var cached = cub.summary(sourceType, numeric) ?: withContext(Dispatchers.IO) {''')
replace(p, '''        if (tmdbKey.isBlank() || preferCached && cached != null) return cached''',
'''        val hint = creditHint(type, id)
        val lookupTitle = cached?.name?.takeIf(String::isNotBlank) ?: hint?.name
        if (!lookupTitle.isNullOrBlank() && (cached == null || cached.posterPath.isNullOrBlank() || !cached.name.hasRussianLetters())) {
            val regional = withTimeoutOrNull(1_850) { optional { cub.findRegional(sourceType, numeric, lookupTitle) } }
            if (regional != null) cached = cub.summary(sourceType, numeric) ?: regional
        }
        if (tmdbKey.isBlank() || preferCached && cached != null && hint == null) return cached''')
# The mutable cached local is never mutated after this point; safe calls below remain valid.
replace(p, '''            ?: synchronized(ids) { ids.entries.firstOrNull { it.key.first == type && it.value == numeric }?.key?.second }''',
'''            ?: synchronized(ids) { ids.entries.firstOrNull { it.key.first == type && it.value == numeric }?.key?.second }
            ?: creditHint(type, id)?.imdbId''')
replace(p, '''            ?: cub.idByImdb(tmdbType(type), id)''',
'''            ?: cub.idByImdb(tmdbType(type), id)
            ?: creditHint(type, id)?.tmdbId''')
replace(p, '''        @Volatile private var instance: CapsuleSources? = null''',
'''        @Volatile private var instance: CapsuleSources? = null
        private data class CreditHint(val tmdbId: Int?, val imdbId: String?, val name: String)
        private val creditHints = android.util.LruCache<Pair<String, String>, CreditHint>(768)
        internal fun rememberCredit(type: String, id: String, imdbId: String?, name: String) {
            if (type != "movie" && type != "series") return
            val numeric = id.takeIf { it.startsWith("tmdb:") }?.removePrefix("tmdb:")?.toIntOrNull()?.takeIf { it > 0 }
            val imdb = imdbId?.takeIf(IMDB_TITLE::matches) ?: id.takeIf(IMDB_TITLE::matches)
            val title = name.filterNot(Char::isISOControl).trim().take(250)
            if ((numeric == null && imdb == null) || title.isBlank()) return
            synchronized(creditHints) {
                val keys = listOfNotNull(numeric?.let { "tmdb:$it" }, imdb).map { type to it }
                val existing = keys.mapNotNull { creditHints.get(it) }
                if (existing.any { (numeric != null && it.tmdbId != null && it.tmdbId != numeric) ||
                            (imdb != null && it.imdbId != null && it.imdbId != imdb) }) return
                val merged = CreditHint(numeric ?: existing.firstNotNullOfOrNull { it.tmdbId },
                    imdb ?: existing.firstNotNullOfOrNull { it.imdbId },
                    preferRussianText(existing.firstOrNull()?.name, title) ?: title)
                listOfNotNull(merged.tmdbId?.let { "tmdb:$it" }, merged.imdbId).forEach {
                    creditHints.put(type to it, merged)
                }
            }
        }
        private fun creditHint(type: String, id: String): CreditHint? = synchronized(creditHints) {
            creditHints.get(type to id)
        }
        internal suspend fun enrichCredit(type: String, id: String, imdbId: String?, name: String, poster: String?): CreditDecoration {
            rememberCredit(type, id, imdbId, name)
            return instance?.decorateCredit(type, id, imdbId, name, poster) ?: CreditDecoration(name, poster, imdbId)
        }''')
replace(p, '''internal class CapsuleSources private constructor(context: Context, private val tmdbKey: String) {''',
'''internal data class CreditDecoration(val name: String, val poster: String?, val imdbId: String?)

internal class CapsuleSources private constructor(context: Context, private val tmdbKey: String) {''')
# Bounded catalogue enrichment, matched on type and exact TMDB identity.
p = base / "CubCatalog.kt"
imp = "com.nuvio.app.features.details" if mobile else "com.nuvio.tv.domain.model"
replace(p, "import " + imp + ".preferRussianText", "import " + imp + ".preferRussianText\nimport " + imp + ".hasRussianLetters")
replace(p, '''        val missing = items.filter { it.posterPath.isNullOrBlank() }''',
'''        val missing = items.filter { it.posterPath.isNullOrBlank() || !it.name.hasRussianLetters() }''')
replace(p, '''                        item.id to match.copy(
                            imdbId = match.imdbId ?: item.imdbId,
                            overview = match.overview?.takeIf(String::isNotBlank) ?: item.overview
                        )''',
'''                        (item.mediaType to item.id) to item.copy(
                            movieTitle = preferRussianText(item.movieTitle, match.movieTitle),
                            tvName = preferRussianText(item.tvName, match.tvName),
                            posterPath = item.posterPath?.takeIf(String::isNotBlank) ?: match.posterPath,
                            backdropPath = item.backdropPath?.takeIf(String::isNotBlank) ?: match.backdropPath,
                            imdbId = item.imdbId ?: match.imdbId,
                            overview = preferRussianText(item.overview, match.overview)
                        )''')
replace(p, '''        return items.map { matches[it.id] ?: it }''',
'''        return items.map { matches[it.mediaType to it.id] ?: it }''')
p = base / "CapsuleSources.kt"
if mobile:
    replace(p, '''        withContext(Dispatchers.IO) { rememberCatalog(type, items) }
        return jsonList("metas", items.map { item ->''',
'''        val decorated = withTimeoutOrNull(2_000) { cub.withRegionalArtwork(items) } ?: items
        withContext(Dispatchers.IO) { rememberCatalog(type, decorated) }
        return jsonList("metas", decorated.map { item ->''')
else:
    replace(p, '''        val payload = jsonList("metas", items.map { item ->''',
'''        val decorated = withTimeoutOrNull(2_000) { cub.withRegionalArtwork(items) } ?: items
        val payload = jsonList("metas", decorated.map { item ->''')
    replace(p, '''            rememberCatalog(type, items)
            if (skip != 0 || id == "cub-search")''',
'''            rememberCatalog(type, decorated)
            if (skip != 0 || id == "cub-search")''')
if mobile:
    p = common / "features/details/PublicPersonDetail.kt"
    with p.open("a", encoding="utf-8") as f:
        f.write("\ninternal expect fun registerPersonCredits(person: PersonDetail)\ninternal expect suspend fun enrichPersonCredit(item: com.nuvio.app.features.home.MetaPreview): com.nuvio.app.features.home.MetaPreview\n")
    p = root / "composeApp/src/iosMain/kotlin/com/nuvio/app/features/details/PublicPersonDetail.ios.kt"
    with p.open("a", encoding="utf-8") as f:
        f.write("\ninternal actual fun registerPersonCredits(person: PersonDetail) = Unit\ninternal actual suspend fun enrichPersonCredit(item: com.nuvio.app.features.home.MetaPreview) = item\n")
    p = root / "composeApp/src/androidMain/kotlin/com/nuvio/app/features/details/PublicPersonDetail.android.kt"
    with p.open("a", encoding="utf-8") as f:
        f.write('''
internal actual fun registerPersonCredits(person: PersonDetail) {
    person.filmography().values.flatten().forEach {
        com.nuvio.capsule.CapsuleSources.rememberCredit(it.type, it.id, it.imdbId, it.name)
    }
}
internal actual suspend fun enrichPersonCredit(item: MetaPreview): MetaPreview {
    val result = com.nuvio.capsule.CapsuleSources.enrichCredit(item.type, item.id, item.imdbId, item.name, item.poster)
    return item.copy(name = result.name, poster = result.poster, imdbId = result.imdbId ?: item.imdbId,
        rawPosterUrl = item.rawPosterUrl ?: item.poster?.takeIf { it != result.poster })
}
''')
    p = common / "DetailsDestinations.kt"
    replace(p, '''        preferCrew = route.preferCrew,
        onBack = onBack,
        onOpenMeta = rememberOpenMeta(navController),''',
'''        preferCrew = route.preferCrew,
        onBack = onBack,
        onOpenMeta = { preview ->
            val verifiedImdb = preview.imdbId?.takeIf { it.matches(Regex("tt[0-9]{5,12}")) }
            val canonicalId = preview.id.takeIf { it.matches(Regex("tmdb:[1-9][0-9]{0,8}")) } ?: verifiedImdb ?: preview.id
            navController.openPreview(preview.copy(id = canonicalId))
        },''')
    p = common / "features/home/components/HomeCatalogSection.kt"
    replace(p, '''        onViewAllClick = onViewAllClick,
        viewAllPillSize''','''        onViewAllClick = if (actor == null) onViewAllClick else null,
        viewAllPillSize''')
    p = common / "features/details/PersonDetailScreen.kt"
    replace(p, "import androidx.compose.material3.TextButton\n", "")
    replace(p, "import androidx.compose.foundation.lazy.LazyRow\n", "import androidx.compose.foundation.lazy.LazyRow\nimport androidx.compose.foundation.lazy.LazyColumn\nimport androidx.compose.foundation.lazy.LazyListState\nimport androidx.compose.foundation.lazy.rememberLazyListState\n")
    replace(p, '''            merged = person
            uiState = PersonDetailUiState.Success''','''            merged = person
            registerPersonCredits(person)
            uiState = PersonDetailUiState.Success''')
    replace(p, "    val scrollState = rememberScrollState()\n    val haptic", "    val scrollState = rememberLazyListState()\n    val haptic")
    replace(p, "(scrollState.value / HERO_COLLAPSE_SCROLL_RANGE).coerceIn(0f, 1f)", "if (scrollState.firstVisibleItemIndex > 0) 1f else (scrollState.firstVisibleItemScrollOffset / HERO_COLLAPSE_SCROLL_RANGE).coerceIn(0f, 1f)")
    replace(p, "derivedStateOf { scrollState.value >= HAPTIC_TRIGGER_SCROLL_THRESHOLD_PX }", "derivedStateOf { scrollState.firstVisibleItemIndex > 0 || scrollState.firstVisibleItemScrollOffset >= HAPTIC_TRIGGER_SCROLL_THRESHOLD_PX }")
    replace(p, '''                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .verticalScroll(scrollState)
                            .windowInsetsPadding(WindowInsets.statusBars)
                            .padding(top = 48.dp),
                    ) {
                        HeroSection(
                            person = person,
                            collapseProgress = { collapseProgress.value },
                            fallbackProfilePhoto = initialProfilePhoto,
                            avatarTransitionKey = avatarTransitionKey,
                            sharedTransitionScope = sharedTransitionScope,
                            animatedVisibilityScope = animatedVisibilityScope,
                        )

                        PersonFilmography(
                            person = person,
                            personKey = personKey,
                            preferCrew = preferCrew,
                            watchedKeys = watchedKeys,
                            fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                            onOpenMeta = onOpenMeta,
                            horizontalPadding = 20.dp,
                        )

                        Spacer(modifier = Modifier.height(32.dp))
                    }''',
'''                    PersonFilmography(
                        person = person, personKey = personKey, preferCrew = preferCrew,
                        watchedKeys = watchedKeys, fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                        onOpenMeta = onOpenMeta, horizontalPadding = 20.dp, listState = scrollState,
                        modifier = Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.statusBars).padding(top = 48.dp),
                        header = {
                            HeroSection(person = person, collapseProgress = { collapseProgress.value },
                                fallbackProfilePhoto = initialProfilePhoto, avatarTransitionKey = avatarTransitionKey,
                                sharedTransitionScope = sharedTransitionScope, animatedVisibilityScope = animatedVisibilityScope)
                        },
                    )''')
    replace(p, '''        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxHeight()
                .verticalScroll(rememberScrollState())
                .padding(start = 40.dp, bottom = 40.dp),
            verticalArrangement = Arrangement.spacedBy(34.dp),
        ) {
            PersonFilmography(
                person = person,
                personKey = personKey,
                preferCrew = preferCrew,
                watchedKeys = watchedKeys,
                fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                onOpenMeta = onOpenMeta,
                horizontalPadding = 0.dp,
            )
        }''',
'''        PersonFilmography(
            person = person, personKey = personKey, preferCrew = preferCrew,
            watchedKeys = watchedKeys, fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
            onOpenMeta = onOpenMeta, horizontalPadding = 0.dp, listState = rememberLazyListState(),
            modifier = Modifier.weight(1f).fillMaxHeight().padding(start = 40.dp, bottom = 40.dp),
        )''')
    s = p.read_text(encoding="utf-8")
    start = s.index("@Composable\nprivate fun PersonFilmography(")
    end = s.index("private fun PersonCreditCategory.label()", start)
    s = s[:start] + '''@Composable
private fun PersonFilmography(
    person: PersonDetail,
    personKey: String,
    preferCrew: Boolean,
    watchedKeys: Set<String>,
    fullyWatchedSeriesKeys: Set<String>,
    onOpenMeta: (MetaPreview) -> Unit,
    horizontalPadding: Dp,
    listState: LazyListState,
    modifier: Modifier = Modifier,
    header: (@Composable () -> Unit)? = null,
) {
    val groups = remember(person) { person.filmography() }
    val initialCategory = groups.keys.firstOrNull {
        preferCrew && it != PersonCreditCategory.MOVIES && it != PersonCreditCategory.SERIES
    }
    var selected by rememberSaveable(personKey) { mutableStateOf(initialCategory) }
    val active = selected?.takeIf { it in groups }
    val allCredits = remember(groups) { mergePersonWorks(groups.values.flatten()) }
    val credits = remember(groups, allCredits, active) {
        (if (active == null) allCredits else groups.getValue(active))
            .sortedWith(compareByDescending<MetaPreview> { it.releaseInfo }.thenByDescending { it.popularity ?: 0.0 })
    }
    val sectionText = if (MaterialTheme.colorScheme.background.luminance() > 0.5f) Color(0xFF1B191F) else PERSON_CONTENT_COLOR
    val chipColors = FilterChipDefaults.filterChipColors(
        labelColor = sectionText.copy(alpha = 0.86f),
        selectedContainerColor = Color(0xFF393640),
        selectedLabelColor = PERSON_CONTENT_COLOR,
    )
    BoxWithConstraints(modifier.fillMaxSize()) {
        val columns = ((maxWidth - horizontalPadding * 2) / 118.dp).toInt().coerceIn(2, 6)
        val rows = remember(credits, columns) { credits.chunked(columns) }
        LazyColumn(state = listState, modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(bottom = 32.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            if (header != null) item(key = "person-header") { header.invoke() }
            if (groups.isNotEmpty()) {
                item(key = "filmography-header") {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Spacer(Modifier.height(6.dp))
                        Text(stringResource(Res.string.person_detail_credits) + " · ${allCredits.size}",
                            color = sectionText, style = MaterialTheme.typography.titleLarge,
                            modifier = Modifier.padding(horizontal = horizontalPadding))
                        LazyRow(modifier = Modifier.fillMaxWidth().focusGroup(),
                            contentPadding = PaddingValues(horizontal = horizontalPadding),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            item(key = "all") {
                                FilterChip(selected = active == null, onClick = { selected = null }, colors = chipColors,
                                    label = { Text(stringResource(Res.string.pcore_all_credits)) })
                            }
                            items(PersonCreditCategory.entries.filter { it in groups }, key = { it.name }) { category ->
                                FilterChip(selected = category == active, colors = chipColors, onClick = { selected = category },
                                    label = { Text(stringResource(category.label()) + " · ${groups.getValue(category).size}") })
                            }
                        }
                    }
                }
                items(rows, key = { row -> "credit-row:${row.first().type}:${row.first().id}" }) { row ->
                    Row(Modifier.fillMaxWidth().padding(horizontal = horizontalPadding), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        row.forEach { item ->
                            key(item.type, item.id) {
                                var presented by remember(item) { mutableStateOf(item) }
                                LaunchedEffect(item) { presented = enrichPersonCredit(item) }
                                NuvioPosterCard(
                                    title = presented.name, imageUrl = presented.poster, modifier = Modifier.weight(1f),
                                    fallbackImageUrl = presented.rawPosterUrl, secondaryImageUrl = presented.banner,
                                    contentType = presented.type, contentId = presented.id, imdbId = presented.imdbId,
                                    detailLine = presented.releaseInfo?.take(4),
                                    isWatched = WatchingState.isPosterWatched(watchedKeys, presented, fullyWatchedSeriesKeys),
                                    onClick = { onOpenMeta(presented) },
                                )
                            }
                        }
                        repeat(columns - row.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
            }
        }
    }
}

''' + s[end:]
    p.write_text(s, encoding="utf-8")
    p = root / "iosApp/Configuration/Version.xcconfig"
    replace(p, "CURRENT_PROJECT_VERSION=174", "CURRENT_PROJECT_VERSION=175")
    replace(p, "MARKETING_VERSION=1.0.15", "MARKETING_VERSION=1.0.16")
else:
    p = tv / "ui/screens/cast/CastDetailViewModel.kt"
    replace(p, '''                    merged = person
                    val displayed''','''                    merged = person
                    person.filmography().values.flatten().forEach {
                        com.nuvio.capsule.CapsuleSources.rememberCredit(it.apiType, it.id, it.imdbId, it.name)
                    }
                    val displayed''')
    p = tv / "ui/screens/cast/CastDetailScreen.kt"
    replace(p, '''                                onNavigateToDetail(item.id, item.apiType, null)''',
'''                                val verifiedImdb = item.imdbId?.takeIf { it.matches(Regex("tt[0-9]{5,12}")) }
                                val canonicalId = item.id.takeIf { it.matches(Regex("tmdb:[1-9][0-9]{0,8}")) } ?: verifiedImdb ?: item.id
                                onNavigateToDetail(canonicalId, item.apiType, null)''')
    replace(p, '''                GridContentCard(
                    item = item,
                    onClick = { onItemClick(item) },
                    onLongPress = { onItemLongPress(item) },''',
'''                var presented by remember(item) { mutableStateOf(item) }
                LaunchedEffect(item) {
                    val decoration = com.nuvio.capsule.CapsuleSources.enrichCredit(item.apiType, item.id, item.imdbId, item.name, item.poster)
                    presented = item.copy(name = decoration.name, poster = decoration.poster, imdbId = decoration.imdbId ?: item.imdbId,
                        rawPosterUrl = item.rawPosterUrl ?: item.poster?.takeIf { it != decoration.poster })
                }
                GridContentCard(
                    item = presented,
                    onClick = { onItemClick(presented) },
                    onLongPress = { onItemLongPress(presented) },''')
    p = tv / "ui/components/CatalogRowSection.kt"
    replace(p, "            if (showSeeAll) {", "            if (showSeeAll && catalogRow.discoveryActor == null) {")
    p = root / "app/build.gradle.kts"
    replace(p, "versionCode = 1092", "versionCode = 1093")
    replace(p, 'versionName = "1.1.12"', 'versionName = "1.1.13"')
print(f"Applied actor identity, lazy filmography, localization and poster recovery patch for {kind}")
