// SPDX-License-Identifier: GPL-2.0-only
package com.vanimusic.lampa.offline

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import android.app.UiModeManager
import android.content.res.Configuration
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONObject
import org.json.JSONTokener
import java.util.Locale

/** A presentation-only overlay; all actions are delegated to the existing UI controller. */
class CleanMenus(private val activity: Activity, root: FrameLayout, private val browser: WebView) {
    private data class Entry(val title:String, val detail:String, val value:String, val style:String, val checked:Boolean, val section:Boolean,val image:String)
    private data class Model(val version:Long, val kind:String, val title:String, val rows:List<Entry>,val screen:Long)
    private val handler=Handler(Looper.getMainLooper())
    private val isTv=activity.getSystemService(UiModeManager::class.java)?.currentModeType == Configuration.UI_MODE_TYPE_TELEVISION
    private val script=activity.assets.open("clean-ui.js").bufferedReader().use { it.readText() }
    private val css=activity.assets.open("clean-theme.css").bufferedReader().use { it.readText() }
    private val installTheme="(function(){if(!document.getElementById('lampa-clean-theme')){const s=document.createElement('style');s.id='lampa-clean-theme';s.textContent="+JSONObject.quote(css)+";document.head.appendChild(s);}document.documentElement.classList.add('lampa-clean-theme');})();"
    private val view=ComposeView(activity)
    private val navView=ComposeView(activity)
    private data class NavRow(val title:String,val action:String)
    private data class Nav(val version:Long,val height:Double,val viewportWidth:Double,val rows:List<NavRow>)
    private val navModel=mutableStateOf<Nav?>(null)
    private var reading=false
    private val model=mutableStateOf<Model?>(null)
    private var running=false
    private var ready=false
    private var destroyed=false
    private var epoch=0
    private var bypassScreen:Long?=null
    private var pending=false
    private val originalAccessibility=browser.importantForAccessibility
    private val russian=Locale.getDefault().language=="ru"
    private val poll=object:Runnable {
        override fun run() {
            if(!running||!ready||destroyed||reading)return
            val generation=epoch
            if(!isLocal()){clear();updateNav(null);ready=false;return}
            reading=true
            browser.evaluateJavascript("window.__lampaCleanUI ? window.__lampaCleanUI.read() : 'null'") { raw ->
                if(generation!=epoch||!running||destroyed)return@evaluateJavascript
                reading=false
                val envelope=decode(raw)
                val next=parse(envelope?.optJSONObject("menu"))
                if(next==null){clear()}
                else if(bypassScreen==next.screen)clear()
                else { model.value=next; show() }
                updateNav(if(next==null||next.kind=="browse") parseNav(envelope?.optJSONObject("nav")) else null)
                handler.postDelayed(this, if(next==null) 350L else 180L)
            }
        }
    }
    init {
        view.visibility=View.GONE
        view.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
        view.setContent { model.value?.let { if(it.kind=="browse"||it.kind=="detail") Content(it) else Screen(it) } }
        navView.visibility=View.GONE
        navView.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
        navView.setContent { navModel.value?.let { Navigation(it) } }
        root.addView(navView,FrameLayout.LayoutParams(-1,1,Gravity.BOTTOM))
        root.addView(view, FrameLayout.LayoutParams(-1,-1))
    }
    private fun isLocal():Boolean {
        val uri=try{java.net.URI(browser.url ?: return false)}catch(_:Exception){return false}
        return uri.scheme=="https" && uri.host=="appassets.androidplatform.net" &&
            uri.port==-1 && uri.rawUserInfo==null &&
            uri.path in setOf("/lampa-clean/","/lampa-clean/index.html")
    }
    fun pageReady(){
        if(isTv||destroyed||!isLocal())return
        val generation=epoch
        browser.evaluateJavascript(installTheme+"\n"+script) {
            if(generation!=epoch||destroyed||!isLocal())return@evaluateJavascript
            ready=true
            schedule()
        }
    }
    fun start(){running=true;if(ready)schedule() else if(isLocal() && browser.progress==100)pageReady()}
    fun stop(){running=false;epoch++;handler.removeCallbacks(poll);pending=false;reading=false;clear();updateNav(null)}
    fun reset(){epoch++;ready=false;pending=false;reading=false;bypassScreen=null;handler.removeCallbacks(poll);clear();updateNav(null)}
    fun destroy(){stop();destroyed=true;view.disposeComposition();navView.disposeComposition();(view.parent as? FrameLayout)?.removeView(view);(navView.parent as? FrameLayout)?.removeView(navView)}
    private fun schedule(){handler.removeCallbacks(poll);if(running&&ready&&!destroyed)handler.post(poll)}
    private fun show(){
        browser.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        view.visibility=View.VISIBLE
    }
    private fun clear(){
        model.value=null
        view.visibility=View.GONE
        browser.importantForAccessibility=originalAccessibility
    }
    private fun decode(raw:String?):JSONObject? = try {
        if(raw==null||raw.length>500000)null else {
            val decoded=JSONTokener(raw).nextValue() as? String
            if(decoded==null||decoded=="null")null else JSONObject(decoded)
        }
    }catch(_:Exception){null}
    private fun parse(o:JSONObject?):Model? = try {
        if(o==null)null else {
            val a=o.getJSONArray("rows")
            if(a.length() !in 1..160)null else Model(o.getLong("version"),o.getString("kind"),o.getString("title"),
                List(a.length()){i->val x=a.getJSONObject(i);Entry(x.optString("title"),x.optString("detail"),x.optString("value"),x.optString("style"),x.optBoolean("checked"),x.optBoolean("section"),x.optString("image"))},o.optLong("screen"))
        }
    }catch(_:Exception){null}
    private fun parseNav(o:JSONObject?):Nav? = try {
        if(o==null)null else {
            val a=o.getJSONArray("rows")
            val width=o.getDouble("viewportWidth");val height=o.getDouble("height")
            if(a.length()!=4||!width.isFinite()||width<100||!height.isFinite()||height !in 25.0..140.0)null
            else Nav(o.getLong("version"),height,width,List(4){i->val r=a.getJSONObject(i);NavRow(r.getString("title").take(64),r.getString("action"))})
        }
    }catch(_:Exception){null}
    private fun updateNav(n:Nav?){
        val height=n?.let{(it.height*browser.width/it.viewportWidth).toInt()}?:0
        if(n==null||height<=0||height>browser.height/3){navModel.value=null;navView.visibility=View.GONE;return}
        val lp=navView.layoutParams
        if(lp.height!=height){lp.height=height;navView.layoutParams=lp}
        navModel.value=n
        navView.visibility=if(model.value?.kind=="browse") View.GONE else View.VISIBLE
    }
    private fun navAct(n:Nav,index:Int){
        if(pending||!running||!ready||!isLocal()||navModel.value?.version!=n.version)return
        pending=true
        val generation=epoch
        browser.evaluateJavascript("window.__lampaCleanUI && window.__lampaCleanUI.navAction(${n.version},$index)") {
            if(generation==epoch&&!destroyed){pending=false;schedule()}
        }
    }
    @Composable private fun Navigation(n:Nav){
        val ink=Color(0xffaeb1bc)
        val accent=Color(0xfff7f7fa)
        Row(Modifier.fillMaxSize().background(Color(0xff121318)),verticalAlignment=Alignment.CenterVertically){
            n.rows.forEachIndexed{index,row->
                Column(Modifier.weight(1f).fillMaxHeight().clickable{navAct(n,index)},horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
                    val color=if(row.action=="main"&&model.value?.kind=="browse")accent else ink
                    Canvas(Modifier.size(22.dp)){
                        val w=size.width;val h=size.height;val stroke=2.dp.toPx()
                        fun line(x:Float,y:Float,x2:Float,y2:Float){drawLine(color,Offset(x*w,y*h),Offset(x2*w,y2*h),stroke)}
                        when(row.action){
                            "back"->{line(.78f,.5f,.22f,.5f);line(.22f,.5f,.46f,.26f);line(.22f,.5f,.46f,.74f)}
                            "main"->{line(.14f,.46f,.5f,.15f);line(.5f,.15f,.86f,.46f);line(.25f,.4f,.25f,.84f);line(.75f,.4f,.75f,.84f);line(.25f,.84f,.75f,.84f)}
                            "search"->{drawCircle(color,w*.28f,Offset(w*.42f,h*.42f),style=Stroke(stroke));line(.63f,.63f,.85f,.85f)}
                            else->{for(y in listOf(.27f,.5f,.73f)){line(.18f,y,.82f,y)};drawCircle(color,w*.065f,Offset(w*.4f,h*.27f));drawCircle(color,w*.065f,Offset(w*.65f,h*.5f));drawCircle(color,w*.065f,Offset(w*.34f,h*.73f))}
                        }
                    }
                    Text(row.title,fontSize=10.sp,color=color,maxLines=1,overflow=TextOverflow.Ellipsis,modifier=Modifier.padding(horizontal=3.dp,vertical=2.dp))
                }
            }
        }
    }
    private var lastPageRequest=0L
    private fun act(m:Model,index:Int,operation:String){
        if(pending||!running||!ready||!isLocal()||model.value?.version!=m.version)return
        if(operation !in setOf("enter","back","menu","search","long"))return
        if(index>=0 && m.rows.getOrNull(index)?.style=="load-more"){
            val now=android.os.SystemClock.elapsedRealtime()
            if(now-lastPageRequest<1000)return
            lastPageRequest=now
        }
        pending=true
        val generation=epoch
        browser.evaluateJavascript("window.__lampaCleanUI && window.__lampaCleanUI.action(${m.version},$index,'$operation')") {
            if(generation==epoch&&!destroyed){pending=false;schedule()}
        }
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
    @Composable private fun Poster(entry:Entry,modifier:Modifier){
        val bitmap by produceState<Bitmap?>(null,entry.image){value=null;value=loadArtwork(entry.image)}
        Box(modifier.clip(RoundedCornerShape(13.dp)).background(Color(0xff202127)),contentAlignment=Alignment.Center){
            bitmap?.let{Image(it.asImageBitmap(),contentDescription=null,modifier=Modifier.fillMaxSize(),contentScale=ContentScale.Crop)}
                ?:Text(entry.title.take(1).uppercase(),color=Color(0xff8d9696),fontSize=28.sp,fontWeight=FontWeight.Light)
        }
    }
    private fun rails(rows:List<Entry>):List<Pair<Int,List<Int>>> {
        val result=mutableListOf<Pair<Int,List<Int>>>()
        var head=-1;var children=mutableListOf<Int>()
        rows.forEachIndexed{i,e->
            if(e.section){if(head>=0&&children.isNotEmpty())result.add(head to children.toList());head=i;children=mutableListOf()}
            else if(e.style=="poster")children.add(i)
        }
        if(head>=0&&children.isNotEmpty())result.add(head to children.toList())
        return result
    }
    // Original presentation code, inspired by common cinematic mobile layouts.
    private val cinemaBg=Color(0xff0c0d10)
    private val cinemaSurface=Color(0xff191a20)
    private val cinemaInk=Color(0xfff7f7fa)
    private val cinemaMuted=Color(0xffaeb1bc)
    private val cinemaAccent=Color(0xffe8e9f0)

    @Composable private fun ClassicButton(m:Model){
        TextButton(onClick={bypassScreen=m.screen;clear()},contentPadding=PaddingValues(horizontal=8.dp)){
            Text(if(russian)"Классика" else "Classic",fontSize=12.sp,color=cinemaMuted,maxLines=1)
        }
    }
    @Composable private fun FeatureCard(entry:Entry,onOpen:()->Unit){
        BoxWithConstraints(Modifier.fillMaxWidth().padding(horizontal=16.dp)){
            val cardHeight=(maxWidth*1.04f).coerceIn(240.dp,410.dp)
            Box(Modifier.fillMaxWidth().height(cardHeight).clip(RoundedCornerShape(22.dp))
                .background(cinemaSurface)){
                Poster(entry,Modifier.fillMaxSize())
                Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
                    listOf(Color.Transparent,Color(0x260c0d10),Color(0xeb0c0d10),cinemaBg))))
                Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(18.dp),
                    verticalArrangement=Arrangement.spacedBy(8.dp)){
                    Text(entry.title,color=cinemaInk,fontSize=27.sp,fontWeight=FontWeight.Bold,
                        maxLines=2,overflow=TextOverflow.Ellipsis,lineHeight=30.sp)
                    if(entry.detail.isNotBlank())Text(entry.detail,color=cinemaMuted,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                    Button(onClick=onOpen,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),
                        shape=RoundedCornerShape(12.dp),colors=ButtonDefaults.buttonColors(containerColor=cinemaAccent,contentColor=cinemaBg)){
                        Text(if(russian)"Подробнее" else "Details",fontWeight=FontWeight.SemiBold)
                    }
                }
            }
        }
    }
    @Composable private fun Content(m:Model){
        MaterialTheme(colorScheme=darkColorScheme(background=cinemaBg,surface=cinemaSurface,onSurface=cinemaInk,
            onBackground=cinemaInk,primary=cinemaAccent,onPrimary=cinemaBg,outline=Color(0xff3a3c45))){
            Column(Modifier.fillMaxSize().background(cinemaBg)){
                Row(Modifier.fillMaxWidth().heightIn(min=56.dp).padding(horizontal=8.dp),verticalAlignment=Alignment.CenterVertically){
                    TextButton(onClick={act(m,-1,if(m.kind=="browse")"menu" else "back")},contentPadding=PaddingValues(horizontal=8.dp)){
                        Text(if(m.kind=="browse")"☰" else "‹",fontSize=25.sp,color=cinemaInk)
                    }
                    Text(if(m.kind=="browse")"Lampa Cinema" else m.title,Modifier.weight(1f),fontSize=20.sp,
                        fontWeight=FontWeight.Bold,color=cinemaInk,maxLines=1,overflow=TextOverflow.Ellipsis)
                    if(m.kind=="browse")TextButton(onClick={act(m,-1,"search")},contentPadding=PaddingValues(horizontal=8.dp)){
                        Text(if(russian)"Поиск" else "Search",color=cinemaInk,fontSize=13.sp)
                    }
                    ClassicButton(m)
                }
                key(m.screen){
                    if(m.kind=="browse"){
                        val groups=remember(m.rows){rails(m.rows)}
                        val featured=remember(m.rows,groups){groups.firstOrNull()?.second.orEmpty().filter{m.rows[it].image.isNotBlank()}.take(5)}
                        LazyColumn(Modifier.weight(1f),contentPadding=PaddingValues(top=6.dp,bottom=20.dp),
                            verticalArrangement=Arrangement.spacedBy(24.dp)){
                            if(featured.isNotEmpty())item{
                                val pager=rememberPagerState(pageCount={featured.size})
                                Column(verticalArrangement=Arrangement.spacedBy(9.dp)){
                                    HorizontalPager(state=pager,modifier=Modifier.fillMaxWidth()){page->
                                        featured.getOrNull(page)?.let { index->
                                            FeatureCard(m.rows[index]){act(m,index,"enter")}
                                        }
                                    }
                                    if(featured.size>1)Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp,Alignment.CenterHorizontally)){
                                        repeat(featured.size){page->
                                            Box(Modifier.size(width=if(page==pager.currentPage)18.dp else 6.dp,height=6.dp)
                                                .clip(RoundedCornerShape(50)).background(if(page==pager.currentPage)cinemaInk else Color(0xff454650)))
                                        }
                                    }
                                }
                            }
                            items(groups){group->
                                val head=m.rows[group.first]
                                Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                                    Row(Modifier.fillMaxWidth().padding(horizontal=16.dp),verticalAlignment=Alignment.CenterVertically){
                                        Text(head.title,Modifier.weight(1f),fontSize=19.sp,fontWeight=FontWeight.SemiBold,
                                            color=cinemaInk,maxLines=2,overflow=TextOverflow.Ellipsis)
                                        if(head.style=="rail-more")TextButton(onClick={act(m,group.first,"enter")},
                                            contentPadding=PaddingValues(horizontal=8.dp)){
                                            Text(if(russian)"Все ›" else "All ›",color=cinemaMuted,fontSize=13.sp)
                                        }
                                    }
                                    LazyRow(contentPadding=PaddingValues(horizontal=16.dp),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                                        items(group.second){i->
                                            val row=m.rows[i]
                                            Column(Modifier.width(120.dp).clip(RoundedCornerShape(13.dp)).clickable{act(m,i,"enter")},
                                                verticalArrangement=Arrangement.spacedBy(4.dp)){
                                                Poster(row,Modifier.fillMaxWidth().aspectRatio(2f/3f))
                                                Text(row.title,fontSize=13.sp,fontWeight=FontWeight.Medium,color=cinemaInk,maxLines=2,overflow=TextOverflow.Ellipsis)
                                                if(row.detail.isNotBlank())Text(row.detail,color=cinemaMuted,fontSize=11.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
                                            }
                                        }
                                    }
                                }
                            }
                            val next=m.rows.indexOfFirst{it.style=="load-more"}
                            if(next>=0)item{OutlinedButton(onClick={act(m,next,"enter")},modifier=Modifier.padding(horizontal=16.dp).fillMaxWidth()){
                                Text(if(russian)"Загрузить ещё" else "Load more")
                            }}
                        }
                        navModel.value?.let { nav->
                            HorizontalDivider(color=Color(0xff24252b))
                            Box(Modifier.fillMaxWidth().height(62.dp)){Navigation(nav)}
                        }
                    }else{
                        val hero=m.rows.firstOrNull()
                        val actions=m.rows.indices.filter{m.rows[it].style=="action"}
                        LazyColumn(Modifier.weight(1f),contentPadding=PaddingValues(bottom=24.dp),verticalArrangement=Arrangement.spacedBy(14.dp)){
                            if(hero!=null)item{
                                BoxWithConstraints(Modifier.fillMaxWidth()){
                                    val height=(maxWidth*.95f).coerceIn(220.dp,390.dp)
                                    Box(Modifier.fillMaxWidth().height(height)){
                                        Poster(hero,Modifier.fillMaxSize())
                                        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
                                            listOf(Color.Transparent,Color(0x220c0d10),Color(0xdb0c0d10),cinemaBg))))
                                        Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal=20.dp,vertical=12.dp),
                                            verticalArrangement=Arrangement.spacedBy(6.dp)){
                                            Text(hero.title,fontSize=29.sp,fontWeight=FontWeight.Bold,color=cinemaInk,maxLines=3,
                                                overflow=TextOverflow.Ellipsis,lineHeight=32.sp)
                                            if(hero.detail.isNotBlank())Text(hero.detail,fontSize=13.sp,color=cinemaMuted,maxLines=4,overflow=TextOverflow.Ellipsis)
                                            if(hero.value.isNotBlank())Text(hero.value,fontSize=13.sp,color=cinemaAccent,maxLines=2,overflow=TextOverflow.Ellipsis)
                                        }
                                    }
                                }
                            }
                            items(m.rows.indices.filter{m.rows[it].style=="primary"}){i->
                                Button(onClick={act(m,i,"enter")},modifier=Modifier.padding(horizontal=16.dp).fillMaxWidth().heightIn(min=50.dp),
                                    shape=RoundedCornerShape(13.dp),colors=ButtonDefaults.buttonColors(containerColor=cinemaAccent,contentColor=cinemaBg)){
                                    Text(m.rows[i].title,fontWeight=FontWeight.SemiBold)
                                }
                            }
                            if(actions.isNotEmpty())item{
                                Column(Modifier.padding(horizontal=16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                                    actions.chunked(2).forEach{pair->
                                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                                            pair.forEach{i->
                                                Button(onClick={act(m,i,"enter")},modifier=Modifier.weight(1f).heightIn(min=48.dp),
                                                    shape=RoundedCornerShape(12.dp),colors=ButtonDefaults.buttonColors(containerColor=cinemaSurface,contentColor=cinemaInk),
                                                    contentPadding=PaddingValues(horizontal=10.dp,vertical=8.dp)){
                                                    Text(m.rows[i].title,fontSize=13.sp)
                                                }
                                            }
                                            if(pair.size==1)Spacer(Modifier.weight(1f))
                                        }
                                    }
                                }
                            }
                            items(m.rows.indices.filter{m.rows[it].style=="description"}){i->
                                Text(m.rows[i].title,color=cinemaInk,fontSize=15.sp,lineHeight=22.sp,
                                    modifier=Modifier.padding(horizontal=16.dp).clickable{act(m,i,"enter")})
                            }
                            item{TextButton(onClick={bypassScreen=m.screen;clear()},modifier=Modifier.padding(horizontal=8.dp)){
                                Text(if(russian)"Сезоны, актёры и все подробности ›" else "Seasons, cast and all details ›",color=cinemaMuted)
                            }}
                        }
                    }
                }
            }
        }
    }
    @Composable private fun Screen(m:Model){
        val bg=cinemaBg;val surface=cinemaSurface;val ink=cinemaInk;val secondary=cinemaMuted
        val colors=darkColorScheme(background=bg,surface=surface,onSurface=ink,primary=cinemaAccent,onPrimary=cinemaBg,onBackground=ink)
        MaterialTheme(colorScheme=colors){
            Column(Modifier.fillMaxSize().background(bg).padding(horizontal=16.dp)){
                Row(Modifier.fillMaxWidth().heightIn(min=64.dp),verticalAlignment=Alignment.CenterVertically){
                    TextButton(onClick={act(m,-1,"back")}){Text("‹",fontSize=30.sp)}
                    Text(m.title,Modifier.weight(1f),fontSize=22.sp,fontWeight=FontWeight.SemiBold,maxLines=2)
                    TextButton(onClick={bypassScreen=m.screen;clear()}){Text(if(russian)"Оригинал" else "Original",fontSize=12.sp)}
                }
                key(m.kind,m.title){
                    LazyColumn(contentPadding=PaddingValues(bottom=20.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
                        itemsIndexed(m.rows){index,row->
                            if(row.section){
                                Text(row.title,Modifier.padding(start=12.dp,top=18.dp,bottom=5.dp),color=secondary,fontSize=12.sp,fontWeight=FontWeight.Medium)
                            }else{
                                Surface(shape=RoundedCornerShape(13.dp),color=if(row.checked) Color(0xff30313a) else surface,
                                    modifier=Modifier.fillMaxWidth().clickable{act(m,index,"enter")}){
                                    Row(Modifier.padding(horizontal=15.dp,vertical=12.dp).heightIn(min=30.dp),verticalAlignment=Alignment.CenterVertically){
                                        Column(Modifier.weight(1f)){
                                            Text(row.title,fontSize=15.sp,fontWeight=FontWeight.Medium,color=ink)
                                            if(row.detail.isNotBlank())Text(row.detail,color=secondary,fontSize=12.sp)
                                        }
                                        if(row.value.isNotBlank())Text(row.value,Modifier.padding(start=12.dp).widthIn(max=140.dp),color=secondary,fontSize=13.sp)
                                        when(row.style){
                                            "check"->Checkbox(checked=row.checked,onCheckedChange=null,modifier=Modifier.padding(start=10.dp))
                                            "selected"->Text("✓",Modifier.padding(start=12.dp),color=colors.primary)
                                            "link"->Text("›",Modifier.padding(start=12.dp),color=secondary,fontSize=22.sp)
                                            else->Unit
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}