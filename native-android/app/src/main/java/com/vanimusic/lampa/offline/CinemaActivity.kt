package com.vanimusic.lampa.offline

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.LruCache
import android.view.View
import android.view.ViewGroup
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.activity.compose.setContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.Spring
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.draw.shadow
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.URL
import javax.net.ssl.HttpsURLConnection

/**
 * Native renderer; the original local WebView is the source of truth for data
 * and plugin lifecycle. No JavascriptInterface or arbitrary native command API.
 */
class CinemaActivity : MainActivity() {
    private var web: WebView? = null
    private var screen by mutableStateOf(Screen())
    private var inFlight = false
    private var busy = false
    private var generation = 0L

    override fun installContent(root: FrameLayout, view: WebView) {
        web = view
        root.setOnApplyWindowInsetsListener(null)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme(
                primary = Ivory, onPrimary = Ink, background = Ink,
                surface = Panel, onSurface = Ivory, surfaceVariant = Raised,
                onSurfaceVariant = Quiet
            )) {
                var starting by remember { mutableStateOf(true) }
                LaunchedEffect(Unit) {
                    val start = android.os.SystemClock.elapsedRealtime()
                    while (true) {
                        if (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) poll()
                        val elapsed = android.os.SystemClock.elapsedRealtime() - start
                        if ((screen.ready && elapsed > 500L) || elapsed > 10000L) starting = false
                        delay(if (starting) 150L else 420L)
                    }
                }
                val local = screen.route == "surface" && !starting
                val nativePlayer = screen.route == "player" && !starting
                val webVisible = local || nativePlayer
                LaunchedEffect(nativePlayer) {
                    if (trustedOrigin()) web?.evaluateJavascript("window.CinemaNative && window.CinemaNative.chrome(" + nativePlayer + ")",null)
                }
                Box(Modifier.fillMaxSize().background(Ink).windowInsetsPadding(WindowInsets.safeDrawing)) {
                    // Same WebView and origin throughout. Only the active plugin/legacy surface is visible.
                    AndroidView(factory = { root }, modifier = Modifier.fillMaxSize()
                        .then(if(local) Modifier.padding(top=76.dp,bottom=12.dp,start=8.dp,end=8.dp).clip(RoundedCornerShape(20.dp)) else Modifier), update = {
                        val blocked = !local
                        val wasBlocked = it.descendantFocusability == ViewGroup.FOCUS_BLOCK_DESCENDANTS
                        it.alpha = if (webVisible) 1f else 0f
                        it.descendantFocusability = if (blocked) ViewGroup.FOCUS_BLOCK_DESCENDANTS else ViewGroup.FOCUS_AFTER_DESCENDANTS
                        it.importantForAccessibility = if (blocked) View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS else View.IMPORTANT_FOR_ACCESSIBILITY_AUTO
                        if (blocked && !wasBlocked) view.clearFocus()
                        if (!blocked && wasBlocked) view.requestFocus()
                    })
                    if(local) {
                        Surface(Modifier.align(Alignment.TopCenter).fillMaxWidth().height(68.dp), color=Ink) {
                            Row(Modifier.padding(horizontal=16.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                                FocusTile(Modifier.size(46.dp).semantics{contentDescription="Назад"},color=Panel,onClick={command("back","")}){
                                    Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}
                                }
                                Column(Modifier.weight(1f)){
                                    Text(screen.title.ifBlank{"Дополнительно"},fontSize=19.sp,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)
                                    Text("Lampa Cinema",fontSize=11.sp,color=Quiet)
                                }
                            }
                        }
                    } else if(!starting) {
                        key(screen.route) {
                            if(nativePlayer) NativePlayer(screen, ::command) { command("playeroptions", "") }
                            else if(screen.route=="pending") PendingPage(screen,::command)
                            else CinemaScreen(screen, ::activate, ::command)
                        }
                    }
                    AnimatedVisibility(starting, enter = fadeIn(), exit = fadeOut()) { Startup() }
                }
            }
        }
    }

    private fun trustedOrigin(): Boolean {
        val uri = web?.url?.let(Uri::parse) ?: return false
        return uri.scheme == "https" && uri.host == "appassets.androidplatform.net" &&
            uri.port == -1 && uri.userInfo == null &&
            uri.path in setOf("/lampa-clean/", "/lampa-clean/index.html")
    }

    private fun poll() {
        val view = web ?: return
        if (!trustedOrigin()) { screen = Screen(); return }
        if (inFlight || busy) return
        inFlight = true
        val stamp = generation
        view.evaluateJavascript("(window.CinemaNative && window.CinemaNative.version===1) ? window.CinemaNative.snapshot() : null") { raw ->
            inFlight = false
            if (stamp != generation || view !== web || !trustedOrigin() || isFinishing) return@evaluateJavascript
            val next = runCatching { parseScreen(raw) }.getOrDefault(Screen(ready = screen.ready))
            if (screen != next) screen = next
        }
    }

    private fun send(script: String) {
        val view = web ?: return
        if (!trustedOrigin() || busy) return
        generation++
        busy = true
        view.evaluateJavascript(script) {
            busy = false
            if (view === web && !isFinishing) poll()
        }
    }

    private fun activate(id: String, longPress: Boolean = false) {
        if (!id.matches(Regex("[0-9]{1,14}"))) return
        send("window.CinemaNative && window.CinemaNative.activate(" + JSONObject.quote(id) + "," + longPress + ")")
    }

    private fun command(name: String, value: String = "") {
        if (name !in setOf("home","menu","search","settings","query","back","playpause","skipback","skipforward","seek","playeroptions") || value.length > 256) return
        if (name == "back") { onBackPressed(); return }
        send("window.CinemaNative && window.CinemaNative.command(" + JSONObject.quote(name) + "," + JSONObject.quote(value) + ")")
    }

    @Deprecated("Existing Lampa back-stack integration")
    override fun onBackPressed() {
        generation++
        super.onBackPressed()
    }

    override fun onDestroy() { generation++; web = null; super.onDestroy() }
}

