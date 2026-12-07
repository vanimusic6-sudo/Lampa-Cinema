package com.example.ui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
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
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Bookmark
import androidx.compose.material.icons.rounded.BookmarkBorder
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Star
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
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
import com.example.model.CinemaPresentation
import com.example.model.MediaItem
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite
import kotlinx.coroutines.delay

@Composable
fun HeroCarousel(
    items: List<MediaItem>,
    bookmarkedIds: Set<String>,
    onPlayClick: (MediaItem) -> Unit,
    onDetailClick: (MediaItem) -> Unit,
    onBookmarkClick: (MediaItem) -> Unit,
    modifier: Modifier = Modifier
) {
    if (items.isEmpty()) return
    val tokens = LocalCinemaTokens.current
    val pagerState = rememberPagerState(pageCount = { items.size })

    if (!tokens.reduceMotion && items.size > 1) {
        LaunchedEffect(pagerState.settledPage, pagerState.isScrollInProgress, items.map { it.id }) {
            if (pagerState.isScrollInProgress) return@LaunchedEffect
            delay(6500L)
            if (!pagerState.isScrollInProgress) {
                val next = (pagerState.currentPage + 1) % items.size
                pagerState.animateScrollToPage(next)
            }
        }
    }

    val heroHeight = if (tokens.isTvLayout) 440.dp else 490.dp

    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(heroHeight)
    ) {
        HorizontalPager(
            state = pagerState,
            key = { page -> items.getOrNull(page)?.id ?: "hero-$page" },
            modifier = Modifier.fillMaxSize()
        ) { page ->
            val item = items.getOrNull(page) ?: return@HorizontalPager
            val isBookmarked = bookmarkedIds.contains(item.id)
            HeroSlide(
                item = item,
                isBookmarked = isBookmarked,
                isTv = tokens.isTvLayout,
                onPlay = { onPlayClick(item) },
                onDetail = { onDetailClick(item) },
                onBookmark = { onBookmarkClick(item) }
            )
        }

        // Apple TV style capsule page indicators
        Row(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            repeat(items.size) { index ->
                val selected = pagerState.currentPage == index
                val width by animateDpAsState(
                    targetValue = if (selected) 24.dp else 7.dp,
                    animationSpec = spring(stiffness = Spring.StiffnessMediumLow),
                    label = "heroDotWidth"
                )
                val color by animateColorAsState(
                    targetValue = if (selected) SilkWhite else SilkWhite.copy(alpha = 0.32f),
                    label = "heroDotColor"
                )
                Box(
                    modifier = Modifier
                        .height(6.dp)
                        .width(width)
                        .clip(CircleShape)
                        .background(color)
                )
            }
        }
    }
}

