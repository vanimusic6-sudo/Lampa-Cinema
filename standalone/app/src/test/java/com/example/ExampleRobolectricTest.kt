package com.example

import android.content.Context
import com.example.data.CatalogRepository
import com.example.model.MediaType
import org.junit.Assert.assertTrue
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class ExampleRobolectricTest {

  @Test
  fun `CUB catalogue accepts missing media_type and season map`() {
    val repo=CatalogRepository()
    val raw="""{"results":[{"id":12,"title":"Film","release_date":"2025-01-01","adult":false,"poster_path":"/abc.jpg"},{"id":13,"name":"Series","first_air_date":"2025-01-01","seasons":{"1":8,"2":10},"adult":false},{"id":14,"title":"Blocked","adult":1},{"id":15,"title":null,"name":null}]}"""
    val items=repo.parseTmdbTrending(raw,"https://image.tmdb.org")
    assertEquals(listOf("tmdb_movie_12","tmdb_tv_13"),items.map{it.id})
    assertEquals(MediaType.SERIES,items[1].mediaType)
    assertEquals(listOf(1,2),items[1].seasons.map{it.seasonNumber})
    assertEquals(listOf(8,10),items[1].seasons.map{it.episodeCount})
    assertTrue(items[1].seasons.all { it.episodes.isEmpty() })
    val episodes = kotlinx.coroutines.runBlocking { repo.season(items[1],1,"","https://image.tmdb.org") }
    assertEquals((1..8).toList(),episodes.map{it.episodeNumber})
    assertTrue(episodes.all{it.streamUrl.isEmpty()})
    assertTrue(items[0].posterUrl.endsWith("/abc.jpg"))
  }

  @Test
  fun `CUB anime and malformed season counts remain bounded`() {
    val repo = CatalogRepository()
    val raw = """{"results":[{"id":71,"name":"Anime","media_type":"anime","seasons":{"0":2,"1":3,"2":-1,"3":9000,"4":1.5}}]}"""
    val item = repo.parseTmdbTrending(raw,"https://image.tmdb.org","anime").single()
    assertEquals(MediaType.ANIME,item.mediaType)
    assertEquals("tmdb_tv_71",item.id)
    assertEquals(listOf(2,3,0,0,0),item.seasons.map{it.episodeCount})
    assertTrue(item.seasons.all{it.episodes.isEmpty()})
  }

  @Test
  fun `switching pending streams resets playback state and exit clears source`() {
    val context = ApplicationProvider.getApplicationContext<Context>()
    val controller = com.example.player.CinemaPlayerController(context) { _, _, _, _, _ -> }
    try {
      controller.startPlayback("first", "First", "", "https://example.com/first.mp4", "", "", resumePositionMs = 42_000L)
      controller.pause()
      assertEquals(com.example.model.PlaybackStatus.Paused, controller.uiState.value.status)
      assertEquals(42_000L, controller.uiState.value.positionMs)
      controller.startPlayback("second", "Second", "", "https://example.com/second.mp4", "", "")
      assertEquals("second", controller.uiState.value.mediaId)
      assertEquals(com.example.model.PlaybackStatus.Buffering, controller.uiState.value.status)
      assertEquals(0L, controller.uiState.value.positionMs)
      assertEquals(0L, controller.uiState.value.durationMs)
      assertEquals(0, controller.uiState.value.bufferedPercent)
      controller.stopAndReleaseSurface()
      assertEquals(com.example.model.PlaybackStatus.Idle, controller.uiState.value.status)
      assertEquals("", controller.uiState.value.streamUrl)
      assertEquals("", controller.uiState.value.mediaId)
      controller.retryStream()
      assertEquals(com.example.model.PlaybackStatus.Idle, controller.uiState.value.status)
    } finally {
      controller.releaseAll()
    }
  }

  @Test
  fun `offline library retains metadata but never signed streams`() {
    val context = ApplicationProvider.getApplicationContext<Context>()
    val prefs = context.getSharedPreferences("cinema_library_metadata_v1", Context.MODE_PRIVATE)
    prefs.edit().clear().commit()
    try {
      val repo = CatalogRepository()
      val raw = """{"results":[{"id":42,"title":"Offline film","poster_path":"/abc.jpg","genre_ids":[18]}]}"""
      val item = repo.parseTmdbTrending(raw, "https://image.tmdb.org").single().copy(
        sources = listOf(com.example.model.StreamSource("1","Source","Voice","1080p","https://example.com/private?token=secret","test")),
        trailerUrl = "https://example.com/private"
      )
      com.example.data.LibraryMetadataCache(context).save(item)
      val restored = com.example.data.LibraryMetadataCache(context).read().single()
      assertEquals(item.id, restored.id)
      assertEquals(item.title, restored.title)
      assertEquals(item.posterUrl, restored.posterUrl)
      assertTrue(restored.sources.isEmpty())
      assertTrue(restored.trailerUrl.isEmpty())
      assertTrue(!prefs.getString("items","").orEmpty().contains("secret"))
      val rails = repo.buildRails(emptyList(), com.example.model.GenreFilter.ALL,
        listOf(com.example.model.PlaybackProgress(item.id, 10_000L, 100_000L)), listOf(restored))
      assertEquals(listOf(item.id), rails.single().items.map { it.id })
    } finally {
      prefs.edit().clear().commit()
    }
  }

  @Test
  fun `discovery contains independent real genre and year requests beyond ten rows`() {
    val repo = CatalogRepository()
    val feeds = (0 until 60).map { requireNotNull(repo.discoveryFeed(it)) }
    assertEquals(60, feeds.map { it.id }.distinct().size)
    assertEquals(60, feeds.map { it.cubPath }.distinct().size)
    assertEquals(60, feeds.map { it.tmdbPath }.distinct().size)
    assertTrue(feeds.any { it.cubPath.contains("airdate=") })
    assertTrue(feeds.any { it.cubPath.contains("genre=") })
    assertTrue(feeds.all { it.type in setOf("movie","tv") })
    assertTrue(repo.discoveryFeed(-1) == null)
    assertTrue(repo.discoveryFeed(1000) == null)
  }

  @Test
  fun `invalid TMDB credentials fail before a network request`() = kotlinx.coroutines.runBlocking {
    val repo = CatalogRepository()
    assertTrue(repo.checkTmdb("").contains("не задан"))
    assertTrue(repo.checkTmdb("not-a-key").contains("неверный формат"))
  }

  @Test
  fun `native trailers use advertised media not provider pages or local network`() {
    val metadata = org.json.JSONObject("""{"videos":[{"url":"https://ok.ru/video/123","name":"ultra"},{"url":"https://cdn.mycdn.me/video.mp4","name":"hd"},{"url":"https://cdn.mycdn.me/1080.mp4","name":"full"},{"url":"https://cdn.mycdn.me/2160.mp4","name":"ultra"},{"url":"https://127.0.0.1/video.mp4","name":"full"}]}""")
    val stream = requireNotNull(com.example.data.NativeTrailerResolver.parseOkMetadata(metadata))
    assertEquals("https://cdn.mycdn.me/1080.mp4",stream.url)
    assertEquals(1080,stream.height)
    assertTrue(!com.example.data.NativeTrailerResolver.validMedia("https://mycdn.me.evil.example/video.mp4","OK.ru"))
    assertTrue(!com.example.data.NativeTrailerResolver.validMedia("https://ok.ru/video/123","OK.ru"))
    metadata.put("blocked",true)
    assertTrue(com.example.data.NativeTrailerResolver.parseOkMetadata(metadata) == null)
  }

  @Test
  fun `playback contract separates trailers and local files from film history`() {
    val request = com.example.model.PlaybackRequest("trailer_1","Trailer","Film",
      "https://cdn.mycdn.me/movie.mp4","OK.ru","1080p",com.example.model.PlaybackOrigin.TRAILER)
    assertTrue(request.isValid())
    assertTrue(!request.persistProgress)
    assertTrue(!request.copy(url="https://www.youtube.com/watch?v=abcdefghijk").isValid())
    assertTrue(!request.copy(url="https://ok.ru/video/123").isValid())
    assertTrue(!request.copy(url="http://localhost/video.mp4").isValid())
    assertTrue(request.copy(origin=com.example.model.PlaybackOrigin.FILM).persistProgress)
    assertTrue(request.copy(origin=com.example.model.PlaybackOrigin.LOCAL_FILE,url="content://documents/video/1").isValid())
    assertTrue(!request.copy(origin=com.example.model.PlaybackOrigin.LOCAL_FILE,url="https://cdn.mycdn.me/movie.mp4").isValid())
  }

  @Test
  fun `read string from context`() {
    val context = ApplicationProvider.getApplicationContext<Context>()
    val appName = context.getString(R.string.app_name)
    assertEquals("Lampa Cinema", appName)
  }
}