private val Ink = Color(0xff08090b)
private val Panel = Color(0xff16181c)
private val Raised = Color(0xff25282f)
private val Ivory = Color(0xfff5f5f7)
private val Quiet = Color(0xffa4a7af)
private val Accent = Color(0xffc6d8ff)
private val Hairline = Color(0xff303239)

private data class Action(val id:String,val title:String,val value:String,val description:String,val kind:String,val selected:Boolean)
private data class Film(val id:String,val title:String,val meta:String,val poster:String,val backdrop:String,val description:String,val rating:String)
private data class Rail(val id:String,val title:String,val cards:List<Film>,val actions:List<Action>)
private data class Screen(
    val ready:Boolean=false,val route:String="pending",val title:String="Lampa",
    val rows:List<Rail> = emptyList(),val actions:List<Action> = emptyList(),
    val description:String="",val poster:String="",val backdrop:String="",val meta:String="",val notice:String="",
    val position:Double=0.0,val duration:Double=0.0,val paused:Boolean=true
)
private val token = Regex("[0-9]{1,14}")
private val artRule = Regex("https://image\\.tmdb\\.org/t/p/w(342|780)/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)", RegexOption.IGNORE_CASE)
private fun art(value:String) = value.takeIf { artRule.matches(it) }.orEmpty()
private fun JSONArray?.objects(max:Int):List<JSONObject> = if(this==null) emptyList() else (0 until minOf(length(),max)).mapNotNull { optJSONObject(it) }
private fun parseActions(a:JSONArray?) = a.objects(180).mapNotNull {
    val id=it.optString("id")
    if(!token.matches(id)) null else Action(id,it.optString("title").take(300),it.optString("value").take(300),it.optString("description").take(400),it.optString("kind").take(64),it.optBoolean("selected"))
}.distinctBy { it.id }
private fun parseScreen(raw:String?):Screen {
    if(raw.isNullOrBlank() || raw == "null" || raw.length > 2_500_000) return Screen()
    val o=JSONObject(raw)
    val route=o.optString("route").takeIf { it in setOf("home","catalog","detail","search","settings","menu","player","choice","dialog","surface","pending") } ?: "pending"
    val rows=o.optJSONArray("rows").objects(36).mapNotNull { r ->
        val id=r.optString("id")
        if(!token.matches(id)) null else Rail(id,r.optString("title").take(250),
            r.optJSONArray("cards").objects(180).mapNotNull { c ->
                val cid=c.optString("id")
                if(!token.matches(cid)) null else Film(cid,c.optString("title").take(400),c.optString("meta").take(80),art(c.optString("poster")),art(c.optString("backdrop")),c.optString("description").take(1200),c.optString("rating").take(8))
            }.distinctBy { it.id },parseActions(r.optJSONArray("actions")))
    }.distinctBy { it.id }
    return Screen(o.optBoolean("ready"),route,o.optString("title").take(400),rows,parseActions(o.optJSONArray("actions")),
        o.optString("description").take(4000),art(o.optString("poster")),art(o.optString("backdrop")),o.optString("meta").take(300),o.optString("notice").take(300),o.optDouble("position",0.0).takeIf{it.isFinite()}?:0.0,o.optDouble("duration",0.0).takeIf{it.isFinite()}?:0.0,o.optBoolean("paused",true))
}

private object Artwork {
    private val cache=object:LruCache<String,Bitmap>(24*1024*1024){
        override fun sizeOf(key:String,value:Bitmap)=value.allocationByteCount
    }
    private val permits=Semaphore(4)
    suspend fun load(url:String):Bitmap? {
        if(!artRule.matches(url)) return null
        cache.get(url)?.let { return it }
        return withContext(Dispatchers.IO) { permits.withPermit {
            cache.get(url)?.let { return@withPermit it }
            try {
                val connection=URL(url).openConnection() as HttpsURLConnection
                connection.connectTimeout=6000;connection.readTimeout=7000
                connection.instanceFollowRedirects=false
                try {
                    if(connection.responseCode!=200 || connection.contentLengthLong>4_000_000L) return@withPermit null
                    val bytes=connection.inputStream.use { input ->
                        val output=ByteArrayOutputStream();val buffer=ByteArray(8192)
                        var n=input.read(buffer)
                        while(n!=-1){if(output.size()+n>4_000_000) return@withPermit null;output.write(buffer,0,n);n=input.read(buffer)}
                        output.toByteArray()
                    }
                    val options=BitmapFactory.Options().apply { inJustDecodeBounds=true }
                    BitmapFactory.decodeByteArray(bytes,0,bytes.size,options)
                    if(options.outWidth !in 1..4096 || options.outHeight !in 1..4096) return@withPermit null
                    val sample=if(maxOf(options.outWidth,options.outHeight)>1600) 2 else 1
                    BitmapFactory.decodeByteArray(bytes,0,bytes.size,BitmapFactory.Options().apply { inSampleSize=sample })?.also { cache.put(url,it) }
                } finally { connection.disconnect() }
            } catch(e:java.io.IOException){null} catch(e:IllegalArgumentException){null}
        }}
    }
}

