// SPDX-License-Identifier: GPL-2.0-only
package cinema.reference

/** UI state does not contain provider URLs, credentials or JavaScript. */
enum class Destination { HOME, SEARCH, LIBRARY, DOWNLOADS, SETTINGS, PLUGINS, DETAIL, PLAYER, PLUGIN_SCREEN }
data class Film(val id: String, val title: String, val subtitle: String, val poster: String? = null, val progress: Float? = null)
data class Shelf(val title: String, val items: List<Film>)
data class UiAction(val id: String, val label: String, val primary: Boolean = false, val enabled: Boolean = true)
data class Setting(val id: String, val title: String, val value: String? = null, val description: String? = null)
data class Download(val id: String, val title: String, val description: String, val progress: Float?, val actions: List<UiAction>)
data class Playback(val title: String, val position: Float, val time: String, val duration: String, val playing: Boolean, val actions: List<UiAction>)
data class CinemaState(
    val destination: Destination = Destination.HOME,
    val heading: String = "Lampa", val shelves: List<Shelf> = emptyList(),
    val featured: Film? = null, val film: Film? = null, val detailActions: List<UiAction> = emptyList(),
    val description: String = "", val query: String = "", val results: List<Film> = emptyList(),
    val settings: List<Setting> = emptyList(), val downloads: List<Download> = emptyList(),
    val playback: Playback? = null, val offline: Boolean = false, val busy: Boolean = false,
    val error: String? = null, val pluginTitle: String? = null
)
sealed interface CinemaEvent {
    data class Navigate(val destination: Destination): CinemaEvent
    data class OpenFilm(val id: String): CinemaEvent
    data class Search(val query: String): CinemaEvent
    data class Invoke(val actionId: String, val ownerId: String? = null): CinemaEvent
    data class ChangeSetting(val id: String): CinemaEvent
    data class Seek(val fraction: Float): CinemaEvent
    data object Back: CinemaEvent
    data object Retry: CinemaEvent
}
/** Implement with existing Lampa controllers; every event is validated by the adapter.
 * Unknown plugin actions are represented as opaque, session-bound IDs, not executable strings.
 */
fun interface CinemaDispatcher { fun dispatch(event: CinemaEvent) }
