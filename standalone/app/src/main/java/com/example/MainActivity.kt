package com.example

import android.app.PictureInPictureParams
import android.content.res.Configuration
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.data.TvDisplayMode
import com.example.model.AppDestination
import com.example.model.OverlayLayer
import com.example.ui.components.CinemaSideNavRail
import com.example.ui.components.FloatingGlassBottomBar
import com.example.ui.components.SourceSelectionDialog
import com.example.ui.screens.CollectionScreen
import com.example.ui.screens.DetailScreen
import com.example.ui.screens.HomeScreen
import com.example.ui.screens.PlayerScreen
import com.example.ui.screens.SearchScreen
import com.example.ui.screens.SettingsScreen
import com.example.ui.theme.LampaCinemaTheme
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite
import kotlinx.coroutines.delay

class MainActivity : ComponentActivity() {

    private val viewModel: CinemaViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent {
            val uiState by viewModel.uiState.collectAsStateWithLifecycle()
            val dispatch by viewModel.dispatchState.collectAsStateWithLifecycle()
            val prefs by viewModel.preferences.collectAsStateWithLifecycle()
            val playerState by viewModel.playerController.uiState.collectAsStateWithLifecycle()

            val canBackConsume = dispatch.activeOverlay != OverlayLayer.NONE ||
                dispatch.activePlayerMediaId != null ||
                dispatch.selectedMediaId != null ||
                dispatch.currentTab != AppDestination.HOME

            BackHandler(enabled = canBackConsume) {
                viewModel.handleBackPress()
            }

            BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
                val isTvDetected = when (prefs.tvDisplayMode) {
                    TvDisplayMode.TV -> true
                    TvDisplayMode.PHONE -> false
                    TvDisplayMode.AUTO -> maxWidth >= 760.dp || isTelevisionUiMode()
                }

                LampaCinemaTheme(
                    isTvLayout = isTvDetected,
                    reduceMotion = prefs.reduceMotion
                ) {
                    LampaCinemaRoot(
                        viewModel = viewModel,
                        uiState = uiState,
                        dispatch = dispatch,
                        prefs = prefs,
                        playerState = playerState,
                        isTvLayout = isTvDetected,
                        onEnterPip = { params ->
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && params != null) {
                                runCatching { enterPictureInPictureMode(params) }
                            }
                        }
                    )
                }
            }
        }
    }

    override fun onPictureInPictureModeChanged(
        isInPictureInPictureMode: Boolean,
        newConfig: Configuration
    ) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        viewModel.playerController.setPipMode(isInPictureInPictureMode)
    }

    override fun onPause() {
        super.onPause()
        val isPip = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) isInPictureInPictureMode else false
        if (!isPip) {
            viewModel.playerController.pause()
        }
    }

    private fun isTelevisionUiMode(): Boolean {
        val uiMode = resources.configuration.uiMode and Configuration.UI_MODE_TYPE_MASK
        return uiMode == Configuration.UI_MODE_TYPE_TELEVISION
    }
}