@Composable private fun Art(url:String,modifier:Modifier=Modifier,scale:ContentScale=ContentScale.Crop){
    val bitmap by produceState<Bitmap?>(initialValue=null,url){value=null;value=Artwork.load(url)}
    Box(modifier.background(Brush.linearGradient(listOf(Raised,Panel,Ink)))){
        bitmap?.let { Image(it.asImageBitmap(),null,Modifier.fillMaxSize(),contentScale=scale) }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable private fun FocusTile(
    modifier:Modifier=Modifier, shape:RoundedCornerShape=RoundedCornerShape(20.dp),
    color:Color=Panel,onClick:()->Unit,onLong:(()->Unit)?=null, content:@Composable ()->Unit
){
    var focused by remember { mutableStateOf(false) }
    val interaction=remember{MutableInteractionSource()}
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(if(pressed) .965f else if(focused) 1.025f else 1f,
        spring(dampingRatio=.78f,stiffness=Spring.StiffnessMedium),label="tileMotion")
    Box(modifier.graphicsLayer{scaleX=scale;scaleY=scale}
        .clip(shape).background(if(focused && color!=Ivory) Raised else color)
        .onFocusChanged { focused=it.isFocused }
        .border(if(focused) 2.dp else 0.dp,if(focused) Accent else Color.Transparent,shape)
        .combinedClickable(interactionSource=interaction,indication=null,onClick=onClick,onLongClick=onLong)) { content() }
}

@Composable private fun Glyph(name:String,tint:Color=Ivory,modifier:Modifier=Modifier.size(23.dp)){
    Canvas(modifier){
        scale(size.width/24f,size.height/24f,pivot=Offset.Zero){
            fun line(x:Float,y:Float,a:Float,b:Float)=drawLine(tint,Offset(x,y),Offset(a,b),2f,cap=StrokeCap.Round)
            val stroke=Stroke(1.9f,cap=StrokeCap.Round)
            when(name){
                "home" -> {drawPath(Path().apply{moveTo(3f,10f);lineTo(12f,3f);lineTo(21f,10f);lineTo(21f,21f);lineTo(15f,21f);lineTo(15f,14f);lineTo(9f,14f);lineTo(9f,21f);lineTo(3f,21f);close()},tint,style=stroke)}
                "search" -> {drawCircle(tint,7f,Offset(10f,10f),style=stroke);line(15f,15f,21f,21f)}
                "settings" -> {drawCircle(tint,7.1f,Offset(12f,12f),style=stroke);drawCircle(tint,2.6f,Offset(12f,12f),style=stroke);for(i in 0..7){val a=i*Math.PI/4;val x=kotlin.math.cos(a).toFloat();val y=kotlin.math.sin(a).toFloat();line(12+7*x,12+7*y,12+10*x,12+10*y)}}
                "back" -> {line(15f,5f,8f,12f);line(8f,12f,15f,19f)}
                "play" -> drawPath(Path().apply{moveTo(8f,4f);lineTo(21f,12f);lineTo(8f,20f);close()},tint)
                "more" -> for(x in listOf(5f,12f,19f)) drawCircle(tint,1.8f,Offset(x,12f))
                "bookmark" -> drawPath(Path().apply{moveTo(6f,3f);lineTo(18f,3f);lineTo(18f,21f);lineTo(12f,16f);lineTo(6f,21f);close()},tint,style=stroke)
                "trailer" -> {drawPath(Path().apply{moveTo(3f,5f);lineTo(21f,5f);lineTo(21f,19f);lineTo(3f,19f);close()},tint,style=stroke);drawPath(Path().apply{moveTo(10f,8f);lineTo(16f,12f);lineTo(10f,16f);close()},tint)}
                "menu" -> {line(4f,6f,20f,6f);line(4f,12f,20f,12f);line(4f,18f,20f,18f)}
                else -> {line(9f,5f,16f,12f);line(16f,12f,9f,19f)}
            }
        }
    }
}

@Composable private fun Startup(){
    Box(Modifier.fillMaxSize().background(Ink).pointerInput(Unit){awaitPointerEventScope{while(true)awaitPointerEvent().changes.forEach{it.consume()}}},contentAlignment=Alignment.Center){
        Column(horizontalAlignment=Alignment.CenterHorizontally){
            Canvas(Modifier.size(88.dp)){
                scale(size.width/96f,size.height/96f,pivot=Offset.Zero){
                    drawCircle(Color(0xff272d3b),45f,Offset(48f,48f))
                    drawPath(Path().apply{moveTo(22f,49f);lineTo(35f,24f);lineTo(61f,24f);lineTo(74f,49f);close();moveTo(45f,52f);lineTo(51f,52f);lineTo(51f,69f);lineTo(61f,69f);lineTo(61f,74f);lineTo(35f,74f);lineTo(35f,69f);lineTo(45f,69f);close()},Ivory)
                }
            }
            Spacer(Modifier.height(20.dp));Text("Lampa",fontSize=33.sp,fontWeight=FontWeight.Bold,letterSpacing=(-1.4).sp)
            Text("C I N E M A",fontSize=11.sp,color=Quiet,letterSpacing=3.sp)
        }
    }
}

@Composable private fun PendingPage(s:Screen,cmd:(String,String)->Unit){
    Column(Modifier.fillMaxSize().padding(28.dp),verticalArrangement=Arrangement.Center,horizontalAlignment=Alignment.CenterHorizontally){
        CircularProgressIndicator(Modifier.size(30.dp),color=Ivory,strokeWidth=2.dp)
        Spacer(Modifier.height(20.dp))
        Text(s.notice.ifBlank{"Подготавливаем каталог"},fontSize=19.sp,fontWeight=FontWeight.SemiBold)
        Spacer(Modifier.height(24.dp))
        TextButton(onClick={cmd("back","")}){Text("Назад",color=Ivory)}
    }
}

@Composable private fun CinemaScreen(s:Screen,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    BoxWithConstraints(Modifier.fillMaxSize().background(Ink)){
        val wide=maxWidth>=720.dp
        val nav=s.route in setOf("home","catalog","detail")
        val controls=listOf("home" to "Главная","search" to "Поиск","menu" to "Коллекция","settings" to "Настройки")
        Row(Modifier.fillMaxSize()){
            if(wide&&nav){
                Column(Modifier.width(86.dp).fillMaxHeight().background(Ink).padding(horizontal=9.dp,vertical=20.dp),
                    horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(16.dp)){
                    Text("L",fontSize=36.sp,fontWeight=FontWeight.Black,letterSpacing=(-2).sp,color=Ivory)
                    Spacer(Modifier.height(16.dp))
                    controls.forEach{(id,title)->NavItem(id,title,s.route=="home"&&id=="home",Modifier.fillMaxWidth(),cmd)}
                }
            }
            Column(Modifier.weight(1f).fillMaxHeight()){
                Header(s,wide,cmd)
                Box(Modifier.weight(1f).fillMaxWidth()){
                    when(s.route){
                        "settings","menu","choice"->OptionsPage(s,wide,act)
                        "dialog"->DialogPage(s,wide,act)
                        "search"->SearchPage(s,wide,act,cmd)
                        "detail"->DetailPage(s,wide,act)
                        else->Catalogue(s,wide,act)
                    }
                }
                if(!wide&&nav){
                    Surface(Modifier.fillMaxWidth().padding(start=14.dp,end=14.dp,bottom=8.dp,top=4.dp).shadow(10.dp,RoundedCornerShape(29.dp)),color=Panel,shape=RoundedCornerShape(29.dp),border=androidx.compose.foundation.BorderStroke(1.dp,Hairline)){
                        Row(Modifier.fillMaxWidth().padding(5.dp),horizontalArrangement=Arrangement.spacedBy(2.dp)){
                            controls.forEach{(id,title)->NavItem(id,title,s.route=="home"&&id=="home",Modifier.weight(1f),cmd)}
                        }
                    }
                }
            }
        }
    }
}

@Composable private fun NavItem(id:String,title:String,selected:Boolean,modifier:Modifier,cmd:(String,String)->Unit){
    FocusTile(modifier.heightIn(min=63.dp),shape=RoundedCornerShape(22.dp),color=if(selected) Raised else Color.Transparent,onClick={cmd(id,"")}){
        Column(Modifier.fillMaxWidth().padding(vertical=9.dp,horizontal=1.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(6.dp)){
            Glyph(id,if(selected) Ivory else Quiet,Modifier.size(23.dp))
            Text(title,fontSize=10.sp,fontWeight=if(selected)FontWeight.SemiBold else FontWeight.Normal,color=if(selected)Ivory else Quiet,maxLines=2,lineHeight=12.sp,overflow=TextOverflow.Ellipsis)
        }
    }
}

@Composable private fun Header(s:Screen,wide:Boolean,cmd:(String,String)->Unit){
    val focus=remember{FocusRequester()}
    LaunchedEffect(s.route,wide){if(wide)runCatching{focus.requestFocus()}}
    Row(Modifier.fillMaxWidth().padding(start=if(wide)28.dp else 20.dp,end=if(wide)28.dp else 16.dp,top=12.dp,bottom=14.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        if(s.route!="home"){
            FocusTile(Modifier.size(44.dp).focusRequester(focus).semantics{contentDescription="Назад"},shape=RoundedCornerShape(22.dp),color=Panel,onClick={cmd("back","")}){
                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}
            }
        }
        Column(Modifier.weight(1f)){
            if(s.route=="home"){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    Text("lampa.",fontSize=32.sp,fontWeight=FontWeight.Black,letterSpacing=(-1.8).sp)
                    Text("CINEMA",fontSize=9.sp,color=Quiet,letterSpacing=2.sp,fontWeight=FontWeight.Medium)
                }
            } else Text(s.title.ifBlank{"Lampa"},fontSize=if(wide)27.sp else 23.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis,lineHeight=27.sp,letterSpacing=(-.5).sp)
        }
        if(s.route=="home"){
            FocusTile(Modifier.size(46.dp).focusRequester(focus).semantics{contentDescription="Поиск"},shape=RoundedCornerShape(23.dp),color=Panel,onClick={cmd("search","")}){
                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("search")}
            }
        }
    }
}

@Composable private fun Catalogue(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    val heroes=if(s.route=="home")s.rows.asSequence().flatMap{it.cards.asSequence()}.filter{it.backdrop.isNotEmpty()}.distinctBy{it.title}.take(5).toList() else emptyList()
    if(s.route=="catalog"&&s.rows.size<=1&&s.rows.firstOrNull()?.cards?.isNotEmpty()==true){
        val rail=s.rows.first()
        LazyVerticalGrid(columns=GridCells.Adaptive(if(wide)150.dp else 103.dp),modifier=Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(wide)26.dp else 16.dp,vertical=12.dp),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalArrangement=Arrangement.spacedBy(16.dp)){
            if(s.actions.isNotEmpty())item(span={GridItemSpan(maxLineSpan)}){ActionStrip(s.actions,act,wide)}
            items(rail.cards,key={it.id}){FilmTile(it,wide,act,Modifier.fillMaxWidth())}
            items(rail.actions,key={it.id}){a->FocusTile(Modifier.fillMaxWidth().heightIn(min=90.dp),onClick={act(a.id,false)}){Text(a.title,Modifier.padding(12.dp),maxLines=3,overflow=TextOverflow.Ellipsis)}}
        }
    } else LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(bottom=22.dp),verticalArrangement=Arrangement.spacedBy(if(wide)30.dp else 23.dp)){
        if(heroes.isNotEmpty())item(key="hero"){
            HeroDeck(heroes,wide,act)
        }
        if(s.actions.isNotEmpty())item(key="filters"){ActionStrip(s.actions,act,wide)}
        items(s.rows,key={it.id}){rail->RailView(rail,wide,act)}
        if(s.rows.isEmpty())item{
            Column(Modifier.fillMaxWidth().padding(32.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(10.dp)){
                Glyph("menu",Quiet,Modifier.size(34.dp))
                Text(s.notice.ifBlank{"Пока нет материалов"},fontSize=19.sp,fontWeight=FontWeight.Medium)
            }
        }
    }
}

