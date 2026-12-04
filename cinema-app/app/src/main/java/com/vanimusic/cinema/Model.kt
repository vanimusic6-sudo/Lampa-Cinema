package com.vanimusic.cinema

import org.json.JSONObject
import org.json.JSONArray
import java.net.URI

data class Stream(val id:String,val voice:String,val quality:Int,val url:String,val mime:String,val downloadable:Boolean)
data class Episode(val id:String,val season:Int,val number:Int,val title:String,val released:Boolean,val streams:List<Stream>)
data class Movie(val id:String,val title:String,val year:String,val genre:String,val synopsis:String,val poster:String,val backdrop:String,val series:Boolean,val streams:List<Stream>,val episodes:List<Episode>,val localUri:String="",val fixture:Boolean=false)
data class Catalog(val movies:List<Movie>,val provider:String)
data class Selection(val movie:Movie,val episode:Episode?=null,val stream:Stream?=null)
data class Transfer(val id:Long,val title:String,val quality:Int,val state:Int=0,val progress:Float=0f,val uri:String="")
enum class Page { HOME, SEARCH, COLLECTION, DOWNLOADS, SETTINGS, DETAILS, PLAYBACK }

private fun JSONArray?.objects(max:Int):List<JSONObject> =
 if(this==null) emptyList() else (0 until minOf(length(),max)).mapNotNull{optJSONObject(it)}
private fun id(s:String)=s.take(96).takeIf{it.matches(Regex("[A-Za-z0-9_.:-]{1,96}"))}
internal fun https(s:String):String {
 if(s.length>4096||s.any{it.isWhitespace()||it.isISOControl()})return ""
 val u=runCatching{URI(s)}.getOrNull()?:return ""
 val host=u.host?.lowercase()?:return ""
 if(u.scheme!="https"||u.rawUserInfo!=null||u.port !in listOf(-1,443)||host.endsWith(".")||!host.contains(".")||host.endsWith(".local")||host.endsWith(".localhost")||host.all{it.isDigit()||it=='.'}||host.contains(":"))return ""
 return s
}
object CatalogCodec {
 fun parse(raw:String):Catalog {
  require(raw.length<=2_000_000){"Каталог превышает 2 МБ"}
  val root=JSONObject(raw)
  require(root.optInt("version")==1){"Неподдерживаемая версия каталога"}
  val list=root.optJSONArray("items")?:error("Нет списка items")
  require(list.length()<=500){"Не более 500 карточек"}
  val items=list.objects(500).mapNotNull{o->
   val key=id(o.optString("id"))?:return@mapNotNull null
   val title=o.optString("title").trim().take(300)
   if(title.isBlank())return@mapNotNull null
   val eps=o.optJSONArray("episodes").objects(600).mapNotNull{e->
    val season=e.optInt("season");val number=e.optInt("number")
    if(season !in 1..100||number !in 1..2000)return@mapNotNull null
    Episode(id(e.optString("id"))?:"s${season}e$number",season,number,e.optString("title").take(250).ifBlank{"Серия $number"},e.optBoolean("released",true),streams(e.optJSONArray("streams")))
   }.distinctBy{it.season to it.number}.sortedWith(compareBy({it.season},{it.number}))
   Movie(key,title,o.optString("year").take(8),o.optString("genre").take(100),o.optString("synopsis").take(4000),https(o.optString("poster")),https(o.optString("backdrop")),o.optBoolean("series")||eps.isNotEmpty(),streams(o.optJSONArray("streams")),eps)
  }.distinctBy{it.id}
  return Catalog(items,root.optString("provider","Capsule Online").take(100))
 }
 private fun streams(a:JSONArray?):List<Stream> = a.objects(60).mapIndexedNotNull{i,s->
  val url=https(s.optString("url"));val height=s.optInt("quality")
  if(url.isBlank()||height !in listOf(360,480,540,576,720,1080,1440,2160))return@mapIndexedNotNull null
  val mime=s.optString("mime")
  if(mime !in setOf("video/mp4","application/x-mpegURL","application/vnd.apple.mpegurl"))return@mapIndexedNotNull null
  Stream(id(s.optString("id"))?:"stream-$i",s.optString("voice").take(120).ifBlank{"Оригинал"},height,url,mime,s.optBoolean("downloadable")&&mime=="video/mp4")
 }.distinctBy{it.id}.sortedByDescending{it.quality}
}
fun commonQualities(episodes:List<Episode>):List<Int> {
 if(episodes.isEmpty()||episodes.any{!it.released})return emptyList()
 return episodes.map{e->e.streams.filter{it.downloadable}.map{it.quality}.toSet()}.reduce{a,b->a.intersect(b)}.sortedDescending()
}
fun qualityLabel(q:Int)=if(q==2160)"4K" else "${q}p"
