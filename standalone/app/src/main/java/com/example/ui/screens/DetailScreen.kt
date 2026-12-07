package com.example.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Bookmark
import androidx.compose.material.icons.rounded.BookmarkBorder
import androidx.compose.material.icons.rounded.Movie
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Star
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.model.CinemaPresentation
import com.example.model.Episode
import com.example.model.MediaItem
import com.example.model.PlaybackProgress
import com.example.ui.components.CinemaArtworkImage
import com.example.ui.components.PosterRailCard
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite

@Composable
fun DetailScreen(
    item: MediaItem,
    isBookmarked: Boolean,
    progress: PlaybackProgress?,
    similarItems: List<MediaItem>,
    onBack: () -> Unit,
    onPlayMain: () -> Unit,
    onPlayTrailer: () -> Unit,
    onOpenSources: () -> Unit,
    onToggleBookmark: () -> Unit,
    onPlayEpisode: (Episode) -> Unit,
    onLoadSeason: (Int) -> Unit,
    onSelectSimilar: (MediaItem) -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    var selectedSeasonIndex by remember(item.id) { mutableIntStateOf(0) }
    val activeSeason = item.seasons.getOrNull(selectedSeasonIndex)
    androidx.compose.runtime.LaunchedEffect(item.id, activeSeason?.seasonNumber) { activeSeason?.let { if (it.episodes.isEmpty()) onLoadSeason(it.seasonNumber) } }

    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .background(ObsidianVoid),
        contentPadding = PaddingValues(bottom = 48.dp)
    ) {
        // Immersive Apple TV / Ivi Header
        item(key = "detail_hero") {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(if (tokens.isTvLayout) 410.dp else 430.dp)
            ) {
                CinemaArtworkImage(
                    imageUrl = item.backdropUrl.ifBlank { item.posterUrl },
                    title = item.title,
                    accentColorHex = item.accentColorHex,
                    contentDescription = item.title,
                    showFallbackTitle = false,
                    modifier = Modifier.fillMaxSize()
                )
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(
                            Brush.verticalGradient(
                                0.0f to ObsidianVoid.copy(alpha = 0.45f),
                                0.55f to ObsidianVoid.copy(alpha = 0.25f),
                                1.0f to ObsidianVoid
                            )
                        )
                )

                // Top bar navigation
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .statusBarsPadding()
                        .padding(horizontal = tokens.screenHorizontalPadding, vertical = 12.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Surface(
                        shape = CircleShape,
                        color = ObsidianVoid.copy(alpha = 0.72f),
                        border = BorderStroke(1.dp, tokens.glassBorder)
                    ) {
                        IconButton(
                            onClick = onBack,
                            modifier = Modifier
                                .size(48.dp)
                                .testTag("detail_back")
                        ) {
                            Icon(
                                imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                                contentDescription = "Назад",
                                tint = SilkWhite
                            )
                        }
                    }

                    Surface(
                        shape = CircleShape,
                        color = ObsidianVoid.copy(alpha = 0.72f),
                        border = BorderStroke(1.dp, tokens.glassBorder)
                    ) {
                        IconButton(
                            onClick = onToggleBookmark,
                            modifier = Modifier
                                .size(48.dp)
                                .testTag("detail_bookmark_top")
                        ) {
                            Icon(
                                imageVector = if (isBookmarked) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder,
                                contentDescription = "Избранное",
                                tint = if (isBookmarked) tokens.ratingGold else SilkWhite
                            )
                        }
                    }
                }

                // Bottom hero title + dual rating pills
                Column(
                    modifier = Modifier
                        .align(Alignment.BottomStart)
                        .padding(horizontal = tokens.screenHorizontalPadding, vertical = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        RatingChip(label = "TMDB", score = CinemaPresentation.formatRating(item.rating), gold = true)
                        if (item.kpRating > 0) RatingChip(label = "KP", score = CinemaPresentation.formatRating(item.kpRating), gold = false)
                        if (item.qualityBadge.isNotBlank()) Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = SilkWhite.copy(alpha = 0.14f)
                        ) {
                            Text(
                                text = item.qualityBadge,
                                style = MaterialTheme.typography.labelSmall,
                                color = SilkWhite,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 5.dp)
                            )
                        }
                    }

                    Text(
                        text = item.title,
                        maxLines=3,overflow=TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.headlineLarge,
                        color = SilkWhite
                    )
                    if (item.originalTitle.isNotBlank()) {
                        Text(
                            text = "${item.originalTitle} · ${CinemaPresentation.buildMetaLine(item)}",
                            maxLines=2,overflow=TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }

        // Primary Action Buttons Row
        item(key = "detail_actions") {
            Column(
                modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Button(
                        onClick = onPlayMain,
                        shape = RoundedCornerShape(16.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min=50.dp)
                            .testTag("detail_play_button")
                    ) {
                        Icon(Icons.Rounded.PlayArrow, contentDescription = null)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(
                            text = if (progress != null && progress.positionMs > 5000L) "Продолжить" else "Смотреть",
                            maxLines=2,overflow=TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.Bold)
                        )
                    }

                    if (item.sources.size > 1) OutlinedButton(
                        onClick = onOpenSources,
                        shape = RoundedCornerShape(16.dp),
                        border = BorderStroke(1.dp, tokens.glassBorder),
                        modifier = Modifier
                            .heightIn(min=50.dp)
                            .testTag("detail_sources_button")
                    ) {
                        Icon(Icons.Rounded.Tune, contentDescription = null, tint = SilkWhite)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("Источники (${item.sources.size})", color = SilkWhite)
                    }
                }

                run {
                    OutlinedButton(
                        onClick = onPlayTrailer,
                        shape = RoundedCornerShape(16.dp),
                        border = BorderStroke(1.dp, tokens.glassBorder),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min=48.dp)
                            .testTag("detail_trailer_button")
                    ) {
                        Icon(Icons.Rounded.Movie, contentDescription = null, tint = tokens.ratingGold)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Смотреть трейлер", color = SilkWhite)
                    }
                }

                if (item.tagline.isNotBlank() && item.tagline != item.overview) Text(item.tagline, style = MaterialTheme.typography.bodyMedium, color = tokens.ratingGold)
                Text(
                    text = item.overview,
                    style = MaterialTheme.typography.bodyLarge,
                    color = SilkWhite.copy(alpha = 0.88f)
                )
            }
        }

        // Seasons & Episodes (if series)
        if (item.seasons.isNotEmpty() && activeSeason != null) {
            item(key = "seasons_section") {
                Column(
                    modifier = Modifier.padding(top = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        text = "Сезоны и серии",
                        style = MaterialTheme.typography.titleLarge,
                        color = SilkWhite,
                        modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)
                    )
                    LazyRow(
                        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        items(item.seasons.size) { index ->
                            val season = item.seasons[index]
                            val selected = index == selectedSeasonIndex
                            Surface(
                                shape = CircleShape,
                                color = if (selected) MaterialTheme.colorScheme.primary else tokens.glassBackground,
                                border = BorderStroke(1.dp, tokens.glassBorder),
                                modifier = Modifier
                                    .height(44.dp)
                                    .clickable { selectedSeasonIndex = index }
                            ) {
                                Box(
                                    contentAlignment = Alignment.Center,
                                    modifier = Modifier.padding(horizontal = 18.dp)
                                ) {
                                    Text(
                                        text = season.title,
                                        style = MaterialTheme.typography.labelLarge,
                                        color = SilkWhite
                                    )
                                }
                            }
                        }
                    }

                    if(activeSeason.episodes.isEmpty()) {
                        Text("Данные серий пока недоступны. Для расширенных данных TMDB проверьте ключ в настройках.", modifier=Modifier.padding(horizontal=tokens.screenHorizontalPadding),style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
                        OutlinedButton(onClick={onLoadSeason(activeSeason.seasonNumber)},modifier=Modifier.padding(horizontal=tokens.screenHorizontalPadding)){Text("Обновить серии")}
                    }
                    LazyRow(
                        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        items(activeSeason.episodes, key = { it.id }) { ep ->
                            Surface(
                                shape = RoundedCornerShape(18.dp),
                                color = MaterialTheme.colorScheme.surface,
                                border = BorderStroke(1.dp, tokens.glassBorder),
                                modifier = Modifier
                                    .width(248.dp)
                                    .clickable { onPlayEpisode(ep) }
                                    .testTag("episode_card_${ep.id}")
                            ) {
                                Column {
                                    Box(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .height(132.dp)
                                    ) {
                                        CinemaArtworkImage(
                                            imageUrl = ep.stillUrl,
                                            title = ep.title,
                                            accentColorHex = item.accentColorHex,
                                            contentDescription = ep.title,
                                            modifier = Modifier.fillMaxSize()
                                        )
                                        Surface(
                                            shape = RoundedCornerShape(8.dp),
                                            color = ObsidianVoid.copy(alpha = 0.78f),
                                            modifier = Modifier
                                                .align(Alignment.TopStart)
                                                .padding(8.dp)
                                        ) {
                                            Text(
                                                text = "Серия ${ep.episodeNumber}" + if (ep.durationMinutes > 0) " · ${ep.durationMinutes}м" else "",
                                                style = MaterialTheme.typography.labelSmall,
                                                color = SilkWhite,
                                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                                            )
                                        }
                                    }
                                    Column(
                                        modifier = Modifier.padding(12.dp),
                                        verticalArrangement = Arrangement.spacedBy(4.dp)
                                    ) {
                                        Text(
                                            text = ep.title,
                                            style = MaterialTheme.typography.titleMedium,
                                            color = SilkWhite,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        Text(
                                            text = ep.overview,
                                            style = MaterialTheme.typography.bodyMedium,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            maxLines = 2,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Cast & Crew
        if (item.cast.isNotEmpty()) {
            item(key = "cast_section") {
                Column(
                    modifier = Modifier.padding(top = 18.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        text = "В главных ролях",
                        style = MaterialTheme.typography.titleLarge,
                        color = SilkWhite,
                        modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)
                    )
                    LazyRow(
                        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        items(item.cast, key = { it.id }) { person ->
                            Surface(
                                shape = RoundedCornerShape(16.dp),
                                color = MaterialTheme.colorScheme.surface,
                                border = BorderStroke(1.dp, tokens.glassBorder),
                                modifier = Modifier.width(172.dp)
                            ) {
                                Row(
                                    modifier = Modifier.padding(12.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(42.dp)
                                            .clip(CircleShape)
                                            .background(Color(person.avatarColorHex)),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Text(
                                            text = person.name.take(1),
                                            style = MaterialTheme.typography.titleMedium,
                                            color = SilkWhite
                                        )
                                    }
                                    Column {
                                        Text(
                                            text = person.name,
                                            style = MaterialTheme.typography.labelLarge,
                                            color = SilkWhite,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        Text(
                                            text = person.role,
                                            style = MaterialTheme.typography.bodyMedium,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        item(key="cub_comments"){com.example.ui.components.CubCommentsSection(item)}

        // Similar Titles
        if (similarItems.isNotEmpty()) {
            item(key = "similar_section") {
                Column(
                    modifier = Modifier.padding(top = 20.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        text = "Рекомендации и похожее",
                        style = MaterialTheme.typography.titleLarge,
                        color = SilkWhite,
                        modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)
                    )
                    LazyRow(
                        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
                        horizontalArrangement = Arrangement.spacedBy(tokens.cardSpacing)
                    ) {
                        items(similarItems, key = { "sim_${it.id}" }) { sim ->
                            PosterRailCard(item = sim, onClick = { onSelectSimilar(sim) })
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RatingChip(label: String, score: String, gold: Boolean) {
    val tokens = LocalCinemaTokens.current
    Surface(
        shape = RoundedCornerShape(8.dp),
        color = if (gold) tokens.ratingGold.copy(alpha = 0.2f) else tokens.glassBackground,
        border = BorderStroke(1.dp, if (gold) tokens.ratingGold.copy(alpha = 0.5f) else tokens.glassBorder)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            if (gold) {
                Icon(
                    imageVector = Icons.Rounded.Star,
                    contentDescription = null,
                    tint = tokens.ratingGold,
                    modifier = Modifier.size(13.dp)
                )
            }
            Text(
                text = "$label $score",
                style = MaterialTheme.typography.labelSmall,
                color = if (gold) tokens.ratingGold else SilkWhite
            )
        }
    }
}
