package com.example.data

import android.text.Html
import com.example.model.MediaItem
import com.example.model.MediaType
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import org.json.JSONObject
import java.net.URLEncoder
import java.util.Locale

data class TrailerCandidate(val title:String,val provider:String,val url:String,val duration:Int,val score:Int)

/** Native discovery adapted from our Capsule Trailer 3.21.0 OK.ru / Dzen adapters.
 * Only provider-hosted playback pages; never execute remote markup or script.
 */
object CapsuleTrailerRepository {
    private fun normalize(s:String)=s.lowercase(Locale.ROOT).replace('ё','е').replace(Regex("[^\\p{L}\\p{N}]+")," ").trim().replace(Regex("\\s+")," ")
    private fun decode(s:String)=Html.fromHtml(s,Html.FROM_HTML_MODE_LEGACY).toString().trim()
    private val cache=object:LinkedHashMap<String,Pair<Long,List<TrailerCandidate>>>(40,.75f,true){
        override fun removeEldestEntry(eldest:MutableMap.MutableEntry<String,Pair<Long,List<TrailerCandidate>>>?)=size>40
    }
    internal fun score(item:MediaItem,title:String,duration:Int):Int?{
        val text=normalize(title)
        if(!Regex("(^| )(трейлер|trailer|тизер|teaser)( |$)").containsMatchIn(text))return null
        if(Regex("обзор|реакци|разбор|рецензи|интервью|саундтрек|review|reaction|breakdown|interview|fan made|fanmade|concept trailer|gameplay|полный фильм|фильм полностью|full movie|смотреть онлайн|отрывок|фрагмент|эпизод|episode\\s*\\d+").containsMatchIn(text))return null
        if(item.mediaType==MediaType.MOVIE&&Regex("(^| )(сезон|season|серия)( |$)").containsMatchIn(text))return null
        if(duration>0&&duration !in 8..420)return null
        val best=listOf(item.title,item.originalTitle).map(::normalize).filter{it.isNotBlank()&&(" "+text+" ").contains(" "+it+" ")}.maxByOrNull{it.length}?:return null
        val years=Regex("\\b(?:19|20)\\d{2}\\b").findAll(text).mapNotNull{it.value.toIntOrNull()}.toList()
        if(item.year>0&&years.isNotEmpty()&&years.none{kotlin.math.abs(it-item.year)<=1})return null
        if(best.split(' ').size==1&&text.split(' ').any{it!=best&&!it.matches(Regex("(?:19|20)\\d{2}|\\d{3,4}p?|4k|hd|uhd|fullhd"))&&it !in setOf("трейлер","trailer","тизер","teaser","русский","russian","официальный","official","фильм","film","movie","дублированный","дубляж","на","языке","сериал","series")})return null
        return 200+(if(item.year in years)45 else 0)+(if(Regex("официальн|official").containsMatchIn(text))42 else 0)+(if(Regex("русск|дубляж|дублирован").containsMatchIn(text))34 else 0)+(if(duration in 45..240)16 else 0)
    }
    private fun parseOk(raw:String,item:MediaItem):List<TrailerCandidate>{
        val tag=Regex("<video-search-result\\b[^>]*>",RegexOption.IGNORE_CASE).find(raw)?.value?:return emptyList()
        val attr=Regex("""data-props\s*=\s*(["'])(.*?)\1""",setOf(RegexOption.IGNORE_CASE,RegexOption.DOT_MATCHES_ALL)).find(tag)?.groupValues?.get(2)?:return emptyList()
        val list=runCatching{JSONObject(decode(attr)).optJSONObject("videos")?.optJSONArray("list")}.getOrNull()?:return emptyList()
        return (0 until minOf(list.length(),30)).mapNotNull{i->
            val row=list.optJSONObject(i)?:return@mapNotNull null
            val movie=row.optJSONObject("movie")?:return@mapNotNull null
            if(movie.optBoolean("blocked")||movie.optInt("blocked")==1)return@mapNotNull null
            if(movie.optString("provider").replace("_","").uppercase() !in setOf("","UPLOADEDODKL","LIVETVAPP"))return@mapNotNull null
            val id=movie.optString("id").takeIf{it.matches(Regex("-?\\d{1,20}"))}?:return@mapNotNull null
            val title=decode(row.optString("name").ifBlank{movie.optString("title")})
            val d=movie.optInt("duration");val duration=if(d>1000)d/1000 else d
            score(item,title,duration)?.let{TrailerCandidate(title,"OK.ru","https://ok.ru/video/"+id,duration,it)}
        }
    }
    private fun parseDzen(raw:String,item:MediaItem):List<TrailerCandidate>{
        val root=runCatching{JSONObject(raw)}.getOrNull()?:return emptyList()
        val list=(root.optJSONObject("feedData")?:root).optJSONArray("items")?:return emptyList()
        return (0 until minOf(list.length(),30)).mapNotNull{i->
            val row=list.optJSONObject(i)?:return@mapNotNull null
            val id=Regex("/video/watch/([A-Za-z0-9_-]{1,100})").find(row.optString("link"))?.groupValues?.get(1)?:return@mapNotNull null
            val title=decode(row.optString("title"));val duration=row.optJSONObject("video")?.optInt("duration")?:0
            score(item,title,duration)?.let{TrailerCandidate(title,"Дзен","https://dzen.ru/video/watch/"+id,duration,it)}
        }
    }
    suspend fun search(item:MediaItem):List<TrailerCandidate> = coroutineScope{
        val key=item.id+":"+item.year+":"+item.trailerUrl
        synchronized(cache){cache[key]?.takeIf{System.currentTimeMillis()-it.first<6*60*60*1000L}?.let{return@coroutineScope it.second}}
        val term=URLEncoder.encode(listOf(item.title,item.year.takeIf{it>0}?.toString().orEmpty(),"трейлер").filter{it.isNotBlank()}.joinToString(" "),"UTF-8")
        val ok=async{LampaNetworkClient.fetchText("https://ok.ru/video/search?st.cmd=anonymVideo&st.ft=search&st.gsq="+term+"&st.m=SEARCH",timeoutMs=5500L).getOrNull()?.let{parseOk(it.body,item)}.orEmpty()}
        val dzen=async{LampaNetworkClient.fetchText("https://dzen.ru/api/web/v1/zen-search?country_code=ru&forced_request_type=long_video_search&query="+term+"&clid=1400&type_filter=video&lang=ru",timeoutMs=5500L).getOrNull()?.let{parseDzen(it.body,item)}.orEmpty()}
        val official=CapsuleTrailer.officialUrl(item)?.let{listOf(TrailerCandidate("Трейлер из TMDB","YouTube",it,0,500))}.orEmpty()
        val result=(official+ok.await()+dzen.await()).distinctBy{it.url}.sortedByDescending{it.score}.take(12)
        if(result.isNotEmpty())synchronized(cache){cache[key]=System.currentTimeMillis() to result}
        result
    }
}
