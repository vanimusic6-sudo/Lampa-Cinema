package com.example

import android.app.Application
import android.content.Context
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.data.CatalogRepository
import com.example.data.LampaNetworkClient
import com.example.data.TvDisplayMode
import com.example.data.UserPreferences
import com.example.data.UserPreferencesRepository
import com.example.data.local.BookmarkEntity
import com.example.data.local.CinemaDatabase
import com.example.data.local.WatchHistoryEntity
import com.example.model.AppDestination
import com.example.model.CinemaDispatch
import com.example.model.ContentRail
import com.example.model.DispatchState
import com.example.model.Episode
import com.example.model.GenreFilter
import com.example.model.MediaItem
import com.example.model.MirrorStatus
import com.example.model.OverlayLayer
import com.example.model.PlaybackProgress
import com.example.model.PlaybackRequest
import com.example.model.PlaybackOrigin
import com.example.model.StreamSource
import com.example.player.CinemaPlayerController
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class MainCinemaUiState(
    val isLoading: Boolean = true,
    val isLoadingDiscovery: Boolean = false,
    val discoveryExhausted: Boolean = false,
    val discoveryFailed: Boolean = false,
    val selectedGenre: GenreFilter = GenreFilter.ALL,
    val heroItems: List<MediaItem> = emptyList(),
    val rails: List<ContentRail> = emptyList(),
    val allCatalog: List<MediaItem> = emptyList(),
    val bookmarkedIds: Set<String> = emptySet(),
    val historyMap: Map<String, PlaybackProgress> = emptyMap(),
    val searchQuery: String = "",
    val isSearching: Boolean = false,
    val searchResults:List<MediaItem> = emptyList(),
    val relatedItems:List<MediaItem> = emptyList(),
    val mirrorStatuses: List<MirrorStatus> = emptyList(),
    val isBenchmarkingMirrors: Boolean = false,
    val statusMessage: String? = null
)

class CinemaViewModel(application: Application) : AndroidViewModel(application) {

    private val db = CinemaDatabase.getInstance(application)
    private val prefsRepo = UserPreferencesRepository(application)
    private val catalogRepo = CatalogRepository(application)
    private val libraryCache = com.example.data.LibraryMetadataCache(application)
    private val libraryItems = MutableStateFlow<List<MediaItem>>(emptyList())
    private val skazOnline=com.example.data.SkazOnlineClient(com.example.data.SkazDeviceStore(application))
    private var onlineJob:kotlinx.coroutines.Job?=null


    val playerController = CinemaPlayerController(application) { mediaId, posMs, durMs, season, ep ->
        viewModelScope.launch(Dispatchers.IO) {
            db.libraryDao().upsertHistory(
                WatchHistoryEntity(
                    mediaId = mediaId,
                    positionMs = posMs,
                    durationMs = durMs,
                    seasonNumber = season,
                    episodeNumber = ep,
                    updatedAtMs = System.currentTimeMillis()
                )
            )
        }
    }

    val preferences: StateFlow<UserPreferences> = prefsRepo.preferencesFlow.stateIn(
        scope = viewModelScope,
        started = SharingStarted.Eagerly,
        initialValue = UserPreferences()
    )

    private val _dispatchState = MutableStateFlow(DispatchState())
    val dispatchState: StateFlow<DispatchState> = _dispatchState.asStateFlow()

    private val _selectedGenre = MutableStateFlow(GenreFilter.ALL)
    private val _catalog = MutableStateFlow<List<MediaItem>>(emptyList())
    private val _isLoading = MutableStateFlow(true)
    private val _searchQuery = MutableStateFlow("")
    private val _isSearching = MutableStateFlow(false)
    private val _mirrors = MutableStateFlow<List<MirrorStatus>>(emptyList())
    private val _isBenchmarkingMirrors = MutableStateFlow(false)
    private val _statusMessage = MutableStateFlow<String?>(null)

