package com.example.ui.screens

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.VideoLibrary
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import com.example.MainCinemaUiState
import com.example.model.MediaItem
import com.example.ui.components.PosterRailCard
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite

@Composable
fun CollectionScreen(
    uiState: MainCinemaUiState,
    onOpenDetail: (MediaItem) -> Unit,
    onPlayLocalUri: (title: String, uri: Uri) -> Unit,
    onClearHistory: () -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    val bookmarkedItems = uiState.allCatalog.filter { uiState.bookmarkedIds.contains(it.id) }
    val historyItems = uiState.historyMap.values
        .sortedByDescending { it.updatedAtMs }
        .mapNotNull { prog -> uiState.allCatalog.find { it.id == prog.mediaId } }

    // Zero-permission Android SAF Document Picker (Google Play policy compliant)
    val videoPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            val label = uri.lastPathSegment?.substringAfterLast('/') ?: "Локальное видео"
            onPlayLocalUri(label, uri)
        }
    }

    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .background(ObsidianVoid)
            .statusBarsPadding(),
        contentPadding = PaddingValues(bottom = if (tokens.isTvLayout) 48.dp else 112.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        item(key = "collection_header") {
            Column(
                modifier = Modifier
                    .padding(horizontal = tokens.screenHorizontalPadding)
                    .padding(top = 14.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = "Моя коллекция",
                    style = MaterialTheme.typography.headlineMedium,
                    color = SilkWhite
                )

                Surface(
                    shape = RoundedCornerShape(20.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = BorderStroke(1.dp, tokens.glassBorder),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Column(
                            modifier = Modifier.weight(1f),
                            verticalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Text(
                                text = "Локальный видеофайл",
                                style = MaterialTheme.typography.titleMedium,
                                color = SilkWhite
                            )
                            Text(
                                text = "Воспроизвести MP4/MKV/WEBM с устройства без разрешений на память.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Spacer(modifier = Modifier.width(12.dp))
                        Button(
                            onClick = { videoPicker.launch(arrayOf("video/*")) },
                            shape = RoundedCornerShape(14.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                            modifier = Modifier
                                .height(48.dp)
                                .testTag("pick_local_video")
                        ) {
                            Icon(Icons.Rounded.VideoLibrary, contentDescription = null)
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Открыть",maxLines=1)
                        }
                    }
                }
            }
        }

        item(key = "bookmarks_section") {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "Избранное (${bookmarkedItems.size})",
                    style = MaterialTheme.typography.titleLarge,
                    color = SilkWhite,
                    modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)
                )
                if (bookmarkedItems.isEmpty()) {
                    Text(
                        text = "Добавляйте фильмы и сериалы в избранное — они появятся здесь.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)
                    )
                } else {
                    LazyRow(
                        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
                        horizontalArrangement = Arrangement.spacedBy(tokens.cardSpacing)
                    ) {
                        items(bookmarkedItems, key = { "fav_${it.id}" }) { item ->
                            PosterRailCard(item = item, onClick = { onOpenDetail(item) })
                        }
                    }
                }
            }
        }

        item(key = "history_section") {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = tokens.screenHorizontalPadding),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "История просмотров (${historyItems.size})",
                        modifier=Modifier.weight(1f),
                        style = MaterialTheme.typography.titleLarge,
                        color = SilkWhite
                    )
                    if (historyItems.isNotEmpty()) {
                        OutlinedButton(
                            onClick = onClearHistory,
                            border = BorderStroke(1.dp, tokens.glassBorder),
                            modifier = Modifier
                                .height(48.dp)
                                .testTag("clear_history_button")
                        ) {
                            Icon(Icons.Rounded.DeleteOutline, contentDescription = null, tint = SilkWhite)
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Очистить", color = SilkWhite)
                        }
                    }
                }
                if (historyItems.isEmpty()) {
                    Text(
                        text = "Запустите любой фильм или серию — прогресс сохранится автоматически.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)
                    )
                } else {
                    LazyRow(
                        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
                        horizontalArrangement = Arrangement.spacedBy(tokens.cardSpacing)
                    ) {
                        items(historyItems, key = { "hist_${it.id}" }) { item ->
                            PosterRailCard(item = item, onClick = { onOpenDetail(item) })
                        }
                    }
                }
            }
        }
    }
}
