package com.example.data

import com.example.model.MediaItem
import com.example.model.MediaType
import com.example.model.Episode
import com.example.model.StreamSource
import kotlinx.coroutines.*
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import org.json.JSONObject
import org.json.JSONArray
import java.io.IOException
import java.util.concurrent.TimeUnit
import android.text.Html

/**
 * Native authenticated catalog client. Protocol reference: our Capsule Online 0.30.82.
 * No downloaded JavaScript, arbitrary RPC, challenge emulation, or account headers to CDNs.
 * Only explicit authorized, identity-matched playable results are accepted.
 */
internal class SkazOnlineClient(private val store:SkazDeviceStore){
    data class Outcome(val sources:List<StreamSource> = emptyList(),val message:String)
    private val hosts=setOf("online3.skaz.tv","online4.skaz.tv","online5.skaz.tv","online7.skaz.tv")
    private val http=OkHttpClient.Builder().followRedirects(false).followSslRedirects(false)
        .connectTimeout(5,TimeUnit.SECONDS).readTimeout(9,TimeUnit.SECONDS).callTimeout(12,TimeUnit.SECONDS).build()
    private class Refusal(val code:Int):IOException("Skaz request rejected")
    private fun safe(base:HttpUrl,value:String):HttpUrl?{
        if(value.length !in 1..4096||value.any{it.isISOControl()})return null
        val u=base.resolve(value)?:return null
        return u.takeIf{it.isHttps&&it.host in hosts&&it.port==443&&it.username.isEmpty()&&it.password.isEmpty()&&it.fragment==null}
    }
    private suspend fun request(url:HttpUrl,approval:SkazApproval):String {
        require(safe(url,url.toString())!=null)
        val u=url.newBuilder().setQueryParameter("account_email",approval.email).setQueryParameter("uid",approval.uid).build()
        val req=Request.Builder().url(u).header("Accept","application/json, text/html").header("Cache-Control","no-store")
        if(approval.key.isNotBlank())req.header("X-Kit-AesGcm",approval.key)
        return suspendCancellableCoroutine { continuation ->
            val call = http.newCall(req.build())
            continuation.invokeOnCancellation { call.cancel() }
            call.enqueue(object : okhttp3.Callback {
                override fun onFailure(call: okhttp3.Call, e: IOException) {
                    continuation.resumeWith(Result.failure(IOException("Сетевая ошибка Skaz")))
                }
                override fun onResponse(call: okhttp3.Call, response: okhttp3.Response) {
                    val result = try {
                        response.use {
                            if(!it.isSuccessful)throw Refusal(it.code)
                            val source=it.body?.source()?:throw IOException("Empty response")
                            if(source.request(2_000_001L))throw IOException("Response too large")
                            Result.success(source.readUtf8())
                        }
                    } catch(e: IOException) { Result.failure(e) }
                    catch(_: RuntimeException) { Result.failure(IOException("Некорректный ответ Skaz")) }
                    continuation.resumeWith(result)
                }
            })
        }
    }
    private fun obj(raw:String):JSONObject?=runCatching{JSONObject(raw)}.getOrNull()
    private fun rows(raw:String):List<JSONObject>{
        val data=obj(raw)
        val array=data?.optJSONArray("online")?:data?.optJSONArray("results")?:runCatching{JSONArray(raw)}.getOrNull()
        if(array!=null)return (0 until minOf(60,array.length())).mapNotNull{array.optJSONObject(it)}
        if(data!=null)return listOf(data)
        // Attribute values only, never run returned markup or script.
        return Regex("""data-json\s*=\s*(["'])(.*?)\1""",setOf(RegexOption.IGNORE_CASE,RegexOption.DOT_MATCHES_ALL))
            .findAll(raw).take(100).mapNotNull{m->
                val value=m.groupValues[2]
                if(value.length>65536)null else obj(Html.fromHtml(value,Html.FROM_HTML_MODE_LEGACY).toString())
            }.toList()
    }
    private fun family(row:JSONObject):String?{
        val id=row.optString("balanser",row.optString("name")).lowercase().replace(Regex("[^a-z0-9]"),"")
        return when(id){"alloha","allohatv"->"alloha";"hdrezka","hdrezkatv","rezkaprem","rezkapremium","rezka"->"hdrezka";"mirkino","mirkinoz","mirkino4k"->"mirkinoz";"filmix","filmixtv","fxapi","rcfilmix"->"filmix";"vibix","vibixtv"->"vibix";else->null}
    }
    private fun identity(row:JSONObject,item:MediaItem,episode:Episode?):Boolean{
        val wanted=item.id.substringAfterLast('_').toIntOrNull()?:return false
        val id=row.optInt("tmdb_id",0)
        if(id>0&&id!=wanted)return false
        if(row.optBoolean("similar")||row.optInt("similar")==1)return false
        val y=row.optString("year",row.optString("release_year")).take(4).toIntOrNull()
        if(y!=null&&item.year>0&&kotlin.math.abs(y-item.year)>1)return false
        val title=listOf("movie_title","film_title","content_title","original_title").firstNotNullOfOrNull{row.optString(it).takeIf{s->s.isNotBlank()&&s!="null"}}
        val exact=title!=null&&listOf(item.title,item.originalTitle).any{it.equals(title,true)}
        if(title!=null&&!exact)return false
        if(id!=wanted&&!(exact&&y!=null&&y==item.year))return false
        val season=row.optInt("season",row.optInt("season_number",0));val ep=row.optInt("episode",row.optInt("episode_number",0))
        return if(item.mediaType==MediaType.MOVIE)season==0&&ep==0&&!row.optBoolean("serial")&&row.optInt("serial")==0
        else episode!=null&&season==episode.seasonNumber&&ep==episode.episodeNumber
    }
    // The server may return an asynchronous catalogue handle rather than finished rows.
    private suspend fun discover(url: HttpUrl, approval: SkazApproval): String {
        val initial = try {
            request(url, approval)
        } catch (e: Refusal) {
            if (e.code != 404 && e.code != 405) throw e
            return request(url.newBuilder().setQueryParameter("life", "false").build(), approval)
        }
        val info = obj(initial) ?: return initial
        if (!(info.optBoolean("life") || info.optInt("life") == 1)) return initial
        val handle = info.optString("memkey")
        if (handle.length !in 1..512 || handle.any { it.isISOControl() || it.isWhitespace() }) return initial
        var latest = initial
        var seen = 0
        val deadline = android.os.SystemClock.elapsedRealtime() + 23_000L
        while (true) {
            currentCoroutineContext().ensureActive()
            val remaining = deadline - android.os.SystemClock.elapsedRealtime()
            if (remaining <= 0) return latest
            val poll = url.newBuilder().encodedPath("/lifeevents").query(null)
                .addQueryParameter("memkey", handle).addQueryParameter("seen", seen.toString()).build()
            val raw = try {
                withTimeoutOrNull(remaining) { request(poll, approval) } ?: return latest
            } catch (e: CancellationException) { throw e }
            catch (e: Refusal) {
                if (e.code == 401 || e.code == 403 || e.code == 429) throw e
                return latest
            } catch (_: IOException) { return latest }
            val snapshot = obj(raw) ?: return raw
            if (snapshot.optBoolean("accsdb") || snapshot.optInt("accsdb") == 1 ||
                snapshot.optBoolean("rch") || snapshot.optInt("rch") == 1) return raw
            val count = snapshot.optJSONArray("online")?.length()
            if (count != null && count >= seen) {
                latest = raw
                seen = count
            }
            if (snapshot.optBoolean("ready") || snapshot.optInt("ready") == 1) return latest
            delay(250)
        }
    }

