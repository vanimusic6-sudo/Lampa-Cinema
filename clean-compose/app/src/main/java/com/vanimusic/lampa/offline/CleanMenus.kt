// SPDX-License-Identifier: GPL-2.0-only
package com.vanimusic.lampa.offline

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import android.os.Handler
import android.os.Looper
import android.view.View
import android.webkit.WebView
import android.widget.FrameLayout
import java.net.URL
import java.util.Locale
import javax.net.ssl.HttpsURLConnection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONObject
import org.json.JSONTokener

/**
 * Native catalogue presentation. The WebView is an engine host only, never a
 * fallback surface. This branch is a development slice, not a complete player.
 */
class CleanMenus(private val activity:Activity, root:FrameLayout, private val browser:WebView){
    private data class Film(val id:String,val kind:String,val source:String,val title:String,val date:String,val image:String,val overview:String,val rating:Double)
    private data class Rail(val title:String,val cards:List<Film>)
    private data class State(val version:Long=0,val status:String="idle",val source:String="tmdb",val screen:String="home",
        val rows:List<Rail> = emptyList(),val more:Boolean=false,val error:String="")
    private val ru=Locale.getDefault().language=="ru"
    private fun tr(r:String,e:String)=if(ru)r else e
    private val state=mutableStateOf(State())
    private val selected=mutableStateOf<Film?>(null)
    private val tab=mutableStateOf("home")
    private val provider=mutableStateOf("tmdb")
    private val query=mutableStateOf("")
    private val bootError=mutableStateOf(false)
    private val handler=Handler(Looper.getMainLooper())
    private val view=ComposeView(activity)
    private val script=activity.assets.open("native-catalogue.js").bufferedReader().use{it.readText()}
    private var running=false
    private var destroyed=false
    private var ready by mutableStateOf(false)
    private var reading=false
    private var epoch=0
    private var startedAt=0L
    private var languageChecked=false
    private val bg=Color(0xff0b0b0f)
    private val panel=Color(0xff1a1a22)
    private val ink=Color(0xfffaf9ff)
    private val muted=Color(0xffb0afbd)
    private val accent=Color(0xffe4dfff)
    init{
        browser.alpha=0f
        browser.isFocusable=false
        browser.isFocusableInTouchMode=false
        browser.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        browser.setOnTouchListener{_,_->true}
        view.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
        view.setContent{Cinema()}
        root.addView(view,FrameLayout.LayoutParams(-1,-1))
    }
    private fun local():Boolean{
        val uri=try{java.net.URI(browser.url?:return false)}catch(_:Exception){return false}
        return uri.scheme=="https"&&uri.host=="appassets.androidplatform.net"&&uri.port==-1&&
            uri.rawUserInfo==null&&uri.path in setOf("/lampa-clean/","/lampa-clean/index.html")
    }
    fun pageReady(){
        if(destroyed||!local())return
        if(!languageChecked){
            languageChecked=true
            val lang=if(ru)"ru" else "en"
            browser.evaluateJavascript("(function(){if(!localStorage.getItem('language')){localStorage.setItem('language','$lang');localStorage.setItem('tmdb_lang','$lang');location.reload();return true;}return false;})()"){
                if(it!="true"&&running&&!destroyed)schedule()
            }
        }else if(running)schedule()
    }
    fun start(){running=true;startedAt=android.os.SystemClock.elapsedRealtime();if(local())schedule()}
    fun stop(){running=false;epoch++;reading=false;handler.removeCallbacks(poll)}
    fun reset(){val wasRunning=running;stop();running=wasRunning;ready=false;bootError.value=false;state.value=State();selected.value=null;startedAt=android.os.SystemClock.elapsedRealtime()}
    fun destroy(){stop();destroyed=true;view.disposeComposition();(view.parent as? FrameLayout)?.removeView(view)}
    fun back():Boolean{
        if(selected.value!=null){selected.value=null;return true}
        if(tab.value!="home"){navigate("home");return true}
        return false
    }
    private fun schedule(){handler.removeCallbacks(poll);if(running&&!destroyed)handler.post(poll)}
    private val poll=object:Runnable{
        override fun run(){
            if(!running||destroyed||reading)return
            if(!local()){handler.postDelayed(this,400);return}
            reading=true
            val generation=epoch
            val expression=if(ready)"window.__nativeCatalogue ? window.__nativeCatalogue.read() : null"
                else script+"\n;(window.__nativeCatalogue ? 'ready' : 'waiting')"
            browser.evaluateJavascript(expression){raw->
                if(generation!=epoch||destroyed||!running)return@evaluateJavascript
                reading=false
                if(!ready){
                    if(raw=="\"ready\""){
                        ready=true;bootError.value=false;requestHome()
                    }else if(android.os.SystemClock.elapsedRealtime()-startedAt>45000)bootError.value=true
                }else{
                    if(raw=="null"){ready=false;startedAt=android.os.SystemClock.elapsedRealtime()}
                    else decode(raw)?.let{next->
                        if(next.screen==tab.value&&next.version!=state.value.version)state.value=next
                        if(next.error=="profile")selected.value=null
                    }
                }
                handler.removeCallbacks(this)
                handler.postDelayed(this,if(ready)400 else 800)
            }
        }
    }
    private fun decode(raw:String?):State?=try{
        if(raw==null||raw.length>3000000)null else{
            val obj=JSONObject(JSONTokener(raw).nextValue() as String)
            val rails=obj.getJSONArray("rows")
            if(rails.length()>48)null else State(
                obj.getLong("version"),obj.getString("status"),obj.getString("source"),obj.getString("screen"),
                List(rails.length()){i->
                    val r=rails.getJSONObject(i);val cards=r.getJSONArray("cards")
                    require(cards.length()<=40)
                    Rail(r.getString("title"),List(cards.length()){j->
                        val c=cards.getJSONObject(j)
                        Film(c.getString("id"),c.getString("kind"),c.getString("source"),c.getString("title"),
                            c.getString("date"),c.getString("image"),c.getString("overview"),c.optDouble("rating",0.0))
                    })
                },obj.optBoolean("more"),obj.optString("error")
            )
        }
    }catch(_:Exception){null}
    private fun command(method:String,arg:String?=null){
        if(!ready||!running||!local()||method !in setOf("home","search","library","loadMore"))return
        val code="window.__nativeCatalogue && window.__nativeCatalogue."+method+"("+(arg?.let{JSONObject.quote(it)}?:"")+")"
        val generation=epoch
        browser.evaluateJavascript(code){if(generation==epoch&&!destroyed)schedule()}
    }
    private fun requestHome(){
        tab.value="home";selected.value=null;state.value=State(status="loading",source=provider.value)
        command("home",provider.value)
    }
    private fun navigate(to:String){
        selected.value=null;tab.value=to
        when(to){
            "home"->requestHome()
            "search"->{state.value=State(screen="search");if(query.value.isNotBlank())submitSearch()}
            "library"->{state.value=State(status="loading",screen="library");command("library")}
        }
    }
    private fun submitSearch(){
        if(query.value.isBlank())return
        state.value=State(status="loading",screen="search")
        command("search",query.value.take(100))
    }
    private val artworkCache=object:LruCache<String,Bitmap>(12*1024*1024){
        override fun sizeOf(key:String,value:Bitmap):Int=value.allocationByteCount
    }
    private val artworkSlots=Semaphore(3)
    private suspend fun loadArtwork(raw:String):Bitmap? {
        if(raw.isBlank()||raw.length>256)return null
        artworkCache.get(raw)?.let{return it}
        return withContext(Dispatchers.IO){
            artworkSlots.withPermit {
                artworkCache.get(raw)?.let{return@withPermit it}
                val url=try{URL(raw)}catch(_:Exception){return@withPermit null}
                if(url.protocol!="https"||url.host!="image.tmdb.org"||url.port!=-1||url.userInfo!=null||
                    url.query!=null||url.ref!=null||!Regex("/t/p/(w[0-9]{2,4}|original)/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)",RegexOption.IGNORE_CASE).matches(url.path))return@withPermit null
                val connection=try{url.openConnection() as HttpsURLConnection}catch(_:Exception){return@withPermit null}
                try{
                    connection.instanceFollowRedirects=false
                    connection.connectTimeout=3500;connection.readTimeout=4000
                    connection.useCaches=true
                    connection.setRequestProperty("Accept","image/*")
                    if(connection.responseCode!=200||connection.contentType?.startsWith("image/")!=true)return@withPermit null
                    val max=2*1024*1024
                    if(connection.contentLength>max)return@withPermit null
                    val bytes=connection.inputStream.use{stream->
                        val out=java.io.ByteArrayOutputStream()
                        val buffer=ByteArray(8192)
                        while(true){val count=stream.read(buffer);if(count<0)break;if(out.size()+count>max)return@withPermit null;out.write(buffer,0,count)}
                        out.toByteArray()
                    }
                    val bounds=BitmapFactory.Options().apply{inJustDecodeBounds=true}
                    BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
                    if(bounds.outWidth !in 1..8192||bounds.outHeight !in 1..8192)return@withPermit null
                    var sample=1
                    while(maxOf(bounds.outWidth,bounds.outHeight)/sample>720)sample*=2
                    BitmapFactory.decodeByteArray(bytes,0,bytes.size,BitmapFactory.Options().apply{inSampleSize=sample})?.also{artworkCache.put(raw,it)}
                }catch(_:java.io.IOException){null}catch(_:IllegalArgumentException){null}finally{connection.disconnect()}
            }
        }
    }

