package com.example

import com.example.model.AppDestination
import com.example.model.CinemaDispatch
import com.example.model.CinemaHostPolicy
import com.example.model.CinemaPlaybackState
import com.example.model.CinemaPresentation
import com.example.model.DispatchState
import com.example.model.OverlayLayer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LampaCoreUnitTests {

    @Test
    fun `host policy enforces https and rejects traversal or userinfo`() {
        assertTrue(CinemaHostPolicy.isValidPluginOrStreamUrl("https://cub.red/plugin/tmdb_proxy"))
        assertTrue(CinemaHostPolicy.isValidPluginOrStreamUrl("http://127.0.0.1:8090/stream"))
        assertFalse(CinemaHostPolicy.isValidPluginOrStreamUrl("http://192.168.1.50:8090", allowLanHttp = false))
        assertTrue(CinemaHostPolicy.isValidPluginOrStreamUrl("http://192.168.1.50:8090", allowLanHttp = true))
        assertFalse(CinemaHostPolicy.isValidPluginOrStreamUrl("http://public-cdn.example.com/plugin.js", allowLanHttp = true))
        assertFalse(CinemaHostPolicy.isValidPluginOrStreamUrl("javascript:alert(1)"))
        assertFalse(CinemaHostPolicy.isValidPluginOrStreamUrl("https://user:pass@cub.red/plugin.js"))
        assertFalse(CinemaHostPolicy.isValidPluginOrStreamUrl("https://cub.red/../../secret.js"))
    }

    @Test
    fun `host policy generates mirror failover candidates`() {
        val candidates = CinemaHostPolicy.candidatePluginUrls("https://lampa.mx/plugins/online.js")
        assertTrue(candidates.contains("https://lampa.mx/plugins/online.js"))
        assertTrue(candidates.contains("https://cub.red/plugins/online.js"))
    }

    @Test
    fun `dispatch resolves strict back stack precedence`() {
        assertEquals(
            CinemaDispatch.BackResolution.DismissOverlay,
            CinemaDispatch.resolveBack(
                DispatchState(
                    currentTab = AppDestination.SEARCH,
                    selectedMediaId = "m1",
                    activePlayerMediaId = "m1",
                    activeOverlay = OverlayLayer.SOURCE_SHEET
                )
            )
        )
        assertEquals(
            CinemaDispatch.BackResolution.ExitPlayer,
            CinemaDispatch.resolveBack(
                DispatchState(
                    currentTab = AppDestination.SEARCH,
                    selectedMediaId = "m1",
                    activePlayerMediaId = "m1"
                )
            )
        )
        assertEquals(
            CinemaDispatch.BackResolution.CloseDetail,
            CinemaDispatch.resolveBack(
                DispatchState(currentTab = AppDestination.SEARCH, selectedMediaId = "m1")
            )
        )
        assertEquals(
            CinemaDispatch.BackResolution.ReturnHome,
            CinemaDispatch.resolveBack(DispatchState(currentTab = AppDestination.EXTENSIONS))
        )
        assertEquals(
            CinemaDispatch.BackResolution.ExitApp,
            CinemaDispatch.resolveBack(DispatchState(currentTab = AppDestination.HOME))
        )
    }

    @Test
    fun `playback state formats durations and computes accelerated TV seek`() {
        assertEquals("00:45", CinemaPlaybackState.formatDurationMs(45_000L))
        assertEquals("1:05:09", CinemaPlaybackState.formatDurationMs(3_909_000L))
        assertEquals(10_000L, CinemaPlaybackState.computeAcceleratedSeekDeltaMs(true, 1))
        assertEquals(-30_000L, CinemaPlaybackState.computeAcceleratedSeekDeltaMs(false, 6))
        assertEquals(60_000L, CinemaPlaybackState.computeAcceleratedSeekDeltaMs(true, 14))
        assertEquals(500L, CinemaPlaybackState.clampPositionMs(500L, 1000L))
        assertEquals(0L, CinemaPlaybackState.clampPositionMs(-200L, 1000L))
        assertEquals(1000L, CinemaPlaybackState.clampPositionMs(5000L, 1000L))
    }

    @Test
    fun `cinema presentation formats runtime and ratings cleanly`() {
        assertEquals("2ч 12м", CinemaPresentation.formatRuntime(132))
        assertEquals("46м", CinemaPresentation.formatRuntime(46))
        assertEquals("8.7", CinemaPresentation.formatRating(8.7))
        assertEquals("120 мс", CinemaPresentation.formatLatency(120L))
    }
}