@Composable private fun HeroDeck(films:List<Film>,wide:Boolean,act:(String,Boolean)->Unit){
    val pager=rememberPagerState(pageCount={films.size})
    Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
        HorizontalPager(state=pager,contentPadding=PaddingValues(horizontal=if(wide)24.dp else 16.dp),pageSpacing=12.dp){
            val f=films[it]
            Featured(f,wide,{act(f.id,false)},{act(f.id,true)})
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
            repeat(films.size){i->
                val current=i==pager.currentPage
                val width by animateFloatAsState(if(current)22f else 5f,label="pageIndicator")
                Box(Modifier.padding(horizontal=3.dp).size(width.dp,5.dp).clip(RoundedCornerShape(5.dp)).background(if(current)Ivory else Hairline))
            }
        }
    }
}

@Composable private fun Featured(f:Film,wide:Boolean,onClick:()->Unit,onLong:()->Unit){
    FocusTile(Modifier.fillMaxWidth(),shape=RoundedCornerShape(22.dp),onClick=onClick,onLong=onLong){
        Box(Modifier.fillMaxWidth().heightIn(min=if(wide)355.dp else 410.dp).background(Ink)){
            Art(f.backdrop,Modifier.matchParentSize())
            Box(Modifier.matchParentSize().background(if(wide)Brush.horizontalGradient(0f to Ink.copy(alpha=.96f),.45f to Ink.copy(alpha=.65f),1f to Color.Transparent) else Brush.verticalGradient(0f to Color.Transparent,.38f to Ink.copy(alpha=.03f),.72f to Ink.copy(alpha=.78f),1f to Ink)))
            Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Transparent,Ink.copy(alpha=.86f)))))
            Column(Modifier.align(Alignment.BottomStart).fillMaxWidth(if(wide).64f else 1f).padding(if(wide)32.dp else 20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){
                    Box(Modifier.size(6.dp).clip(RoundedCornerShape(3.dp)).background(Accent))
                    Text("СЕГОДНЯ В КИНОТЕКЕ",color=Ivory,fontSize=10.sp,letterSpacing=1.8.sp,fontWeight=FontWeight.Bold)
                }
                Text(f.title,fontSize=if(wide)44.sp else 34.sp,fontWeight=FontWeight.Bold,lineHeight=if(wide)47.sp else 37.sp,maxLines=3,overflow=TextOverflow.Ellipsis,letterSpacing=(-1.1).sp)
                Text(listOf(f.meta,f.rating.takeIf{it.isNotBlank()}?.let{"★ "+it}.orEmpty()).filter{it.isNotBlank()}.joinToString("  ·  "),color=Quiet,fontSize=13.sp,fontWeight=FontWeight.Medium)
                if(f.description.isNotBlank())Text(f.description,color=Ivory.copy(alpha=.85f),fontSize=14.sp,lineHeight=20.sp,maxLines=if(wide)3 else 2,overflow=TextOverflow.Ellipsis)
                Row(Modifier.fillMaxWidth(if(wide).70f else 1f).clip(RoundedCornerShape(14.dp)).background(Ivory).padding(horizontal=16.dp,vertical=13.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                    Glyph("play",Ink,Modifier.size(19.dp));Spacer(Modifier.width(8.dp));Text("Подробнее",color=Ink,fontWeight=FontWeight.Bold,fontSize=15.sp)
                }
            }
        }
    }
}

