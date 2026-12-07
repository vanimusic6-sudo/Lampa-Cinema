package com.example.ui.screens

import android.app.PictureInPictureParams
import android.os.Build
import android.util.Rational
import android.view.KeyEvent
import android.widget.VideoView
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.AspectRatio
import androidx.compose.material.icons.rounded.Forward10
import androidx.compose.material.icons.rounded.Pause
import androidx.compose.material.icons.rounded.PictureInPictureAlt
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Replay10
import androidx.compose.material.icons.rounded.Speed
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.onKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.example.model.AspectRatioMode
import com.example.model.CinemaPlaybackState
import com.example.model.PlaybackStatus
import com.example.model.PlayerUiState
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite
import kotlinx.coroutines.delay

/** Original Gemini player chrome. The existing Lampa video surface is behind
 * this overlay. No VideoView or independent playback lifecycle. */
@Composable
fun PlayerScreen(
    state: PlayerUiState,
    onExitPlayer: () -> Unit,
    onTogglePlay: () -> Unit,
    onSeekBy: (Long) -> Unit,
    onSeekTo: (Long) -> Unit,
    onSpeed: () -> Unit,
    onAspect: () -> Unit,
    onRetry: () -> Unit,
    onSettings: () -> Unit,
    modifier: Modifier = Modifier,
    extraControls: @Composable () -> Unit = {}
) {
    val tokens = LocalCinemaTokens.current
    var hudFeedbackText by remember { mutableStateOf<String?>(null) }
    var visible by remember(state.mediaId) { mutableStateOf(true) }
    var interaction by remember { mutableIntStateOf(0) }
    var dragging by remember(state.mediaId) { mutableStateOf(false) }
    var preview by remember(state.mediaId) { mutableStateOf(0f) }
    val currentState by androidx.compose.runtime.rememberUpdatedState(state)
    val seekBy by androidx.compose.runtime.rememberUpdatedState(onSeekBy)
    val togglePlay by androidx.compose.runtime.rememberUpdatedState(onTogglePlay)
    fun touch(){visible=true;interaction++}
    LaunchedEffect(visible,state.status,interaction,dragging){
        if(visible&&state.status is PlaybackStatus.Playing&&!dragging&&!tokens.isTvLayout){delay(4500L);visible=false}
    }
    LaunchedEffect(state.status){if(state.status !is PlaybackStatus.Playing)visible=true}
    LaunchedEffect(hudFeedbackText){if(hudFeedbackText!=null){delay(1400L);hudFeedbackText=null}}
    androidx.compose.foundation.layout.BoxWithConstraints(modifier.fillMaxSize()){
        val compact=maxHeight<360.dp
        val narrow=maxWidth<480.dp
        Box(Modifier.fillMaxSize().pointerInput(state.mediaId){
            detectTapGestures(onTap={if(currentState.status is PlaybackStatus.Playing){visible=!visible;interaction++}else touch()},
                onDoubleTap={offset->
                    val width=size.width.coerceAtLeast(1)
                    when{
                        offset.x<width*.4f->{seekBy(-10000L);hudFeedbackText="−10 сек"}
                        offset.x>width*.6f->{seekBy(10000L);hudFeedbackText="+10 сек"}
                        else->togglePlay()
                    }
                    touch()
                })
        })
        // Transient HUD Gesture Feedback Pill
        hudFeedbackText?.let { text ->
            Surface(
                shape = CircleShape,
                color = ObsidianVoid.copy(alpha = 0.84f),
                border = BorderStroke(1.dp, tokens.glassBorder),
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .statusBarsPadding()
                    .padding(top = 72.dp)
            ) {
                Text(
                    text = text,
                    style = MaterialTheme.typography.titleMedium,
                    color = SilkWhite,
                    modifier = Modifier.padding(horizontal = 18.dp, vertical = 8.dp)
                )
            }
        }

        // Buffering or Error Center Overlay
        when (val st = state.status) {
            is PlaybackStatus.Buffering -> {
                CircularProgressIndicator(
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.align(Alignment.Center)
                )
            }
            is PlaybackStatus.Error -> {
                Surface(
                    shape = RoundedCornerShape(20.dp),
                    color = ObsidianVoid.copy(alpha = 0.9f),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.6f)),
                    modifier = Modifier
                        .align(Alignment.Center)
                        .padding(24.dp)
                ) {
                    Column(
                        modifier = Modifier.padding(20.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Text(
                            text = st.message,
                            style = MaterialTheme.typography.bodyLarge,
                            color = SilkWhite
                        )
                        Button(
                            onClick = { onRetry() },
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                            modifier = Modifier.height(48.dp)
                        ) {
                            Icon(Icons.Rounded.Refresh, contentDescription = null)
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Повторить поток")
                        }
                    }
                }
            }
            else -> Unit
        }

        // Frosted Apple TV / Netflix Transport Controls
        AnimatedVisibility(
            visible = visible && !state.isInPipMode,
            enter = fadeIn(),
            exit = fadeOut(),
            modifier = Modifier.fillMaxSize()
        ) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(
                        Brush.verticalGradient(
                            0.0f to ObsidianVoid.copy(alpha = 0.85f),
                            0.3f to Color.Transparent,
                            0.7f to Color.Transparent,
                            1.0f to ObsidianVoid.copy(alpha = 0.92f)
                        )
                    )
            ) {
                // Top Bar
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .statusBarsPadding()
                        .padding(horizontal = 18.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Surface(
                            shape = CircleShape,
                            color = ObsidianVoid.copy(alpha = 0.65f),
                            border = BorderStroke(1.dp, tokens.glassBorder)
                        ) {
                            IconButton(
                                onClick = onExitPlayer,
                                modifier = Modifier
                                    .size(48.dp)
                                    .testTag("player_back")
                            ) {
                                Icon(
                                    imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                                    contentDescription = "Закрыть плеер",
                                    tint = SilkWhite
                                )
                            }
                        }

                        Column {
                            Text(
                                text = state.title,
                                style = MaterialTheme.typography.titleLarge,
                                color = SilkWhite,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                text = "${state.voiceOver} · ${state.quality}",
                                style = MaterialTheme.typography.bodyMedium,
                                color = tokens.ratingGold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if(!narrow){
                        PlayerPillControl(
                            label = "${state.playbackSpeed}x",
                            icon = Icons.Rounded.Speed,
                            testTag = "player_speed",
                            onClick = { onSpeed();touch() }
                        )
                        PlayerPillControl(
                            label = state.aspectMode.label,
                            icon = Icons.Rounded.AspectRatio,
                            testTag = "player_aspect",
                            onClick = {
                                onAspect();touch()
                            }
                        )
                        }
                        IconButton(onClick={onSettings();touch()}){
                            Icon(Icons.Rounded.Settings,contentDescription="Настройки",tint=SilkWhite)
                        }
                    }
                }

                // Center Transport Buttons
                if (state.status !is PlaybackStatus.Error && !compact) {
                    Row(
                        modifier = Modifier.align(Alignment.Center),
                        horizontalArrangement = Arrangement.spacedBy(26.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Surface(
                            shape = CircleShape,
                            color = ObsidianVoid.copy(alpha = 0.65f),
                            border = BorderStroke(1.dp, tokens.glassBorder)
                        ) {
                            IconButton(
                                onClick = {
                                    onSeekBy(-10_000L);touch()
                                    hudFeedbackText = "−10 сек"
                                },
                                modifier = Modifier
                                    .size(56.dp)
                                    .testTag("player_rewind")
                            ) {
                                Icon(Icons.Rounded.Replay10, contentDescription = "Назад 10с", tint = SilkWhite, modifier = Modifier.size(30.dp))
                            }
                        }

                        Surface(
                            shape = CircleShape,
                            color = MaterialTheme.colorScheme.primary
                        ) {
                            IconButton(
                                onClick = { onTogglePlay();touch() },
                                modifier = Modifier
                                    .size(72.dp)
                                    .testTag("player_play_pause")
                            ) {
                                Icon(
                                    imageVector = if (state.status is PlaybackStatus.Playing) Icons.Rounded.Pause else Icons.Rounded.PlayArrow,
                                    contentDescription = if (state.status is PlaybackStatus.Playing) "Пауза" else "Воспроизвести",
                                    tint = SilkWhite,
                                    modifier = Modifier.size(40.dp)
                                )
                            }
                        }

                        Surface(
                            shape = CircleShape,
                            color = ObsidianVoid.copy(alpha = 0.65f),
                            border = BorderStroke(1.dp, tokens.glassBorder)
                        ) {
                            IconButton(
                                onClick = {
                                    onSeekBy(10_000L);touch()
                                    hudFeedbackText = "+10 сек"
                                },
                                modifier = Modifier
                                    .size(56.dp)
                                    .testTag("player_forward")
                            ) {
                                Icon(Icons.Rounded.Forward10, contentDescription = "Вперёд 10с", tint = SilkWhite, modifier = Modifier.size(30.dp))
                            }
                        }
                    }
                }

                // Bottom Scrubbing Timeline
                Column(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .fillMaxWidth()
                        .navigationBarsPadding()
                        .padding(horizontal = 20.dp, vertical = 16.dp)
                ) {
                    val dur = state.durationMs.coerceAtLeast(1L).toFloat()
                    val pos = if(dragging)preview.coerceIn(0f,dur) else state.positionMs.coerceIn(0L, state.durationMs.coerceAtLeast(1L)).toFloat()

                    if(compact)Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.Center){
                        IconButton(onClick={onSeekBy(-10000);touch()}){Icon(Icons.Rounded.Replay10,"Назад",tint=SilkWhite)}
                        IconButton(onClick={onTogglePlay();touch()}){Icon(if(state.status is PlaybackStatus.Playing)Icons.Rounded.Pause else Icons.Rounded.PlayArrow,"Пауза / воспроизведение",tint=SilkWhite)}
                        IconButton(onClick={onSeekBy(10000);touch()}){Icon(Icons.Rounded.Forward10,"Вперёд",tint=SilkWhite)}
                    }
                    Slider(
                        value = pos,
                        onValueChange = { preview=it;dragging=true;touch() },
                        onValueChangeFinished = { if(dragging){onSeekTo(preview.toLong());dragging=false;touch()} },
                        enabled = state.durationMs>0 && state.status !is PlaybackStatus.Error,
                        valueRange = 0f..dur,
                        colors = SliderDefaults.colors(
                            thumbColor = SilkWhite,
                            activeTrackColor = MaterialTheme.colorScheme.primary,
                            inactiveTrackColor = SilkWhite.copy(alpha = 0.25f)
                        ),
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("player_seek_slider")
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = CinemaPlaybackState.formatDurationMs(state.positionMs),
                            style = MaterialTheme.typography.labelSmall,
                            color = SilkWhite
                        )
                        Text(
                            text = CinemaPlaybackState.formatDurationMs(state.durationMs),
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    extraControls()
                }
            }
        }
    }
}

@Composable
private fun PlayerPillControl(
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    testTag: String,
    onClick: () -> Unit
) {
    val tokens = LocalCinemaTokens.current
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(14.dp),
        color = ObsidianVoid.copy(alpha = 0.65f),
        border = BorderStroke(1.dp, tokens.glassBorder),
        modifier = Modifier
            .height(48.dp)
            .testTag(testTag)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Icon(icon, contentDescription = label, tint = SilkWhite, modifier = Modifier.size(18.dp))
            Text(
                text = label,
                style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.SemiBold),
                color = SilkWhite
            )
        }
    }
}