    @Composable private fun Artwork(film:Film,modifier:Modifier,rounded:Boolean=true){
        val bitmap by produceState<Bitmap?>(null,film.image){value=null;value=loadArtwork(film.image)}
        Box(modifier.clip(RoundedCornerShape(if(rounded)14.dp else 0.dp)).background(panel),contentAlignment=Alignment.Center){
            bitmap?.let{Image(it.asImageBitmap(),null,Modifier.fillMaxSize(),contentScale=ContentScale.Crop)}
                ?:Text(film.title.take(1).uppercase(),color=muted,fontSize=28.sp)
        }
    }
    @Composable private fun Cinema(){
        val current=state.value
        val currentTab=tab.value
        val film=selected.value
        MaterialTheme(colorScheme=darkColorScheme(background=bg,surface=panel,onSurface=ink,onBackground=ink,primary=accent,onPrimary=bg)){
            Column(Modifier.fillMaxSize().background(bg)){
                if(film!=null){Detail(film);return@Column}
                Row(Modifier.fillMaxWidth().padding(horizontal=20.dp,vertical=16.dp),verticalAlignment=Alignment.CenterVertically){
                    Text(when(currentTab){"search"->tr("Поиск","Search");"library"->tr("Библиотека","Library");else->"Lampa Cinema"},
                        color=ink,fontSize=25.sp,fontWeight=FontWeight.Bold,modifier=Modifier.weight(1f))
                    if(currentTab=="home")TextButton(enabled=ready,onClick={requestHome()}){Text("↻",fontSize=22.sp,color=ink)}
                }
                if(currentTab=="home"){
                    Row(Modifier.fillMaxWidth().padding(horizontal=20.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                        listOf("tmdb" to "TMDB","cub" to tr("Куб","CUB")).forEach{(id,label)->
                            FilterChip(selected=provider.value==id,enabled=ready,onClick={if(provider.value!=id){provider.value=id;requestHome()}},label={Text(label)})
                        }
                    }
                }
                if(currentTab=="search")OutlinedTextField(value=query.value,onValueChange={query.value=it.take(100)},
                    modifier=Modifier.fillMaxWidth().padding(horizontal=16.dp),singleLine=true,
                    placeholder={Text(tr("Фильмы и сериалы","Films and series"))},
                    keyboardOptions=KeyboardOptions(imeAction=ImeAction.Search),keyboardActions=KeyboardActions(onSearch={submitSearch()}),
                    trailingIcon={TextButton(onClick={submitSearch()}){Text(tr("Найти","Go"))}})
                Box(Modifier.weight(1f).fillMaxWidth()){
                    if(!ready){
                        Column(Modifier.align(Alignment.Center),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                            if(!bootError.value)CircularProgressIndicator()
                            Text(if(bootError.value)tr("Ядро не запустилось","Core startup failed") else tr("Запуск каталога…","Starting catalogue…"),color=muted)
                            if(bootError.value)Button(onClick={bootError.value=false;startedAt=android.os.SystemClock.elapsedRealtime();browser.reload()}){
                                Text(tr("Повторить","Retry"))
                            }
                        }
                    }else if(current.screen!=currentTab||current.status in setOf("loading","idle")&&current.rows.isEmpty()){
                        if(currentTab=="search"&&query.value.isBlank())Text(tr("Введите название","Enter a title"),Modifier.align(Alignment.Center),color=muted)
                        else CircularProgressIndicator(Modifier.align(Alignment.Center))
                    }else if(current.rows.isEmpty()){
                        Column(Modifier.align(Alignment.Center).padding(24.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                            Text(when(current.error){
                                "profile"->tr("Этот профиль пока не поддерживается нативным каталогом","This profile is not yet supported")
                                "timeout"->tr("Источник не ответил вовремя","Provider timed out")
                                "provider"->tr("Не удалось загрузить каталог","Could not load catalogue")
                                else->tr("Нет результатов","No results")
                            },color=muted)
                            if(current.error!="profile")Button(onClick={navigate(currentTab)}){Text(tr("Повторить","Retry"))}
                        }
                    }else Catalogue(current)
                }
                NavigationBar(containerColor=panel){
                    listOf(Triple("home","⌂",tr("Главная","Home")),Triple("search","⌕",tr("Поиск","Search")),Triple("library","▤",tr("Библиотека","Library"))).forEach{(id,symbol,label)->
                        NavigationBarItem(selected=currentTab==id,enabled=ready,onClick={if(currentTab!=id)navigate(id)},
                            icon={Text(symbol,fontSize=24.sp)},label={Text(label,fontSize=11.sp)})
                    }
                }
            }
        }
    }
    @Composable private fun Catalogue(current:State){
        val featured=remember(current.rows){current.rows.firstOrNull()?.cards.orEmpty().filter{it.image.isNotEmpty()}.take(5)}
        LazyColumn(contentPadding=PaddingValues(top=10.dp,bottom=22.dp),verticalArrangement=Arrangement.spacedBy(24.dp)){
            if(current.screen=="home"&&featured.isNotEmpty())item{
                val pager=rememberPagerState(pageCount={featured.size})
                HorizontalPager(state=pager){page->featured.getOrNull(page)?.let{film->
                    BoxWithConstraints(Modifier.fillMaxWidth().padding(horizontal=20.dp)){
                        val h=(maxWidth*1.12f).coerceIn(240.dp,440.dp)
                        Box(Modifier.fillMaxWidth().height(h).clip(RoundedCornerShape(24.dp))){
                            Artwork(film,Modifier.fillMaxSize(),false)
                            Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color(0x220b0b0f),Color(0xf00b0b0f)))))
                            Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(20.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
                                Text(film.title,color=ink,fontSize=28.sp,fontWeight=FontWeight.Bold,maxLines=2,overflow=TextOverflow.Ellipsis)
                                Button(onClick={selected.value=film},modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(14.dp)){Text(tr("Подробнее","Details"))}
                            }
                        }
                    }
                }}
                Row(Modifier.fillMaxWidth().padding(top=9.dp),horizontalArrangement=Arrangement.spacedBy(6.dp,Alignment.CenterHorizontally)){
                    repeat(featured.size){i->Box(Modifier.size(if(i==pager.currentPage)18.dp else 6.dp,6.dp).clip(RoundedCornerShape(50)).background(if(i==pager.currentPage)ink else muted.copy(alpha=.4f)))}
                }
            }
            items(current.rows){rail->
                Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                    Text(rail.title,Modifier.padding(horizontal=20.dp),fontSize=20.sp,fontWeight=FontWeight.SemiBold,color=ink,maxLines=2,overflow=TextOverflow.Ellipsis)
                    LazyRow(contentPadding=PaddingValues(horizontal=20.dp),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                        items(rail.cards){film->
                            Column(Modifier.width(116.dp).clickable{selected.value=film},verticalArrangement=Arrangement.spacedBy(5.dp)){
                                Artwork(film,Modifier.fillMaxWidth().aspectRatio(2f/3f))
                                Text(film.title,color=ink,fontSize=13.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                                Text(film.date.take(4),color=muted,fontSize=11.sp)
                            }
                        }
                    }
                }
            }
            if(current.more)item{OutlinedButton(onClick={command("loadMore")},modifier=Modifier.fillMaxWidth().padding(horizontal=20.dp)){Text(tr("Ещё подборки","More collections"))}}
            if(current.status=="paging")item{Box(Modifier.fillMaxWidth(),contentAlignment=Alignment.Center){CircularProgressIndicator()}}
            if(current.status=="error")item{TextButton(onClick={requestHome()},modifier=Modifier.padding(horizontal=20.dp)){Text(tr("Повторить загрузку","Retry"))}}
        }
    }
    @Composable private fun ColumnScope.Detail(film:Film){
        Row(Modifier.fillMaxWidth().padding(horizontal=12.dp),verticalAlignment=Alignment.CenterVertically){
            TextButton(onClick={selected.value=null}){Text("‹",fontSize=28.sp)}
            Text(film.title,color=ink,fontSize=18.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
        LazyColumn(Modifier.weight(1f),contentPadding=PaddingValues(bottom=24.dp),verticalArrangement=Arrangement.spacedBy(16.dp)){
            item{
                Box(Modifier.fillMaxWidth().height(360.dp)){
                    Artwork(film,Modifier.fillMaxSize(),false)
                    Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color(0x550b0b0f),bg))))
                    Column(Modifier.align(Alignment.BottomStart).padding(20.dp)){
                        Text(film.title,color=ink,fontSize=30.sp,fontWeight=FontWeight.Bold)
                        Text(film.date.take(4)+(if(film.rating>0)"  •  "+String.format(Locale.US,"%.1f",film.rating) else ""),color=muted)
                    }
                }
            }
            item{Text(film.overview.ifBlank{tr("Описание отсутствует","No description")},Modifier.padding(horizontal=20.dp),color=ink,lineHeight=23.sp)}
            item{Text(tr("Воспроизведение в этой ветке ещё не подключено","Playback is not connected in this branch"),Modifier.padding(horizontal=20.dp),color=muted,fontSize=13.sp)}
        }
    }
}