@Composable
private fun LampaCinemaRoot(
    viewModel: CinemaViewModel,
    uiState: MainCinemaUiState,
    dispatch: com.example.model.DispatchState,
    prefs: com.example.data.UserPreferences,
    playerState: com.example.model.PlayerUiState,
    isTvLayout: Boolean,
    onEnterPip: (PictureInPictureParams?) -> Unit
) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val tokens = LocalCinemaTokens.current
    val selectedItem = dispatch.selectedMediaId?.let { id ->
        uiState.allCatalog.firstOrNull { it.id == id }
    }

    // Auto-dismiss transient status banner
    LaunchedEffect(uiState.statusMessage) {
        if (uiState.statusMessage != null) {
            delay(3200L)
            viewModel.dismissStatusMessage()
        }
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(ObsidianVoid)
    ) {
        when {
            dispatch.activePlayerMediaId != null -> {
                PlayerScreen(
                    state = playerState,
                    controller = viewModel.playerController,
                    onExitPlayer = { viewModel.exitPlayer() },
                    onEnterPip = onEnterPip
                )
            }

            selectedItem != null -> {
                var showTrailers by remember(selectedItem.id){mutableStateOf(false)}
                if (showTrailers) com.example.ui.components.CapsuleTrailerDialog(
                    item = selectedItem,
                    onPlay = { candidate, stream ->
                        showTrailers = false
                        viewModel.playTrailer(selectedItem, candidate, stream)
                    },
                    onDismiss = { showTrailers = false }
                )
                val similar = uiState.relatedItems.filter{it.id!=selectedItem.id}.ifEmpty{
                    uiState.allCatalog.filter{it.id!=selectedItem.id&&it.mediaType==selectedItem.mediaType&&it.genres.any{g->g in selectedItem.genres}}.take(15)
                }

                DetailScreen(
                    item = selectedItem,
                    isBookmarked = uiState.bookmarkedIds.contains(selectedItem.id),
                    progress = uiState.historyMap[selectedItem.id],
                    similarItems = similar,
                    onBack = { viewModel.closeDetail() },
                    onPlayMain = { viewModel.playMediaItem(selectedItem) },
                    onPlayTrailer = { showTrailers=true },
                    onOpenSources = { viewModel.setOverlay(OverlayLayer.SOURCE_SHEET) },
                    onToggleBookmark = { viewModel.toggleBookmark(selectedItem.id) },
                    onPlayEpisode = { ep -> viewModel.playMediaItem(selectedItem, episode = ep) },
                    onLoadSeason = { number -> viewModel.loadSeason(selectedItem, number) },
                    onSelectSimilar = { sim -> viewModel.openDetail(sim.id) }
                )
            }

            else -> {
                Row(modifier = Modifier.fillMaxSize()) {
                    if (isTvLayout) {
                        CinemaSideNavRail(
                            currentTab = dispatch.currentTab,
                            onSelectTab = { viewModel.selectTab(it) }
                        )
                    }

                    Box(modifier = Modifier.weight(1f)) {
                        when (dispatch.currentTab) {
                            AppDestination.HOME -> HomeScreen(
                                uiState = uiState,
                                onSelectGenre = viewModel::selectGenre,
                                onOpenDetail = { viewModel.openDetail(it.id) },
                                onPlayItem = { viewModel.playMediaItem(it) },
                                onToggleBookmark = { viewModel.toggleBookmark(it.id) },
                                onRefresh = viewModel::refreshCatalog,
                                heroEnabled = prefs.heroEnabled,
                                onLoadMore = viewModel::loadMoreCatalog,
                                onLoadMoreDiscovery = viewModel::loadMoreDiscovery
                            )

                            AppDestination.SEARCH -> SearchScreen(
                                uiState = uiState,
                                onQueryChange = viewModel::updateSearchQuery,
                                onOpenDetail = { viewModel.openDetail(it.id) }
                            )

                            AppDestination.COLLECTION -> CollectionScreen(
                                uiState = uiState,
                                onOpenDetail = { viewModel.openDetail(it.id) },
                                onPlayLocalUri = { title, uri ->
                                    viewModel.playExternalStream(title, uri.toString(), "Локальный файл", "Original")
                                },
                                onClearHistory = viewModel::clearWatchHistory
                            )

                            AppDestination.EXTENSIONS -> com.example.ui.screens.ServicesScreen()

                            AppDestination.SETTINGS -> SettingsScreen(
                                prefs = prefs,
                                mirrorStatuses = uiState.mirrorStatuses,
                                isBenchmarking = uiState.isBenchmarkingMirrors,
                                onTvModeChange = viewModel::setTvDisplayMode,
                                onReduceMotionChange = viewModel::setReduceMotion,
                                onAutoPlayNextChange = viewModel::setAutoPlayNext,
                                onAllowLanHttpChange = viewModel::setAllowLanHttp,
                                onTorServerUrlSave = viewModel::setTorServerUrl,
                                onSelectTmdbMirror = viewModel::setPreferredTmdbMirror,
                                onTmdbKeySave = viewModel::setTmdbApiKey,
                                onSelectImageMirror = viewModel::setPreferredImageMirror,
                                onHeroEnabledChange = viewModel::setHeroEnabled,
                                onSelectQuality = viewModel::setPreferredQuality,
                                onBenchmarkMirrors = viewModel::benchmarkMirrors,
                                onClearHistory = viewModel::clearWatchHistory
                            )

                            else -> Unit
                        }

                        if (!isTvLayout) {
                            FloatingGlassBottomBar(
                                currentTab = dispatch.currentTab,
                                onSelectTab = { viewModel.selectTab(it) },
                                modifier = Modifier.align(Alignment.BottomCenter)
                            )
                        }
                    }
                }
            }
        }

        // Modal Overlays
        when (dispatch.activeOverlay) {
            OverlayLayer.SOURCE_SHEET -> {
                selectedItem?.let { item ->
                    SourceSelectionDialog(
                        title = item.title,
                        sources = item.sources,
                        onSelectSource = { src -> viewModel.playMediaItem(item, source = src) },
                        onDismiss = { viewModel.setOverlay(OverlayLayer.NONE) }
                    )
                }
            }

            else -> Unit
        }

        // Floating Status Feedback Pill
        AnimatedVisibility(
            visible = uiState.statusMessage != null,
            enter = fadeIn(),
            exit = fadeOut(),
            modifier = Modifier
                .align(Alignment.TopCenter)
                .statusBarsPadding()
                .padding(top = 12.dp, start = 20.dp, end = 20.dp)
        ) {
            uiState.statusMessage?.let { msg ->
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = BorderStroke(1.dp, tokens.glassBorder),
                    shadowElevation = 12.dp
                ) {
                    Text(
                        text = msg,
                        style = MaterialTheme.typography.bodyMedium,
                        color = SilkWhite,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp)
                    )
                }
            }
        }
    }
}