@Composable private fun RailView(rail:Rail,wide:Boolean,act:(String,Boolean)->Unit){
    val gutter=if(wide)24.dp else 16.dp
    Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
        if(rail.title.isNotBlank()||rail.actions.isNotEmpty()){
            Row(Modifier.fillMaxWidth().padding(horizontal=gutter),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                Text(rail.title,Modifier.weight(1f),fontWeight=FontWeight.Bold,fontSize=if(wide)26.sp else 22.sp,lineHeight=28.sp,letterSpacing=(-.5).sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                rail.actions.firstOrNull()?.let{a->FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(14.dp),onClick={act(a.id,false)}){Text(a.title,Modifier.padding(12.dp),fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)}}
            }
        }
        LazyRow(contentPadding=PaddingValues(horizontal=gutter),horizontalArrangement=Arrangement.spacedBy(if(wide)14.dp else 10.dp)){
            items(rail.cards,key={it.id}){f->FilmTile(f,wide,act)}
            items(rail.actions.drop(1),key={it.id}){a->FocusTile(Modifier.width(124.dp).height(150.dp),onClick={act(a.id,false)}){Box(Modifier.fillMaxSize().padding(12.dp),contentAlignment=Alignment.Center){Text(a.title,maxLines=4,overflow=TextOverflow.Ellipsis)}}}
        }
    }
}

