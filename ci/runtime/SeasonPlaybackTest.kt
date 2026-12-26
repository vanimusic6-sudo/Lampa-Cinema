package com.nuvio.capsule

import kotlinx.coroutines.runBlocking
import okhttp3.HttpUrl
import org.junit.Assert.*
import org.junit.Test

class SeasonPlaybackTest {
    private class Fake : SkazMediaTransport {
        var listings = 0
        var expired = false
        var denied = false
        var crowded = false
        var direct = false
        val probes = mutableListOf<String>()
        override suspend fun menu(url: HttpUrl, limit: Long): String = when (url.encodedPath) {
            "/lite/events" -> {
                listings++
                """[{"name":"Alloha","url":"/lite/season"}]"""
            }
            "/lite/season" -> (1..4).joinToString(",", "[", "]") { e ->
                if (direct) """{"method":"play","s":1,"e":$e,"voice_name":"TVShows","url":"https://media.example.com/direct$e.mp4","quality_label":"1080p"}"""
                else """{"method":"call","s":1,"e":$e,"url":"/lite/item?s=1&e=$e","voice_name":"TVShows"}"""
            }
            "/lite/item" -> {
                val e = url.queryParameter("e")!!.toInt()
                val rows = if (crowded) (1..14).joinToString("") {
                    """{"method":"play","voice_name":"Українська","url":"https://media.example.com/ua$it.mp4","quality_label":"1440p"},"""
                } else ""
                when {
                    denied -> """{"blocked":true}"""
                    expired -> { expired=false; "[]" }
                    else -> """[$rows{"method":"play","voice_name":"TVShows","url":"https://media.example.com/$e.mp4","quality_label":"1080p"}]"""
                }
            }
            else -> error("Unexpected menu")
        }
        override suspend fun probe(url: HttpUrl, headers: Map<String,String>): String {
            probes.add(url.encodedPath)
            return "video/mp4"
        }
    }
    private suspend fun Fake.play(id: Int, episode: Int, kids: Boolean = false, uid: String = "fixture") =
        SkazPlayback.Resolver(this, CapsuleSecrets.Account("demo@example.com",uid),
            MediaIdentity(tmdbId=id,tmdbType="tv",title="Demo",season=1,episode=episode),
            kids,2160,origins=SkazRules.mirrors.take(1),preferResolution=true,seasonKey="tmdb:$id:1").find()

    @Test fun consecutiveEpisodesUseDifferentAuthenticatedCallsAndSkipDiscovery() = runBlocking {
        val fake = Fake()
        assertTrue(fake.play(7931,1).single().url.endsWith("/1.mp4"))
        assertTrue(fake.play(7931,3).single().url.endsWith("/3.mp4"))
        assertEquals(listOf("/1.mp4","/3.mp4"),fake.probes)
        assertEquals(1,fake.listings)
        fake.play(7931,2,kids=true)
        fake.play(7931,2,uid="other")
        assertEquals(3,fake.listings)
    }
    @Test fun expiredMenuRediscoveredButDeniedMenuStops() = runBlocking {
        val fake = Fake()
        fake.play(7932,1)
        fake.expired = true
        assertTrue(fake.play(7932,2).single().url.endsWith("/2.mp4"))
        assertEquals(2,fake.listings)
        fake.denied = true
        assertTrue(fake.play(7932,3).isEmpty())
        assertEquals(2,fake.listings)
    }
    @Test fun lowerResolutionPreferredVoiceSurvivesProbeLimit() = runBlocking {
        val fake = Fake().apply { crowded = true }
        val selected = fake.play(7933,1).single()
        assertTrue(selected.name.contains("TVShows"))
        assertEquals(StreamQuality.Q1080,selected.quality)
        assertTrue(PcoreVoicePriority.rank("UA дубляж",1) > PcoreVoicePriority.rank("TV Shows",4))
    }
    @Test fun trailerPrefixMustMatchMedia() {
        assertNull(TrailerHttpPolicy.detect("<html>Access denied</html>".toByteArray(),"video/mp4"))
        assertNull(TrailerHttpPolicy.detect("{}".toByteArray(),"application/octet-stream"))
        assertEquals("video/mp4",TrailerHttpPolicy.detect("0000ftypisom".toByteArray(),null))
        assertEquals("application/vnd.apple.mpegurl",TrailerHttpPolicy.detect("#EXTM3U".toByteArray(),"text/plain"))
        assertEquals("application/dash+xml",TrailerHttpPolicy.detect("<?xml?><MPD>".toByteArray(),null))
    }
    @Test fun directSeasonRowsAlsoSkipRepeatedListing() = runBlocking {
        val fake = Fake().apply { direct = true }
        assertTrue(fake.play(7934,1).single().url.endsWith("/direct1.mp4"))
        assertTrue(fake.play(7934,4).single().url.endsWith("/direct4.mp4"))
        assertEquals(listOf("/direct1.mp4","/direct4.mp4"),fake.probes)
        assertEquals(1,fake.listings)
    }

    @Test fun closedCatalogDoesNotRetryAnEmptyReserve() = runBlocking {
        var attempts = 0
        val transport = object : SkazMediaTransport {
            override suspend fun menu(url: HttpUrl, limit: Long): String {
                if (url.encodedPath == "/lite/events")
                    return """[{"name":"Vibix","url":"/lite/empty"}]"""
                attempts++
                return "[]"
            }
            override suspend fun probe(url: HttpUrl, headers: Map<String,String>): String =
                error("Empty menus cannot produce media probes")
        }
        val selected = SkazPlayback.Resolver(transport, CapsuleSecrets.Account("demo@example.com","fixture"),
            MediaIdentity(tmdbId=7936, tmdbType="tv", title="Demo", season=1, episode=1),
            false, 2160, origins=SkazRules.mirrors.take(1), preferResolution=true).find()
        assertTrue(selected.isEmpty())
        assertEquals(1, attempts)
    }

    @Test fun exactHitCancelsStalledSibling() = runBlocking {
        val started = kotlinx.coroutines.CompletableDeferred<Unit>()
        var cancelled = false
        val hits = PcoreCompletionRace.collectUntilDeadline(listOf(0,1), 2_000L, 2,
            grace = { items: List<String> -> if ("match" in items) 20L else null }) { provider ->
            if (provider == 0) {
                started.complete(Unit)
                try {
                    kotlinx.coroutines.delay(600)
                    listOf("late")
                } finally {
                    cancelled = !kotlinx.coroutines.currentCoroutineContext()[kotlinx.coroutines.Job]!!.isActive
                }
            } else {
                started.await()
                listOf("match")
            }
        }
        assertEquals(listOf("match"), hits)
        assertTrue(cancelled)
    }
}
