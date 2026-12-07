package com.example.data

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

enum class TvDisplayMode(val label: String) {
    AUTO("Авто (по экрану)"),
    TV("Всегда TV (10-foot UI)"),
    PHONE("Всегда Смартфон")
}

data class UserPreferences(
    val tvDisplayMode: TvDisplayMode = TvDisplayMode.AUTO,
    val safeModePlugins: Boolean = false,
    val reduceMotion: Boolean = false,
    val allowLanHttp: Boolean = true,
    val torServerUrl: String = "http://127.0.0.1:8090",
    val preferredTmdbMirror: String = "https://apitmdb.cub.red",
    val preferredImageMirror: String = "https://imagetmdb.com",
    val preferredQuality: String = "4K UHD",
    val autoPlayNextEpisode: Boolean = true,
    val pluginTimeoutMs: Long = 8000L,
    val tmdbApiKey:String = "",
    val heroEnabled:Boolean = true
)

private val Context.cinemaDataStore: DataStore<Preferences> by preferencesDataStore(name = "lampa_cinema_prefs")

class UserPreferencesRepository(private val context: Context) {

    private object Keys {
        val TV_DISPLAY_MODE = stringPreferencesKey("tv_display_mode")
        val SAFE_MODE_PLUGINS = booleanPreferencesKey("safe_mode_plugins")
        val REDUCE_MOTION = booleanPreferencesKey("reduce_motion")
        val ALLOW_LAN_HTTP = booleanPreferencesKey("allow_lan_http")
        val TORSERVER_URL = stringPreferencesKey("torserver_url")
        val PREFERRED_TMDB_MIRROR = stringPreferencesKey("preferred_tmdb_mirror")
        val PREFERRED_IMAGE_MIRROR = stringPreferencesKey("preferred_image_mirror")
        val PREFERRED_QUALITY = stringPreferencesKey("preferred_quality")
        val AUTOPLAY_NEXT = booleanPreferencesKey("autoplay_next")
        val PLUGIN_TIMEOUT_MS = longPreferencesKey("plugin_timeout_ms")
        val TMDB_KEY = stringPreferencesKey("tmdb_api_key")
        val HERO_ENABLED = booleanPreferencesKey("hero_enabled")
    }

    val preferencesFlow: Flow<UserPreferences> = context.cinemaDataStore.data.map { prefs ->
        val mode = prefs[Keys.TV_DISPLAY_MODE]?.let { name ->
            TvDisplayMode.entries.firstOrNull { it.name == name }
        } ?: TvDisplayMode.AUTO

        UserPreferences(
            tvDisplayMode = mode,
            safeModePlugins = prefs[Keys.SAFE_MODE_PLUGINS] ?: false,
            reduceMotion = prefs[Keys.REDUCE_MOTION] ?: false,
            allowLanHttp = prefs[Keys.ALLOW_LAN_HTTP] ?: true,
            torServerUrl = prefs[Keys.TORSERVER_URL] ?: "http://127.0.0.1:8090",
            preferredTmdbMirror = prefs[Keys.PREFERRED_TMDB_MIRROR] ?: "https://apitmdb.cub.red",
            preferredImageMirror = prefs[Keys.PREFERRED_IMAGE_MIRROR] ?: "https://imagetmdb.com",
            preferredQuality = prefs[Keys.PREFERRED_QUALITY] ?: "4K UHD",
            autoPlayNextEpisode = prefs[Keys.AUTOPLAY_NEXT] ?: true,
            pluginTimeoutMs = prefs[Keys.PLUGIN_TIMEOUT_MS] ?: 8000L,
            tmdbApiKey = prefs[Keys.TMDB_KEY].orEmpty(),
            heroEnabled = prefs[Keys.HERO_ENABLED] ?: true
        )
    }

    suspend fun setTmdbApiKey(key:String) { context.cinemaDataStore.edit { it[Keys.TMDB_KEY]=key.trim().removePrefix("Bearer ").trim().take(2048) } }
    suspend fun setHeroEnabled(enabled:Boolean) { context.cinemaDataStore.edit { it[Keys.HERO_ENABLED]=enabled } }
    suspend fun setTvDisplayMode(mode: TvDisplayMode) {
        context.cinemaDataStore.edit { it[Keys.TV_DISPLAY_MODE] = mode.name }
    }

    suspend fun setSafeModePlugins(enabled: Boolean) {
        context.cinemaDataStore.edit { it[Keys.SAFE_MODE_PLUGINS] = enabled }
    }

    suspend fun setReduceMotion(enabled: Boolean) {
        context.cinemaDataStore.edit { it[Keys.REDUCE_MOTION] = enabled }
    }

    suspend fun setAllowLanHttp(enabled: Boolean) {
        context.cinemaDataStore.edit { it[Keys.ALLOW_LAN_HTTP] = enabled }
    }

    suspend fun setTorServerUrl(url: String) {
        context.cinemaDataStore.edit { it[Keys.TORSERVER_URL] = url.trim() }
    }

    suspend fun setPreferredTmdbMirror(mirror: String) {
        context.cinemaDataStore.edit { it[Keys.PREFERRED_TMDB_MIRROR] = mirror }
    }

    suspend fun setPreferredImageMirror(mirror: String) {
        context.cinemaDataStore.edit { it[Keys.PREFERRED_IMAGE_MIRROR] = mirror }
    }

    suspend fun setPreferredQuality(quality: String) {
        context.cinemaDataStore.edit { it[Keys.PREFERRED_QUALITY] = quality }
    }

    suspend fun setAutoPlayNextEpisode(enabled: Boolean) {
        context.cinemaDataStore.edit { it[Keys.AUTOPLAY_NEXT] = enabled }
    }

    suspend fun setPluginTimeoutMs(timeoutMs: Long) {
        context.cinemaDataStore.edit { it[Keys.PLUGIN_TIMEOUT_MS] = timeoutMs.coerceIn(3000L, 20000L) }
    }
}
