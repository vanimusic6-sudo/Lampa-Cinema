import com.example.data.*
import com.example.model.*

fun main() {
    val film = MediaItem("tmdb_movie_1", "Test", "Test", "", "", 2020, 0.0, 0.0, 0, "", "", MediaType.MOVIE, emptyList(), "", "", 0L)
    fun stream(id:String, voice:String, quality:String, provider:String, url:String="https://media.example.org/video.mp4") = StreamSource(id, id, voice, quality, url, provider)
    val rhs = stream("rhs", "RHS", "1080p", "Alloha")
    val dub = stream("dub", "Дубляж", "4K", "HDRezka")
    val unknown = stream("unknown", "Неизвестно", "4K", "Filmix")
    val child = stream("18", "Rezka 18+", "4K", "HDRezka")
    check(CapsuleOnline.choose(film.copy(sources=listOf(unknown,dub,rhs))) == rhs)
    check(CapsuleOnline.choose(film.copy(sources=listOf(dub,rhs)), maxHeight=1080) == rhs)
    check(CapsuleOnline.choose(film.copy(sources=listOf(child)), kidsMode=true) == null)
    check(CapsuleOnline.choose(film.copy(sources=listOf(stream("bad", "Казино", "1080p", "Alloha")))) == null)
    check(CapsuleOnline.choose(film.copy(sources=listOf(stream("wrong", "RHS", "1080p", "Vibix")))) == null)
    check(CapsuleOnline.stream(film.copy(trailerUrl="https://www.youtube.com/watch?v=abcdefghijk"), null, null) == null)
    check(CapsuleOnline.stream(film, rhs, null) == null)
    check(CapsuleOnline.stream(film.copy(sources=listOf(rhs)), null, null) == rhs.url)
    check(!CapsuleOnline.isHttpsStream("http://media.example.org/a.mp4"))
    check(!CapsuleOnline.isHttpsStream("https://user:password@media.example.org/a.mp4"))
    check(!CapsuleOnline.isHttpsStream("https://127.0.0.1/a.mp4"))
    check(!CapsuleOnline.isHttpsStream("https://example.local/a.mp4"))
    check(CapsuleTrailer.officialUrl(film.copy(trailerUrl="https://www.youtube.com/watch?v=abcdefghijk")) != null)
    check(CapsuleTrailer.officialUrl(film.copy(trailerUrl="https://www.youtube.com.evil.org/watch?v=abcdefghijk")) == null)
    println("14 native service checks passed")
}
