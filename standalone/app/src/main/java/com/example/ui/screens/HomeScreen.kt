package com.example.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.MainCinemaUiState
import com.example.model.GenreFilter
import com.example.model.MediaItem
import com.example.ui.components.CinemaContentRail
import com.example.ui.components.GenreFilterStrip
import com.example.ui.components.HeroCarousel
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid

@Composable
fun HomeScreen(
    uiState: MainCinemaUiState,
    onSelectGenre: (GenreFilter) -> Unit,
    onOpenDetail: (MediaItem) -> Unit,
    onPlayItem: (MediaItem) -> Unit,
    onToggleBookmark: (MediaItem) -> Unit,
    onRefresh: () -> Unit,
    heroEnabled:Boolean=true,
    onLoadMore:()->Unit={},
    onLoadMoreDiscovery:()->Unit={},
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current

    if (uiState.isLoading && uiState.allCatalog.isEmpty()) {
        Box(
            modifier = modifier
                .fillMaxSize()
                .background(ObsidianVoid),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
                Text(
                    text = "Загрузка витрины Lampa Cinema…",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
        return
    }

    val listState = androidx.compose.foundation.lazy.rememberLazyListState()
    val latestLoadMore = androidx.compose.runtime.rememberUpdatedState(onLoadMoreDiscovery)
    androidx.compose.runtime.LaunchedEffect(listState, uiState.selectedGenre, uiState.rails.size, uiState.isLoadingDiscovery, uiState.discoveryExhausted, uiState.discoveryFailed, uiState.isLoading) {
        if (uiState.selectedGenre != GenreFilter.ALL || uiState.discoveryExhausted || uiState.discoveryFailed || uiState.isLoadingDiscovery || uiState.isLoading) return@LaunchedEffect
        androidx.compose.runtime.snapshotFlow {
            val layout = listState.layoutInfo
            val last = layout.visibleItemsInfo.lastOrNull()?.index ?: -1
            last >= 0 && last >= layout.totalItemsCount - 3
        }.collect { nearEnd -> if (nearEnd) latestLoadMore.value() }
    }

    LazyColumn(
        state = listState,
        modifier = modifier
            .fillMaxSize()
            .background(ObsidianVoid),
        contentPadding = PaddingValues(bottom = if (tokens.isTvLayout) 48.dp else 112.dp)
    ) {
        if(heroEnabled&&uiState.heroItems.isNotEmpty())item(key = "hero_carousel") {
            HeroCarousel(
                items = uiState.heroItems,
                bookmarkedIds = uiState.bookmarkedIds,
                onPlayClick = onPlayItem,
                onDetailClick = onOpenDetail,
                onBookmarkClick = onToggleBookmark
            )
        }

        item(key = "genre_strip") {
            Spacer(modifier = Modifier.height(6.dp))
            GenreFilterStrip(
                selected = uiState.selectedGenre,
                onSelect = onSelectGenre
            )
            Spacer(modifier = Modifier.height(4.dp))
        }

        items(uiState.rails, key = { it.id }) { rail ->
            CinemaContentRail(
                rail = rail,
                historyMap = uiState.historyMap,
                onItemClick = onOpenDetail,
                onPlayClick = onPlayItem,
                onNearEnd = if(rail.id.startsWith("discover_") || rail.style==com.example.model.RailStyle.TOP_TEN || rail.style==com.example.model.RailStyle.CONTINUE_WATCHING) null else onLoadMore
            )
        }

        if (uiState.discoveryFailed && uiState.selectedGenre == GenreFilter.ALL) {
            item(key="discovery_retry") {
                Column(Modifier.fillMaxWidth().padding(16.dp), horizontalAlignment=Alignment.CenterHorizontally) {
                    Text("Не удалось загрузить следующую подборку", color=MaterialTheme.colorScheme.onSurfaceVariant)
                    androidx.compose.material3.OutlinedButton(onClick=onLoadMoreDiscovery) { Text("Повторить") }
                }
            }
        }
        if (uiState.isLoadingDiscovery && uiState.selectedGenre == GenreFilter.ALL) {
            item(key="discovery_loading") {
                Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment=Alignment.Center) {
                    CircularProgressIndicator(modifier=Modifier.height(24.dp),strokeWidth=2.dp)
                }
            }
        }

        if (uiState.rails.isEmpty()) {
            item(key = "empty_genre") {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(32.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(if (uiState.allCatalog.isEmpty()) "Каталог недоступен" else "По выбранному фильтру пока нет карточек.", style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        androidx.compose.material3.OutlinedButton(onClick = onRefresh) { Text("Обновить") }
                    }
                }
            }
        }
    }
}