@Composable private fun FilmTile(f:Film,wide:Boolean,act:(String,Boolean)->Unit,modifier:Modifier=Modifier.width(if(wide)148.dp else 122.dp)){
    FocusTile(modifier,shape=RoundedCornerShape(13.dp),color=Ink,onClick={act(f.id,false)},onLong={act(f.id,true)}){
        Column(Modifier.padding(2.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
            Box(Modifier.fillMaxWidth().aspectRatio(2f/3f).clip(RoundedCornerShape(13.dp))){
                Art(f.poster,Modifier.fillMaxSize())
                if(f.rating.isNotBlank())Surface(color=Ink.copy(alpha=.82f),shape=RoundedCornerShape(7.dp),modifier=Modifier.align(Alignment.TopEnd).padding(6.dp)){
                    Text("★ "+f.rating,Modifier.padding(horizontal=7.dp,vertical=4.dp),fontSize=11.sp,fontWeight=FontWeight.SemiBold,color=Ivory)
                }
            }
            Column(Modifier.padding(horizontal=4.dp)){
                Text(f.title,Modifier.heightIn(min=38.dp),fontSize=14.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis,lineHeight=18.sp)
                if(f.meta.isNotBlank())Text(f.meta,fontSize=12.sp,color=Quiet,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
        }
    }
}

@Composable private fun ActionStrip(actions:List<Action>,act:(String,Boolean)->Unit,wide:Boolean){
    LazyRow(contentPadding=PaddingValues(horizontal=if(wide)24.dp else 16.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
        items(actions,key={it.id}){a->
            FocusTile(Modifier.widthIn(max=240.dp).heightIn(min=46.dp),shape=RoundedCornerShape(16.dp),color=if(a.selected)Raised else Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                Text(listOf(a.title,a.value).filter{it.isNotBlank()}.joinToString(" · "),Modifier.padding(13.dp),maxLines=3,overflow=TextOverflow.Ellipsis,fontSize=14.sp,fontWeight=FontWeight.Medium)
            }
        }
    }
}

@Composable private fun DetailPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    val primary=s.actions.firstOrNull{it.kind=="play"}
    val secondary=s.actions.filter{it.id!=primary?.id}
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(bottom=36.dp),verticalArrangement=Arrangement.spacedBy(22.dp)){
        item(key="detailHero"){
            Column{
                Box(Modifier.fillMaxWidth().heightIn(min=if(wide)370.dp else 330.dp).background(Ink)){
                    Art(s.backdrop.ifBlank{s.poster},Modifier.matchParentSize())
                    Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Color.Transparent,.38f to Ink.copy(alpha=.06f),.82f to Ink.copy(alpha=.83f),1f to Ink)))
                    if(wide)Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Ink.copy(alpha=.94f),Ink.copy(alpha=.3f),Color.Transparent))))
                    Row(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal=if(wide)34.dp else 20.dp,vertical=20.dp),verticalAlignment=Alignment.Bottom,horizontalArrangement=Arrangement.spacedBy(18.dp)){
                        if(wide&&s.poster.isNotBlank())Art(s.poster,Modifier.width(126.dp).aspectRatio(2f/3f).clip(RoundedCornerShape(14.dp)))
                        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(10.dp)){
                            Text(s.title,fontSize=if(wide)42.sp else 34.sp,fontWeight=FontWeight.Bold,maxLines=4,lineHeight=if(wide)47.sp else 37.sp,overflow=TextOverflow.Ellipsis,letterSpacing=(-1).sp)
                            if(s.meta.isNotBlank())Text(s.meta,color=Quiet,fontSize=13.sp,lineHeight=19.sp,maxLines=5,overflow=TextOverflow.Ellipsis)
                        }
                    }
                }
                if(primary!=null)FocusTile(Modifier.fillMaxWidth().padding(horizontal=if(wide)34.dp else 20.dp).heightIn(min=55.dp),shape=RoundedCornerShape(14.dp),color=Ivory,onClick={act(primary.id,false)},onLong={act(primary.id,true)}){
                    Row(Modifier.fillMaxWidth().padding(15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                        Glyph("play",Ink,Modifier.size(22.dp));Spacer(Modifier.width(9.dp))
                        Text(primary.title,color=Ink,fontWeight=FontWeight.Bold,fontSize=17.sp)
                    }
                }
                if(secondary.isNotEmpty()){
                    LazyRow(contentPadding=PaddingValues(horizontal=if(wide)34.dp else 20.dp,vertical=15.dp),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                        items(secondary,key={it.id}){a->
                            FocusTile(Modifier.widthIn(min=88.dp,max=170.dp).heightIn(min=78.dp),shape=RoundedCornerShape(17.dp),onClick={act(a.id,false)},onLong={act(a.id,true)}){
                                Column(Modifier.padding(horizontal=13.dp,vertical=10.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(7.dp)){
                                    Glyph(if(a.kind in setOf("bookmark","trailer","more"))a.kind else "next",Ivory,Modifier.size(22.dp))
                                    Text(a.title,fontSize=12.sp,lineHeight=16.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                                }
                            }
                        }
                    }
                }
            }
        }
        if(s.description.isNotBlank())item(key="description"){
            Column(Modifier.padding(horizontal=if(wide)34.dp else 20.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
                Text("О фильме",fontSize=24.sp,fontWeight=FontWeight.Bold,letterSpacing=(-.5).sp)
                Text(s.description,color=Quiet,fontSize=15.sp,lineHeight=23.sp)
            }
        }
        items(s.rows,key={it.id}){rail->RailView(rail,wide,act)}
    }
}