    private val bookmarksFlow: StateFlow<Set<String>> = db.libraryDao().observeBookmarks()
        .map { list -> list.map { it.mediaId }.toSet() }
        .stateIn(viewModelScope, SharingStarted.Eagerly, emptySet())

    private val historyFlow: StateFlow<List<PlaybackProgress>> = db.libraryDao().observeHistory()
        .map { list ->
            list.map {
                PlaybackProgress(
                    mediaId = it.mediaId,
                    positionMs = it.positionMs,
                    durationMs = it.durationMs,
                    seasonNumber = it.seasonNumber,
                    episodeNumber = it.episodeNumber,
                    updatedAtMs = it.updatedAtMs
                )
            }
        }
        .stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())

    private var searchJob: kotlinx.coroutines.Job? = null
    private var detailJob: kotlinx.coroutines.Job? = null
    private var seasonJob: kotlinx.coroutines.Job? = null
    private var catalogueJob: kotlinx.coroutines.Job? = null
    private var pageJob:kotlinx.coroutines.Job?=null
    private var discoveryJob: kotlinx.coroutines.Job? = null
    private var discoveryIndex = 0
    private val discoveryRows = MutableStateFlow<List<ContentRail>>(emptyList())
    private val discoveryLoading = MutableStateFlow(false)
    private val discoveryExhausted = MutableStateFlow(false)
    private val discoveryFailed = MutableStateFlow(false)
    private var nextPage=2
    private var endReached=false
    private val _searchResults = MutableStateFlow<List<MediaItem>>(emptyList())
    private val _related=MutableStateFlow<List<MediaItem>>(emptyList())
    private val _detailCache=MutableStateFlow<List<MediaItem>>(emptyList())

    val uiState: StateFlow<MainCinemaUiState> = combine(
        _isLoading,
        _selectedGenre,
        _catalog,
        bookmarksFlow,
        historyFlow,
        _searchQuery,
        _searchResults,
        _mirrors,
        _isBenchmarkingMirrors,
        _statusMessage,
        _related,
        _detailCache,
        _isSearching,
        libraryItems,
        discoveryRows,
        discoveryLoading,
        discoveryExhausted,
        discoveryFailed
    ) { values ->
        val loading = values[0] as Boolean
        val genre = values[1] as GenreFilter
        @Suppress("UNCHECKED_CAST")
        val catalog = values[2] as List<MediaItem>
        @Suppress("UNCHECKED_CAST")
        val bookmarks = values[3] as Set<String>
        @Suppress("UNCHECKED_CAST")
        val history = values[4] as List<PlaybackProgress>
        val query = values[5] as String
        @Suppress("UNCHECKED_CAST")
        val searchResults = values[6] as List<MediaItem>
        @Suppress("UNCHECKED_CAST")
        val mirrors = values[7] as List<MirrorStatus>
        val bench = values[8] as Boolean
        val statusMsg = values[9] as String?
        @Suppress("UNCHECKED_CAST") val related=values[10] as List<MediaItem>
        @Suppress("UNCHECKED_CAST") val details=values[11] as List<MediaItem>
        @Suppress("UNCHECKED_CAST") val savedItems = values[13] as List<MediaItem>
        val filtered = catalogRepo.filterCatalog(catalog, genre)
        val historyIds = history.mapTo(hashSetOf()) { it.mediaId }
        @Suppress("UNCHECKED_CAST") val discovered = values[14] as List<ContentRail>
        val rails = catalogRepo.buildRails(catalog, genre, history, savedItems) +
            if (genre == GenreFilter.ALL) discovered else emptyList()
        MainCinemaUiState(
            isLoading = loading,
            isLoadingDiscovery = values[15] as Boolean,
            discoveryExhausted = values[16] as Boolean,
            discoveryFailed = values[17] as Boolean,
            selectedGenre = genre,
            heroItems = filtered.take(5),
            rails = rails,
            allCatalog = (details + catalog + searchResults + related + discovered.flatMap { it.items } + savedItems.filter { it.id in bookmarks || it.id in historyIds }).distinctBy { it.id },
            relatedItems=related,
            bookmarkedIds = bookmarks,
            historyMap = history.associateBy { it.mediaId },
            searchQuery = query,
            isSearching = values[12] as Boolean,
            searchResults = searchResults,
            mirrorStatuses = mirrors,
            isBenchmarkingMirrors = bench,
            statusMessage = statusMsg
        )
    }.flowOn(Dispatchers.Default).stateIn(viewModelScope, SharingStarted.Eagerly, MainCinemaUiState())

    init {
        viewModelScope.launch(Dispatchers.IO) {
            synchronized(libraryCache) { libraryItems.value = libraryCache.read() }
        }
        refreshCatalog()
    }

    private fun rememberLibraryItem(item: MediaItem) {
        viewModelScope.launch(Dispatchers.IO) {
            synchronized(libraryCache) {
                libraryCache.save(item)
                libraryItems.value = libraryCache.read()
            }
        }
    }

    fun refreshCatalog() {
        catalogueJob?.cancel()
        pageJob?.cancel()
        discoveryJob?.cancel()
        discoveryIndex = 0
        discoveryRows.value = emptyList()
        discoveryLoading.value = false
        discoveryExhausted.value = false
        discoveryFailed.value = false
        nextPage=2;endReached=false
        catalogueJob = viewModelScope.launch {
            _isLoading.value = true
            try {
                val prefs = prefsRepo.preferencesFlow.first()
                val items = withContext(Dispatchers.Default) {
                    catalogRepo.loadCatalog(prefs.preferredTmdbMirror, prefs.preferredImageMirror,prefs.tmdbApiKey) { partial -> _catalog.value=partial }
                }
                kotlinx.coroutines.currentCoroutineContext().ensureActive()
                if (items.isNotEmpty()) { _catalog.value = items; _statusMessage.value=null }
                else _statusMessage.value = "Каталог недоступен. Проверьте подключение."
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (_: Exception) { _statusMessage.value = "Не удалось обновить каталог. Сохранённые карточки доступны." }
            finally { if(kotlinx.coroutines.currentCoroutineContext().isActive) _isLoading.value = false }
        }
    }

    fun loadMoreDiscovery() {
        if (discoveryJob?.isActive == true || discoveryExhausted.value || _selectedGenre.value != GenreFilter.ALL) return
        discoveryLoading.value = true
        discoveryFailed.value = false
        discoveryJob = viewModelScope.launch {
            try {
                val prefs = prefsRepo.preferencesFlow.first()
                val start = discoveryIndex
                val batch = withContext(Dispatchers.Default) { catalogRepo.discoveryBatch(start, prefs.preferredImageMirror, prefs.tmdbApiKey) }
                kotlinx.coroutines.currentCoroutineContext().ensureActive()
                discoveryFailed.value = batch.nextIndex == discoveryIndex && !batch.exhausted
                discoveryIndex = batch.nextIndex
                discoveryRows.update { old -> (old + batch.rails).distinctBy { it.id } }
                discoveryExhausted.value = batch.exhausted
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (_: Exception) { discoveryFailed.value = true }
            finally { if (kotlinx.coroutines.currentCoroutineContext().isActive) discoveryLoading.value = false }
        }
    }

    fun loadMoreCatalog(){
        if(catalogueJob?.isActive==true||pageJob?.isActive==true||endReached||nextPage>30)return
        pageJob=viewModelScope.launch{
            try {
                val prefs=prefsRepo.preferencesFlow.first()
                // Repeated pages are not proof that the entire catalogue is exhausted.
                repeat(3) {
                    if (nextPage > 30) { endReached = true; return@launch }
                    val page = nextPage
                    val items = withContext(Dispatchers.Default) { catalogRepo.loadMore(page,prefs.preferredImageMirror,prefs.tmdbApiKey) }
                    kotlinx.coroutines.currentCoroutineContext().ensureActive()
                    // Empty data also represents temporary network failure; retry the same page later.
                    if (items.isEmpty()) return@launch
                    nextPage++
                    val ids = _catalog.value.mapTo(hashSetOf()){it.id}
                    val fresh = items.filter{it.id !in ids}
                    if(fresh.isNotEmpty()) {
                        _catalog.update{(it+fresh).distinctBy{row->row.id}}
                        return@launch
                    }
                }
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (_: Exception) { /* Existing catalogue remains available. */ }
        }
    }
    fun selectTab(tab: AppDestination) {
        onlineJob?.cancel()
        detailJob?.cancel()
        seasonJob?.cancel()
        _related.value = emptyList()
        _statusMessage.value = null
        _dispatchState.update {
            it.copy(currentTab = tab, selectedMediaId = null, activeOverlay = OverlayLayer.NONE)
        }
    }

    fun openDetail(mediaId: String) {
        onlineJob?.cancel()
        _statusMessage.value = null
        val item = uiState.value.allCatalog.firstOrNull { it.id == mediaId } ?: return
        _detailCache.update{(listOf(item)+it.filter{old->old.id!=mediaId}).take(100)}
        _dispatchState.update { it.copy(selectedMediaId = mediaId, activeOverlay = OverlayLayer.NONE) }
        detailJob?.cancel()
        seasonJob?.cancel()
        _related.value=emptyList()
        detailJob = viewModelScope.launch {
            val prefs = preferences.value
            kotlinx.coroutines.coroutineScope{
                launch{
                    val detail=withContext(Dispatchers.Default) { catalogRepo.details(item,prefs.preferredTmdbMirror,prefs.preferredImageMirror,prefs.tmdbApiKey) }
                    if (_dispatchState.value.selectedMediaId == mediaId) {
                        // A concurrent season request may already have populated the episode list.
                        fun merge(old: MediaItem): MediaItem {
                            if (old.id != mediaId) return old
                            return detail.copy(seasons = detail.seasons.map { season ->
                                if (season.episodes.isNotEmpty()) season else
                                    season.copy(episodes = old.seasons.firstOrNull { it.seasonNumber == season.seasonNumber }?.episodes.orEmpty())
                            })
                        }
                        _detailCache.update { it.map(::merge) }
                        _catalog.update { it.map(::merge) }
                        _searchResults.update { it.map(::merge) }
                    }
                }
                launch{
                    val related=withContext(Dispatchers.Default) { catalogRepo.related(item,prefs.preferredImageMirror,prefs.tmdbApiKey) }
                    if(_dispatchState.value.selectedMediaId==mediaId)_related.value=related
                }
            }
        }
    }

    fun loadSeason(item: MediaItem, number: Int) {
        if (_dispatchState.value.selectedMediaId != item.id || item.seasons.firstOrNull { it.seasonNumber == number }?.episodes?.isNotEmpty() == true) return
        seasonJob?.cancel()
        seasonJob = viewModelScope.launch {
            val prefs = preferences.value
            val episodes = withContext(Dispatchers.Default) { catalogRepo.season(item, number, prefs.preferredTmdbMirror, prefs.preferredImageMirror, prefs.tmdbApiKey) }
            kotlinx.coroutines.currentCoroutineContext().ensureActive()
            if (_dispatchState.value.selectedMediaId != item.id) return@launch
            fun update(list: List<MediaItem>) = list.map { entry -> if (entry.id == item.id) entry.copy(seasons = entry.seasons.map { if (it.seasonNumber == number) it.copy(episodes = episodes) else it }) else entry }
            _catalog.update(::update)
            _searchResults.update(::update)
            _detailCache.update(::update)
        }
    }

    fun closeDetail() {
        onlineJob?.cancel()
        seasonJob?.cancel()
        detailJob?.cancel()
        _related.value = emptyList()
        _statusMessage.value = null
        _dispatchState.update { it.copy(selectedMediaId = null, activeOverlay = OverlayLayer.NONE) }
    }

    fun setOverlay(layer: OverlayLayer) {
        _dispatchState.update { it.copy(activeOverlay = layer) }
    }

    fun handleBackPress(): Boolean {
        return when (CinemaDispatch.resolveBack(_dispatchState.value)) {
            CinemaDispatch.BackResolution.DismissOverlay -> {
                _dispatchState.update { it.copy(activeOverlay = OverlayLayer.NONE) }
                true
            }
            CinemaDispatch.BackResolution.ExitPlayer -> {
                exitPlayer()
                true
            }
            CinemaDispatch.BackResolution.CloseDetail -> {
                closeDetail()
                true
            }
            CinemaDispatch.BackResolution.ReturnHome -> {
                _dispatchState.update { it.copy(currentTab = AppDestination.HOME) }
                true
            }
            CinemaDispatch.BackResolution.ExitApp -> false
        }
    }

    fun selectGenre(genre: GenreFilter) {
        _selectedGenre.value = genre
    }

    fun updateSearchQuery(query: String) {
        val bounded = query.take(150)
        if (_searchQuery.value == bounded) return
        _searchQuery.value = bounded
        searchJob?.cancel()
        _searchResults.value = emptyList()
        _isSearching.value = bounded.trim().length >= 2
        if (!_isSearching.value) return
        searchJob = viewModelScope.launch {
            try {
                kotlinx.coroutines.delay(300)
                val prefs = preferences.value
                val results = withContext(Dispatchers.Default) { catalogRepo.search(bounded, prefs.preferredTmdbMirror, prefs.preferredImageMirror, prefs.tmdbApiKey) }
                kotlinx.coroutines.currentCoroutineContext().ensureActive()
                if (_searchQuery.value == bounded) _searchResults.value = results
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (_: Exception) { /* Local results remain available. */ }
            finally {
                if (kotlinx.coroutines.currentCoroutineContext().isActive && _searchQuery.value == bounded) _isSearching.value = false
            }
        }
    }

    fun toggleBookmark(mediaId: String) {
        val item = uiState.value.allCatalog.firstOrNull { it.id == mediaId }
        viewModelScope.launch(Dispatchers.IO) {
            val isBookmarked = bookmarksFlow.value.contains(mediaId)
            if (isBookmarked) {
                db.libraryDao().removeBookmark(mediaId)
            } else {
                if (item != null) synchronized(libraryCache) {
                    libraryCache.save(item)
                    libraryItems.value = libraryCache.read()
                }
                db.libraryDao().addBookmark(BookmarkEntity(mediaId, System.currentTimeMillis()))
            }
        }
    }

    fun playMediaItem(
        item: MediaItem,
        source: StreamSource? = null,
        episode: Episode? = null
    ) {
        if (item.mediaType != com.example.model.MediaType.MOVIE && episode == null) {
            playSeriesMain(item)
            return
        }
        val chosenSource = source ?: com.example.data.CapsuleOnline.choose(item, maxHeight = if (preferences.value.preferredQuality == "1080p") 1080 else 2160)
        val chosenUrl = com.example.data.CapsuleOnline.stream(item, chosenSource, episode)
        if (chosenUrl.isNullOrBlank()) {
            onlineJob?.cancel()
            onlineJob=viewModelScope.launch{
                _statusMessage.value="Capsule Online: проверяем источники…"
                val result=skazOnline.find(item,episode)
                kotlinx.coroutines.currentCoroutineContext().ensureActive()
                val selected=com.example.data.CapsuleOnline.choose(item.copy(sources=result.sources),maxHeight=if(preferences.value.preferredQuality=="1080p")1080 else 2160)
                if(selected==null){_statusMessage.value=if(result.sources.isEmpty())result.message else "Найдены потоки, но нет подходящего качества или озвучки. Проверьте настройки.";return@launch}
                _statusMessage.value=null
                startVerifiedPlayback(item,selected,episode,selected.url)
            }
            return
        }
        onlineJob?.cancel()
        startVerifiedPlayback(item,chosenSource,episode,chosenUrl)
    }

    private fun playSeriesMain(item: MediaItem) {
        onlineJob?.cancel()
        val current = uiState.value.allCatalog.firstOrNull { it.id == item.id } ?: item
        val history = uiState.value.historyMap[item.id]
        val seasons = current.seasons.sortedBy { it.seasonNumber }
        val season = history?.let { h -> seasons.firstOrNull { it.seasonNumber == h.seasonNumber } }
            ?: seasons.firstOrNull { it.seasonNumber > 0 } ?: seasons.firstOrNull()
        if (season == null) {
            if (_dispatchState.value.selectedMediaId != item.id) openDetail(item.id)
            _statusMessage.value = "Выберите сезон после загрузки карточки"
            return
        }
        onlineJob = viewModelScope.launch {
            try {
                val prefs = preferences.value
                val episodes = season.episodes.ifEmpty {
                    withContext(Dispatchers.Default) { catalogRepo.season(current, season.seasonNumber, prefs.preferredTmdbMirror, prefs.preferredImageMirror, prefs.tmdbApiKey) }
                }.sortedBy { it.episodeNumber }
                kotlinx.coroutines.currentCoroutineContext().ensureActive()
                val selected = history?.takeIf { it.seasonNumber == season.seasonNumber }?.let { h ->
                    episodes.firstOrNull { it.episodeNumber == h.episodeNumber }
                } ?: episodes.firstOrNull()
                if (selected == null) {
                    if (_dispatchState.value.selectedMediaId != item.id) openDetail(item.id)
                    _statusMessage.value = "CUB не вернул номера серий. Обновите карточку или выберите другой сезон."
                    return@launch
                }
                val enriched = current.copy(seasons = current.seasons.map {
                    if (it.seasonNumber == season.seasonNumber) it.copy(episodes = episodes) else it
                })
                _detailCache.update { (listOf(enriched) + it.filter { old -> old.id != enriched.id }).take(100) }
                // The existing episode-specific flow handles authorization and source verification.
                playMediaItem(enriched, episode = selected)
            } catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (_: Exception) { _statusMessage.value = "Не удалось загрузить серии. Попробуйте ещё раз." }
        }
    }

    private fun startVerifiedPlayback(item:MediaItem,chosenSource:StreamSource?,episode:Episode?,chosenUrl:String){
        rememberLibraryItem(item)
        val history = uiState.value.historyMap[item.id]
        val subtitle = when {
            episode != null -> "S%02d·E%02d  ${episode.title}".format(episode.seasonNumber, episode.episodeNumber)
            else -> item.tagline.ifBlank { "${item.year} · ${item.qualityBadge}" }
        }
        val resumeMs = if (history != null && history.fraction < 0.94f && (episode == null || history.seasonNumber == episode.seasonNumber && history.episodeNumber == episode.episodeNumber)) {
            history.positionMs
        } else {
            0L
        }

        startPlaybackSession(PlaybackRequest(
            mediaId = item.id, title = item.title, subtitle = subtitle,
            url = chosenUrl, voice = chosenSource?.voiceOver ?: "Оригинал",
            quality = chosenSource?.quality ?: item.qualityBadge,
            origin = if (episode != null) PlaybackOrigin.EPISODE else PlaybackOrigin.FILM,
            season = episode?.seasonNumber ?: 1, episode = episode?.episodeNumber ?: 1,
            resumePositionMs = resumeMs
        ))
    }

    fun playTrailer(item: MediaItem, candidate: com.example.data.TrailerCandidate, stream: com.example.data.NativeTrailerStream) {
        if (_dispatchState.value.selectedMediaId != item.id || candidate.provider != stream.provider ||
            !com.example.data.NativeTrailerResolver.validMedia(stream.url, stream.provider)) {
            _statusMessage.value = "Нет совместимого потока трейлера"
            return
        }
        onlineJob?.cancel()
        startPlaybackSession(PlaybackRequest(
            mediaId = "trailer_${item.id}_${candidate.url.hashCode()}",
            title = candidate.title, subtitle = item.title, url = stream.url,
            voice = stream.provider, quality = if (stream.height > 0) "${stream.height}p" else "Авто",
            origin = PlaybackOrigin.TRAILER
        ))
    }

    fun playExternalStream(title: String, streamUrl: String, voice: String, quality: String) {
        onlineJob?.cancel()
        startPlaybackSession(PlaybackRequest(
            mediaId = "ext_${streamUrl.hashCode()}", title = title.ifBlank { "Локальное видео" },
            subtitle = "Локальный файл", url = streamUrl, voice = voice, quality = quality,
            origin = PlaybackOrigin.LOCAL_FILE
        ))
    }

    private fun startPlaybackSession(request: PlaybackRequest) {
        if (!request.isValid()) {
            _statusMessage.value = "Недопустимый адрес воспроизведения"
            return
        }
        _statusMessage.value = null
        playerController.startPlayback(
            mediaId = request.mediaId, title = request.title, subtitle = request.subtitle,
            streamUrl = request.url, voiceOver = request.voice, quality = request.quality,
            seasonNumber = request.season, episodeNumber = request.episode,
            resumePositionMs = request.resumePositionMs, persistProgress = request.persistProgress
        )
        _dispatchState.update { it.copy(activePlayerMediaId = request.mediaId, activeOverlay = OverlayLayer.NONE) }
    }

    fun exitPlayer() {
        onlineJob?.cancel()
        playerController.stopAndReleaseSurface()
        _dispatchState.update { it.copy(activePlayerMediaId = null) }
    }

    fun clearWatchHistory() {
        viewModelScope.launch(Dispatchers.IO) {
            db.libraryDao().clearHistory()
            _statusMessage.value = "История просмотров очищена"
        }
    }

    fun benchmarkMirrors() {
        viewModelScope.launch {
            _isBenchmarkingMirrors.value = true
            try {
                _mirrors.value = LampaNetworkClient.benchmarkMirrors()
                _statusMessage.value = catalogRepo.checkTmdb(preferences.value.tmdbApiKey)
            } catch(e: kotlinx.coroutines.CancellationException) { throw e }
            catch(_: Exception) { _statusMessage.value = "Проверка соединения завершилась ошибкой" }
            finally { _isBenchmarkingMirrors.value = false }
        }
    }

    fun setTvDisplayMode(mode: TvDisplayMode) = viewModelScope.launch { prefsRepo.setTvDisplayMode(mode) }
    fun setReduceMotion(enabled: Boolean) = viewModelScope.launch { prefsRepo.setReduceMotion(enabled) }
    fun setAllowLanHttp(enabled: Boolean) = viewModelScope.launch { prefsRepo.setAllowLanHttp(enabled) }
    fun setTorServerUrl(url: String) = viewModelScope.launch { prefsRepo.setTorServerUrl(url) }
    fun setPreferredTmdbMirror(mirror: String) = viewModelScope.launch {
        prefsRepo.setPreferredTmdbMirror(mirror)
        refreshCatalog()
    }
    fun setTmdbApiKey(key:String)=viewModelScope.launch {
        prefsRepo.setTmdbApiKey(key)
        refreshCatalog()
        catalogueJob?.join()
        _statusMessage.value = catalogRepo.checkTmdb(key.trim().removePrefix("Bearer ").trim())
    }
    fun setPreferredImageMirror(mirror:String)=viewModelScope.launch { prefsRepo.setPreferredImageMirror(mirror);refreshCatalog() }
    fun setHeroEnabled(enabled:Boolean)=viewModelScope.launch { prefsRepo.setHeroEnabled(enabled) }
    fun setPreferredQuality(quality: String) = viewModelScope.launch { prefsRepo.setPreferredQuality(quality) }
    fun setAutoPlayNext(enabled: Boolean) = viewModelScope.launch { prefsRepo.setAutoPlayNextEpisode(enabled) }

    fun dismissStatusMessage() {
        _statusMessage.value = null
    }

    override fun onCleared() {
        super.onCleared()
        playerController.releaseAll()
    }
}
