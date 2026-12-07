package com.example.player

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.PlaybackParams
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.widget.VideoView
import com.example.model.AspectRatioMode
import com.example.model.CinemaPlaybackState
import com.example.model.PlaybackStatus
import com.example.model.PlayerUiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/**
 * Unified native video playback lifecycle controller.
 * Handles:
 * - AudioFocus acquisition & ducking/loss pause
 * - ACTION_AUDIO_BECOMING_NOISY (headphone unplug pause)
 * - MediaSession transport sync
 * - Hardware-accelerated VideoView + MediaPlayer speed & buffering telemetry
 */
class CinemaPlayerController(
    context: Context,
    private val onProgressPersist: (mediaId: String, posMs: Long, durMs: Long, season: Int, ep: Int) -> Unit
) {
    private val appContext = context.applicationContext
    private val audioManager = appContext.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private val mainHandler = Handler(Looper.getMainLooper())

    private val _uiState = MutableStateFlow(PlayerUiState())
    val uiState: StateFlow<PlayerUiState> = _uiState.asStateFlow()

    private var videoView: VideoView? = null
    private var mediaPlayer: MediaPlayer? = null
    private var audioFocusRequest: AudioFocusRequest? = null
    private var noisyReceiverRegistered = false
    private var hasAudioFocus = false
    private var currentStreamUrl: String = ""
    private var pendingSeekMs: Long = 0L

    private val mediaSession = MediaSession(appContext, "LampaCinemaSession").apply {
        setCallback(object : MediaSession.Callback() {
            override fun onPlay() { resume() }
            override fun onPause() { pause() }
            override fun onSeekTo(pos: Long) { seekTo(pos) }
            override fun onFastForward() { seekBy(10_000L) }
            override fun onRewind() { seekBy(-10_000L) }
        })
    }

    private val becomingNoisyReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (intent?.action == AudioManager.ACTION_AUDIO_BECOMING_NOISY) {
                pause()
            }
        }
    }

    private val audioFocusChangeListener = AudioManager.OnAudioFocusChangeListener { focusChange ->
        when (focusChange) {
            AudioManager.AUDIOFOCUS_LOSS,
            AudioManager.AUDIOFOCUS_LOSS_TRANSIENT -> {
                hasAudioFocus = false
                pause()
            }
            AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK -> {
                runCatching { mediaPlayer?.setVolume(0.25f, 0.25f) }
            }
            AudioManager.AUDIOFOCUS_GAIN -> {
                hasAudioFocus = true
                val vol = _uiState.value.volumeLevel
                runCatching { mediaPlayer?.setVolume(vol, vol) }
            }
        }
    }

    private val progressTicker = object : Runnable {
        override fun run() {
            val vv = videoView
            val state = _uiState.value
            if (vv != null && state.status is PlaybackStatus.Playing) {
                val pos = runCatching { vv.currentPosition.toLong() }.getOrDefault(state.positionMs)
                val dur = runCatching { vv.duration.toLong() }.getOrDefault(state.durationMs).coerceAtLeast(state.durationMs)
                val buf = runCatching { vv.bufferPercentage }.getOrDefault(state.bufferedPercent)
                _uiState.update {
                    it.copy(positionMs = pos, durationMs = dur, bufferedPercent = buf)
                }
                if (state.mediaId.isNotBlank() && dur > 0L) {
                    onProgressPersist(state.mediaId, pos, dur, state.seasonNumber, state.episodeNumber)
                }
                updateMediaSessionState(PlaybackState.STATE_PLAYING, pos)
                mainHandler.postDelayed(this, 500L)
            }
        }
    }

    fun startPlayback(
        mediaId: String,
        title: String,
        subtitle: String,
        streamUrl: String,
        voiceOver: String,
        quality: String,
        seasonNumber: Int = 1,
        episodeNumber: Int = 1,
        resumePositionMs: Long = 0L
    ) {
        currentStreamUrl = streamUrl
        pendingSeekMs = resumePositionMs.coerceAtLeast(0L)
        _uiState.update {
            it.copy(
                mediaId = mediaId,
                title = title,
                subtitle = subtitle,
                streamUrl = streamUrl,
                voiceOver = voiceOver,
                quality = quality,
                seasonNumber = seasonNumber,
                episodeNumber = episodeNumber,
                status = PlaybackStatus.Buffering,
                positionMs = pendingSeekMs,
                controlsVisible = true
            )
        }
        loadUriIntoVideoView(streamUrl)
    }

    fun attachVideoView(view: VideoView) {
        if (videoView === view) return
        videoView = view
        view.setOnPreparedListener { mp ->
            mediaPlayer = mp
            val dur = runCatching { mp.duration.toLong() }.getOrDefault(0L).coerceAtLeast(0L)
            applySpeedToMediaPlayer(_uiState.value.playbackSpeed)
            val vol = _uiState.value.volumeLevel
            runCatching { mp.setVolume(vol, vol) }

            if (pendingSeekMs > 0L && (dur == 0L || pendingSeekMs < dur)) {
                runCatching { view.seekTo(pendingSeekMs.toInt()) }
                pendingSeekMs = 0L
            }

            if (requestFocus()) {
                registerNoisyReceiver()
                view.start()
                _uiState.update {
                    it.copy(
                        durationMs = dur,
                        status = PlaybackStatus.Playing
                    )
                }
                startTicker()
                mediaSession.isActive = true
                updateMediaSessionState(PlaybackState.STATE_PLAYING, view.currentPosition.toLong())
            } else {
                _uiState.update { it.copy(durationMs = dur, status = PlaybackStatus.Paused) }
            }
        }

        view.setOnCompletionListener {
            stopTicker()
            val dur = _uiState.value.durationMs
            _uiState.update { it.copy(status = PlaybackStatus.Completed, positionMs = dur) }
            updateMediaSessionState(PlaybackState.STATE_STOPPED, dur)
        }

        view.setOnInfoListener { _, what, _ ->
            when (what) {
                MediaPlayer.MEDIA_INFO_BUFFERING_START -> {
                    _uiState.update { it.copy(status = PlaybackStatus.Buffering) }
                    true
                }
                MediaPlayer.MEDIA_INFO_BUFFERING_END -> {
                    val isPlaying = runCatching { view.isPlaying }.getOrDefault(false)
                    _uiState.update {
                        it.copy(status = if (isPlaying) PlaybackStatus.Playing else PlaybackStatus.Paused)
                    }
                    true
                }
                else -> false
            }
        }

        view.setOnErrorListener { _, what, extra ->
            stopTicker()
            _uiState.update {
                it.copy(
                    status = PlaybackStatus.Error(
                        message = "Ошибка потока ($what/$extra). Попробуйте другой источник или проверьте сеть.",
                        isRecoverable = true
                    ),
                    controlsVisible = true
                )
            }
            true
        }

        if (currentStreamUrl.isNotBlank()) {
            loadUriIntoVideoView(currentStreamUrl)
        }
    }

    private fun loadUriIntoVideoView(url: String) {
        val vv = videoView ?: return
        runCatching {
            vv.stopPlayback()
            vv.setVideoURI(Uri.parse(url))
            vv.requestFocus()
        }.onFailure { err ->
            _uiState.update {
                it.copy(status = PlaybackStatus.Error(err.message ?: "Не удалось открыть поток"))
            }
        }
    }

    fun togglePlayPause() {
        val status = _uiState.value.status
        if (status is PlaybackStatus.Playing) pause() else resume()
    }

    fun pause() {
        val vv = videoView
        runCatching {
            if (vv != null && vv.isPlaying) {
                vv.pause()
            }
        }
        stopTicker()
        val pos = runCatching { vv?.currentPosition?.toLong() }.getOrNull() ?: _uiState.value.positionMs
        val state = _uiState.value
        if (state.mediaId.isNotBlank() && state.durationMs > 0L) {
            onProgressPersist(state.mediaId, pos, state.durationMs, state.seasonNumber, state.episodeNumber)
        }
        _uiState.update { it.copy(status = PlaybackStatus.Paused, positionMs = pos) }
        updateMediaSessionState(PlaybackState.STATE_PAUSED, pos)
    }

    fun resume() {
        val vv = videoView ?: return
        if (_uiState.value.status is PlaybackStatus.Error) {
            retryStream()
            return
        }
        if (requestFocus()) {
            registerNoisyReceiver()
            runCatching { vv.start() }
            _uiState.update { it.copy(status = PlaybackStatus.Playing) }
            startTicker()
            updateMediaSessionState(PlaybackState.STATE_PLAYING, vv.currentPosition.toLong())
        }
    }

    fun retryStream() {
        if (currentStreamUrl.isBlank()) return
        pendingSeekMs = _uiState.value.positionMs
        _uiState.update { it.copy(status = PlaybackStatus.Buffering) }
        loadUriIntoVideoView(currentStreamUrl)
    }

    fun seekTo(targetMs: Long) {
        val dur = _uiState.value.durationMs
        val clamped = CinemaPlaybackState.clampPositionMs(targetMs, dur)
        runCatching { videoView?.seekTo(clamped.toInt()) }
        _uiState.update { it.copy(positionMs = clamped, seekPreviewMs = null) }
    }

    fun seekBy(deltaMs: Long) {
        val target = _uiState.value.positionMs + deltaMs
        seekTo(target)
    }

    fun cyclePlaybackSpeed() {
        val next = CinemaPlaybackState.nextSpeed(_uiState.value.playbackSpeed)
        applySpeedToMediaPlayer(next)
        _uiState.update { it.copy(playbackSpeed = next) }
    }

    fun cycleAspectRatio(): AspectRatioMode {
        val next = CinemaPlaybackState.nextAspectMode(_uiState.value.aspectMode)
        _uiState.update { it.copy(aspectMode = next) }
        return next
    }

    fun adjustVolume(delta: Float) {
        val next = (_uiState.value.volumeLevel + delta).coerceIn(0f, 1f)
        runCatching { mediaPlayer?.setVolume(next, next) }
        _uiState.update { it.copy(volumeLevel = next) }
    }

    fun adjustBrightness(delta: Float) {
        val next = (_uiState.value.brightnessLevel + delta).coerceIn(0.1f, 1f)
        _uiState.update { it.copy(brightnessLevel = next) }
    }

    fun setControlsVisible(visible: Boolean) {
        _uiState.update { it.copy(controlsVisible = visible) }
    }

    fun setPipMode(inPip: Boolean) {
        _uiState.update { it.copy(isInPipMode = inPip, controlsVisible = if (inPip) false else it.controlsVisible) }
    }

    fun stopAndReleaseSurface() {
        stopTicker()
        val state = _uiState.value
        val pos = runCatching { videoView?.currentPosition?.toLong() }.getOrNull() ?: state.positionMs
        if (state.mediaId.isNotBlank() && state.durationMs > 0L) {
            onProgressPersist(state.mediaId, pos, state.durationMs, state.seasonNumber, state.episodeNumber)
        }
        runCatching { videoView?.stopPlayback() }
        videoView = null
        mediaPlayer = null
        abandonFocus()
        unregisterNoisyReceiver()
        mediaSession.isActive = false
    }

    fun releaseAll() {
        stopAndReleaseSurface()
        mediaSession.release()
    }

    private fun applySpeedToMediaPlayer(speed: Float) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            runCatching {
                mediaPlayer?.let { mp ->
                    val params = mp.playbackParams ?: PlaybackParams()
                    mp.playbackParams = params.setSpeed(speed)
                }
            }
        }
    }

    private fun startTicker() {
        mainHandler.removeCallbacks(progressTicker)
        mainHandler.post(progressTicker)
    }

    private fun stopTicker() {
        mainHandler.removeCallbacks(progressTicker)
    }

    private fun requestFocus(): Boolean {
        if (hasAudioFocus) return true
        val result = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val attrs = AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MOVIE)
                .build()
            val req = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                .setAudioAttributes(attrs)
                .setOnAudioFocusChangeListener(audioFocusChangeListener)
                .build()
            audioFocusRequest = req
            audioManager.requestAudioFocus(req)
        } else {
            @Suppress("DEPRECATION")
            audioManager.requestAudioFocus(
                audioFocusChangeListener,
                AudioManager.STREAM_MUSIC,
                AudioManager.AUDIOFOCUS_GAIN
            )
        }
        hasAudioFocus = result == AudioManager.AUDIOFOCUS_REQUEST_GRANTED
        return hasAudioFocus
    }

    private fun abandonFocus() {
        if (!hasAudioFocus) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            audioFocusRequest?.let { audioManager.abandonAudioFocusRequest(it) }
        } else {
            @Suppress("DEPRECATION")
            audioManager.abandonAudioFocus(audioFocusChangeListener)
        }
        hasAudioFocus = false
    }

    private fun registerNoisyReceiver() {
        if (noisyReceiverRegistered) return
        val filter = IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            appContext.registerReceiver(becomingNoisyReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            appContext.registerReceiver(becomingNoisyReceiver, filter)
        }
        noisyReceiverRegistered = true
    }

    private fun unregisterNoisyReceiver() {
        if (!noisyReceiverRegistered) return
        runCatching { appContext.unregisterReceiver(becomingNoisyReceiver) }
        noisyReceiverRegistered = false
    }

    private fun updateMediaSessionState(state: Int, positionMs: Long) {
        val playbackState = PlaybackState.Builder()
            .setActions(
                PlaybackState.ACTION_PLAY or
                    PlaybackState.ACTION_PAUSE or
                    PlaybackState.ACTION_SEEK_TO or
                    PlaybackState.ACTION_FAST_FORWARD or
                    PlaybackState.ACTION_REWIND
            )
            .setState(state, positionMs, _uiState.value.playbackSpeed)
            .build()
        mediaSession.setPlaybackState(playbackState)
    }
}
