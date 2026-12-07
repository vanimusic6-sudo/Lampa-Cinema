package com.example.model

enum class AppDestination(val route: String) {
    HOME("home"),
    SEARCH("search"),
    COLLECTION("collection"),
    EXTENSIONS("extensions"),
    SETTINGS("settings"),
    DETAIL("detail"),
    PLAYER("player")
}

enum class OverlayLayer {
    NONE,
    SOURCE_SHEET,
    PLUGIN_INSTALL_DIALOG,
    PLUGIN_WEB_PREVIEW
}

data class DispatchState(
    val currentTab: AppDestination = AppDestination.HOME,
    val selectedMediaId: String? = null,
    val activePlayerMediaId: String? = null,
    val activeOverlay: OverlayLayer = OverlayLayer.NONE,
    val backStackDepth: Int = 0
)

/**
 * Deterministic back/navigation Precedence State Machine replacing CinemaDispatch.java.
 * Precedence: Overlay > Player > Detail > Non-Home Tab > Exit.
 */
object CinemaDispatch {

    sealed interface BackResolution {
        data object DismissOverlay : BackResolution
        data object ExitPlayer : BackResolution
        data object CloseDetail : BackResolution
        data object ReturnHome : BackResolution
        data object ExitApp : BackResolution
    }

    fun resolveBack(state: DispatchState): BackResolution {
        return when {
            state.activeOverlay != OverlayLayer.NONE -> BackResolution.DismissOverlay
            state.activePlayerMediaId != null -> BackResolution.ExitPlayer
            state.selectedMediaId != null -> BackResolution.CloseDetail
            state.currentTab != AppDestination.HOME -> BackResolution.ReturnHome
            else -> BackResolution.ExitApp
        }
    }

    fun isSamePlaybackTarget(currentMediaId: String?, nextMediaId: String): Boolean {
        return !currentMediaId.isNullOrBlank() && currentMediaId == nextMediaId
    }
}
