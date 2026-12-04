package com.vanimusic.cinema
import org.junit.Assert.*
import org.junit.Test

class CatalogTest {
 @Test fun rejectsUnsafeUrlAndUnsupportedFormats(){
  for(u in listOf("http://example.org/a","file:///etc/passwd","https://user@example.org/a","https://127.0.0.1/a","https://example.local/a","https://example.org:444/a")) assertEquals("",https(u))
  assertEquals("https://example.org/a",https("https://example.org/a"))
 }
 @Test fun invalidVersionFails(){assertTrue(runCatching{CatalogCodec.parse("""{"version":2,"items":[]}""")}.isFailure)}
 @Test fun supportsOnlyActualCommonQuality(){
  val a=Stream("a","RU",1080,"https://example.org/1080.mp4","video/mp4",true)
  val b=a.copy(id="b",quality=720)
  assertEquals(listOf(720),commonQualities(listOf(Episode("1",1,1,"",true,listOf(a,b)),Episode("2",1,2,"",true,listOf(b)))))
  assertEquals(emptyList<Int>(),commonQualities(listOf(Episode("1",1,1,"",false,listOf(a)))))
 }
 @Test fun rejectsHlsDownload(){
  val c=CatalogCodec.parse("""{"version":1,"items":[{"id":"1","title":"Movie","streams":[{"quality":1080,"mime":"application/x-mpegURL","url":"https://example.org/hls.m3u8","downloadable":true}]}]}""")
  assertFalse(c.movies.single().streams.single().downloadable)
 }
}
