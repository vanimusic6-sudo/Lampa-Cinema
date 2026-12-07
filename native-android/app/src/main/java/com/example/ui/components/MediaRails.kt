package com.example.ui.components

import kotlinx.coroutines.flow.collect
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Star
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import com.example.model.CinemaPlaybackState
import com.example.model.CinemaPresentation
import com.example.model.ContentRail
import com.example.model.GenreFilter
import com.example.model.MediaItem
import com.example.model.PlaybackProgress
import com.example.model.RailStyle
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.OutfitFontFamily
import com.example.ui.theme.SilkWhite

@Composable
fun GenreFilterStrip(
    selected: GenreFilter,
    onSelect: (GenreFilter) -> Unit,
    modifier: Modifier = Modifier,
    availableGenres: List<GenreFilter> = GenreFilter.entries
) {
    val tokens = LocalCinemaTokens.current
    LazyRow(
        modifier = modifier.fillMaxWidth(),
        contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding, vertical = 6.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(availableGenres, key = { it.name }) { genre ->
            val isSelected = genre == selected
            var focused by remember { mutableStateOf(false) }
            val bgColor by animateColorAsState(
                targetValue = when {
                    isSelected -> MaterialTheme.colorScheme.primary
                    focused -> SilkWhite.copy(alpha = 0.22f)
                    else -> tokens.glassBackground
                },
                label = "genreBg"
            )
            val scale by animateFloatAsState(
                targetValue = if (focused && !tokens.reduceMotion) 1.05f else 1f,
                animationSpec = spring(stiffness = Spring.StiffnessMedium),
                label = "genreScale"
            )

            Surface(
                shape = CircleShape,
                color = bgColor,
                border = BorderStroke(
                    width = if (focused) 2.dp else 1.dp,
                    color = when {
                        focused -> tokens.focusRing
                        isSelected -> MaterialTheme.colorScheme.primary
                        else -> tokens.glassBorder
                    }
                ),
                modifier = Modifier
                    .height(48.dp)
                    .graphicsLayer {
                        scaleX = scale
                        scaleY = scale
                    }
                    .onFocusChanged { focused = it.isFocused }
                    .focusable()
                    .clickable { onSelect(genre) }
                    .testTag("genre_chip_${genre.name}")
            ) {
                Box(
                    contentAlignment = Alignment.Center,
                    modifier = Modifier.padding(horizontal = 18.dp)
                ) {
                    Text(
                        text = genre.label,
                        style = MaterialTheme.typography.labelLarge,
                        color = SilkWhite
                    )
                }
            }
        }
    }
}