@Composable private fun DialogPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(wide)64.dp else 22.dp,vertical=26.dp),verticalArrangement=Arrangement.spacedBy(14.dp)){
        if(s.description.isNotBlank())item{
            Text(s.description,fontSize=18.sp,lineHeight=27.sp,color=Ivory)
        }
        items(s.actions,key={it.id}){a->OptionRow(a,act,false)}
    }
}

@Composable private fun OptionsPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(wide)36.dp else 18.dp,vertical=12.dp),verticalArrangement=Arrangement.spacedBy(5.dp)){
        if(s.route=="menu"||s.route=="settings")item{
            Column(Modifier.padding(top=8.dp,bottom=20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                Text(if(s.route=="menu")"Всё под рукой" else "Ваш кинотеатр",fontSize=if(wide)36.sp else 31.sp,fontWeight=FontWeight.Bold,letterSpacing=(-1).sp,lineHeight=37.sp)
                Text(if(s.route=="menu")"Коллекции и разделы" else "Настройте просмотр под себя",fontSize=14.sp,color=Quiet)
            }
        }
        items(s.actions,key={it.id}){item->OptionRow(item,act,s.route=="choice")}
        if(s.actions.isEmpty())item{Text(s.notice.ifBlank{"Нет доступных вариантов"},Modifier.padding(20.dp),color=Quiet)}
    }
}

@Composable private fun OptionRow(a:Action,act:(String,Boolean)->Unit,choice:Boolean){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=64.dp),shape=RoundedCornerShape(15.dp),color=Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
        Row(Modifier.fillMaxWidth().padding(horizontal=16.dp,vertical=14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){
            if(!choice)Box(Modifier.size(39.dp).clip(RoundedCornerShape(11.dp)).background(Raised),contentAlignment=Alignment.Center){
                Glyph(when(a.kind){"main"->"home";"interface","settings","player","more"->"settings";"search"->"search";else->"menu"},Accent,Modifier.size(21.dp))
            }
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                Text(a.title,fontWeight=FontWeight.Medium,fontSize=16.sp,lineHeight=21.sp)
                if(a.value.isNotBlank())Text(a.value,color=Quiet,fontSize=13.sp,lineHeight=18.sp)
                if(a.description.isNotBlank())Text(a.description,color=Quiet,fontSize=13.sp,lineHeight=18.sp)
            }
            if(choice||a.kind=="checkbox"){
                Box(Modifier.size(22.dp).clip(RoundedCornerShape(if(a.kind=="checkbox")6.dp else 11.dp)).background(if(a.selected)Ivory else Raised).border(1.dp,if(a.selected)Ivory else Hairline,RoundedCornerShape(if(a.kind=="checkbox")6.dp else 11.dp)),contentAlignment=Alignment.Center){
                    if(a.selected)Canvas(Modifier.size(14.dp)){drawLine(Ink,Offset(size.width*.15f,size.height*.52f),Offset(size.width*.42f,size.height*.79f),2.dp.toPx(),cap=StrokeCap.Round);drawLine(Ink,Offset(size.width*.42f,size.height*.79f),Offset(size.width*.86f,size.height*.23f),2.dp.toPx(),cap=StrokeCap.Round)}
                }
            } else Glyph("next",Quiet,Modifier.size(17.dp))
        }
    }
}

