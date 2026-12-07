package com.example.ui.components

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Extension
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.rounded.Bookmark
import androidx.compose.material.icons.rounded.Extension
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Settings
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
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.sp
import androidx.compose.ui.unit.dp
import com.example.model.AppDestination
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite

data class NavTabItem(
    val destination: AppDestination,
    val label: String,
    val selectedIcon: ImageVector,
    val unselectedIcon: ImageVector
)

val primaryNavTabs = listOf(
    NavTabItem(AppDestination.HOME, "Главная", Icons.Rounded.Home, Icons.Outlined.Home),
    NavTabItem(AppDestination.SEARCH, "Поиск", Icons.Rounded.Search, Icons.Outlined.Search),
    NavTabItem(AppDestination.COLLECTION, "Моё", Icons.Rounded.Bookmark, Icons.Outlined.BookmarkBorder),
    NavTabItem(AppDestination.EXTENSIONS, "Сервисы", Icons.Rounded.Extension, Icons.Outlined.Extension),
    NavTabItem(AppDestination.SETTINGS, "Настройки", Icons.Rounded.Settings, Icons.Outlined.Settings)
)

@Composable
fun FloatingGlassBottomBar(
    currentTab: AppDestination,
    onSelectTab: (AppDestination) -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    Box(
        modifier = modifier
            .fillMaxWidth()
            .navigationBarsPadding()
            .padding(horizontal = 10.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center
    ) {
        Surface(
            shape = RoundedCornerShape(28.dp),
            color = ObsidianVoid.copy(alpha = 0.88f),
            border = BorderStroke(1.dp, tokens.glassBorder),
            shadowElevation = 18.dp,
            modifier = Modifier.fillMaxWidth()
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 4.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(2.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                primaryNavTabs.forEach { tab ->
                    val selected = tab.destination == currentTab
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(20.dp))
                            .background(
                                if (selected) MaterialTheme.colorScheme.primary.copy(alpha = 0.2f)
                                else Color.Transparent
                            )
                            .clickable { onSelectTab(tab.destination) }
                            .padding(horizontal = 1.dp, vertical = 7.dp)
                            .testTag("nav_tab_${tab.destination.route}"),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(2.dp)
                    ) {
                        Icon(
                            imageVector = if (selected) tab.selectedIcon else tab.unselectedIcon,
                            contentDescription = tab.label,
                            tint = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(22.dp)
                        )
                        Text(
                            text = tab.label,
                            style = MaterialTheme.typography.labelSmall.copy(fontFamily=androidx.compose.ui.text.font.FontFamily.SansSerif,fontSize=10.sp,letterSpacing=0.sp),
                            color = if (selected) SilkWhite else MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1, overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun CinemaSideNavRail(
    currentTab: AppDestination,
    onSelectTab: (AppDestination) -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    var railFocused by remember { mutableStateOf(false) }

    Surface(
        color = ObsidianVoid.copy(alpha = 0.92f),
        border = BorderStroke(1.dp, tokens.glassBorder),
        modifier = modifier
            .fillMaxHeight()
            .width(if (railFocused) 208.dp else 84.dp)
            .onFocusChanged { railFocused = it.hasFocus }
    ) {
        Column(
            modifier = Modifier
                .fillMaxHeight()
                .background(
                    Brush.verticalGradient(
                        colors = listOf(
                            MaterialTheme.colorScheme.surface,
                            ObsidianVoid
                        )
                    )
                )
                .padding(horizontal = 12.dp, vertical = 28.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            horizontalAlignment = Alignment.Start
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 8.dp)
            ) {
                Box(
                    modifier = Modifier
                        .size(36.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primary),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "L",
                        style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Black),
                        color = SilkWhite
                    )
                }
                AnimatedVisibility(visible = railFocused) {
                    Row {
                        Spacer(modifier = Modifier.width(12.dp))
                        Text(
                            text = "LAMPA",
                            style = MaterialTheme.typography.titleLarge,
                            color = SilkWhite
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(12.dp))

            primaryNavTabs.forEach { tab ->
                val selected = tab.destination == currentTab
                var itemFocused by remember { mutableStateOf(false) }
                val scale by animateFloatAsState(
                    targetValue = if (itemFocused && !tokens.reduceMotion) 1.04f else 1f,
                    animationSpec = spring(stiffness = Spring.StiffnessMedium),
                    label = "railItemScale"
                )

                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = when {
                        itemFocused -> SilkWhite.copy(alpha = 0.16f)
                        selected -> MaterialTheme.colorScheme.primary.copy(alpha = 0.24f)
                        else -> Color.Transparent
                    },
                    border = if (itemFocused) BorderStroke(1.5.dp, tokens.focusRing) else null,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(52.dp)
                        .graphicsLayer {
                            scaleX = scale
                            scaleY = scale
                        }
                        .onFocusChanged { itemFocused = it.isFocused }
                        .focusable()
                        .clickable { onSelectTab(tab.destination) }
                        .testTag("rail_tab_${tab.destination.route}")
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 16.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = if (selected) tab.selectedIcon else tab.unselectedIcon,
                            contentDescription = tab.label,
                            tint = if (selected || itemFocused) SilkWhite else MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(24.dp)
                        )
                        AnimatedVisibility(visible = railFocused) {
                            Row {
                                Spacer(modifier = Modifier.width(14.dp))
                                Text(
                                    text = tab.label,
                                    style = MaterialTheme.typography.titleMedium,
                                    color = SilkWhite
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
