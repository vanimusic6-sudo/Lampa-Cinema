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
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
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
    onTmdbKeySave:(String)->Unit,
    onSelectImageMirror:(String)->Unit,
    onHeroEnabledChange:(Boolean)->Unit,
    onSelectQuality: (String) -> Unit,
    onBenchmarkMirrors: () -> Unit,
    onClearHistory: () -> Unit,
    modifier: Modifier = Modifier
) {
    val tokens = LocalCinemaTokens.current
    var apiInput by remember(prefs.tmdbApiKey) { mutableStateOf(prefs.tmdbApiKey) }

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
                                .heightIn(min=48.dp)
                                .clickable { onTvModeChange(mode) }
                                .testTag("tv_mode_${mode.name}")
                        ) {
                            Box(contentAlignment = Alignment.Center, modifier = Modifier.padding(horizontal = 6.dp)) {
                                Text(
                                    text = mode.label.substringBefore(' '),
                                    style = MaterialTheme.typography.labelLarge,
                                    color = if(selected)ObsidianVoid else SilkWhite,
                                    maxLines = 2, overflow=TextOverflow.Ellipsis
                                )
                            }
                        }
                    }
                }

                SettingsToggleRow("Рекомендательный баннер","Показывать крупный баннер на главной",prefs.heroEnabled,onHeroEnabledChange,"hero_enabled")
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
                    text = "Предпочтительное качество (для подключённых источников)",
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
                                .heightIn(min=48.dp)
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
                    text = "Каталог CUB и TMDB",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text("CUB работает без ключа. Для TMDB используйте свой API-ключ v3 или Read Access Token. После сохранения приложение проверит доступ.",style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
                OutlinedTextField(value=apiInput,onValueChange={apiInput=it.take(2048)},label={Text("API-ключ или Read Access Token TMDB")},singleLine=true,visualTransformation=PasswordVisualTransformation(),modifier=Modifier.fillMaxWidth())
                Button(onClick={onTmdbKeySave(apiInput)},modifier=Modifier.fillMaxWidth()){Text("Сохранить и обновить каталог")}
                Text("Сервер изображений",style=MaterialTheme.typography.titleMedium)
                CinemaHostPolicy.imageMirrors.forEach{host ->
                    Surface(shape=RoundedCornerShape(12.dp),color=if(prefs.preferredImageMirror==host)MaterialTheme.colorScheme.primary.copy(alpha=.20f) else MaterialTheme.colorScheme.surfaceVariant,modifier=Modifier.fillMaxWidth().clickable{onSelectImageMirror(host)}){
                        Row(Modifier.padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                            Text(host.removePrefix("https://"),Modifier.weight(1f),maxLines=2,overflow=TextOverflow.Ellipsis)
                            if(prefs.preferredImageMirror==host)Text("Выбрано",color=tokens.ratingGold,style=MaterialTheme.typography.labelSmall)
                        }
                    }
                }
                Button(onClick=onBenchmarkMirrors,enabled=!isBenchmarking,modifier=Modifier.fillMaxWidth().testTag("benchmark_mirrors_button")){Text(if(isBenchmarking)"Проверка…" else "Проверить подключение")}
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

        item(key="history"){SettingsCard("История просмотров"){OutlinedButton(onClick=onClearHistory,modifier=Modifier.fillMaxWidth().testTag("clear_history_button")){Text("Очистить историю")}}}
        item(key = "settings_about") {
            SettingsCard(title = "О Lampa Cinema") {
                Text(
                    text = "Lampa Cinema Standalone · нативное приложение для смартфонов и Android TV.",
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