@Composable private fun SearchPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    var query by remember{mutableStateOf("")}
    var lastSent by remember{mutableStateOf("")}
    LaunchedEffect(query){
        delay(350)
        if(query!=lastSent){lastSent=query;cmd("query",query)}
    }
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(bottom=24.dp),verticalArrangement=Arrangement.spacedBy(18.dp)){
        item(key="input"){
            OutlinedTextField(query,{query=it.take(256)},Modifier.fillMaxWidth().padding(horizontal=if(wide)24.dp else 16.dp),
                label={Text("Название фильма или сериала")},singleLine=true,shape=RoundedCornerShape(20.dp),
                leadingIcon={Glyph("search",Quiet)},colors=OutlinedTextFieldDefaults.colors(focusedBorderColor=Accent,unfocusedBorderColor=Hairline))
        }
        if(s.actions.isNotEmpty())item(key="sources"){ActionStrip(s.actions,act,wide)}
        if(s.notice.isNotBlank())item(key="notice"){Text(s.notice,Modifier.padding(horizontal=20.dp),color=Quiet,fontSize=15.sp)}
        items(s.rows,key={it.id}){rail->RailView(rail,wide,act)}
    }
}

private fun clockTime(value:Double):String {
    val total=value.coerceIn(0.0,356400.0).toLong()
    val hours=total/3600
    val minutes=(total%3600)/60
    val seconds=total%60
    return if(hours>0) "%d:%02d:%02d".format(hours,minutes,seconds) else "%d:%02d".format(minutes,seconds)
}

@Composable private fun NativePlayer(s:Screen,cmd:(String,String)->Unit,options:()->Unit){
    BoxWithConstraints(Modifier.fillMaxSize()){
        val wide=maxWidth>=720.dp
        var visible by remember{mutableStateOf(true)}
        var interaction by remember{mutableIntStateOf(0)}
        var seeking by remember{mutableStateOf(false)}
        var position by remember{mutableFloatStateOf(0f)}
        val maxDuration=s.duration.coerceAtLeast(1.0).coerceAtMost(356400.0).toFloat()
        LaunchedEffect(s.position,seeking){if(!seeking)position=s.position.toFloat().coerceIn(0f,maxDuration)}
        LaunchedEffect(s.paused,interaction,wide,seeking){if(!s.paused&&!wide&&!seeking){delay(4500);visible=false}}
        LaunchedEffect(s.paused){if(s.paused)visible=true}
        Box(Modifier.fillMaxSize().clickable(interactionSource=remember{MutableInteractionSource()},indication=null){visible=!visible;interaction++})
        AnimatedVisibility(visible,modifier=Modifier.align(Alignment.TopCenter),enter=fadeIn(),exit=fadeOut()){
            Row(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Black.copy(alpha=.85f),Color.Transparent))).padding(if(wide)24.dp else 14.dp),
                verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                FocusTile(Modifier.size(48.dp),color=Ink.copy(alpha=.8f),onClick={cmd("back","")}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}}
                Text(s.title,Modifier.weight(1f),fontSize=if(wide)24.sp else 17.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                FocusTile(Modifier.heightIn(min=46.dp),shape=RoundedCornerShape(22.dp),color=Ink.copy(alpha=.8f),onClick=options){
                    Text("Настройки",Modifier.padding(12.dp),fontSize=13.sp)
                }
            }
        }
        AnimatedVisibility(visible,modifier=Modifier.align(Alignment.BottomCenter),enter=fadeIn(),exit=fadeOut()){
            Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Black.copy(alpha=.9f)))).padding(horizontal=if(wide)32.dp else 16.dp,vertical=20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                Slider(value=position.coerceIn(0f,maxDuration),onValueChange={seeking=true;position=it;interaction++},valueRange=0f..maxDuration,
                    onValueChangeFinished={cmd("seek",position.toDouble().toString());seeking=false;interaction++},
                    colors=SliderDefaults.colors(thumbColor=Ivory,activeTrackColor=Ivory,inactiveTrackColor=Color.White.copy(alpha=.24f)))
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){
                    Text(clockTime(position.toDouble()),fontSize=13.sp,color=Ivory)
                    Text(clockTime(s.duration),fontSize=13.sp,color=Quiet)
                }
                Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                    FocusTile(Modifier.size(58.dp),shape=RoundedCornerShape(29.dp),color=Ink.copy(alpha=.8f),onClick={cmd("skipback","");interaction++}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Text("−",fontSize=29.sp)}}
                    Spacer(Modifier.width(18.dp))
                    FocusTile(Modifier.size(76.dp),shape=RoundedCornerShape(38.dp),color=Ivory,onClick={cmd("playpause","");interaction++}){
                        Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){
                            if(s.paused)Glyph("play",Ink,Modifier.size(31.dp)) else Canvas(Modifier.size(26.dp)){val w=size.width*.27f;drawRect(Ink,Offset(size.width*.12f,0f),androidx.compose.ui.geometry.Size(w,size.height));drawRect(Ink,Offset(size.width*.61f,0f),androidx.compose.ui.geometry.Size(w,size.height))}
                        }
                    }
                    Spacer(Modifier.width(18.dp))
                    FocusTile(Modifier.size(58.dp),shape=RoundedCornerShape(29.dp),color=Ink.copy(alpha=.8f),onClick={cmd("skipforward","");interaction++}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Text("+",fontSize=29.sp)}}
                }
            }
        }
    }
}
