package com.example.model

import kotlin.math.max
import kotlin.math.min

enum class AspectRatioMode(val label: String) {
    FIT("По экрану"),
    FILL("Заполнить"),
    ZOOM("Кино-зум"),
    RATIO_16_9("16:9")
}

sealed interface PlaybackStatus {
    data object Idle : PlaybackStatus
    data object Buffering : PlaybackStatus
    data object Playing : PlaybackStatus
    data object Paused : PlaybackStatus
    data object Completed : PlaybackStatus
    data class Error(val message: String, val isRecoverable: Boolean = true) : PlaybackStatus
}

data class PlayerUiState(
    val mediaId: String = "",
    val title: String = "",
    val subtitle: String = "",
    val streamUrl: String = "",
    val voiceOver: String = "Оригинал / Дубляж",
    val quality: String = "1080p Full HD",
    val seasonNumber: Int = 1,
    val episodeNumber: Int = 1,
    val status: PlaybackStatus = PlaybackStatus.Idle,
    val positionMs: Long = 0L,
    val durationMs: Long = 0L,
    val bufferedPercent: Int = 0,
    val playbackSpeed: Float = 1.0f,
    val aspectMode: AspectRatioMode = AspectRatioMode.FIT,
    val controlsVisible: Boolean = true,
    val isInPipMode: Boolean = false,
    val brightnessLevel: Float = 0.7f,
    val volumeLevel: Float = 0.8f,
    val seekPreviewMs: Long? = null
)

object CinemaPlaybackState {

    val supportedSpeeds = listOf(0.5f, 0.75f, 1.0f, 1.25f, 1.5f, 2.0f)

    fun clampPositionMs(targetMs: Long, durationMs: Long): Long {
        if (durationMs <= 0L) return max(0L, targetMs)
        return min(max(0L, targetMs), durationMs)
    }

    /**
     * Progressive TV D-pad seek step: quick taps jump 10s; sustained holds step up to 30s / 60s.
     */
    fun computeAcceleratedSeekDeltaMs(forward: Boolean, repeatCount: Int): Long {
        val baseSeconds = when {
            repeatCount >= 12 -> 60L
            repeatCount >= 5 -> 30L
            else -> 10L
        }
        val signedMs = baseSeconds * 1000L
        return if (forward) signedMs else -signedMs
    }

    fun formatDurationMs(ms: Long): String {
        val totalSeconds = max(0L, ms / 1000L)
        val hours = totalSeconds / 3600L
        val minutes = (totalSeconds % 3600L) / 60L
        val seconds = totalSeconds % 60L
        return if (hours > 0L) {
            "%d:%02d:%02d".format(hours, minutes, seconds)
        } else {
            "%02d:%02d".format(minutes, seconds)
        }
    }

    fun nextSpeed(current: Float): Float {
        val idx = supportedSpeeds.indexOfFirst { kotlin.math.abs(it - current) < 0.05f }
        return if (idx == -1) 1.0f else supportedSpeeds[(idx + 1) % supportedSpeeds.size]
    }

    fun nextAspectMode(current: AspectRatioMode): AspectRatioMode {
        val values = AspectRatioMode.entries
        return values[(current.ordinal + 1) % values.size]
    }
}