    suspend fun find(item:MediaItem,episode:Episode?):Outcome=withContext(Dispatchers.Default){
        val approval=withContext(Dispatchers.IO){store.approval()}?:return@withContext Outcome(message="Привяжите устройство Skaz в сервисах")
        val id=item.id.substringAfterLast('_').toIntOrNull()?.takeIf{it>0}?:return@withContext Outcome(message="Нет идентификатора фильма")
        if(item.mediaType!=MediaType.MOVIE&&episode==null)return@withContext Outcome(message="Выберите сезон и серию")
        var selectedBase: HttpUrl? = null
        var catalogue: String? = null
        // Retry only transport/server failures. An explicit access refusal is final.
        for (host in listOf("online3.skaz.tv", "online4.skaz.tv")) {
            val candidate = "https://$host/".toHttpUrlOrNull() ?: continue
            val url = candidate.newBuilder().addPathSegments("lite/events").addQueryParameter("life","true")
                .addQueryParameter("id",id.toString()).addQueryParameter("tmdb_id",id.toString())
                .addQueryParameter("source","tmdb").addQueryParameter("title",item.title)
                .addQueryParameter("original_title",item.originalTitle).addQueryParameter("year",item.year.toString())
                .addQueryParameter("serial",if(item.mediaType==MediaType.MOVIE)"0" else "1")
                .addQueryParameter("similar","false").addQueryParameter("clarification","0").build()
            try {
                catalogue = discover(url, approval)
                selectedBase = candidate
                break
            } catch(e: CancellationException) { throw e }
            catch(e: Refusal) {
                if (e.code < 500) return@withContext Outcome(message=when(e.code) {
                    401,403 -> "Skaz отклонил авторизацию. Проверьте подписку."
                    429 -> "Skaz ограничил запросы. Повторите позднее."
                    else -> "Skaz: HTTP ${e.code}"
                })
            } catch(_: IOException) { /* Try the next official mirror on connection failure. */ }
        }
        val raw = catalogue ?: return@withContext Outcome(message="Не удалось получить каталог Skaz")
        val base = selectedBase ?: return@withContext Outcome(message="Нет доступного сервера Skaz")
        val info=obj(raw)
        if(info?.optBoolean("rch")==true||info?.optInt("rch")==1)return@withContext Outcome(message="Источник требует неподдерживаемый RCH-режим")
        if(info?.optBoolean("accsdb")==true||info?.optInt("accsdb")==1)return@withContext Outcome(message="Skaz требует повторной авторизации или подписки")
        val order=if(item.mediaType==MediaType.MOVIE)listOf("alloha","hdrezka","mirkinoz","filmix") else listOf("alloha","hdrezka","vibix","filmix")
        val providers=rows(raw).filter { row -> !row.has("show") || (row.optBoolean("show", true) && row.optInt("show",1) != 0) }.mapNotNull{row->val f=family(row);val u=safe(base,row.optString("url"));if(f in order&&u!=null)f!! to u else null}.distinctBy{it.first}.sortedBy{order.indexOf(it.first)}.take(4)
        data class ProviderResult(val streams: List<StreamSource>, val state: String)
        val results=providers.map{(family,providerUrl)->async{
            val rawResult=try{request(providerUrl,approval)}catch(e:CancellationException){throw e}
            catch(e:Refusal){return@async ProviderResult(emptyList(),if(e.code in listOf(401,403))"auth" else "http")}
            catch(_:Exception){return@async ProviderResult(emptyList(),"network")}
            val response=obj(rawResult)
            if(response?.optBoolean("accsdb")==true||response?.optInt("accsdb")==1)
                return@async ProviderResult(emptyList(),"auth")
            if(response?.optBoolean("rch")==true||response?.optInt("rch")==1)
                return@async ProviderResult(emptyList(),"unsupported")
            val entries=rows(rawResult)
            val matched=entries.filter{identity(it,item,episode)&&it.optString("method")=="play"}
            val streams=matched.mapIndexedNotNull{i,row->
                val stream=row.optString("url")
                val voice=row.optString("voice_name",row.optString("translate_voice",row.optString("text")))
                if(row.optJSONObject("headers")?.length()?.let{it>0}==true||!CapsuleOnline.isHttpsStream(stream)||voice.isBlank())null
                else StreamSource("$family-$i",family,voice,row.optString("quality"),stream,family,stream.contains(".m3u8",true))
            }
            ProviderResult(streams,when{
                streams.isNotEmpty()->"ok"
                entries.any{it.optString("method") in setOf("call","link","folder")}->"unsupported"
                matched.isNotEmpty()->"unsupported"
                else->"empty"
            })
        }}.awaitAll()
        val found=results.flatMap{it.streams}
        val message=when{
            found.isNotEmpty()->"Найдены разрешённые потоки"
            providers.isEmpty()->"Skaz не вернул доступные источники после проверки каталога"
            results.any{it.state=="auth"}->"Skaz: источник требует действующей авторизации или подписки"
            results.any{it.state=="unsupported"}->"Skaz вернул способ воспроизведения, который нативный клиент пока не поддерживает"
            results.all{it.state in setOf("network","http")}->"Skaz: источники недоступны по сети"
            else->"Skaz не вернул подтверждённый прямой поток для выбранного фильма или серии"
        }
        Outcome(found,message)
    }
}