@Composable
fun CinemaContentRail(
    rail: ContentRail,
    historyMap: Map<String, PlaybackProgress>,
    onItemClick: (MediaItem) -> Unit,
    onPlayClick: (MediaItem) -> Unit,
    modifier: Modifier = Modifier,
    onNearEnd: (() -> Unit)? = null
) {
    val tokens = LocalCinemaTokens.current
    val rowState=androidx.compose.foundation.lazy.rememberLazyListState()
    val currentEnd by androidx.compose.runtime.rememberUpdatedState(onNearEnd)
    androidx.compose.runtime.LaunchedEffect(rowState,rail.id,rail.items.size){
        if(currentEnd==null)return@LaunchedEffect
        androidx.compose.runtime.snapshotFlow {
            val layout=rowState.layoutInfo
            val last=layout.visibleItemsInfo.lastOrNull()?.index?:-1
            rowState.isScrollInProgress&&last>=0&&last>=layout.totalItemsCount-3
        }.collect{nearEnd->if(nearEnd)currentEnd?.invoke()}
    }
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Column(modifier = Modifier.padding(horizontal = tokens.screenHorizontalPadding)) {
            Text(
                text = rail.title,
                style = MaterialTheme.typography.titleLarge,
                color = SilkWhite
            )
            if (rail.subtitle.isNotBlank()) {
                Text(
                    text = rail.subtitle,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        LazyRow(
            state = rowState,
            contentPadding = PaddingValues(horizontal = tokens.screenHorizontalPadding),
            horizontalArrangement = Arrangement.spacedBy(tokens.cardSpacing)
        ) {
            items(rail.items, key = { "${rail.id}_${it.id}" }) { item ->
                when (rail.style) {
                    RailStyle.TOP_TEN -> TopTenPosterCard(
                        item = item,
                        rank = item.isTopTenRank ?: 1,
                        onClick = { onItemClick(item) }
                    )
                    RailStyle.CONTINUE_WATCHING -> ContinueWatchingCard(
                        item = item,
                        progress = historyMap[item.id],
                        onClick = { onPlayClick(item) }
                    )
                    RailStyle.WIDE_BACKDROP -> WideBackdropCard(
                        item = item,
                        onClick = { onItemClick(item) }
                    )
                    RailStyle.POSTER -> PosterRailCard(
                        item = item,
                        onClick = { onItemClick(item) }
                    )
                }
            }
        }
    }
}

@Composable
fun PosterRailCard(
    item: MediaItem,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        targetValue = if (focused && !tokens.reduceMotion) 1.06f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessMediumLow),
        label = "posterScale"
    )
    val cardWidth = if (tokens.isTvLayout) 168.dp else 138.dp
    val cardHeight = if (tokens.isTvLayout) 252.dp else 206.dp

    Column(
        modifier = modifier
            .width(cardWidth)
            .zIndex(if (focused) 2f else 0f)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .onFocusChanged { focused = it.isFocused }
            .focusable()
            .clickable(onClick = onClick)
            .testTag("poster_card_${item.id}"),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(cardHeight)
                .clip(RoundedCornerShape(18.dp))
                .border(
                    width = if (focused) 2.5.dp else 1.dp,
                    color = if (focused) tokens.focusRing else tokens.glassBorder,
                    shape = RoundedCornerShape(18.dp)
                )
        ) {
            CinemaArtworkImage(
                imageUrl = item.posterUrl,
                title = item.title,
                accentColorHex = item.accentColorHex,
                contentDescription = item.title,
                modifier = Modifier.fillMaxSize()
            )
            // Rating & Quality overlay pill
            Row(
                modifier = Modifier
                    .align(Alignment.TopStart)
                    .padding(8.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(ObsidianVoid.copy(alpha = 0.78f))
                    .padding(horizontal = 6.dp, vertical = 3.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(3.dp)
            ) {
                Icon(
                    imageVector = Icons.Rounded.Star,
                    contentDescription = null,
                    tint = tokens.ratingGold,
                    modifier = Modifier.size(12.dp)
                )
                Text(
                    text = CinemaPresentation.formatRating(item.rating),
                    style = MaterialTheme.typography.labelSmall,
                    color = SilkWhite
                )
            }
        }

        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                text = item.title,
                style = MaterialTheme.typography.titleMedium,
                color = if (focused) SilkWhite else SilkWhite.copy(alpha = 0.92f),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = CinemaPresentation.buildMetaLine(item),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

@Composable
private fun TopTenPosterCard(
    item: MediaItem,
    rank: Int,
    onClick: () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        targetValue = if (focused && !tokens.reduceMotion) 1.06f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessMediumLow),
        label = "topTenScale"
    )
    val posterWidth = if (tokens.isTvLayout) 152.dp else 128.dp
    val posterHeight = if (tokens.isTvLayout) 224.dp else 190.dp

    Box(
        modifier = Modifier
            .width(posterWidth + 34.dp)
            .height(posterHeight + 28.dp)
            .zIndex(if (focused) 2f else 0f)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .onFocusChanged { focused = it.isFocused }
            .focusable()
            .clickable(onClick = onClick)
            .testTag("topten_card_${item.id}")
    ) {
        // Netflix-style monumental rank numeral
        Text(
            text = rank.toString(),
            fontFamily = OutfitFontFamily,
            fontWeight = FontWeight.Black,
            fontSize = if (tokens.isTvLayout) 108.sp else 92.sp,
            color = if (focused) MaterialTheme.colorScheme.primary else SilkWhite.copy(alpha = 0.18f),
            modifier = Modifier
                .align(Alignment.BottomStart)
                .offset(x = (-2).dp, y = (-12).dp)
        )

        Box(
            modifier = Modifier
                .align(Alignment.TopEnd)
                .width(posterWidth)
                .height(posterHeight)
                .clip(RoundedCornerShape(18.dp))
                .border(
                    width = if (focused) 2.5.dp else 1.dp,
                    color = if (focused) tokens.focusRing else tokens.glassBorder,
                    shape = RoundedCornerShape(18.dp)
                )
        ) {
            CinemaArtworkImage(
                imageUrl = item.posterUrl,
                title = item.title,
                accentColorHex = item.accentColorHex,
                contentDescription = "${rank}. ${item.title}",
                modifier = Modifier.fillMaxSize()
            )
            Box(
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .fillMaxWidth()
                    .background(
                        Brush.verticalGradient(
                            colors = listOf(Color.Transparent, ObsidianVoid.copy(alpha = 0.9f))
                        )
                    )
                    .padding(10.dp)
            ) {
                Text(
                    text = item.title,
                    style = MaterialTheme.typography.labelLarge,
                    color = SilkWhite,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}

@Composable
private fun ContinueWatchingCard(
    item: MediaItem,
    progress: PlaybackProgress?,
    onClick: () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        targetValue = if (focused && !tokens.reduceMotion) 1.05f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessMediumLow),
        label = "continueScale"
    )
    val cardWidth = if (tokens.isTvLayout) 280.dp else 236.dp
    val cardHeight = if (tokens.isTvLayout) 158.dp else 134.dp
    val fraction = progress?.fraction ?: 0.25f

    Column(
        modifier = Modifier
            .width(cardWidth)
            .zIndex(if (focused) 2f else 0f)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .onFocusChanged { focused = it.isFocused }
            .focusable()
            .clickable(onClick = onClick)
            .testTag("continue_card_${item.id}"),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(cardHeight)
                .clip(RoundedCornerShape(18.dp))
                .border(
                    width = if (focused) 2.5.dp else 1.dp,
                    color = if (focused) tokens.focusRing else tokens.glassBorder,
                    shape = RoundedCornerShape(18.dp)
                )
        ) {
            CinemaArtworkImage(
                imageUrl = item.backdropUrl.ifBlank { item.posterUrl },
                title = item.title,
                accentColorHex = item.accentColorHex,
                contentDescription = item.title,
                modifier = Modifier.fillMaxSize()
            )
            Box(
                modifier = Modifier
                    .align(Alignment.Center)
                    .size(44.dp)
                    .clip(CircleShape)
                    .background(ObsidianVoid.copy(alpha = 0.72f))
                    .border(1.dp, SilkWhite.copy(alpha = 0.4f), CircleShape),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.Rounded.PlayArrow,
                    contentDescription = "Продолжить",
                    tint = SilkWhite
                )
            }
            // Progress track bar
            Box(
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .fillMaxWidth()
                    .height(4.dp)
                    .background(SilkWhite.copy(alpha = 0.25f))
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxHeight()
                        .fillMaxWidth(fraction.coerceIn(0f, 1f))
                        .background(MaterialTheme.colorScheme.primary)
                )
            }
        }
        Text(
            text = item.title,
            style = MaterialTheme.typography.titleMedium,
            color = SilkWhite,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
        if (progress != null) {
            Text(
                text = progress.engineLabel.ifBlank { if (progress.durationMs > 0) "${CinemaPlaybackState.formatDurationMs(progress.positionMs)} / ${CinemaPlaybackState.formatDurationMs(progress.durationMs)}" else "${(progress.fraction*100).toInt()}%" },
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun WideBackdropCard(
    item: MediaItem,
    onClick: () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        targetValue = if (focused && !tokens.reduceMotion) 1.05f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessMediumLow),
        label = "wideScale"
    )
    val cardWidth = if (tokens.isTvLayout) 304.dp else 256.dp
    val cardHeight = if (tokens.isTvLayout) 172.dp else 146.dp

    Box(
        modifier = Modifier
            .width(cardWidth)
            .height(cardHeight)
            .zIndex(if (focused) 2f else 0f)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .clip(RoundedCornerShape(20.dp))
            .border(
                width = if (focused) 2.5.dp else 1.dp,
                color = if (focused) tokens.focusRing else tokens.glassBorder,
                shape = RoundedCornerShape(20.dp)
            )
            .onFocusChanged { focused = it.isFocused }
            .focusable()
            .clickable(onClick = onClick)
            .testTag("wide_card_${item.id}")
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
                        0.2f to Color.Transparent,
                        1.0f to ObsidianVoid.copy(alpha = 0.92f)
                    )
                )
        )
        Row(
            modifier = Modifier
                .align(Alignment.TopEnd)
                .padding(10.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(ObsidianVoid.copy(alpha = 0.72f))
                .padding(horizontal = 8.dp, vertical = 4.dp)
        ) {
            Text(
                text = item.qualityBadge,
                style = MaterialTheme.typography.labelSmall,
                color = tokens.ratingGold
            )
        }
        Column(
            modifier = Modifier
                .align(Alignment.BottomStart)
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Text(
                text = item.title,
                style = MaterialTheme.typography.titleMedium,
                color = SilkWhite,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = CinemaPresentation.buildMetaLine(item),
                style = MaterialTheme.typography.bodyMedium,
                color = SilkWhite.copy(alpha = 0.76f),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}