@Composable
private fun HeroSlide(
    item: MediaItem,
    isBookmarked: Boolean,
    isTv: Boolean,
    onPlay: () -> Unit,
    onDetail: () -> Unit,
    onBookmark: () -> Unit
) {
    val tokens = LocalCinemaTokens.current

    Box(modifier = Modifier.fillMaxSize()) {
        CinemaArtworkImage(
            imageUrl = item.backdropUrl.ifBlank { item.posterUrl },
            title = item.title,
            accentColorHex = item.accentColorHex,
            contentDescription = item.title,
            showFallbackTitle = false,
            modifier = Modifier.fillMaxSize()
        )

        // Multi-stop cinematic scrim (vertical obsidian fade + horizontal TV left fade)
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        0.0f to ObsidianVoid.copy(alpha = 0.35f),
                        0.45f to ObsidianVoid.copy(alpha = 0.15f),
                        0.72f to ObsidianVoid.copy(alpha = 0.72f),
                        1.0f to ObsidianVoid
                    )
                )
        )
        if (isTv) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(
                        Brush.horizontalGradient(
                            0.0f to ObsidianVoid.copy(alpha = 0.92f),
                            0.48f to ObsidianVoid.copy(alpha = 0.62f),
                            0.82f to Color.Transparent
                        )
                    )
            )
        }

        Column(
            modifier = Modifier
                .align(if (isTv) Alignment.CenterStart else Alignment.BottomStart)
                .statusBarsPadding()
                .padding(
                    start = tokens.screenHorizontalPadding,
                    end = tokens.screenHorizontalPadding,
                    bottom = if (isTv) 36.dp else 32.dp,
                    top = 24.dp
                )
                .fillMaxWidth(if (isTv) 0.62f else 1f),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            // Badges Row (Ivi Rating + Quality + Year)
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = tokens.ratingGold.copy(alpha = 0.18f),
                    border = BorderStroke(1.dp, tokens.ratingGold.copy(alpha = 0.45f))
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Star,
                            contentDescription = null,
                            tint = tokens.ratingGold,
                            modifier = Modifier.size(14.dp)
                        )
                        Text(
                            text = CinemaPresentation.formatRating(item.rating),
                            style = MaterialTheme.typography.labelLarge,
                            color = tokens.ratingGold
                        )
                    }
                }

                if (item.qualityBadge.isNotBlank()) Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = SilkWhite.copy(alpha = 0.14f),
                    border = BorderStroke(1.dp, tokens.glassBorder)
                ) {
                    Text(
                        text = item.qualityBadge,
                        style = MaterialTheme.typography.labelSmall,
                        color = SilkWhite,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 5.dp)
                    )
                }

                if (item.ageRating.isNotBlank()) {
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = ObsidianVoid.copy(alpha = 0.55f),
                        border = BorderStroke(1.dp, tokens.glassBorder)
                    ) {
                        Text(
                            text = item.ageRating,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 7.dp, vertical = 5.dp)
                        )
                    }
                }
            }

            Text(
                text = item.title,
                style = if (isTv) MaterialTheme.typography.displayLarge else MaterialTheme.typography.headlineLarge,
                color = SilkWhite,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )

            Text(
                text = CinemaPresentation.buildMetaLine(item),
                style = MaterialTheme.typography.bodyMedium,
                color = SilkWhite.copy(alpha = 0.82f),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )

            Text(
                text = item.overview,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = if (isTv) 3 else 2,
                overflow = TextOverflow.Ellipsis
            )

            Spacer(modifier = Modifier.height(2.dp))

            Row(
                modifier=Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                HeroFocusableButton(
                    modifier=Modifier.weight(1f),
                    isPrimary = true,
                    testTag = "hero_play_${item.id}",
                    onClick = onPlay
                ) {
                    if(isTv) { Icon(
                        imageVector = Icons.Rounded.PlayArrow,
                        contentDescription = null,
                        modifier = Modifier.size(22.dp)
                    )
                    Spacer(modifier = Modifier.width(6.dp)) }
                    Text(
                        text = "Смотреть",
                        maxLines=1,overflow=TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.Bold)
                    )
                }

                HeroFocusableButton(
                    modifier=Modifier.weight(1f),
                    isPrimary = false,
                    testTag = "hero_detail_${item.id}",
                    onClick = onDetail
                ) {
                    if(isTv) { Icon(
                        imageVector = Icons.Rounded.Info,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(modifier = Modifier.width(6.dp)) }
                    Text(
                        text = "О фильме",
                        maxLines=1,overflow=TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.labelLarge
                    )
                }

                HeroIconPill(
                    selected = isBookmarked,
                    testTag = "hero_bookmark_${item.id}",
                    contentDescription = if (isBookmarked) "Удалить из избранного" else "В избранное",
                    onClick = onBookmark
                ) {
                    Icon(
                        imageVector = if (isBookmarked) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder,
                        contentDescription = null,
                        tint = if (isBookmarked) tokens.ratingGold else SilkWhite
                    )
                }
            }
        }
    }
}

@Composable
private fun HeroFocusableButton(
    modifier:Modifier=Modifier,
    isPrimary: Boolean,
    testTag: String,
    onClick: () -> Unit,
    content: @Composable () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        targetValue = if (focused && !tokens.reduceMotion) 1.05f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessMedium),
        label = "heroBtnScale"
    )

    if (isPrimary) {
        Button(
            onClick = onClick,
            shape = RoundedCornerShape(16.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = ObsidianVoid
            ),
            contentPadding = PaddingValues(horizontal = 7.dp, vertical = 8.dp),
            modifier = modifier
                .heightIn(min=48.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .then(
                    if (focused) Modifier.border(2.dp, tokens.focusRing, RoundedCornerShape(16.dp))
                    else Modifier
                )
                .onFocusChanged { focused = it.isFocused }
                .focusable()
                .testTag(testTag)
        ) {
            content()
        }
    } else {
        OutlinedButton(
            onClick = onClick,
            shape = RoundedCornerShape(16.dp),
            colors = ButtonDefaults.outlinedButtonColors(
                containerColor = tokens.glassBackground.copy(alpha = 0.72f),
                contentColor = SilkWhite
            ),
            border = BorderStroke(
                width = if (focused) 2.dp else 1.dp,
                color = if (focused) tokens.focusRing else tokens.glassBorder
            ),
            contentPadding = PaddingValues(horizontal = 7.dp, vertical = 8.dp),
            modifier = modifier
                .heightIn(min=48.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .onFocusChanged { focused = it.isFocused }
                .focusable()
                .testTag(testTag)
        ) {
            content()
        }
    }
}

@Composable
private fun HeroIconPill(
    selected: Boolean,
    testTag: String,
    contentDescription: String,
    onClick: () -> Unit,
    content: @Composable () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        targetValue = if (focused && !tokens.reduceMotion) 1.08f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessMedium),
        label = "heroIconScale"
    )

    Surface(
        shape = CircleShape,
        color = tokens.glassBackground.copy(alpha = 0.75f),
        border = BorderStroke(
            width = if (focused) 2.dp else 1.dp,
            color = when {
                focused -> tokens.focusRing
                selected -> tokens.ratingGold.copy(alpha = 0.6f)
                else -> tokens.glassBorder
            }
        ),
        modifier = Modifier
            .size(48.dp)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .onFocusChanged { focused = it.isFocused }
            .focusable()
            .clickable(onClick = onClick)
            .testTag(testTag)
    ) {
        Box(contentAlignment = Alignment.Center) {
            content()
        }
    }
}
