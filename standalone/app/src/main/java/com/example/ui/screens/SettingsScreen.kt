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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Speed
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import com.example.data.TvDisplayMode
import com.example.data.UserPreferences
import com.example.model.CinemaHostPolicy
import com.example.model.MirrorStatus
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite

@Composable
fun SettingsScreen(
    prefs: UserPreferences,
    mirrorStatuses: List<MirrorStatus>,
    isBenchmarking: Boolean,
    onTvModeChange: (TvDisplayMode) -> Unit,
    onReduceMotionChange: (Boolean) -> Unit,
    onAutoPlayNextChange: (Boolean) -> Unit,
    onAllowLanHttpChange: (Boolean) -> Unit,
    onTorServerUrlSave: (String) -> Unit,
    onSelectTmdbMirror: (String) -> Unit,
    onSelectQuality: (String) -> Unit,
    onBenchmarkMirrors: () -> Unit,
    onClearHistory: () -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    var torInput by remember(prefs.torServerUrl) { mutableStateOf(prefs.torServerUrl) }

    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .background(ObsidianVoid)
            .statusBarsPadding(),
        contentPadding = PaddingValues(
            start = tokens.screenHorizontalPadding,
            end = tokens.screenHorizontalPadding,
            top = 14.dp,
            bottom = if (tokens.isTvLayout) 48.dp else 112.dp
        ),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        item(key = "settings_header") {
            Text(
                text = "Настройки",
                style = MaterialTheme.typography.headlineMedium,
                color = SilkWhite
            )
        }

        item(key = "account_skaz") { SkazAccountCard() }

        // Interface & TV Optimization
        item(key = "settings_interface") {
            SettingsCard(title = "Интерфейс: ТВ и смартфон") {
                Text(
                    text = "Режим компоновки экрана",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    TvDisplayMode.entries.forEach { mode ->
                        val selected = prefs.tvDisplayMode == mode
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                            modifier = Modifier
                                .weight(1f)
                                .height(48.dp)
                                .clickable { onTvModeChange(mode) }
                                .testTag("tv_mode_${mode.name}")
                        ) {
                            Box(contentAlignment = Alignment.Center, modifier = Modifier.padding(horizontal = 6.dp)) {
                                Text(
                                    text = mode.label.substringBefore(' '),
                                    style = MaterialTheme.typography.labelLarge,
                                    color = SilkWhite,
                                    maxLines = 1
                                )
                            }
                        }
                    }
                }

                SettingsToggleRow(
                    title = "Снизить интенсивность анимаций",
                    subtitle = "Отключает авто-прокрутку Hero и spring-масштабирование",
                    checked = prefs.reduceMotion,
                    onCheckedChange = onReduceMotionChange,
                    testTag = "reduce_motion_switch"
                )
            }
        }

        // Player & Stream Quality
        item(key = "settings_player") {
            SettingsCard(title = "Плеер и воспроизведение") {
                Text(
                    text = "Предпочтительное качество потока",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    listOf("4K UHD", "1080p", "Авто").forEach { q ->
                        val selected = prefs.preferredQuality == q
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                            modifier = Modifier
                                .weight(1f)
                                .height(48.dp)
                                .clickable { onSelectQuality(q) }
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Text(q, style = MaterialTheme.typography.labelLarge, color = SilkWhite)
                            }
                        }
                    }
                }


            }
        }

        // Network, TorServer & Mirrors
        item(key = "settings_network") {
            SettingsCard(title = "Каталог и сеть") {
                Text(
                    text = "Основное зеркало каталога TMDB",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                CinemaHostPolicy.tmdbMirrors.filter { it != "https://api.themoviedb.org" }.forEach { mirror ->
                    val active = prefs.preferredTmdbMirror == mirror
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = if (active) MaterialTheme.colorScheme.primary.copy(alpha = 0.24f) else MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, if (active) MaterialTheme.colorScheme.primary else tokens.glassBorder),
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(48.dp)
                            .clickable { onSelectTmdbMirror(mirror) }
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 14.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(mirror, style = MaterialTheme.typography.bodyMedium, color = SilkWhite)
                            if (active) {
                                Text("Выбрано", style = MaterialTheme.typography.labelSmall, color = tokens.ratingGold)
                            }
                        }
                    }
                }

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = onBenchmarkMirrors,
                        enabled = !isBenchmarking,
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                        modifier = Modifier
                            .weight(1f)
                            .height(48.dp)
                            .testTag("benchmark_mirrors_button")
                    ) {
                        Icon(Icons.Rounded.Speed, contentDescription = null)
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(if (isBenchmarking) "Проверка…" else "Пинг зеркал")
                    }

                    OutlinedButton(
                        onClick = onClearHistory,
                        border = BorderStroke(1.dp, tokens.glassBorder),
                        modifier = Modifier
                            .height(48.dp)
                            .testTag("clear_history_button")
                    ) {
                        Text("Очистить историю", color = SilkWhite)
                    }
                }

                mirrorStatuses.forEach { st ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(st.label, style = MaterialTheme.typography.bodyMedium, color = SilkWhite)
                        Text(
                            text = if (st.isHealthy) "${st.latencyMs} мс" else "Недоступно",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (st.isHealthy) tokens.freshGreen else MaterialTheme.colorScheme.error
                        )
                    }
                }
            }
        }

        item(key = "settings_about") {
            SettingsCard(title = "О Lampa Cinema") {
                Text(
                    text = "Версия 2.0 (Native Jetpack Compose + CinemaNative v2 Push Bridge). Адаптировано для смартфонов и Android TV.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun SettingsCard(
    title: String,
    content: @Composable () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, tokens.glassBorder),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleLarge,
                color = SilkWhite
            )
            content()
        }
    }
}

@Composable
private fun SettingsToggleRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    testTag: String
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Text(title, style = MaterialTheme.typography.titleMedium, color = SilkWhite)
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Spacer(modifier = Modifier.width(8.dp))
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            modifier = Modifier.testTag(testTag)
        )
    }
}
