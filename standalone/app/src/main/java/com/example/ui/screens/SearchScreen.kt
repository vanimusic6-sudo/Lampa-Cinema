package com.example.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Clear
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import com.example.MainCinemaUiState
import com.example.model.MediaItem
import com.example.model.MediaType
import com.example.ui.components.PosterRailCard
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite

@Composable
fun SearchScreen(
    uiState: MainCinemaUiState,
    onQueryChange: (String) -> Unit,
    onOpenDetail: (MediaItem) -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    val filteredItems = remember(uiState.searchQuery, uiState.allCatalog,uiState.searchResults) {
        val q = uiState.searchQuery.trim()
        if (q.isEmpty()) {
            uiState.allCatalog
        } else {
            (uiState.searchResults + uiState.allCatalog.filter { item ->
                item.title.contains(q, ignoreCase = true) ||
                    item.originalTitle.contains(q, ignoreCase = true) ||
                    item.genres.any { it.contains(q, ignoreCase = true) } ||
                    item.overview.contains(q, ignoreCase = true)
            }).distinctBy{it.id}
        }
    }

    BoxWithConstraints(
        modifier = modifier
            .fillMaxSize()
            .background(ObsidianVoid)
            .statusBarsPadding()
    ) {
        val columns = when {
            maxWidth >= 960.dp -> 5
            maxWidth >= 640.dp -> 4
            else -> 2
        }

        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(horizontal = tokens.screenHorizontalPadding)
        ) {
            Spacer(modifier = Modifier.height(14.dp))
            Text(
                text = "Поиск по каталогу",
                style = MaterialTheme.typography.headlineMedium,
                color = SilkWhite
            )
            Spacer(modifier = Modifier.height(12.dp))

            OutlinedTextField(
                value = uiState.searchQuery,
                onValueChange = onQueryChange,
                placeholder = { Text("Название, жанр или настроение…") },
                leadingIcon = {
                    Icon(Icons.Rounded.Search, contentDescription = null, tint = SilkWhite)
                },
                trailingIcon = {
                    if (uiState.searchQuery.isNotEmpty()) {
                        IconButton(
                            onClick = { onQueryChange("") },
                            modifier = Modifier.testTag("clear_search_button")
                        ) {
                            Icon(Icons.Rounded.Clear, contentDescription = "Очистить", tint = SilkWhite)
                        }
                    }
                },
                singleLine = true,
                shape = RoundedCornerShape(18.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedContainerColor = MaterialTheme.colorScheme.surface,
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                    unfocusedBorderColor = tokens.glassBorder,
                    focusedTextColor = SilkWhite,
                    unfocusedTextColor = SilkWhite
                ),
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("search_input")
            )

            Spacer(modifier = Modifier.height(12.dp))

            LazyVerticalGrid(
                columns = GridCells.Fixed(columns),
                contentPadding = PaddingValues(bottom = if (tokens.isTvLayout) 40.dp else 112.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
                modifier = Modifier.fillMaxSize()
            ) {
                val sections=listOf(MediaType.MOVIE to "Фильмы",MediaType.SERIES to "Сериалы",MediaType.ANIME to "Аниме")
                sections.forEach{(kind,label)->
                    val cards=filteredItems.filter{it.mediaType==kind}
                    if(cards.isNotEmpty()){
                        item(key="section_$kind",span={GridItemSpan(maxLineSpan)}){
                            Text(label,style=MaterialTheme.typography.titleLarge,color=SilkWhite,modifier=Modifier.padding(top=8.dp,bottom=2.dp))
                        }
                        items(cards,key={"search_"+it.id}){item->
                            PosterRailCard(item,onClick={onOpenDetail(item)},modifier=Modifier.fillMaxWidth())
                        }
                    }
                }
                if (uiState.isSearching) item(key="search_loading",span={GridItemSpan(maxLineSpan)}) {
                    Row(
                        modifier=Modifier.fillMaxWidth().padding(16.dp),
                        horizontalArrangement=Arrangement.spacedBy(12.dp),
                        verticalAlignment=Alignment.CenterVertically
                    ) {
                        androidx.compose.material3.CircularProgressIndicator(
                            modifier=Modifier.size(20.dp), strokeWidth=2.dp
                        )
                        Text("Ищем в каталоге…",color=MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                } else if(filteredItems.isEmpty()&&uiState.searchQuery.isNotBlank())item(key="search_empty",span={GridItemSpan(maxLineSpan)}){
                    Text(if(uiState.searchQuery.trim().length<2) "Введите хотя бы два символа" else "Нет результатов",color=MaterialTheme.colorScheme.onSurfaceVariant,modifier=Modifier.padding(16.dp))
                }
            }
        }
    }
}
