from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1])
mobile=sys.argv[2]=="mobile"
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
folder=ui/("features/collection" if mobile else "ui/screens/collection")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")
def scoped(p,start,end,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    a=s.index(start)
    b=s.index(end,a+len(start))
    section=s[a:b]
    if section.count(old)!=n: raise RuntimeError(f"Unexpected scoped source {p}: {old[:100]!r} ({section.count(old)})")
    p.write_text(s[:a]+section.replace(old,new)+s[b:],encoding="utf-8")
def imp(p,name):
    s=p.read_text(encoding="utf-8")
    line="import "+name+"\n"
    if line not in s:
        assert "\n\nimport " in s
        p.write_text(s.replace("\n\nimport ","\n\n"+line+"import ",1),encoding="utf-8")

# Retain the genres actually returned by the metadata API. Unknown identifiers
# remain unknown, rather than inventing matching genres for a recommendation.
p=folder/"DiscoveryPolicy.kt"
edit(p,"data class Candidate(val aliases: Set<String>, val genres: List<String>, val watched: Boolean = false)",
       "data class Candidate(val aliases: Set<String>, val genres: List<String>, val watched: Boolean = false, val providerRelated: Boolean = false)")
edit(p,"    fun rank(current: Set<String>",'''    fun tmdbGenres(ids: List<Int>): List<String> = ids.flatMap { id ->
        when (id) {
            28 -> listOf("action")
            12 -> listOf("adventure")
            16 -> listOf("animation")
            35 -> listOf("comedy")
            80 -> listOf("crime")
            99 -> listOf("documentary")
            18 -> listOf("drama")
            10751 -> listOf("family")
            14 -> listOf("fantasy")
            36 -> listOf("history")
            27 -> listOf("horror")
            10402 -> listOf("music")
            9648 -> listOf("mystery")
            10749 -> listOf("romance")
            878 -> listOf("science fiction")
            10770 -> listOf("tv movie")
            53 -> listOf("thriller")
            10752 -> listOf("war")
            37 -> listOf("western")
            10759 -> listOf("action", "adventure")
            10765 -> listOf("science fiction", "fantasy")
            10768 -> listOf("war", "politics")
            10762 -> listOf("kids")
            10763 -> listOf("news")
            10764 -> listOf("reality")
            10766 -> listOf("soap")
            10767 -> listOf("talk")
            else -> emptyList()
        }
    }.distinct()

    fun rank(current: Set<String>''')
edit(p,'''        val watchedGroups = groups.filterValues { members -> members.any { all[it].watched } }.keys''','''        val watchedGroups = groups.filterValues { members -> members.any { all[it].watched } }.keys
        val providerGroups = groups.filterValues { members -> members.any { all[it].providerRelated } }.keys''')
edit(p,'''                (overlap(i) > 0 || target.isEmpty() && affinity(i) > 0)''','''                (overlap(i) > 0 || target.isEmpty() && affinity(i) > 0 ||
                    i in providerGroups && (target.isEmpty() || genresByGroup[i].isNullOrEmpty()))''')
# If a provider explicitly supplies a related title but leaves out genre data,
# retain the relation. Do not treat arbitrary catalog items without genres as related.
tests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/collection" if mobile else "app/src/test/java/com/nuvio/tv/ui/screens/collection")
p=tests/"DiscoveryPolicyTest.kt"
s=p.read_text(encoding="utf-8")
a=s.rindex("}")
s=s[:a]+'''    @org.junit.Test fun recommendationMetadataIsNotDiscarded() {
        val p = DiscoveryPolicy
        org.junit.Assert.assertEquals(listOf("animation","fantasy","mystery"), p.tmdbGenres(listOf(16,14,9648,999999)))
        org.junit.Assert.assertEquals(listOf("science fiction","fantasy"), p.tmdbGenres(listOf(10765)))
        val candidates = listOf(
            DiscoveryPolicy.Candidate(setOf("related"), emptyList(), providerRelated = true),
            DiscoveryPolicy.Candidate(setOf("unknown"), emptyList()),
            DiscoveryPolicy.Candidate(setOf("watched"), emptyList(), watched = true, providerRelated = true),
            DiscoveryPolicy.Candidate(setOf("matching"), listOf("Fantasy"))
        )
        val result = p.rank(emptySet(),listOf("Fantasy"),emptyList(),emptyList(),candidates)
        org.junit.Assert.assertEquals(listOf(3,0),result.recommended)
    }
'''+s[a:]
p.write_text(s,encoding="utf-8")

if mobile:
    # Preserve the startup state until the user actually chooses a profile.
    # The previously active profile is selectable, but PIN validation is unchanged.
    p=ui/"AppGate.kt"
    edit(p,'''        autoSkipProfileSelection = false
        gateScreen = AppGateScreen.ProfileSelection.name''','''        autoSkipProfileSelection = true
        gateScreen = AppGateScreen.ProfileSelection.name''')
    edit(p,"            if (profileState.profiles.isNotEmpty()) autoSkipProfileSelection = false",
           "            // Keep the startup gate active until explicit selection or remembered-profile entry.")
    edit(p,'''                        if (
                            !profileSelectionLoading &&
                            (autoSkipProfileSelection || profile.profileIndex != ProfileRepository.state.value.activeProfile?.profileIndex)
                        ) {''','''                        if (!profileSelectionLoading) {''')
    edit(p,'''                            selectProfile(
                                profile = profile,
                                sync = authState is AuthState.Authenticated,
                            )''','''                            if (autoSkipProfileSelection || !renderMainContent ||
                                profile.profileIndex != ProfileRepository.state.value.activeProfile?.profileIndex
                            ) {
                                selectProfile(
                                    profile = profile,
                                    sync = authState is AuthState.Authenticated,
                                )
                            }''')
    edit(p,"                    activeProfileIndex = if (autoSkipProfileSelection) null else profileState.activeProfile?.profileIndex,",
           "                    activeProfileIndex = null, // selection gate: choosing the current profile continues into the app")
    # Other profile-switcher call sites retain their existing 'already active'
    # behavior. The selection gate still uses routeProfileSelection and PinEntryDialog.
    p=ui/"MainTabsDestination.kt"
    imp(p,"androidx.compose.material.icons.filled.CollectionsBookmark")
    imp(p,"nuvio.composeapp.generated.resources.collections_header")
    edit(p,"    onTabSelected: (AppScreenTab) -> Unit,","    onTabSelected: (AppScreenTab) -> Unit,\n    onCollectionsSelected: () -> Unit,")
    edit(p,'''            FloatingNavigationItem(
                selected = selectedTab == AppScreenTab.Settings,''','''            FloatingNavigationItem(
                selected = false,
                onClick = onCollectionsSelected,
                icon = Icons.Default.CollectionsBookmark,
                label = stringResource(Res.string.collections_header),
            ),
            FloatingNavigationItem(
                selected = selectedTab == AppScreenTab.Settings,''')
    edit(p,'''                        NavItem(
                            selected = selectedTab == AppScreenTab.Settings,''','''                        NavItem(
                            selected = false,
                            onClick = onCollectionsSelected,
                            icon = Icons.Default.CollectionsBookmark,
                            contentDescription = stringResource(Res.string.collections_header),
                        )
                        NavItem(
                            selected = selectedTab == AppScreenTab.Settings,''')
    edit(p,"widthIn(max = 416.dp)","widthIn(max = 500.dp)")
    p=ui/"MainAppContent.kt"
    edit(p,"                        onTabSelected = ::handleRootTabClick,","                        onTabSelected = ::handleRootTabClick,\n                        onCollectionsSelected = { navController.navigate(CollectionsRoute(collectionsTitle)) },")
    # Use the existing localized metadata API. Add genre IDs to the real DTO.
    p=ui/"features/tmdb/TmdbMetadataService.kt"
    imp(p,"com.nuvio.app.features.collection.DiscoveryPolicy")
    scoped(p,"private data class TmdbRecommendationItem(","private data class TmdbCollectionResponse(",
        '    @SerialName("media_type") val mediaType: String? = null,',
        '    @SerialName("media_type") val mediaType: String? = null,\n    @SerialName("genre_ids") val genreIds: List<Int> = emptyList(),')
    scoped(p,"    private suspend fun fetchMoreLikeThis(","    private suspend fun fetchCollection(",
        "                    imdbRating = recommendation.voteAverage?.formatRating(),",
        "                    imdbRating = recommendation.voteAverage?.formatRating(),\n                    genres = DiscoveryPolicy.tmdbGenres(recommendation.genreIds),")
    scoped(p,"    private suspend fun fetchMoreLikeThis(","    private suspend fun fetchCollection(",
        "        moreLikeThisCache[cacheKey] = items",
        "        if (items.isNotEmpty()) moreLikeThisCache[cacheKey] = items")
    edit(p,"    private suspend fun fetchMoreLikeThis(",
        '''    internal suspend fun fetchRelatedForMeta(meta: MetaDetails, fallbackItemId: String): List<MetaPreview> {
        val settings = TmdbSettingsRepository.snapshot()
        if (!settings.enabled || !settings.useMoreLikeThis) return emptyList()
        val type = normalizeMetaType(meta.type)
        if (type != "movie" && type != "tv") return emptyList()
        val id = TmdbService.ensureTmdbId(meta.id, type, fallbackImdbId = meta.imdbId)
            ?: TmdbService.ensureTmdbId(fallbackItemId, type, fallbackImdbId = meta.imdbId)
        val numericId = id?.toIntOrNull() ?: return emptyList()
        return fetchMoreLikeThis(numericId, type, normalizeTmdbLanguage(settings.language))
    }

    private suspend fun fetchMoreLikeThis(''')
    p=ui/"features/details/MetaDetailsRepository.kt"
    edit(p,'''            return meta.copy(
                moreLikeThis = items,
                moreLikeThisSource = MoreLikeThisSource.SIMKL.takeIf { items.isNotEmpty() },
            )''','''            if (items.isNotEmpty()) return meta.copy(
                moreLikeThis = items,
                moreLikeThisSource = MoreLikeThisSource.SIMKL,
            )''')
    edit(p,'''            return meta.copy(
                moreLikeThis = items,
                moreLikeThisSource = MoreLikeThisSource.TRAKT.takeIf { items.isNotEmpty() },
            )''','''            if (items.isNotEmpty()) return meta.copy(
                moreLikeThis = items,
                moreLikeThisSource = MoreLikeThisSource.TRAKT,
            )''')
    edit(p,'''        return meta.copy(
            moreLikeThisSource = MoreLikeThisSource.TMDB.takeIf { meta.moreLikeThis.isNotEmpty() },
        )''','''        val related = meta.moreLikeThis.ifEmpty {
            withTimeoutOrNull(4_500) { TmdbMetadataService.fetchRelatedForMeta(meta, fallbackItemId) }.orEmpty()
        }
        kotlin.coroutines.coroutineContext.ensureActive()
        return meta.copy(
            moreLikeThis = related,
            moreLikeThisSource = MoreLikeThisSource.TMDB.takeIf { related.isNotEmpty() },
        )''')
    # Place the discovery section in the *outer lazy list*, not inside an
    # already grouped tab. Existing settings remain available for other sections.
    p=ui/"features/details/MetaDetailsScreen.kt"
    imp(p,"com.nuvio.app.features.home.HomeRepository")
    imp(p,"com.nuvio.app.features.home.discoveryCandidates")
    imp(p,"nuvio.composeapp.generated.resources.pcore_no_recommendations")
    edit(p,"                    meta.moreLikeThis.isNotEmpty() || meta.collectionItems.isNotEmpty()",
        '                    meta.type in setOf("movie", "series", "tv") || meta.moreLikeThis.isNotEmpty() || meta.collectionItems.isNotEmpty()')
    s=p.read_text(encoding="utf-8")
    # The first enabledItems declaration belongs to the outer LazyListScope,
    # whose items each compose ConfiguredMetaSections separately.
    a=s.index("    val enabledItems = settings.items.filter { it.enabled }")
    b=s.index("    fun sectionHasContent",a)
    s=s[:a]+'''    val configuredItems = settings.items.filter { it.enabled }
    val discoveryItem = configuredItems.firstOrNull { it.key == MetaScreenSectionKey.MORE_LIKE_THIS }?.copy(tabGroup = null)
    val enabledItems = configuredItems.filterNot { it.key == MetaScreenSectionKey.MORE_LIKE_THIS } + listOfNotNull(discoveryItem)
'''+s[b:]
    p.write_text(s,encoding="utf-8")
    edit(p,'''                    val library by LibraryRepository.uiState.collectAsStateWithLifecycle()
                    val rows = remember(meta, watchedKeys, fullyWatchedSeriesKeys, library.items) {
                        fun candidate(item: MetaPreview) = DiscoveryPolicy.Candidate(''','''                    val library by LibraryRepository.uiState.collectAsStateWithLifecycle()
                    val home by HomeRepository.uiState.collectAsStateWithLifecycle()
                    val rows = remember(meta, watchedKeys, fullyWatchedSeriesKeys, library.items, home.sections) {
                        fun candidate(item: MetaPreview, related: Boolean = false) = DiscoveryPolicy.Candidate(''')
    edit(p,'''                                (item.imdbId?.let { WatchingState.isPosterWatched(watchedKeys, item.copy(id = it), fullyWatchedSeriesKeys) } == true)
                        )
                        val all = meta.collectionItems + meta.moreLikeThis
                        val result = DiscoveryPolicy.rank(DiscoveryPolicy.aliases(meta.type, meta.id, meta.imdbId),
                            meta.genres, library.items.take(150).flatMap { it.genres },
                            meta.collectionItems.map(::candidate), meta.moreLikeThis.map(::candidate))''','''                                (item.imdbId?.let { WatchingState.isPosterWatched(watchedKeys, item.copy(id = it), fullyWatchedSeriesKeys) } == true),
                            providerRelated = related
                        )
                        val targetGenres = meta.genres.map(DiscoveryPolicy::genre).toSet()
                        val reserve = if (meta.moreLikeThis.size >= 8 || targetGenres.isEmpty()) emptyList() else {
                            discoveryCandidates(home.sections.take(12)).asSequence()
                                .filter { it.type == meta.type && it.genres.any { g -> DiscoveryPolicy.genre(g) in targetGenres } }
                                .take(64).toList()
                        }
                        val all = meta.collectionItems + meta.moreLikeThis + reserve
                        val result = DiscoveryPolicy.rank(DiscoveryPolicy.aliases(meta.type, meta.id, meta.imdbId),
                            meta.genres, library.items.take(150).flatMap { it.genres },
                            meta.collectionItems.map { candidate(it) },
                            meta.moreLikeThis.map { candidate(it, related = true) } + reserve.map { candidate(it) })''')
    edit(p,'''                        onPosterClick = onOpenMeta,
                    )
                }
            }
        }
    }

    if (!settings.tabLayout)''','''                        onPosterClick = onOpenMeta,
                    )
                    if (rows.second.isEmpty()) {
                        Text(stringResource(Res.string.pcore_recommended), style = MaterialTheme.typography.titleLarge)
                        Text(stringResource(Res.string.pcore_no_recommendations), style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }

    if (!settings.tabLayout)''')
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=184","CURRENT_PROJECT_VERSION=186")
    edit(p,"MARKETING_VERSION=1.0.25","MARKETING_VERSION=1.0.27")
else:
    p=ui/"data/remote/api/TmdbApi.kt"
    scoped(p,"data class TmdbRecommendationResult(","// ── Person / Cast Detail DTOs",
        '    @Json(name = "vote_count") val voteCount: Int? = null',
        '    @Json(name = "vote_count") val voteCount: Int? = null,\n    @Json(name = "genre_ids") val genreIds: List<Int>? = null')
    p=ui/"core/tmdb/TmdbMetadataService.kt"
    imp(p,"com.nuvio.tv.ui.screens.collection.DiscoveryPolicy")
    scoped(p,"    suspend fun fetchMoreLikeThis(","    private val collectionCache",
        "                            genres = emptyList(),",
        "                            genres = DiscoveryPolicy.tmdbGenres(rec.genreIds.orEmpty()),")
    scoped(p,"    suspend fun fetchMoreLikeThis(","    private val collectionCache",
        "            moreLikeThisCache[cacheKey] = items","            if (items.isNotEmpty()) moreLikeThisCache[cacheKey] = items")
    p=ui/"ui/screens/detail/MetaDetailsViewModel.kt"
    scoped(p,"    private fun loadMoreLikeThisAsync(","    private fun shouldLoadMoreLikeThis(",
        "            val pattern = layoutPreferenceDataStore.customPosterUrlPattern.first()",
        '''            var usedSource = source
            val candidates = if (rawRecommendations.isEmpty() && source != MoreLikeThisSource.TMDB) {
                val settings = tmdbSettingsDataStore.settings.first()
                if (shouldLoadMoreLikeThis(settings)) {
                    val fallback = kotlinx.coroutines.withTimeoutOrNull(4_500) {
                        val contentType = resolveTmdbContentType(meta)
                        val id = tmdbService.ensureTmdbId(meta.id, contentType.toApiString(), fallbackImdbId = meta.imdbId)
                            ?: tmdbService.ensureTmdbId(itemId, itemType, fallbackImdbId = meta.imdbId)
                        if (id.isNullOrBlank()) emptyList() else tmdbMetadataService.fetchMoreLikeThis(id, contentType, settings.language)
                    }.orEmpty()
                    if (fallback.isNotEmpty()) usedSource = MoreLikeThisSource.TMDB
                    fallback
                } else emptyList()
            } else rawRecommendations
            val pattern = layoutPreferenceDataStore.customPosterUrlPattern.first()''')
    scoped(p,"    private fun loadMoreLikeThisAsync(","    private fun shouldLoadMoreLikeThis(",
        "rawRecommendations.filterNot { it.isUnreleased(today) }","candidates.filterNot { it.isUnreleased(today) }")
    scoped(p,"    private fun loadMoreLikeThisAsync(","    private fun shouldLoadMoreLikeThis(",
        "                rawRecommendations\n","                candidates\n")
    scoped(p,"    private fun loadMoreLikeThisAsync(","    private fun shouldLoadMoreLikeThis(",
        "moreLikeThisSource = source.takeIf { recommendations.isNotEmpty() }","moreLikeThisSource = usedSource.takeIf { recommendations.isNotEmpty() }")
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    edit(p,"        fun candidate(item: MetaPreview) = DiscoveryPolicy.Candidate(","        fun candidate(item: MetaPreview, related: Boolean = false) = DiscoveryPolicy.Candidate(")
    edit(p,'''                (item.imdbId?.let { relatedWatchedStatus["$it|${item.apiType}"] } == true)
        )''','''                (item.imdbId?.let { relatedWatchedStatus["$it|${item.apiType}"] } == true),
            providerRelated = related
        )''')
    edit(p,"meta.genres, recommendationTasteGenres, collection.map(::candidate), moreLikeThis.map(::candidate))",
        "meta.genres, recommendationTasteGenres, collection.map { candidate(it) }, moreLikeThis.map { candidate(it, related = true) })")
    # Related titles are no longer hidden behind the cast/trailer tabs.
    edit(p,'''            if (hasMoreLikeThisSection) {
                add(
                    PeopleTabItem(
                        tab = PeopleSectionTab.MORE_LIKE_THIS,
                        label = strTabMoreLikeThis,
                        focusRequester = moreLikeTabFocusRequester
                    )
                )
            }
''',"")
    edit(p,"        if (pendingRestoreType == RestoreTarget.MORE_LIKE_THIS) return@LaunchedEffect\n","")
    edit(p,"            RestoreTarget.MORE_LIKE_THIS -> activePeopleTab = PeopleSectionTab.MORE_LIKE_THIS","            RestoreTarget.MORE_LIKE_THIS -> Unit")
    edit(p,"                                    RestoreTarget.MORE_LIKE_THIS -> PeopleSectionTab.MORE_LIKE_THIS","                                    RestoreTarget.MORE_LIKE_THIS -> null")
    # Remove the unreachable tab body and attach the existing restoration
    # machinery to the new independent lazy row.
    s=p.read_text(encoding="utf-8")
    a=s.index("                            PeopleSectionTab.MORE_LIKE_THIS -> {\n                                MoreLikeThisSection(")
    b=s.index("                            PeopleSectionTab.TRAILER -> {",a)
    s=s[:a]+"                            PeopleSectionTab.MORE_LIKE_THIS -> Unit\n\n"+s[b:]
    p.write_text(s,encoding="utf-8")
    edit(p,"                    val hasItemsBelow = discoveryRows.second.isNotEmpty() || meta.networks.isNotEmpty()",
        "                    val hasItemsBelow = discoveryRows.first.isNotEmpty() || discoveryRows.second.isNotEmpty() || meta.networks.isNotEmpty()")
    edit(p,"downFocusRequester = if (discoveryRows.second.isNotEmpty()) recommendedSectionFocusRequester else if (shouldShowCommentsSection && canToggleEpisodeComments) commentsSelectedModeFocusRequester else null,",
        "downFocusRequester = if (discoveryRows.first.isNotEmpty()) moreLikeSectionFocusRequester else if (discoveryRows.second.isNotEmpty()) recommendedSectionFocusRequester else if (shouldShowCommentsSection && canToggleEpisodeComments) commentsSelectedModeFocusRequester else null,")
    edit(p,'''            if (discoveryRows.second.isNotEmpty()) {
                item(key = "pcore_recommended", contentType = "horizontal_row") {''','''            if (discoveryRows.first.isNotEmpty()) {
                item(key = "pcore_similar", contentType = "horizontal_row") {
                    CollectionSection(
                        items = discoveryRows.first,
                        listState = moreLikeThisListState,
                        title = strTabMoreLikeThis,
                        posterCardCornerRadius = posterCardCornerRadiusDp.dp,
                        upFocusRequester = if (!hasVisiblePeopleSection) seasonDownFocusRequester ?: heroPlayFocusRequester else when (activePeopleTab) {
                            PeopleSectionTab.CAST -> castSectionFocusRequester
                            PeopleSectionTab.TRAILER -> trailerSectionFocusRequester
                            PeopleSectionTab.COLLECTION -> collectionSectionFocusRequester
                            PeopleSectionTab.RATINGS -> ratingsContentFocusRequester
                            else -> castSectionFocusRequester
                        },
                        downFocusRequester = recommendedSectionFocusRequester.takeIf { discoveryRows.second.isNotEmpty() },
                        sectionFocusRequester = moreLikeSectionFocusRequester,
                        restoreItemId = if (!childOverlayVisible && pendingRestoreType == RestoreTarget.MORE_LIKE_THIS) pendingRestoreMoreLikeItemId else null,
                        restoreFocusToken = if (pendingRestoreType == RestoreTarget.MORE_LIKE_THIS) restoreFocusToken else 0,
                        blockDefaultRestore = pendingRestoreType != null && pendingRestoreType != RestoreTarget.MORE_LIKE_THIS,
                        lastFocusedItemId = lastFocusedMoreLikeItemId,
                        onLastFocusedItemIdChange = { lastFocusedMoreLikeItemId = it },
                        onRestoreFocusHandled = { clearPendingRestore() },
                        isItemWatched = { relatedWatchedStatus["${it.id}|${it.apiType}"] == true },
                        onItemClick = { item ->
                            markMoreLikeThisRestore(item.id)
                            onNavigateToDetail(item.id, item.apiType, item.sourceAddonBaseUrl)
                        },
                        onItemLongPress = { onPosterLongPress(it) },
                        onItemFocused = { restorePinnedDetailPageIfNudge() },
                        windowResetKey = meta.id
                    )
                }
            }
            if (discoveryRows.second.isNotEmpty()) {
                item(key = "pcore_recommended", contentType = "horizontal_row") {''')
    edit(p,'''                        title = stringResource(R.string.pcore_recommended),
                        posterCardCornerRadius = posterCardCornerRadiusDp.dp,''','''                        title = stringResource(R.string.pcore_recommended),
                        upFocusRequester = moreLikeSectionFocusRequester.takeIf { discoveryRows.first.isNotEmpty() },
                        posterCardCornerRadius = posterCardCornerRadiusDp.dp,''')
    edit(p,'''        hasVisiblePeopleSection,
        hasVisiblePeopleTabs
    ) {
        var index = 1''','''        hasVisiblePeopleSection,
        hasVisiblePeopleTabs,
        discoveryRows.first.isNotEmpty(),
        discoveryRows.second.isNotEmpty(),
        shouldSplitCollection,
        collection.isNotEmpty()
    ) {
        var index = 1''')
    edit(p,'''            index += 1
        }
        index
    }
    val initialPeopleTab''','''            index += 1
        }
        if (discoveryRows.first.isNotEmpty()) index += 1
        if (discoveryRows.second.isNotEmpty()) index += 1
        if (shouldSplitCollection && collection.isNotEmpty()) index += 1
        index
    }
    val initialPeopleTab''')
    edit(p,'''    val commentsUpFocusRequester = when {
        shouldSplitCollection && collection.isNotEmpty() -> collectionSectionFocusRequester''','''    val commentsUpFocusRequester = when {
        shouldSplitCollection && collection.isNotEmpty() -> collectionSectionFocusRequester
        discoveryRows.second.isNotEmpty() -> recommendedSectionFocusRequester
        discoveryRows.first.isNotEmpty() -> moreLikeSectionFocusRequester''')
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1105","versionCode = 1106")
    edit(p,'versionName = "1.1.25"','versionName = "1.1.26"')
if mobile:
    res=root/"composeApp/src/commonMain/composeResources"
    for lang,value in [("values","No suitable unwatched recommendations yet."),("values-ru","Пока нет подходящих непросмотренных рекомендаций.")]:
        p=res/lang/"strings.xml"
        edit(p,"</resources>",f'    <string name="pcore_no_recommendations">{value}</string>\n</resources>')
        ET.parse(p)
print("Profile entry, direct collections navigation and standalone discovery rows; preserve real genre metadata and watched filtering")

# PIX: the discovery rails belong at the very end of the detail list.
# Do not change any ranking, provider settings, or other section ordering.
if not mobile:
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index('            if (discoveryRows.first.isNotEmpty()) {\n                item(key = "pcore_similar"')
    b=s.index("            // Collection as separate section when there are too many tabs",a)
    rows=s[a:b]
    s=s[:a]+s[b:]
    end=s.index("\n        seasonOptionsDialogSeason?.let { season ->",a)
    closing="\n        }\n        }\n"
    pos=s.rfind(closing,a,end)
    if pos<0 or s[pos+len(closing):end].strip(): raise RuntimeError("Unexpected end of details LazyColumn")
    # The final preceding focusable row depends on the film/series layout.
    old='''                        upFocusRequester = if (!hasVisiblePeopleSection) seasonDownFocusRequester ?: heroPlayFocusRequester else when (activePeopleTab) {
                            PeopleSectionTab.CAST -> castSectionFocusRequester
                            PeopleSectionTab.TRAILER -> trailerSectionFocusRequester
                            PeopleSectionTab.COLLECTION -> collectionSectionFocusRequester
                            PeopleSectionTab.RATINGS -> ratingsContentFocusRequester
                            else -> castSectionFocusRequester
                        },'''
    new="                        upFocusRequester = discoveryUpFocusRequester,"
    if rows.count(old)!=1: raise RuntimeError("Unexpected similar row focus")
    rows=rows.replace(old,new,1)
    old="                        upFocusRequester = moreLikeSectionFocusRequester.takeIf { discoveryRows.first.isNotEmpty() },"
    if rows.count(old)!=1: raise RuntimeError("Unexpected recommended row focus")
    rows=rows.replace(old,"                        upFocusRequester = if (discoveryRows.first.isNotEmpty()) moreLikeSectionFocusRequester else discoveryUpFocusRequester,",1)
    s=s[:pos]+"\n"+rows.rstrip()+"\n"+s[pos:]
    p.write_text(s,encoding="utf-8")
    # Restore the original Cast -> Comments focus chain. When no explicit
    # requester is appropriate, Compose can find the nearest following row.
    edit(p,"downFocusRequester = if (discoveryRows.first.isNotEmpty()) moreLikeSectionFocusRequester else if (discoveryRows.second.isNotEmpty()) recommendedSectionFocusRequester else if (shouldShowCommentsSection && canToggleEpisodeComments) commentsSelectedModeFocusRequester else null,",
       "downFocusRequester = if (shouldShowCommentsSection && canToggleEpisodeComments) commentsSelectedModeFocusRequester else null,")
    edit(p,"        if (discoveryRows.first.isNotEmpty()) index += 1\n        if (discoveryRows.second.isNotEmpty()) index += 1\n","")
    edit(p,"        discoveryRows.first.isNotEmpty(),\n        discoveryRows.second.isNotEmpty(),\n        shouldSplitCollection,","        shouldSplitCollection,")
    edit(p,"        discoveryRows.second.isNotEmpty() -> recommendedSectionFocusRequester\n        discoveryRows.first.isNotEmpty() -> moreLikeSectionFocusRequester\n","")
    edit(p,"    val canToggleEpisodeComments = isSeries && episodesForSeason.isNotEmpty()",
        """    val discoveryUpFocusRequester = when {
        isTvShow && meta.productionCompanies.isNotEmpty() -> productionSectionFocusRequester
        !isTvShow && meta.networks.isNotEmpty() -> networkSectionFocusRequester
        meta.productionCompanies.isNotEmpty() -> productionSectionFocusRequester
        meta.networks.isNotEmpty() -> networkSectionFocusRequester
        shouldShowCommentsSection -> commentsRowEntryFocusRequester
        else -> commentsUpFocusRequester
    }
    val canToggleEpisodeComments = isSeries && episodesForSeason.isNotEmpty()""")
    # Fast scrolling must land on the newly independent footer rows.
    edit(p,'                                name == "collection_section" -> collectionSectionFocusRequester',
        '                                name == "pcore_similar" -> moreLikeSectionFocusRequester\n                                name == "pcore_recommended" -> recommendedSectionFocusRequester\n                                name == "collection_section" -> collectionSectionFocusRequester')
    s=p.read_text(encoding="utf-8")
    assert s.count('item(key = "pcore_similar"')==1 and s.count('item(key = "pcore_recommended"')==1
    assert s.rindex('item(key = "networks"') < s.index('item(key = "pcore_similar"') < s.index('item(key = "pcore_recommended"') < s.index('seasonOptionsDialogSeason?.let')
    assert s.rindex('item(key = "production"') < s.index('item(key = "pcore_similar"')
    assert s.index('item(key = "trakt_comments"') < s.index('item(key = "pcore_similar"')
print("Discovery footer: both rails after all detail sections; TV fast-scroll focus updated")
