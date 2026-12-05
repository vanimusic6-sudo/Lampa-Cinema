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
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.ui.platform.LocalConfiguration
import android.content.res.Configuration
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.ui.platform.LocalContext
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.Fill
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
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
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume
import java.io.File
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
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
    private var loadingSince = 0L
    private var forceFrame = true
    private var queryPending: Pair<String,String>? = null
    private var pageInFlight=false
    private data class PageDemand(val scope:String,val revision:Int,val target:Int=0)
    private var pagePending: PageDemand? = null
    private var lastGoodFrame = android.os.SystemClock.elapsedRealtime()

    override fun installContent(root: FrameLayout, view: WebView) {
        web = view
        Artwork.disk = File(cacheDir,"cinema-art-v1")
        Artwork.clearSession()
        Artwork.proxy = { url -> proxyArtwork(url) }
        root.setOnApplyWindowInsetsListener(null)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme(
                primary = Accent, onPrimary = Ink, background = Ink,
                surface = Panel, onSurface = Ivory, surfaceVariant = Raised,
                onSurfaceVariant = Quiet
            )) {
                val mode=LocalConfiguration.current.uiMode
                val isTv=remember(mode){(mode and Configuration.UI_MODE_TYPE_MASK)==Configuration.UI_MODE_TYPE_TELEVISION || packageManager.hasSystemFeature("android.software.leanback")}
                val density=androidx.compose.ui.platform.LocalDensity.current
                val factor=when(screen.ui.size){"small"->.90f;"bigger"->1.12f;else->1f}
                CompositionLocalProvider(LocalContentColor provides Ivory,LocalCinemaTv provides isTv,LocalUiPrefs provides screen.ui,androidx.compose.ui.platform.LocalDensity provides androidx.compose.ui.unit.Density(density.density*factor,density.fontScale)) {
                var starting by remember { mutableStateOf(true) }
                val screenStates=rememberSaveableStateHolder()
                var lastCatalogue by remember{mutableStateOf<Screen?>(null)}
                SideEffect{if(screen.route=="home"||screen.route=="catalog")lastCatalogue=screen;Artwork.tmdbProxy=screen.tmdbProxy}
                val retained=remember{linkedSetOf<String>()}
                LaunchedEffect(screen.route,screen.scope){
                    val id=screen.route+":"+screen.scope
                    retained.remove(id);retained.add(id)
                    while(retained.size>12){val expired=retained.first();retained.remove(expired);screenStates.removeState(expired)}
                }
                LaunchedEffect(Unit) {
                    val start = android.os.SystemClock.elapsedRealtime()
                    while (true) {
                        if (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) poll()
                        val elapsed = android.os.SystemClock.elapsedRealtime() - start
                        if ((screen.ready && screen.route!="pending" && elapsed > 500L) || screen.route=="error") starting = false
                        else if(starting&&elapsed>100000L){screen=Screen(route="error",notice="Не удалось завершить запуск кинотеки");starting=false}
                        delay(if(starting||screen.route=="pending")150L else if(screen.route=="player"||screen.loading)240L else if(screen.route=="home"||screen.route=="catalog")400L else 400L)
                    }
                }
                val local = !starting && screen.route == "surface"
                val player = !starting && screen.route == "player"
                val covered = !local && !player
                Box(Modifier.fillMaxSize().background(Ink).windowInsetsPadding(WindowInsets.safeDrawing)) {
                    AndroidView(factory = { root }, modifier = Modifier.fillMaxSize().then(
                        if(local) Modifier.padding(top=70.dp,bottom=8.dp,start=8.dp,end=8.dp).clip(RoundedCornerShape(20.dp)) else Modifier
                    ), update = {
                        val blocked = !local
                        val wasBlocked = it.descendantFocusability == ViewGroup.FOCUS_BLOCK_DESCENDANTS
                        it.alpha = if (covered) 0f else 1f
                        it.descendantFocusability = if (blocked) ViewGroup.FOCUS_BLOCK_DESCENDANTS else ViewGroup.FOCUS_AFTER_DESCENDANTS
                        it.importantForAccessibility = if (blocked) View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS else View.IMPORTANT_FOR_ACCESSIBILITY_AUTO
                        if (blocked && !wasBlocked) view.clearFocus()
                        if (!blocked && wasBlocked) view.requestFocus()
                    })
                    if(!starting) {
                        key(screen.route, screen.scope) {
                            when {
                                local -> Surface(Modifier.align(Alignment.TopCenter).fillMaxWidth().height(64.dp),color=Ink,contentColor=Ivory) {
                                    Row(Modifier.padding(horizontal=16.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                                        FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},color=Panel,onClick={command("back","")}){
                                            Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}
                                        }
                                        Text(screen.title.ifBlank{"Lampa"},Modifier.weight(1f),fontSize=22.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                                        LampMark(Modifier.size(40.dp))
                                    }
                                }
                                player -> NativePlayer(screen,::command,::activate)
                                screen.route=="input" -> NativeInput(screen,::command)
                                screen.route=="error" -> RecoveryPage(screen,::command)
                                screen.route=="menu" -> SectionsDrawer(screen,::activate,::command){
                                    lastCatalogue?.takeIf{it.scope.substringBefore(":")==screen.scope.substringBefore(":")}?.let{previous->
                                        CompositionLocalProvider(LocalCinemaInteractive provides false){
                                            screenStates.SaveableStateProvider(previous.route+":"+previous.scope){CinemaScreen(previous,{_,_->},{_,_->})}
                                        }
                                    }
                                }
                                else -> screenStates.SaveableStateProvider(screen.route+":"+screen.scope){ScreenEntrance(screen.route,screen.scope){CinemaScreen(screen, ::activate, ::command)}}
                            }
                        }
                    }
                    AnimatedVisibility(starting, enter = fadeIn(), exit = fadeOut(tween(340))) { Startup() }
                }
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
        val view=web?:return
        if(!trustedOrigin()||inFlight||busy||pageInFlight)return
        inFlight=true
        val stamp=generation
        val force=forceFrame
        forceFrame=false
        view.evaluateJavascript("(function(){try{return (window.CinemaNative && window.CinemaNative.version===1) ? window.CinemaNative.readFrame("+force+") : null}catch(e){return {ready:!!window.show_app,route:'error'}}})()"){raw->
            lifecycleScope.launch {
                try{
                    if(stamp!=generation||view!==web||!trustedOrigin()||isFinishing){forceFrame=true;return@launch}
                    if(raw.isNullOrBlank()||raw=="null"){
                        if(!screen.ready&&android.os.SystemClock.elapsedRealtime()-lastGoodFrame>20000L&&screen.route!="error"){
                            screen=Screen(route="error",notice="Не удалось запустить кинотеку. Попробуйте перезапустить приложение.")
                        }
                        return@launch
                    }
                    val next=withContext(Dispatchers.Default){runCatching{parseScreen(raw)}.getOrNull()}
                    if(stamp!=generation||view!==web||!trustedOrigin()||isFinishing){forceFrame=true;return@launch}
                    if(next==null){if(!screen.ready)screen=Screen(route="error",notice="Не удалось прочитать данные экрана");return@launch}
                    lastGoodFrame=android.os.SystemClock.elapsedRealtime()
                    if(next.route=="pending"&&screen.ready&&screen.route!="pending"){
                        val now=android.os.SystemClock.elapsedRealtime()
                        if(loadingSince==0L)loadingSince=now
                        if(!next.detailPending&&now-loadingSince<120L){forceFrame=true;return@launch}
                    }else loadingSince=0L
                    // The bridge already scopes HTML to the active controller. Do not wait for a duplicate frame.
                    if(screen!=next)screen=next
                }finally{
                    inFlight=false
                    if(!busy){flushQuery();if(stamp!=generation&&view===web)poll() else flushPage()}
                }
            }
        }
    }

    private fun flushQuery(){
        val queued=queryPending?:return
        queryPending=null
        if(screen.route=="search"&&screen.scope==queued.first)command("query",queued.second)
    }

    private fun send(script:String){
        val view=web?:return
        if(!trustedOrigin()||busy)return
        generation++
        forceFrame=true
        busy=true
        view.evaluateJavascript(script){
            busy=false
            if(view===web&&!isFinishing){
                flushQuery()
                poll()
            }
        }
    }

    private fun activate(id: String, longPress: Boolean = false) {
        if (!id.matches(Regex("[0-9]{1,14}"))) return
        send("window.CinemaNative && window.CinemaNative.activate(" + JSONObject.quote(id) + "," + longPress + ")")
    }

    private fun flushPage(){
        val request=pagePending?:return
        val view=web?:return
        if(!trustedOrigin()||busy||inFlight||pageInFlight)return
        pagePending=null
        if(screen.route !in setOf("home","catalog")||request.scope!=screen.scope||!screen.canLoadMore)return
        if(request.target==0&&(request.revision!=screen.pageRevision||screen.loading))return
        if(request.target>0&&(screen.route!="home"||screen.pageError||screen.rows.size>=request.target))return
        pageInFlight=true
        val value=if(request.target>0)request.target.toString() else ""
        view.evaluateJavascript("window.CinemaNative && window.CinemaNative.command(\"nextpage\","+JSONObject.quote(value)+")"){
            pageInFlight=false
            if(view===web&&!isFinishing){forceFrame=true;poll()}
        }
    }

    private fun command(name: String, value: String = "") {
        if (name !in setOf("home","menu","search","settings","query","back","playpause","skipback","skipforward","seek","playeroptions","nextpage","inputSubmit","inputCancel","inputLinks","reload","refresh","menuclose","menu_settings","cancel_online") || value.length > (if(name=="inputSubmit")4096 else 256)) return
        if(name=="reload"){if(trustedOrigin()){generation++;forceFrame=true;queryPending=null;lastGoodFrame=android.os.SystemClock.elapsedRealtime();screen=Screen();Artwork.clearSession();web?.reload()};return}
        if(name=="nextpage"){
            val target=value.toIntOrNull()?.takeIf{it in 1..400}?:0
            if(value.isNotEmpty()&&target==0)return
            if(screen.route in setOf("home","catalog")&&screen.canLoadMore){
                if(target>0&&screen.route=="home"&&!screen.pageError){
                    val previous=pagePending?.takeIf{it.scope==screen.scope}?.target?:0
                    pagePending=PageDemand(screen.scope,screen.pageRevision,maxOf(previous,target));flushPage()
                }else if(target==0&&!screen.loading&&!pageInFlight){pagePending=PageDemand(screen.scope,screen.pageRevision);flushPage()}
            }
            return
        }
        pagePending=null
        if(name=="query"&&busy){queryPending=screen.scope to value;return}
        if (name == "back") { onBackPressed(); return }
        send("window.CinemaNative && window.CinemaNative.command(" + JSONObject.quote(name) + "," + JSONObject.quote(value) + ")")
    }

    @Deprecated("Existing Lampa back-stack integration")
    override fun onBackPressed() {
        if(screen.route=="detail"&&screen.onlineMode=="film"){command("cancel_online");return}
        if(screen.route=="input"){command("inputCancel","");return}
        if(screen.route=="surface"&&screen.widget){send("window.CinemaNative && window.CinemaNative.command(\"back\",\"\")");return}
        if(screen.route=="menu"){command("menuclose");return}
        if(screen.scope=="language")return
        generation++;forceFrame=true;queryPending=null
        super.onBackPressed()
    }

    private suspend fun proxyArtwork(url:String):ByteArray?=withContext(Dispatchers.Main){
        val view=web?:return@withContext null
        if(!trustedOrigin())return@withContext null
        suspend fun evaluate(script:String):String?=suspendCancellableCoroutine{continuation->
            if(view!==web||!trustedOrigin()){continuation.resume(null);return@suspendCancellableCoroutine}
            view.evaluateJavascript(script){raw->if(continuation.isActive)continuation.resume(raw)}
        }
        withTimeoutOrNull(8500L){
            val raw=evaluate("window.CinemaNative && window.CinemaNative.artStart("+JSONObject.quote(url)+")")
            val id=raw?.trim('"')?.takeIf{it.matches(Regex("[0-9]{1,14}"))}?:return@withTimeoutOrNull null
            repeat(26){
                delay(260)
                val frame=evaluate("window.CinemaNative && window.CinemaNative.artRead("+JSONObject.quote(id)+")")?:return@withTimeoutOrNull null
                val data=runCatching{JSONObject(frame)}.getOrNull()?:return@withTimeoutOrNull null
                if(data.optBoolean("done")){
                    val encoded=data.optString("data")
                    return@withTimeoutOrNull if(encoded.length in 1..1800000)runCatching{android.util.Base64.decode(encoded,android.util.Base64.DEFAULT)}.getOrNull()else null
                }
            }
            null
        }
    }

    override fun onDestroy() { generation++; web = null; Artwork.proxy=null; super.onDestroy() }
}

private val Ink = Color(0xff171513)
private val Panel = Color(0xff24211e)
private val Raised = Color(0xff332d27)
private val Ivory = Color(0xfff4eee4)
private val Quiet = Color(0xffb9ada0)
private val Accent = Color(0xffefb96e)
private val Hairline = Color(0xff453b31)
// Device capabilities, not orientation, select the motion profile.
private val LocalCinemaTv=staticCompositionLocalOf{false}
private val LocalCinemaInteractive=staticCompositionLocalOf{true}
private data class UiPrefs(val animation:Boolean=true,val advanced:Boolean=true,val size:String="normal",val poster:Boolean=true,val cover:Boolean=true,val reactions:Boolean=true)
private val LocalUiPrefs=staticCompositionLocalOf{UiPrefs()}

private data class Action(val id:String,val title:String,val value:String,val description:String,val kind:String,val selected:Boolean,val icon:String="",val glyph:String="")
private data class Film(val id:String,val title:String,val meta:String,val poster:String,val backdrop:String,val description:String,val rating:String,val shape:String="poster",val disabled:Boolean=false)
private data class Rail(val id:String,val title:String,val cards:List<Film>,val actions:List<Action>,val media:String="")
private data class OnlineItem(val id:String,val title:String,val value:String,val description:String,val kind:String,val selected:Boolean,val disabled:Boolean,val art:String,val progress:Float)
private data class Screen(
    val ready:Boolean=false,val route:String="pending",val title:String="Lampa",
    val rows:List<Rail> = emptyList(),val actions:List<Action> = emptyList(),
    val description:String="",val poster:String="",val backdrop:String="",val meta:String="",val notice:String="",
    val position:Double=0.0,val duration:Double=0.0,val paused:Boolean=true,val scope:String="",val query:String="",val headerActions:List<Action> = emptyList(),val canLoadMore:Boolean=false,val secret:Boolean=false,val loading:Boolean=false,val pageError:Boolean=false,val extraActions:List<Action> = emptyList(),val rating:String="",val tagline:String="",val settingsRoot:Boolean=false,val offline:Boolean=false,val pageRevision:Int=0,val customStore:Boolean=false,val widget:Boolean=false,val detailPending:Boolean=false,val tmdbProxy:Boolean=false,val ui:UiPrefs=UiPrefs(),val onlineMode:String="",val onlineControls:List<OnlineItem> = emptyList(),val onlineSeasons:List<OnlineItem> = emptyList(),val onlineEntries:List<OnlineItem> = emptyList()
)
private val token = Regex("[0-9]{1,14}")
private val artRule = Regex("https://image\\.tmdb\\.org/t/p/w(200|300|342|500|780)/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)", RegexOption.IGNORE_CASE)
private val cubArtRule=Regex("https://(?:(?:img|image|images|cdn|tmdb)\\.)?(?:cub\\.best|cub\\.black|durex\\.monster|cubnotrip\\.top)/[A-Za-z0-9_./-]+\\.(jpg|jpeg|png|webp)",RegexOption.IGNORE_CASE)
private val webArtRule=Regex("webart:[0-9]{1,14}")
private fun directArt(value:String)=artRule.matches(value)||(cubArtRule.matches(value)&&!value.contains(".."))
private fun art(value:String) = value.takeIf { directArt(it)||webArtRule.matches(it) }.orEmpty()
private fun JSONArray?.objects(max:Int):List<JSONObject> = if(this==null) emptyList() else (0 until minOf(length(),max)).mapNotNull { optJSONObject(it) }
private fun parseActions(a:JSONArray?) = a.objects(500).mapNotNull {
    val id=it.optString("id")
    if(!token.matches(id)) null else Action(id,it.optString("title").take(300),it.optString("value").take(300),it.optString("description").take(400),it.optString("kind").take(64),it.optBoolean("selected"),art(it.optString("icon")),it.optString("glyph").take(32))
}.distinctBy { it.id }
private fun parseOnline(a:JSONArray?,limit:Int):List<OnlineItem> = a.objects(limit).mapNotNull { o ->
    val id=o.optString("id")
    if(!token.matches(id))null else OnlineItem(id,o.optString("title").take(300),o.optString("value").take(120),o.optString("description").take(1000),o.optString("kind").take(32),o.optBoolean("selected"),o.optBoolean("disabled"),art(o.optString("art")),o.optDouble("progress",-1.0).takeIf{it.isFinite()&&it in 0.0..100.0}?.toFloat()?:-1f)
}.distinctBy{it.id}
private fun parseScreen(raw:String?):Screen {
    require(!raw.isNullOrBlank() && raw != "null" && raw.length <= 8_000_000) { "Invalid snapshot" }
    val o=JSONObject(raw)
    val route=o.optString("route").takeIf { it in setOf("home","catalog","detail","search","settings","menu","player","choice","dialog","surface","pending","input","error","extensions","online") } ?: "pending"
    val rows=o.optJSONArray("rows").objects(400).mapNotNull { r ->
        val id=r.optString("id")
        if(!token.matches(id)) null else Rail(id,r.optString("title").take(250),
            r.optJSONArray("cards").objects(1800).mapNotNull { c ->
                val cid=c.optString("id")
                if(!token.matches(cid)) null else Film(cid,c.optString("title").take(400),c.optString("meta").take(80),art(c.optString("poster")),art(c.optString("backdrop")),c.optString("description").take(1200),c.optString("rating").take(8),c.optString("shape").take(16),c.optBoolean("disabled"))
            }.distinctBy { it.id },parseActions(r.optJSONArray("actions")),r.optString("media").take(20))
    }.distinctBy { it.id }
    return Screen(o.optBoolean("ready"),route,o.optString("title").take(400),rows,parseActions(o.optJSONArray("actions")),
        o.optString("description").take(4000),art(o.optString("poster")),art(o.optString("backdrop")),o.optString("meta").take(300),o.optString("notice").take(300),o.optDouble("position",0.0).takeIf{it.isFinite()}?:0.0,o.optDouble("duration",0.0).takeIf{it.isFinite()}?:0.0,o.optBoolean("paused",true),o.optString("scope").take(128),o.optString("query").take(if(route=="input")4096 else 256),parseActions(o.optJSONArray("headerActions")),o.optBoolean("canLoadMore"),o.optBoolean("secret"),o.optBoolean("loading"),o.optBoolean("pageError"),parseActions(o.optJSONArray("extraActions")),o.optString("rating").take(8),o.optString("tagline").take(250),o.optBoolean("settingsRoot"),o.optBoolean("offline"),o.optInt("pageRevision"),o.optBoolean("customStore"),o.optBoolean("widget"),o.optBoolean("detailPending"),o.optBoolean("tmdbProxy"),o.optJSONObject("ui")?.let{UiPrefs(it.optBoolean("animation",true),it.optBoolean("advanced",true),it.optString("size","normal").takeIf{v->v in setOf("small","normal","bigger") }?:"normal",it.optBoolean("poster",true),it.optBoolean("cover",true),it.optBoolean("reactions",true))}?:UiPrefs(),o.optString("onlineMode").take(16),parseOnline(o.optJSONArray("onlineControls"),100),parseOnline(o.optJSONArray("onlineSeasons"),80),parseOnline(o.optJSONArray("onlineEntries"),500))
}

private object Artwork {
    private val cache=object:LruCache<String,Bitmap>(40*1024*1024){
        override fun sizeOf(key:String,value:Bitmap)=value.allocationByteCount
    }
    private val permits=Semaphore(6)
    @Volatile var disk:File?=null
    @Volatile var tmdbProxy=false
    @Volatile var proxy:(suspend (String)->ByteArray?)?=null
    private val failed=LruCache<String,Long>(512)
    fun clearSession(){cache.evictAll();failed.evictAll()}
    fun cached(url:String):Bitmap?=cache.get(url)
    private fun decode(bytes:ByteArray):Bitmap?{
        val bounds=BitmapFactory.Options().apply{inJustDecodeBounds=true}
        BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
        if(bounds.outWidth !in 1..4096||bounds.outHeight !in 1..4096)return null
        return BitmapFactory.decodeByteArray(bytes,0,bytes.size,BitmapFactory.Options().apply{inSampleSize=if(maxOf(bounds.outWidth,bounds.outHeight)>1600)2 else 1})
    }
    private fun file(url:String):File?=disk?.let{dir->val name=java.security.MessageDigest.getInstance("SHA-256").digest(url.toByteArray()).joinToString(""){"%02x".format(it)};File(dir,name+".img")}
    @Synchronized private fun save(file:File?,bytes:ByteArray){
        if(file==null)return
        runCatching{file.parentFile?.mkdirs();val tmp=File(file.parentFile,file.name+".tmp");tmp.writeBytes(bytes);if(!tmp.renameTo(file))tmp.delete();val files=file.parentFile?.listFiles()?.filter{it.extension=="img"}?.sortedBy{it.lastModified()}?:emptyList();var total=files.sumOf{it.length()};for(old in files){if(total<=96L*1024*1024)break;val size=old.length();if(old.delete())total-=size}}
    }
    suspend fun load(url:String):Bitmap? {
        if(art(url).isEmpty()) return null
        cache.get(url)?.let { return it }
        return withContext(Dispatchers.IO) { permits.withPermit {
            cache.get(url)?.let { return@withPermit it }
            val file=if(directArt(url))file(url) else null
            if(file!=null&&file.isFile&&file.length() in 1L..4_000_000L){runCatching{decode(file.readBytes())}.getOrNull()?.let{file.setLastModified(System.currentTimeMillis());cache.put(url,it);return@withPermit it}}
            if((failed.get(url)?:0L)>android.os.SystemClock.elapsedRealtime())return@withPermit null
            if(webArtRule.matches(url)||(tmdbProxy&&artRule.matches(url)))proxy?.invoke(url)?.let{bytes->decode(bytes)?.let{cache.put(url,it);save(file,bytes);return@withPermit it}}
            if(!directArt(url)){failed.put(url,android.os.SystemClock.elapsedRealtime()+8000);return@withPermit null}
            try {
                val connection=URL(url).openConnection() as HttpsURLConnection
                connection.connectTimeout=6000;connection.readTimeout=7000
                connection.instanceFollowRedirects=false
                try {
                    if(connection.responseCode!=200 || connection.contentLengthLong>4_000_000L){failed.put(url,android.os.SystemClock.elapsedRealtime()+12000);return@withPermit null}
                    val bytes=connection.inputStream.use { input ->
                        val output=ByteArrayOutputStream();val buffer=ByteArray(8192)
                        var n=input.read(buffer)
                        while(n!=-1){if(output.size()+n>4_000_000) return@withPermit null;output.write(buffer,0,n);n=input.read(buffer)}
                        output.toByteArray()
                    }
                    decode(bytes)?.also { cache.put(url,it);save(file,bytes) }
                } finally { connection.disconnect() }
            } catch(e:java.io.IOException){failed.put(url,android.os.SystemClock.elapsedRealtime()+12000);null} catch(e:IllegalArgumentException){null}
        }}
    }
}

@Composable private fun Art(url:String,modifier:Modifier=Modifier,scale:ContentScale=ContentScale.Crop,transparent:Boolean=false,deferPlaceholder:Boolean=false,placeholder:@Composable ()->Unit={}){
    var bitmap by remember(url) { mutableStateOf(Artwork.cached(url)) }
    var finished by remember(url){mutableStateOf(url.isBlank()||bitmap!=null)}
    LaunchedEffect(url) { if(url.isNotBlank()&&bitmap==null){for(attempt in 0..2){bitmap=Artwork.load(url);if(bitmap!=null)break;if(attempt<2)delay(if(attempt==0)13000L else 20000L)};finished=true} }
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    val artAlpha by animateFloatAsState(if(bitmap==null)0f else 1f,tween(if(!motion)0 else if(tv)80 else 150),label="artReveal")
    Box(if(transparent)modifier else modifier.background(Raised),contentAlignment=Alignment.Center){
        if(bitmap==null&&(!deferPlaceholder||finished))placeholder()
        bitmap?.let { Image(it.asImageBitmap(),null,Modifier.fillMaxSize().then(if(tv||transparent||!motion)Modifier else Modifier.graphicsLayer{scaleX=1.012f-.012f*artAlpha;scaleY=scaleX}),contentScale=scale,alpha=artAlpha) }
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
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    val scale by animateFloatAsState(if(tv||!motion)1f else if(pressed).965f else 1f,
        spring(dampingRatio=.83f,stiffness=Spring.StiffnessMedium),label="tileMotion")
    val ring by animateColorAsState(if(focused)Accent else Color.Transparent,tween(if(!motion)0 else if(tv)90 else 170),label="focusRing")
    val fill=if(focused&&color!=Ivory&&color!=Accent&&color!=Color.Transparent)Raised else color
    Box(modifier.then(if(tv)Modifier else Modifier.graphicsLayer{scaleX=scale;scaleY=scale})
        .clip(shape).background(fill)
        .onFocusChanged { focused=it.isFocused }
        .border(2.dp,ring,shape)
        .combinedClickable(enabled=LocalCinemaInteractive.current,interactionSource=interaction,indication=null,onClick=onClick,onLongClick=onLong),
        contentAlignment=Alignment.Center) { content() }
}

private fun actionIcon(a:Action):String{
    val value=(a.kind+" "+a.title).lowercase()
    return when{
        a.kind in setOf("play","online")->"play"
        a.kind in setOf("extension_installed","extension_store","extension_add")->"plugin"
        a.kind=="sort"->"sort"
        a.kind=="notification"->"subscribe"
        a.kind in setOf("plugin_header","plugin_widget")->"plugin"
        a.kind in setOf("bookmark","download","trailer","more","reaction","subscribe")->a.kind
        value.contains("sync")||value.contains("синхрон")->"sync"
        value.contains("account")||value.contains("аккаунт")||value.contains("профил")->"account"
        value.contains("plugin")||value.contains("extension")||value.contains("плагин")||value.contains("расширен")->"plugin"
        value.contains("interface")||value.contains("интерфейс")||value.contains("оформлен")->"display"
        value.contains("channel")||value.contains("канал")->"channels"
        value.contains("parser")||value.contains("парсер")->"parser"
        value.contains("tmdb")||value.contains("cub")->"database"
        value.contains("player")||value.contains("плеер")||value.contains("воспроизвед")->"player"
        value.contains("network")||value.contains("proxy")||value.contains("vpn")||value.contains("сеть")||value.contains("прокси")->"network"
        value.contains("server")||value.contains("torrent")||value.contains("сервер")||value.contains("торрент")||value.contains("parser")->"server"
        value.contains("language")||value.contains("язык")->"network"
        value.contains("parent")||value.contains("детск")||value.contains("безопас")->"shield"
        value.contains("about")||value.contains("информац")||value.contains("приложении")->"info"
        value.contains("search")||value.contains("поиск")->"search"
        value.contains("favorite")||value.contains("избран")||value.contains("заклад")->"bookmark"
        value.contains("history")||value.contains("истори")->"history"
        value.contains("download")||value.contains("скач")||value.contains("загруз")->"download"
        value.contains("main")||value.contains("главн")->"home"
        value.contains("movie")||value.contains("фильм")||value.contains("кино")->"movie"
        value.contains("series")||value.contains("сериал")||value.contains("tv")->"channels"
        value.contains("anime")||value.contains("аниме")->"movie"
        value.contains("genre")||value.contains("жанр")->"collection"
        value.contains("setting")||value.contains("настрой")->"settings"
        value.contains("tmdb")||value.contains("cub")||value.contains("источник")->"collection"
        else->"collection"
    }
}

@Composable private fun ActionGlyph(a:Action,tint:Color,modifier:Modifier=Modifier.size(23.dp)){
    val builtin=a.glyph.takeIf{it in setOf("account","display","player","parser","server","database","plugin","shield","settings","channels","home","feed","movie","cartoon","collection","calendar","history","bookmark","download","info","terminal","sort","search")}
    if(builtin!=null)Glyph(builtin,tint,modifier)
    else if(a.icon.isNotBlank())Art(a.icon,modifier,ContentScale.Fit,true){Glyph(actionIcon(a),tint,Modifier.fillMaxSize())}
    else Glyph(actionIcon(a),tint,modifier)
}

@Composable private fun Glyph(name:String,tint:Color=Ivory,modifier:Modifier=Modifier.size(23.dp)){
    Canvas(modifier){
        scale(size.width/24f,size.height/24f,pivot=Offset.Zero){
            fun line(x:Float,y:Float,a:Float,b:Float)=drawLine(tint,Offset(x,y),Offset(a,b),2f,cap=StrokeCap.Round)
            val stroke=Stroke(1.9f,cap=StrokeCap.Round)
            when(name){
                "movie"->{drawPath(Path().apply{moveTo(3f,8f);lineTo(21f,8f);lineTo(21f,20f);lineTo(3f,20f);close()},tint,style=stroke);line(3f,8f,20f,3f);line(7f,7f,10f,3f);line(14f,5f,17f,1f)}
                "sort"->{line(4f,6f,20f,6f);line(4f,12f,15f,12f);line(4f,18f,10f,18f)}
                "home" -> {drawPath(Path().apply{moveTo(3f,10f);lineTo(12f,3f);lineTo(21f,10f);lineTo(21f,21f);lineTo(15f,21f);lineTo(15f,14f);lineTo(9f,14f);lineTo(9f,21f);lineTo(3f,21f);close()},tint,style=stroke)}
                "search" -> {drawCircle(tint,7f,Offset(10f,10f),style=stroke);line(15f,15f,21f,21f)}
                "settings" -> {val outline=Path();for(i in 0..31){val a=i*Math.PI/16;val r=if(i%4==1||i%4==2)10f else 7.5f;val x=12+r*kotlin.math.cos(a).toFloat();val y=12+r*kotlin.math.sin(a).toFloat();if(i==0)outline.moveTo(x,y)else outline.lineTo(x,y)};outline.close();drawPath(outline,tint,style=stroke);drawCircle(tint,3f,Offset(12f,12f),style=stroke)}
                "feed"->{for(y in listOf(5f,12f,19f)){drawCircle(tint,1.5f,Offset(4f,y));line(9f,y,21f,y)}}
                "calendar"->{drawPath(Path().apply{moveTo(4f,5f);lineTo(20f,5f);lineTo(20f,21f);lineTo(4f,21f);close()},tint,style=stroke);line(4f,10f,20f,10f);line(8f,3f,8f,7f);line(16f,3f,16f,7f);for(x in listOf(8f,12f,16f))drawCircle(tint,1f,Offset(x,15f))}
                "cartoon"->{drawCircle(tint,9f,Offset(12f,12f),style=stroke);drawCircle(tint,1.25f,Offset(8f,10f));drawCircle(tint,1.25f,Offset(16f,10f));drawArc(tint,0f,180f,false,topLeft=Offset(7f,10f),size=Size(10f,7f),style=stroke)}
                "terminal"->{drawPath(Path().apply{moveTo(3f,4f);lineTo(21f,4f);lineTo(21f,20f);lineTo(3f,20f);close()},tint,style=stroke);line(7f,8f,11f,12f);line(11f,12f,7f,16f);line(13f,16f,17f,16f)}
                "back" -> {line(15f,5f,8f,12f);line(8f,12f,15f,19f)}
                "play" -> drawPath(Path().apply{moveTo(8f,4f);lineTo(21f,12f);lineTo(8f,20f);close()},tint)
                "more" -> for(x in listOf(5f,12f,19f)) drawCircle(tint,1.8f,Offset(x,12f))
                "download" -> {line(12f,3f,12f,15f);line(7f,10f,12f,15f);line(12f,15f,17f,10f);drawPath(Path().apply{moveTo(4f,16f);lineTo(4f,21f);lineTo(20f,21f);lineTo(20f,16f)},tint,style=stroke)}
                "bookmark" -> drawPath(Path().apply{moveTo(6f,3f);lineTo(18f,3f);lineTo(18f,21f);lineTo(12f,16f);lineTo(6f,21f);close()},tint,style=stroke)
                "trailer" -> {drawPath(Path().apply{moveTo(3f,5f);lineTo(21f,5f);lineTo(21f,19f);lineTo(3f,19f);close()},tint,style=stroke);drawPath(Path().apply{moveTo(10f,8f);lineTo(16f,12f);lineTo(10f,16f);close()},tint)}
                "account"->{drawCircle(tint,4f,Offset(12f,7f),style=stroke);drawPath(Path().apply{moveTo(4f,21f);quadraticBezierTo(4f,13f,12f,13f);quadraticBezierTo(20f,13f,20f,21f)},tint,style=stroke)}
                "plugin"->{drawPath(Path().apply{moveTo(4f,4f);lineTo(9f,4f);quadraticBezierTo(9f,0f,12f,2f);quadraticBezierTo(15f,2f,15f,4f);lineTo(20f,4f);lineTo(20f,9f);quadraticBezierTo(24f,9f,22f,12f);quadraticBezierTo(22f,15f,20f,15f);lineTo(20f,20f);lineTo(15f,20f);quadraticBezierTo(15f,16f,12f,18f);quadraticBezierTo(9f,18f,9f,20f);lineTo(4f,20f);close()},tint,style=stroke)}
                "display","player"->{drawPath(Path().apply{moveTo(3f,4f);lineTo(21f,4f);lineTo(21f,17f);lineTo(3f,17f);close()},tint,style=stroke);line(8f,21f,16f,21f);if(name=="player")drawPath(Path().apply{moveTo(10f,7f);lineTo(15f,10.5f);lineTo(10f,14f);close()},tint)}
                "network"->{drawCircle(tint,9f,Offset(12f,12f),style=stroke);line(3f,12f,21f,12f);drawPath(Path().apply{moveTo(12f,3f);quadraticBezierTo(4f,12f,12f,21f);quadraticBezierTo(20f,12f,12f,3f)},tint,style=stroke)}
                "channels"->{drawPath(Path().apply{moveTo(3f,6f);lineTo(21f,6f);lineTo(21f,19f);lineTo(3f,19f);close()},tint,style=stroke);line(7f,2f,12f,6f);line(17f,2f,12f,6f);line(7f,22f,17f,22f)}
                "parser"->{drawPath(Path().apply{moveTo(3f,4f);lineTo(21f,4f);lineTo(15f,12f);lineTo(15f,20f);lineTo(9f,17f);lineTo(9f,12f);close()},tint,style=stroke)}
                "database"->{drawOval(tint,topLeft=Offset(3f,3f),size=androidx.compose.ui.geometry.Size(18f,7f),style=stroke);line(3f,6.5f,3f,18f);line(21f,6.5f,21f,18f);drawArc(tint,0f,180f,false,topLeft=Offset(3f,14f),size=androidx.compose.ui.geometry.Size(18f,8f),style=stroke);drawArc(tint,0f,180f,false,topLeft=Offset(3f,8f),size=androidx.compose.ui.geometry.Size(18f,8f),style=stroke)}
                "server"->{for(y in listOf(4f,13f)){drawPath(Path().apply{moveTo(3f,y);lineTo(21f,y);lineTo(21f,y+7f);lineTo(3f,y+7f);close()},tint,style=stroke);drawCircle(tint,1f,Offset(7f,y+3.5f));line(11f,y+3.5f,17f,y+3.5f)}}
                "shield"->{drawPath(Path().apply{moveTo(12f,3f);lineTo(20f,6f);lineTo(19f,15f);quadraticBezierTo(17f,20f,12f,22f);quadraticBezierTo(7f,20f,5f,15f);lineTo(4f,6f);close()},tint,style=stroke);line(8f,12f,11f,15f);line(11f,15f,16f,9f)}
                "sync","history"->{drawArc(tint,35f,290f,false,topLeft=Offset(3f,3f),size=Size(18f,18f),style=stroke);if(name=="history"){line(12f,7f,12f,12f);line(12f,12f,16f,14f)}else{line(20f,4f,20f,10f);line(20f,10f,14f,10f)}}
                "info"->{drawCircle(tint,9f,Offset(12f,12f),style=stroke);drawCircle(tint,1.3f,Offset(12f,7f));line(12f,11f,12f,17f)}
                "reaction"->{drawPath(Path().apply{moveTo(3f,4f);lineTo(21f,4f);lineTo(21f,17f);lineTo(11f,17f);lineTo(7f,21f);lineTo(7f,17f);lineTo(3f,17f);close()},tint,style=stroke);drawCircle(tint,1f,Offset(8f,9f));drawCircle(tint,1f,Offset(16f,9f));drawArc(tint,0f,180f,false,topLeft=Offset(8f,9f),size=Size(8f,5f),style=stroke)}
                "subscribe"->{drawPath(Path().apply{moveTo(5f,17f);lineTo(7f,13f);lineTo(7f,8f);quadraticBezierTo(12f,0f,17f,8f);lineTo(17f,13f);lineTo(19f,17f);close()},tint,style=stroke);line(10f,21f,14f,21f)}
                "rewind","forward"->{val start=if(name=="rewind")19f else 5f;val end=if(name=="rewind")5f else 19f;drawPath(Path().apply{moveTo(start,5f);lineTo(end,12f);lineTo(start,19f);close()},tint,style=stroke);line(end,5f,end,19f)}
                "close"->{line(5f,5f,19f,19f);line(19f,5f,5f,19f)}
                "collection","menu"->{for(x in listOf(4f,10f,16f)){drawPath(Path().apply{moveTo(x,4f);lineTo(x+4f,4f);lineTo(x+4f,20f);lineTo(x,20f);close()},tint,style=stroke)}}
                else -> {line(9f,5f,16f,12f);line(16f,12f,9f,19f)}
            }
        }
    }
}

@Composable private fun LampMark(modifier:Modifier=Modifier.size(48.dp), light:Float=1f, pull:Float=0f) {
    Canvas(modifier) {
        scale(size.width/96f,size.height/110f,pivot=Offset.Zero){
            val brass=Color(0xffefb96e)
            val glow=Color(0xffffc77d)
            val shade=androidx.compose.ui.graphics.lerp(Color(0xff6d6256),glow,light)
            drawPath(Path().apply{
                moveTo(20f,56f);lineTo(32f,25f);quadraticBezierTo(34f,21f,39f,21f)
                lineTo(57f,21f);quadraticBezierTo(62f,21f,64f,25f);lineTo(76f,56f);close()
            },Brush.verticalGradient(listOf(shade,androidx.compose.ui.graphics.lerp(shade,brass,.32f)),21f,56f))
            drawPath(Path().apply{moveTo(44f,60f);lineTo(52f,60f);lineTo(52f,70f);lineTo(60f,70f);lineTo(60f,75f);lineTo(36f,75f);lineTo(36f,70f);lineTo(44f,70f);close()},shade)
            drawLine(shade,Offset(65f,56f),Offset(65f,83f+pull*6f),1.6f,cap=StrokeCap.Round)
            drawCircle(shade,2.8f,Offset(65f,85f+pull*6f))
        }
    }
}

@Composable private fun Startup(){
    var lit by remember { mutableStateOf(false) }
    var pulled by remember { mutableStateOf(false) }
    val light by animateFloatAsState(if(lit)1f else 0f,tween(480,easing=FastOutSlowInEasing),label="lampLight")
    val pull by animateFloatAsState(if(pulled)1f else 0f,spring(dampingRatio=.55f,stiffness=Spring.StiffnessMedium),label="lampCord")
    LaunchedEffect(Unit){
        delay(100);pulled=true;delay(125);lit=true;pulled=false
    }
    Box(Modifier.fillMaxSize().background(Ink).pointerInput(Unit){awaitPointerEventScope{while(true)awaitPointerEvent().changes.forEach{it.consume()}}},contentAlignment=Alignment.Center){
        Canvas(Modifier.fillMaxSize()){
            drawCircle(Brush.radialGradient(listOf(Color(0xffcf8637).copy(alpha=.23f*light),Color.Transparent),center=Offset(size.width*.5f,size.height*.43f),radius=size.minDimension*.6f),radius=size.minDimension*.6f,center=Offset(size.width*.5f,size.height*.43f))
        }
        Column(horizontalAlignment=Alignment.CenterHorizontally){
            LampMark(Modifier.size(150.dp),light,pull)
            Text("Lampa",fontSize=36.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-1.4).sp,color=Ivory)
            Spacer(Modifier.height(8.dp))
            Text("КИНО У СЕБЯ ДОМА",fontSize=10.sp,color=Quiet,letterSpacing=2.6.sp)
        }
    }
}

@Composable private fun LoadingSkeleton(wide:Boolean){
    val tv=LocalCinemaTv.current
    val pulse:State<Float> = if(tv)remember{mutableStateOf(.60f)} else {
        val transition=androidx.compose.animation.core.rememberInfiniteTransition(label="skeleton")
        transition.animateFloat(initialValue=.2f,targetValue=.85f,animationSpec=androidx.compose.animation.core.infiniteRepeatable(tween(900),androidx.compose.animation.core.RepeatMode.Reverse),label="pulse")
    }
    Column(Modifier.fillMaxWidth().padding(horizontal=if(wide)32.dp else 18.dp,vertical=22.dp),verticalArrangement=Arrangement.spacedBy(20.dp)){
        Box(Modifier.fillMaxWidth().height(if(wide)190.dp else 200.dp).clip(RoundedCornerShape(20.dp)).drawBehind{drawRect(Panel);drawRect(Raised.copy(alpha=pulse.value*.40f))})
        repeat(2){
            Box(Modifier.width(150.dp).height(18.dp).clip(RoundedCornerShape(7.dp)).drawBehind{drawRect(Raised.copy(alpha=pulse.value))})
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp)){
                repeat(if(wide)5 else 3){Box(Modifier.weight(1f).aspectRatio(2f/3f).clip(RoundedCornerShape(11.dp)).drawBehind{drawRect(Panel);drawRect(Raised.copy(alpha=pulse.value*.40f))})}
            }
        }
    }
}

@Composable private fun PendingPage(s:Screen,cmd:(String,String)->Unit){
    var slow by remember(s.scope){mutableStateOf(false)}
    LaunchedEffect(s.scope){delay(9000);slow=true}
    BoxWithConstraints(Modifier.fillMaxSize().background(Ink)){
        val wide=LocalCinemaTv.current||maxWidth>=720.dp
        if(s.detailPending){
            Column(Modifier.fillMaxWidth().padding(top=72.dp,start=20.dp,end=20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)){
                Box(Modifier.fillMaxWidth().height(if(wide)260.dp else 330.dp).clip(RoundedCornerShape(14.dp)).background(Panel))
                Box(Modifier.fillMaxWidth(.72f).height(24.dp).clip(RoundedCornerShape(6.dp)).background(Raised))
                Box(Modifier.fillMaxWidth(.48f).height(14.dp).clip(RoundedCornerShape(5.dp)).background(Panel))
                Row(Modifier.fillMaxWidth().padding(top=12.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){CircularProgressIndicator(Modifier.size(23.dp),color=Accent,strokeWidth=2.dp);Spacer(Modifier.width(12.dp));Text("Открываем карточку",color=Quiet,fontSize=14.sp)}
            }
        }else LoadingSkeleton(wide)
        FocusTile(Modifier.align(Alignment.TopStart).padding(16.dp).size(44.dp).semantics{contentDescription="Назад"},color=Panel,onClick={cmd("back","")}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}}
        AnimatedVisibility(slow,modifier=Modifier.align(Alignment.BottomCenter).padding(24.dp),enter=fadeIn()){
            Surface(shape=RoundedCornerShape(20.dp),color=Raised){Column(Modifier.padding(18.dp),horizontalAlignment=Alignment.CenterHorizontally){Text(s.notice.ifBlank{"Подключаемся к источнику"},color=Ivory,fontSize=16.sp);TextButton(onClick={cmd("reload","")}){Text("Повторить",color=Accent)}}}
        }
    }
}

@Composable private fun ScreenEntrance(route:String,scope:String,content:@Composable ()->Unit){
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    val progress=remember(route,scope,motion){Animatable(if(tv||!motion||route=="pending")1f else .88f)}
    val forward=route in setOf("detail","settings","extensions","choice","dialog","menu")
    LaunchedEffect(route,scope,tv,motion){
        if(motion)progress.animateTo(1f,tween(if(tv)90 else if(forward)210 else 180,easing=FastOutSlowInEasing)) else progress.snapTo(1f)
    }
    Box(Modifier.fillMaxSize().graphicsLayer{
        val p=progress.value
        alpha=p
        if(!tv){translationX=if(forward)(1f-p)*48.dp.toPx() else 0f;translationY=if(forward)0f else (1f-p)*32.dp.toPx();scaleX=.97f+.03f*p;scaleY=scaleX}
    }){content()}
}

@Composable private fun CinemaScreen(s:Screen,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val interactive=LocalCinemaInteractive.current
    val tv=LocalCinemaTv.current
    val nav=s.route in setOf("home","catalog","search")
    val onCommand by rememberUpdatedState(cmd)
    val swipe=if(nav&&interactive&&!tv)Modifier.pointerInput(s.scope){
        var travel=0f
        detectHorizontalDragGestures(onDragStart={travel=0f},onDragEnd={if(travel < -64.dp.toPx())onCommand("menu","")},onDragCancel={travel=0f}){change,amount->travel+=amount;change.consume()}
    }else Modifier
    BoxWithConstraints(Modifier.fillMaxSize().then(swipe).background(Ink).semantics{contentDescription="Cinema screen: "+s.route}){
        val wide=LocalCinemaTv.current||(maxWidth>=720.dp && maxWidth>maxHeight)
        val controls=listOf("home" to "Главная","search" to "Поиск","settings" to "Настройки")
        Row(Modifier.fillMaxSize()){
            if(wide&&nav){
                Column(Modifier.width(84.dp).fillMaxHeight().background(Ink).padding(horizontal=8.dp,vertical=20.dp),
                    horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                    LampMark(Modifier.size(54.dp));Spacer(Modifier.height(12.dp))
                    controls.forEach{(id,title)->NavItem(id,title,(s.route=="home"&&id=="home")||(s.route=="search"&&id=="search"),Modifier.fillMaxWidth(),cmd)}
                }
            }
            if(wide || !nav || s.route=="search"){
                Column(Modifier.weight(1f).fillMaxHeight()){
                    if(s.route!="detail"&&s.route!="pending"&&s.route!="online")Header(s,wide,cmd,act)
                    Box(Modifier.weight(1f).fillMaxWidth()){
                        when(s.route){
                            "settings","menu","choice"->OptionsPage(s,wide,act,cmd)
                            "extensions"->ExtensionsPage(s,wide,act)
                            "online"->CapsuleOnlinePage(s,wide,act){cmd("back","")}
                            "dialog"->DialogPage(s,wide,act)
                            "search"->SearchPage(s,wide,act,cmd)
                            "detail"->Box(Modifier.fillMaxSize()){
                                CompositionLocalProvider(LocalCinemaInteractive provides (interactive&&s.onlineMode!="film")){DetailPage(s,wide,act,{cmd("back","")})}
                                if(s.onlineMode=="film"&&s.loading){
                                    Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.78f)),contentAlignment=Alignment.Center){
                                        Column(horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(14.dp)){
                                            CircularProgressIndicator(progress={ (s.position/100.0).toFloat().coerceIn(0f,1f) },modifier=Modifier.size(64.dp),color=if(s.position<35)Color(0xffe35a59) else if(s.position<75)Accent else Color(0xff56c995),trackColor=Hairline)
                                            Text("Подбираем видео",color=Ivory,fontWeight=FontWeight.SemiBold)
                                            TextButton(onClick={cmd("cancel_online","")}){Text("Отмена",color=Accent)}
                                        }
                                    }
                                }
                            }
                            "pending"->PendingPage(s,cmd)
                            else->Catalogue(s,wide,act,{cmd("nextpage","")},prefetch={cmd("nextpage",it.toString())},openMenu={cmd("menu","")},reload={cmd("refresh","")})
                        }
                    }
                    if(!wide&&nav)BottomNavigation(s,controls,cmd)
                }
            }else{
                // Native mobile catalogue scrolls behind the translucent chrome.
                Box(Modifier.weight(1f).fillMaxHeight()){
                    Catalogue(s,false,act,{cmd("nextpage","")},prefetch={cmd("nextpage",it.toString())},topInset=72.dp,bottomInset=86.dp,openMenu={cmd("menu","")},reload={cmd("refresh","")})
                    Box(Modifier.align(Alignment.TopCenter).fillMaxWidth()){
                        Box(Modifier.fillMaxWidth().height(116.dp).drawBehind{drawRect(Brush.verticalGradient(0f to Ink,.28f to Ink.copy(alpha=.91f),.55f to Ink.copy(alpha=.48f),.80f to Ink.copy(alpha=.10f),1f to Color.Transparent))})
                        Header(s,false,cmd,act)
                    }
                    Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth()){
                        BottomNavigation(s,controls,cmd)
                    }
                }
            }
        }
    }
}

@Composable private fun CapsuleOnlinePage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,back:()->Unit){
    val gutter=if(wide)32.dp else 16.dp
    val downloading=s.onlineMode=="download"||s.onlineMode=="manage"
    val library=s.onlineMode=="library"||s.onlineMode=="manage"
    Column(Modifier.fillMaxSize().background(Ink)){
        Box(Modifier.fillMaxWidth().height(if(wide)156.dp else 142.dp)){
            if(s.backdrop.isNotBlank())Art(s.backdrop,Modifier.matchParentSize())
            Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Ink,Ink.copy(alpha=.94f),Ink.copy(alpha=.45f)))))
            Column(Modifier.fillMaxSize().padding(horizontal=gutter,vertical=12.dp),verticalArrangement=Arrangement.spacedBy(9.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                    FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},color=Panel,onClick=back){Glyph("back")}
                    Text("CAPSULE ONLINE",color=Accent,fontSize=11.sp,fontWeight=FontWeight.Bold,letterSpacing=1.7.sp)
                }
                Text(s.title,fontSize=if(wide)32.sp else 25.sp,fontWeight=FontWeight.Bold,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(s.meta.isNotBlank())Text(s.meta,color=Quiet,fontSize=13.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
        }
        if(s.onlineControls.isNotEmpty())LazyRow(contentPadding=PaddingValues(horizontal=gutter,vertical=8.dp),horizontalArrangement=Arrangement.spacedBy(9.dp)){
            items(s.onlineControls,key={it.id}){item->OnlineControl(item,act)}
        }
        if(s.loading)LinearProgressIndicator(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=4.dp),color=Accent,trackColor=Hairline)
        if(s.notice.isNotBlank())Text(s.notice,Modifier.padding(horizontal=gutter,vertical=8.dp),color=Quiet,fontSize=13.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
        if(!wide&&s.onlineSeasons.isNotEmpty())LazyRow(contentPadding=PaddingValues(horizontal=gutter,vertical=8.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
            items(s.onlineSeasons,key={it.id}){item->OnlineControl(item,act)}
        }
        Row(Modifier.weight(1f).fillMaxWidth()){
            if(wide&&s.onlineSeasons.isNotEmpty())LazyColumn(Modifier.width(200.dp).fillMaxHeight().padding(start=gutter,end=14.dp),contentPadding=PaddingValues(vertical=12.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                items(s.onlineSeasons,key={it.id}){item->OnlineControl(item,act,Modifier.fillMaxWidth())}
            }
            LazyColumn(Modifier.weight(1f).fillMaxHeight(),contentPadding=PaddingValues(start=if(wide&&s.onlineSeasons.isNotEmpty())12.dp else gutter,end=gutter,top=10.dp,bottom=24.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                items(s.onlineEntries,key={it.id}){item->
                    FocusTile(Modifier.fillMaxWidth().heightIn(min=if(wide)98.dp else 90.dp),shape=RoundedCornerShape(13.dp),color=if(item.selected)Raised else Panel,onClick={if(!item.disabled)act(item.id,false)},onLong=if(item.disabled)null else ({act(item.id,true)})){
                        Row(Modifier.fillMaxWidth().padding(10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                            Box(Modifier.width(if(wide)146.dp else 102.dp).aspectRatio(16f/9f).clip(RoundedCornerShape(9.dp)),contentAlignment=Alignment.Center){
                                Art(item.art,Modifier.fillMaxSize()){Glyph(if(library)"download" else "trailer",Quiet)}
                                if(item.disabled)Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.42f)))
                            }
                            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                                Text(item.title,color=if(item.disabled)Quiet else Ivory,fontSize=if(wide)18.sp else 15.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                                if(item.value.isNotBlank())Text(item.value,color=if(item.selected)Accent else Quiet,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                                if(wide&&item.description.isNotBlank())Text(item.description,color=Quiet,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                                if(item.progress>=0f)LinearProgressIndicator(progress={item.progress/100f},modifier=Modifier.fillMaxWidth().height(3.dp).clip(RoundedCornerShape(3.dp)),color=if(item.progress>=100f)Color(0xff56c995) else if(item.progress<35f)Color(0xffe35a59) else Accent,trackColor=Hairline)
                            }
                            if(!item.disabled){
                                if(downloading)Box(Modifier.size(24.dp).clip(RoundedCornerShape(7.dp)).border(1.dp,if(item.selected)Accent else Quiet,RoundedCornerShape(7.dp)).background(if(item.selected)Accent else Color.Transparent),contentAlignment=Alignment.Center){if(item.selected)Text("✓",color=Ink,fontWeight=FontWeight.Bold)}
                                else Glyph(if(library)"next" else "play",if(item.selected)Accent else Ivory,Modifier.size(23.dp))
                            }
                        }
                    }
                }
                if(s.onlineEntries.isEmpty()&&!s.loading)item{Text("Нет доступных материалов",color=Quiet,modifier=Modifier.padding(20.dp))}
            }
        }
    }
}
@Composable private fun OnlineControl(item:OnlineItem,act:(String,Boolean)->Unit,modifier:Modifier=Modifier){
    FocusTile(modifier.heightIn(min=46.dp),shape=RoundedCornerShape(12.dp),color=if(item.selected)Accent else Panel,onClick={if(!item.disabled)act(item.id,false)},onLong=if(item.disabled)null else ({act(item.id,true)})){
        Column(Modifier.padding(horizontal=14.dp,vertical=10.dp),horizontalAlignment=Alignment.Start){
            Text(item.title,color=if(item.selected)Ink else Ivory,fontSize=14.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
            if(item.value.isNotBlank())Text(item.value,color=if(item.selected)Ink.copy(alpha=.8f) else Quiet,fontSize=11.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
    }
}

@Composable private fun BottomNavigation(s:Screen,controls:List<Pair<String,String>>,cmd:(String,String)->Unit){
    Column(Modifier.fillMaxWidth().background(Ink.copy(alpha=.98f))){
        HorizontalDivider(color=Hairline.copy(alpha=.45f))
        Row(Modifier.fillMaxWidth().padding(horizontal=8.dp,vertical=2.dp),horizontalArrangement=Arrangement.spacedBy(4.dp)){
            controls.forEach{(id,title)->NavItem(id,title,(s.route=="home"&&id=="home")||(s.route=="search"&&id=="search"),Modifier.weight(1f),cmd)}
        }
    }
}
@Composable private fun NavItem(id:String,title:String,selected:Boolean,modifier:Modifier,cmd:(String,String)->Unit){
    val tv=LocalCinemaTv.current
    val tint by animateColorAsState(if(selected)Ivory else Quiet.copy(alpha=.72f),tween(if(tv)90 else 150),label="navigationTint")
    val directional=if(tv)Modifier.onPreviewKeyEvent{event->if(event.type==KeyEventType.KeyDown&&event.key==Key.DirectionLeft){cmd("menu","");true}else false}else Modifier
    FocusTile(modifier.then(directional).heightIn(min=58.dp).semantics{contentDescription=title},shape=RoundedCornerShape(10.dp),color=Color.Transparent,onClick={cmd(id,"")}){
        Column(Modifier.fillMaxWidth().padding(vertical=6.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(5.dp)){
            Glyph(id,tint,Modifier.size(24.dp))
            Text(title,fontSize=11.sp,fontWeight=if(selected)FontWeight.SemiBold else FontWeight.Normal,color=tint,maxLines=1,overflow=TextOverflow.Ellipsis,lineHeight=13.sp)
        }
    }
}
@Composable private fun SectionsDrawer(s:Screen,act:(String,Boolean)->Unit,cmd:(String,String)->Unit,background:@Composable ()->Unit){
    val tv=LocalCinemaTv.current
    val focus=remember{FocusRequester()}
    val motion=LocalUiPrefs.current.animation
    val progress=remember(s.scope,motion){Animatable(if(tv||!motion)1f else 0f)}
    LaunchedEffect(s.scope,motion){if(!tv&&motion)progress.animateTo(1f,tween(200,easing=FastOutSlowInEasing));runCatching{focus.requestFocus()}}
    BoxWithConstraints(Modifier.fillMaxSize().background(Ink).semantics{contentDescription="Cinema screen: menu"}){
        val drawerWidth=if(tv)320.dp else (maxWidth*.83f).coerceAtMost(340.dp)
        background()
        Box(Modifier.fillMaxSize().drawBehind{drawRect(Color.Black.copy(alpha=.68f*progress.value))}.clickable(onClick={cmd("menuclose","")}))
        Column(Modifier.width(drawerWidth).fillMaxHeight().graphicsLayer{translationX=if(tv)0f else -(1f-progress.value)*size.width}.background(Ink).padding(horizontal=14.dp,vertical=12.dp)){
            Row(Modifier.fillMaxWidth().padding(start=10.dp,bottom=12.dp),verticalAlignment=Alignment.CenterVertically){
                LampMark(Modifier.size(36.dp));Spacer(Modifier.width(10.dp))
                Text("Разделы",Modifier.weight(1f),fontSize=22.sp,fontWeight=FontWeight.SemiBold,color=Ivory)
                FocusTile(Modifier.size(42.dp).focusRequester(focus).semantics{contentDescription="Закрыть разделы"},shape=RoundedCornerShape(10.dp),color=Color.Transparent,onClick={cmd("menuclose","")}){Glyph("back",Quiet)}
            }
            HorizontalDivider(color=Hairline.copy(alpha=.6f))
            LazyColumn(Modifier.weight(1f).fillMaxWidth(),contentPadding=PaddingValues(vertical=8.dp),verticalArrangement=Arrangement.spacedBy(2.dp)){
                items(s.actions.filterNot{it.kind=="settings"},key={it.id}){a->
                    FocusTile(Modifier.fillMaxWidth().heightIn(min=if(tv)52.dp else 48.dp),shape=RoundedCornerShape(8.dp),color=Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                        Row(Modifier.fillMaxWidth().padding(horizontal=10.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){
                            ActionGlyph(a,Ivory,Modifier.size(23.dp))
                            Text(a.title,Modifier.weight(1f),color=Ivory,fontSize=if(tv)17.sp else 15.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                        }
                    }
                }
            }

        }
    }
}

@Composable private fun Header(s:Screen,wide:Boolean,cmd:(String,String)->Unit,act:(String,Boolean)->Unit){
    var more by remember{mutableStateOf(false)}
    val focus=remember{FocusRequester()}
    val plugins=s.headerActions.filter{it.kind!="notification"}
    val direct=if(wide)plugins.take(3) else if(plugins.size==1&&s.headerActions.none{it.kind=="notification"})plugins else emptyList()
    val overflow=plugins.filter{p->direct.none{it.id==p.id}}
    val interactive=LocalCinemaInteractive.current
    LaunchedEffect(s.route,wide,interactive){if(wide&&interactive)runCatching{focus.requestFocus()}}
    Row(Modifier.fillMaxWidth().heightIn(min=64.dp).padding(horizontal=if(wide)28.dp else 16.dp,vertical=8.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
        if(s.route!="home"&&s.scope!="language"){
            FocusTile(Modifier.size(44.dp).focusRequester(focus).semantics{contentDescription="Назад"},shape=RoundedCornerShape(22.dp),color=Panel,onClick={cmd("back","")}){
                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}
            }
        }
        Column(Modifier.weight(1f)){
            if(s.route=="home"){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(5.dp)){
                    LampMark(Modifier.size(32.dp))
                    Text("Lampa",fontSize=26.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-1.2).sp,color=Ivory,maxLines=1)
                }
            } else Text(s.title.ifBlank{"Lampa"},fontSize=if(wide)27.sp else 22.sp,fontWeight=FontWeight.SemiBold,color=Ivory,maxLines=2,overflow=TextOverflow.Ellipsis,lineHeight=27.sp,letterSpacing=(-.5).sp)
        }
        s.headerActions.firstOrNull{it.kind=="notification"}?.let{a->FocusTile(Modifier.size(44.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(22.dp),color=Color.Transparent,onClick={act(a.id,false)}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("subscribe",Quiet)}}}
        direct.forEach{a->FocusTile(Modifier.size(if(wide)48.dp else 38.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(20.dp),color=Panel.copy(alpha=.72f),onClick={act(a.id,false)},onLong={act(a.id,true)}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){ActionGlyph(a,Ivory,Modifier.size(22.dp))}}}
        if(overflow.isNotEmpty()||s.route=="home"||s.route=="catalog")FocusTile(Modifier.size(44.dp).semantics{contentDescription="Дополнительно"},shape=RoundedCornerShape(22.dp),color=Panel.copy(alpha=.72f),onClick={more=true}){
            Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("more",Accent)}
        }
        if(s.route=="home"&&wide){
            FocusTile(Modifier.size(44.dp).focusRequester(focus).semantics{contentDescription="Поиск"},shape=RoundedCornerShape(22.dp),color=Panel.copy(alpha=.72f),onClick={cmd("search","")}){
                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("search")}
            }
        }
    }
    if(more) androidx.compose.ui.window.Dialog(onDismissRequest={more=false}) {
        Surface(shape=RoundedCornerShape(25.dp),color=Panel,contentColor=Ivory,border=androidx.compose.foundation.BorderStroke(1.dp,Hairline)){
            LazyColumn(Modifier.fillMaxWidth().heightIn(max=440.dp).padding(12.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
                item{Text("Действия",Modifier.padding(12.dp),fontSize=22.sp,fontWeight=FontWeight.SemiBold,color=Ivory)}
                if(s.route=="home"||s.route=="catalog")item{FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(14.dp),color=Raised,onClick={more=false;cmd("refresh","")}){Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Glyph("sync",Accent);Text("Обновить каталог",color=Ivory,fontSize=16.sp)}}}
                if(s.route=="home"||s.route=="catalog")item{FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(12.dp),color=Color.Transparent,onClick={more=false;cmd("settings","")}){Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Glyph("settings",Ivory);Text("Настройки",color=Ivory,fontSize=16.sp)}}}
                items(overflow,key={it.id}){a->OptionRow(a,{id,longPress->more=false;act(id,longPress)},false)}
            }
        }
    }
}

@Composable private fun Catalogue(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,nextPage:()->Unit,prefetch:(Int)->Unit,topInset:androidx.compose.ui.unit.Dp=0.dp,bottomInset:androidx.compose.ui.unit.Dp=22.dp,openMenu:()->Unit,reload:()->Unit){
    val gridState=rememberLazyGridState()
    val listState=rememberLazyListState()
    val isGrid=s.route=="catalog"&&s.rows.size==1&&s.rows.first().cards.isNotEmpty()&&s.rows.first().title.isBlank()
    val nearEnd by remember(isGrid,gridState,listState){derivedStateOf{if(isGrid){val l=gridState.layoutInfo;l.totalItemsCount>0&&(l.visibleItemsInfo.maxOfOrNull{it.index}?:-1)>=l.totalItemsCount-12}else{val l=listState.layoutInfo;l.totalItemsCount>0&&(l.visibleItemsInfo.maxOfOrNull{it.index}?:-1)>=l.totalItemsCount-4}}}
    val interactive=LocalCinemaInteractive.current
    val home=s.route=="home"
    val heroes=remember(s.rows.firstOrNull(),s.route){if(home)s.rows.firstOrNull()?.cards.orEmpty().filter{it.backdrop.isNotEmpty()&&it.shape=="poster"}.distinctBy{it.title}.take(5) else emptyList()}
    val headerItems=(if(heroes.isNotEmpty())1 else 0)+(if(s.actions.isNotEmpty()&&s.rows.isNotEmpty())1 else 0)
    // Keep four rows beyond the visible rows. Quantize demand to pairs of rows
    // so a moving viewport does not issue a command for every pixel or frame.
    val target by remember(listState,headerItems,s.rows.size){derivedStateOf{
        val lastVisible=(listState.layoutInfo.visibleItemsInfo.maxOfOrNull{it.index}?:-1)-headerItems
        val visibleRows=(lastVisible+1).coerceIn(0,s.rows.size)
        ((visibleRows+5)/2*2).coerceIn(4,400)
    }}
    LaunchedEffect(interactive,home,target,s.canLoadMore,s.pageError,s.scope){
        if(interactive&&home&&s.canLoadMore&&!s.pageError&&target>s.rows.size)prefetch(target)
    }
    LaunchedEffect(interactive,home,nearEnd,s.pageRevision,s.canLoadMore,s.loading,s.pageError){
        if(interactive&&!home&&nearEnd&&s.canLoadMore&&!s.loading&&!s.pageError)nextPage()
    }
    if(isGrid){
        val rail=s.rows.first()
        LazyVerticalGrid(columns=GridCells.Adaptive(if(wide)150.dp else 103.dp),state=gridState,modifier=Modifier.fillMaxSize(),contentPadding=PaddingValues(start=if(wide)26.dp else 16.dp,end=if(wide)26.dp else 16.dp,top=topInset+12.dp,bottom=bottomInset),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalArrangement=Arrangement.spacedBy(16.dp)){
            if(s.actions.isNotEmpty())item(span={GridItemSpan(maxLineSpan)}){ActionStrip(s.actions,act,wide)}
            items(rail.cards,key={it.id}){FilmTile(it,wide,act,Modifier.fillMaxWidth())}
            items(rail.actions,key={it.id}){a->FocusTile(Modifier.fillMaxWidth().heightIn(min=90.dp),onClick={act(a.id,false)}){Text(a.title,Modifier.padding(12.dp),maxLines=3,overflow=TextOverflow.Ellipsis)}}
            if(s.loading||s.pageError)item(span={GridItemSpan(maxLineSpan)}){PageStatus(s,nextPage)}
        }
    } else LazyColumn(Modifier.fillMaxSize(),state=listState,contentPadding=PaddingValues(top=topInset,bottom=bottomInset),verticalArrangement=Arrangement.spacedBy(if(wide)30.dp else 23.dp)){
        if(heroes.isNotEmpty())item(key="hero"){
            HeroDeck(heroes,wide,act)
        }
        if(s.actions.isNotEmpty()&&s.rows.isNotEmpty())item(key="filters"){ActionStrip(s.actions,act,wide)}
        items(s.rows,key={it.id}){rail->RailView(rail,wide,act)}
        if((s.loading||s.pageError)&&s.rows.isNotEmpty())item(key="more-content"){PageStatus(s,nextPage)}
        if(s.rows.isEmpty()&&s.loading)item(key="initial-load"){
            if(s.route=="home")PageStatus(s,nextPage) else LoadingSkeleton(wide)
        }
        if(s.rows.isEmpty()&&!s.loading)item{
            Column(Modifier.fillMaxWidth().padding(horizontal=if(wide)64.dp else 24.dp,vertical=if(wide)64.dp else 42.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                Box(Modifier.size(86.dp).clip(RoundedCornerShape(26.dp)).background(Panel),contentAlignment=Alignment.Center){LampMark(Modifier.size(70.dp))}
                Text(if(s.offline)"Кино даже без сети" else s.notice.ifBlank{"Здесь пока пусто"},color=Ivory,fontSize=if(wide)28.sp else 23.sp,fontWeight=FontWeight.SemiBold,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
                if(s.offline)Text("Скачанные материалы и сохранённые коллекции можно открыть в разделах.",color=Quiet,fontSize=15.sp,lineHeight=22.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center,modifier=Modifier.widthIn(max=420.dp))
                if(s.route=="home"&&s.offline)Button(onClick=openMenu){Text("Открыть разделы",color=Ink)}
                if(!s.offline)Button(onClick=reload){Text("Обновить каталог",color=Ink)}
                if(s.actions.isNotEmpty())ActionStrip(s.actions,act,wide)
            }
        }
    }
}

@Composable private fun PageStatus(s:Screen,retry:()->Unit){
    Row(Modifier.fillMaxWidth().padding(18.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
        if(s.loading)CircularProgressIndicator(Modifier.size(24.dp),color=Accent,strokeWidth=2.dp)
        else if(s.pageError)TextButton(onClick=retry){Text("Повторить загрузку",color=Accent)}

    }
}

@Composable private fun HeroDeck(films:List<Film>,wide:Boolean,act:(String,Boolean)->Unit){
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.let{it.animation&&it.advanced}
    val pager=rememberPagerState(pageCount={films.size})
    Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
        HorizontalPager(state=pager,contentPadding=PaddingValues(horizontal=if(wide)24.dp else 16.dp),pageSpacing=12.dp){ page ->
            val f=films[page]
            Box(Modifier.then(if(tv||!motion)Modifier else Modifier.graphicsLayer{
                val distance=kotlin.math.abs((pager.currentPage-page)+pager.currentPageOffsetFraction).coerceIn(0f,1f)
                scaleX=1f-.055f*distance;scaleY=scaleX;alpha=1f-.20f*distance
            })){Featured(f,wide,{act(f.id,false)},{act(f.id,true)})}
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
            repeat(films.size){i->
                val current=i==pager.currentPage
                val width by animateFloatAsState(if(current)22f else 5f,animationSpec=tween(if(motion)150 else 0),label="pageIndicator")
                Box(Modifier.padding(horizontal=3.dp).size(width.dp,5.dp).clip(RoundedCornerShape(5.dp)).background(if(current)Accent else Hairline))
            }
        }
    }
}

@Composable private fun Featured(f:Film,wide:Boolean,onClick:()->Unit,onLong:()->Unit){
    FocusTile(Modifier.fillMaxWidth(),shape=RoundedCornerShape(16.dp),onClick=onClick,onLong=onLong){
        Box(Modifier.fillMaxWidth().heightIn(min=if(wide)355.dp else 365.dp).background(Ink)){
            Art(f.backdrop,Modifier.matchParentSize())
            Box(Modifier.matchParentSize().background(if(wide)Brush.horizontalGradient(0f to Ink.copy(alpha=.96f),.45f to Ink.copy(alpha=.65f),1f to Color.Transparent) else Brush.verticalGradient(0f to Color.Transparent,.38f to Ink.copy(alpha=.03f),.72f to Ink.copy(alpha=.78f),1f to Ink)))

            Column(Modifier.align(Alignment.BottomStart).fillMaxWidth(if(wide).64f else 1f).padding(if(wide)32.dp else 20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){

                Text(f.title,fontSize=if(wide)44.sp else 34.sp,fontWeight=FontWeight.Bold,lineHeight=if(wide)47.sp else 37.sp,maxLines=3,overflow=TextOverflow.Ellipsis,letterSpacing=(-1.1).sp)
                Text(listOf(f.meta,f.rating.takeIf{it.isNotBlank()}?.let{"★ "+it}.orEmpty()).filter{it.isNotBlank()}.joinToString("  ·  "),color=Quiet,fontSize=13.sp,fontWeight=FontWeight.Medium)
                if(f.description.isNotBlank())Text(f.description,color=Ivory.copy(alpha=.85f),fontSize=14.sp,lineHeight=20.sp,maxLines=if(wide)3 else 2,overflow=TextOverflow.Ellipsis)
                Row(Modifier.fillMaxWidth(if(wide).70f else 1f).clip(RoundedCornerShape(14.dp)).background(Accent).padding(horizontal=16.dp,vertical=13.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                    Glyph("info",Ink,Modifier.size(19.dp));Spacer(Modifier.width(8.dp));Text("Подробнее",color=Ink,fontWeight=FontWeight.Bold,fontSize=15.sp)
                }
            }
        }
    }
}

@Composable private fun RailView(rail:Rail,wide:Boolean,act:(String,Boolean)->Unit,detail:Boolean=false){
    val gutter=if(detail){if(wide)40.dp else 20.dp}else if(wide)24.dp else 16.dp
    val tv=LocalCinemaTv.current
    // Do not replay decorative entrance motion as items enter a scrolling viewport.
    Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
        if(rail.title.isNotBlank()||rail.actions.isNotEmpty()){
            Row(Modifier.fillMaxWidth().padding(horizontal=gutter),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                Text(rail.title,Modifier.weight(1f),fontWeight=FontWeight.Bold,fontSize=if(wide)25.sp else 19.sp,lineHeight=if(wide)29.sp else 23.sp,letterSpacing=(-.4).sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                rail.actions.firstOrNull()?.let{a->FocusTile(Modifier.heightIn(min=44.dp).widthIn(max=120.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(14.dp),color=Color.Transparent,onClick={act(a.id,false)}){Row(Modifier.padding(horizontal=8.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(3.dp)){Text(a.title,fontSize=12.sp,color=Quiet,maxLines=1,overflow=TextOverflow.Ellipsis);Glyph("next",Quiet,Modifier.size(15.dp))}}}
            }
        }
        LazyRow(contentPadding=PaddingValues(horizontal=gutter),horizontalArrangement=Arrangement.spacedBy(if(wide)14.dp else 8.dp)){
            items(rail.cards,key={it.id}){f->FilmTile(f,wide,act,Modifier.width(when(f.shape){"logo"->if(wide)180.dp else 142.dp;"episode"->if(wide)228.dp else 174.dp;"person"->if(wide)114.dp else 94.dp;else->if(wide)148.dp else 122.dp}))}
            items(rail.actions.drop(1),key={it.id}){a->FocusTile(Modifier.width(124.dp).height(150.dp),onClick={act(a.id,false)}){Box(Modifier.fillMaxSize().padding(12.dp),contentAlignment=Alignment.Center){Text(a.title,maxLines=4,overflow=TextOverflow.Ellipsis)}}}
        }
    }
}

@Composable private fun FilmTile(f:Film,wide:Boolean,act:(String,Boolean)->Unit,modifier:Modifier=Modifier.width(if(wide)148.dp else 122.dp)){
    FocusTile(modifier.then(if(f.shape=="episode")Modifier.widthIn(min=132.dp) else Modifier),shape=RoundedCornerShape(13.dp),color=Ink,onClick={if(!f.disabled)act(f.id,false)},onLong=if(f.disabled)null else ({act(f.id,true)})){
        Column(Modifier.padding(2.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
            Box(Modifier.fillMaxWidth().aspectRatio(when(f.shape){"logo","episode"->16f/9f;"person"->1f;else->2f/3f}).clip(RoundedCornerShape(if(f.shape=="person")48.dp else 13.dp))){
                if(f.shape=="logo"){
                    Box(Modifier.fillMaxSize().background(Panel),contentAlignment=Alignment.Center){
                        Art(f.poster,Modifier.fillMaxSize().padding(horizontal=16.dp,vertical=12.dp),ContentScale.Fit,true){Text(f.title,color=Ivory,fontSize=13.sp,fontWeight=FontWeight.SemiBold,textAlign=androidx.compose.ui.text.style.TextAlign.Center,maxLines=2,overflow=TextOverflow.Ellipsis)}
                    }
                }else Art(f.poster,Modifier.fillMaxSize())
                if(f.poster.isBlank()&&f.shape!="logo")Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph(if(f.shape=="person")"account" else "trailer",Quiet.copy(alpha=.55f),Modifier.size(28.dp))}
                if(f.disabled)Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.65f)),contentAlignment=Alignment.Center){Text("Скоро",color=Ivory,fontSize=12.sp)}
                if(f.rating.isNotBlank())Surface(color=Ink.copy(alpha=.82f),shape=RoundedCornerShape(7.dp),modifier=Modifier.align(Alignment.TopEnd).padding(6.dp)){
                    Text("★ "+f.rating,Modifier.padding(horizontal=7.dp,vertical=4.dp),fontSize=11.sp,fontWeight=FontWeight.SemiBold,color=Ivory)
                }
            }
            Column(Modifier.padding(horizontal=4.dp)){
                Text(f.title,Modifier.heightIn(min=if(f.shape=="logo")22.dp else 36.dp),fontSize=if(f.shape=="logo")12.sp else 13.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis,lineHeight=18.sp)
                if(f.shape!="logo"&&f.meta.isNotBlank())Text(f.meta,fontSize=12.sp,color=Quiet,maxLines=1,overflow=TextOverflow.Ellipsis,lineHeight=16.sp)
            }
        }
    }
}

@Composable private fun ActionStrip(actions:List<Action>,act:(String,Boolean)->Unit,wide:Boolean){
    LazyRow(contentPadding=PaddingValues(horizontal=if(wide)24.dp else 16.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
        items(actions,key={it.id}){a->
            FocusTile(Modifier.widthIn(max=240.dp).heightIn(min=46.dp),shape=RoundedCornerShape(16.dp),color=if(a.selected)Raised else Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                Row(Modifier.padding(horizontal=12.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    if(a.icon.isNotBlank())ActionGlyph(a,Quiet,Modifier.size(22.dp))
                    Text(listOf(a.title,a.value).filter{it.isNotBlank()}.joinToString(" · "),maxLines=2,overflow=TextOverflow.Ellipsis,fontSize=14.sp,fontWeight=FontWeight.Medium)
                }
            }
        }
    }
}

@Composable private fun DetailPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,back:()->Unit){
    val primary=s.actions.firstOrNull{it.kind=="online"} ?: s.actions.firstOrNull{it.kind=="play"}
    val download=s.actions.firstOrNull{it.kind=="download"}
    val prefs=LocalUiPrefs.current
    val remaining=s.actions.filter{it.id!=primary?.id&&it.id!=download?.id&&(prefs.reactions||it.kind!="reaction")}
    val quick=remaining.filter{it.kind in setOf("bookmark","reaction","subscribe","more")}.distinctBy{it.kind}
    val other=remaining.filter{a->quick.none{it.id==a.id}}
    val gutter=if(wide)40.dp else 20.dp
    val scroll=rememberLazyListState()
    var expanded by rememberSaveable(s.scope){mutableStateOf(false)}
    val tv=LocalCinemaTv.current
    val drift by remember(tv,prefs.animation,prefs.advanced){derivedStateOf{if(!tv&&prefs.animation&&prefs.advanced&&scroll.firstVisibleItemIndex==0)scroll.firstVisibleItemScrollOffset*.06f else 0f}}
    val collapseOffset=with(androidx.compose.ui.platform.LocalDensity.current){120.dp.roundToPx()}
    val collapsed by remember(scroll,collapseOffset){derivedStateOf{scroll.firstVisibleItemIndex>0||scroll.firstVisibleItemScrollOffset>collapseOffset}}
    val toolbarAlpha by animateFloatAsState(if(collapsed).98f else .65f,tween(if(!prefs.animation)0 else if(tv)100 else 240),label="detailToolbar")
    Box(Modifier.fillMaxSize()){
    LazyColumn(Modifier.fillMaxSize(),state=scroll,contentPadding=PaddingValues(bottom=40.dp),verticalArrangement=Arrangement.spacedBy(if(wide)28.dp else 24.dp)){
        item(key="film"){
            Column{
                Box(Modifier.fillMaxWidth().height(if(wide)410.dp else 365.dp).clip(RoundedCornerShape(0.dp)).background(Ink)){
                    if(prefs.cover)Art(s.backdrop.ifBlank{s.poster},Modifier.matchParentSize().graphicsLayer{translationY=drift;scaleX=if(tv||!prefs.animation||!prefs.advanced)1f else 1.025f;scaleY=scaleX})
                    Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Color.Transparent,.33f to Color.Transparent,.49f to Ink.copy(alpha=.09f),.64f to Ink.copy(alpha=.34f),.80f to Ink.copy(alpha=.72f),.94f to Ink.copy(alpha=.96f),1f to Ink)))
                    if(wide)Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Ink.copy(alpha=.98f),Ink.copy(alpha=.61f),Color.Transparent))))
                    Row(Modifier.align(Alignment.BottomStart).fillMaxWidth(if(wide).74f else 1f).padding(horizontal=gutter,vertical=14.dp),verticalAlignment=Alignment.Bottom,horizontalArrangement=Arrangement.spacedBy(18.dp)){
                        if(wide&&prefs.poster&&s.poster.isNotBlank())Art(s.poster,Modifier.width(144.dp).aspectRatio(2f/3f).clip(RoundedCornerShape(12.dp)).border(1.dp,Ivory.copy(alpha=.12f),RoundedCornerShape(12.dp)))
                        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(9.dp)){
                            Text(s.title,color=Ivory,fontSize=if(wide)43.sp else 32.sp,fontWeight=FontWeight.Bold,lineHeight=if(wide)47.sp else 36.sp,maxLines=4,overflow=TextOverflow.Ellipsis,letterSpacing=(-1).sp)
                            Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(9.dp)){
                                if(s.rating.isNotBlank())Surface(shape=RoundedCornerShape(7.dp),color=Accent){Text("★ "+s.rating,Modifier.padding(horizontal=8.dp,vertical=4.dp),color=Ink,fontSize=13.sp,fontWeight=FontWeight.Bold)}
                                if(s.meta.isNotBlank())Text(s.meta,Modifier.weight(1f),color=Ivory.copy(alpha=.83f),fontSize=13.sp,lineHeight=19.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                            }
                            if(s.tagline.isNotBlank())Text(s.tagline,color=Quiet,fontSize=14.sp,lineHeight=20.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                        }
                    }
                }
                Column(Modifier.fillMaxWidth().padding(horizontal=gutter),verticalArrangement=Arrangement.spacedBy(10.dp)){
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                        if(primary!=null)FocusTile(Modifier.weight(1f).heightIn(min=56.dp),shape=RoundedCornerShape(15.dp),color=Accent,onClick={act(primary.id,false)},onLong={act(primary.id,true)}){
                            Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                                Glyph("play",Ink,Modifier.size(22.dp));Spacer(Modifier.width(8.dp))
                                Text(primary.title,color=Ink,fontWeight=FontWeight.Bold,fontSize=16.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                            }
                        }
                        if(download!=null)FocusTile((if(primary==null)Modifier.weight(1f) else Modifier.widthIn(min=56.dp,max=if(wide)230.dp else 126.dp)).heightIn(min=56.dp),shape=RoundedCornerShape(15.dp),color=Panel,onClick={act(download.id,false)},onLong={act(download.id,true)}){
                            Row(Modifier.padding(horizontal=12.dp,vertical=15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){Glyph("download",Ivory,Modifier.size(21.dp));Text(download.title,color=Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis)}
                        }
                    }
                    if(primary==null&&s.notice.isNotBlank())Text(s.notice,color=Quiet,fontSize=14.sp)
                }
                if(quick.isNotEmpty())Row(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=15.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    quick.forEach{a->
                        FocusTile(Modifier.weight(1f).height(48.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(15.dp),color=if(a.selected)Raised else Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                            Row(Modifier.fillMaxWidth().padding(vertical=10.dp,horizontal=6.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
                                ActionGlyph(a,if(a.selected)Accent else Ivory,Modifier.size(23.dp))
                                if(wide){Spacer(Modifier.width(8.dp));Text(a.title,fontSize=13.sp,color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis)}
                            }
                        }
                    }
                }
                if(other.isNotEmpty())ActionStrip(other,act,wide)
                if(s.description.isNotBlank())Column(Modifier.padding(horizontal=gutter).then(if(LocalCinemaTv.current)Modifier else Modifier.animateContentSize(tween(280,easing=FastOutSlowInEasing))),verticalArrangement=Arrangement.spacedBy(7.dp)){
                    Text("Описание",color=Ivory,fontSize=22.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.4).sp)
                    Text(s.description,color=Quiet,fontSize=15.sp,lineHeight=23.sp,maxLines=if(expanded||wide)Int.MAX_VALUE else 4,overflow=TextOverflow.Ellipsis)
                    if(!wide&&s.description.length>175)FocusTile(Modifier.fillMaxWidth().heightIn(min=42.dp),shape=RoundedCornerShape(12.dp),color=Panel,onClick={expanded=!expanded}){Row(Modifier.fillMaxWidth().padding(12.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){Text(if(expanded)"Свернуть" else "Подробнее",color=Ivory,fontSize=13.sp);Spacer(Modifier.width(7.dp));Glyph("next",Quiet,Modifier.size(14.dp))}}
                }
            }
        }
        items(s.rows,key={it.id}){rail->RailView(rail,wide,act,detail=true)}
        if(s.extraActions.isNotEmpty()||s.headerActions.isNotEmpty())item(key="additional-actions"){
            Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
                Text("Подробнее",Modifier.padding(horizontal=gutter),color=Ivory,fontSize=21.sp,fontWeight=FontWeight.SemiBold)
                ActionStrip((s.extraActions+s.headerActions).distinctBy{it.id},act,wide)
            }
        }
    }
    Box(Modifier.align(Alignment.TopCenter).fillMaxWidth().height(if(wide)124.dp else 116.dp).drawBehind{
        val a=toolbarAlpha
        drawRect(Brush.verticalGradient(0f to Ink.copy(alpha=a),.18f to Ink.copy(alpha=a*.96f),.38f to Ink.copy(alpha=a*.70f),.62f to Ink.copy(alpha=a*.32f),.84f to Ink.copy(alpha=a*.07f),1f to Color.Transparent))
    }){
        Row(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},shape=RoundedCornerShape(22.dp),color=Ink.copy(alpha=.72f),onClick=back){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}}
            AnimatedVisibility(collapsed,enter=fadeIn(),exit=fadeOut()){Text(s.title,color=Ivory,fontSize=18.sp,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)}
        }
    }
    }
}

@Composable private fun ExtensionsPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    var filter by rememberSaveable(s.scope){mutableStateOf("")}
    var installedOnly by rememberSaveable(s.scope){mutableStateOf(false)}
    val add=s.rows.flatMap{it.actions}.firstOrNull{it.kind=="extension_add"}
    val groups=s.rows.map{row->row.copy(actions=row.actions.filter{a->a.kind!="extension_add"&&(!installedOnly||a.kind=="extension_installed")&&(filter.isBlank()||listOf(a.title,a.value,a.description).any{it.contains(filter.trim(),true)})})}.filter{it.actions.isNotEmpty()}
    val count=s.rows.sumOf{row->row.actions.count{it.kind=="extension_installed"}}
    val gutter=if(wide)36.dp else 20.dp
    LazyVerticalGrid(GridCells.Adaptive(if(wide)300.dp else 500.dp),Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=gutter,vertical=12.dp),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
        item(span={GridItemSpan(maxLineSpan)}){
            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(Brush.linearGradient(listOf(Raised,Panel))).padding(20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){
                    Box(Modifier.size(58.dp).clip(RoundedCornerShape(19.dp)).background(Ink.copy(alpha=.55f)),contentAlignment=Alignment.Center){Glyph("plugin",Accent,Modifier.size(32.dp))}
                    Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){Text(if(s.customStore)s.title else "Ваши расширения",color=Ivory,fontSize=23.sp,fontWeight=FontWeight.SemiBold);Text(if(s.customStore)"Каталог · установлено: $count" else "Установлено: $count",color=Quiet,fontSize=14.sp)}
                }
                if(add!=null)FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(14.dp),color=Accent,onClick={act(add.id,false)}){
                    Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){Text("+",color=Ink,fontSize=23.sp,fontWeight=FontWeight.Bold);Spacer(Modifier.width(8.dp));Text(add.title,color=Ink,fontSize=15.sp,fontWeight=FontWeight.Bold)}
                }
            }
        }
        item(span={GridItemSpan(maxLineSpan)}){
            Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                OutlinedTextField(filter,{filter=it.take(120)},Modifier.fillMaxWidth(),singleLine=true,placeholder={Text("Найти расширение",color=Quiet)},leadingIcon={Glyph("search",Quiet)},shape=RoundedCornerShape(15.dp),colors=OutlinedTextFieldDefaults.colors(focusedTextColor=Ivory,unfocusedTextColor=Ivory,focusedBorderColor=Accent,unfocusedBorderColor=Hairline,cursorColor=Accent))
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    listOf(false to "Все",true to "Установленные").forEach{(selected,label)->
                        FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(22.dp),color=if(installedOnly==selected)Accent else Panel,onClick={installedOnly=selected}){Text(label,Modifier.padding(horizontal=15.dp,vertical=11.dp),color=if(installedOnly==selected)Ink else Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium)}
                    }
                }
            }
        }
        if(s.loading)item(span={GridItemSpan(maxLineSpan)}){Row(Modifier.padding(vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){CircularProgressIndicator(Modifier.size(20.dp),color=Accent,strokeWidth=2.dp);Text("Обновляем каталог расширений",color=Quiet,fontSize=13.sp)}}
        if(s.notice.isNotBlank())item(span={GridItemSpan(maxLineSpan)}){Text(s.notice,color=Quiet,fontSize=14.sp,lineHeight=20.sp)}
        if(groups.isEmpty()&&!s.loading)item(span={GridItemSpan(maxLineSpan)}){Text(if(filter.isNotBlank())"Ничего не найдено" else "Нет расширений в этом разделе",Modifier.padding(vertical=24.dp),color=Quiet,fontSize=16.sp)}
        groups.forEach{row->
            item(key="section-"+row.id,span={GridItemSpan(maxLineSpan)}){Text(row.title,Modifier.padding(top=14.dp,bottom=4.dp),color=Ivory,fontSize=21.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.3).sp)}
            items(row.actions,key={row.id+"-"+it.id}){a->
                FocusTile(Modifier.fillMaxWidth().heightIn(min=92.dp),shape=RoundedCornerShape(17.dp),color=Panel,onClick={act(a.id,false)}){
                    Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                        Box(Modifier.size(49.dp).clip(RoundedCornerShape(15.dp)).background(Raised),contentAlignment=Alignment.Center){ActionGlyph(a,if(a.selected)Accent else Quiet,Modifier.size(28.dp))}
                        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){
                            Text(a.title,color=Ivory,fontSize=16.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                            if(a.value.isNotBlank())Text(a.value,color=if(a.selected)Accent else Quiet,fontSize=12.sp,lineHeight=17.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                            if(a.description.isNotBlank())Text(a.description,color=Quiet,fontSize=13.sp,lineHeight=18.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                        }
                        Glyph("next",Quiet,Modifier.size(18.dp))
                    }
                }
            }
        }
    }
}

@Composable private fun DialogPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(wide)64.dp else 22.dp,vertical=26.dp),verticalArrangement=Arrangement.spacedBy(14.dp)){
        if(s.description.isNotBlank())item{
            Text(s.description,fontSize=16.sp,lineHeight=24.sp,color=Ivory)
        }
        items(s.actions,key={it.id}){a->OptionRow(a,act,false)}
    }
}

private fun optionGroup(a:Action,menu:Boolean):Int{
    val k=(a.kind+" "+a.title).lowercase()
    if(menu)return when{
        listOf("history","favorite","bookmark","download","истори","избран","заклад","загруз","смотрю").any{k.contains(it)}->0
        listOf("movie","tv","anime","film","фильм","сериал","аниме","мульт","каталог").any{k.contains(it)}->1
        else->2
    }
    return when{
        listOf("account","sync","parent","синхрон","аккаунт","профил","родитель").any{k.contains(it)}->0
        listOf("interface","player","channel","интерфейс","плеер","канал").any{k.contains(it)}->1
        listOf("parser","server","tmdb","cub","proxy","плагин","расширен","plugin","прокси","торр","парсер").any{k.contains(it)}->2
        else->3
    }
}
private fun optionSubtitle(a:Action):String{
    if(a.description.isNotBlank())return a.description
    if(a.value.isNotBlank())return a.value
    return when(a.kind){
        "account"->"Аккаунт и синхронизация"
        "interface"->"Оформление и поведение"
        "player"->"Воспроизведение и звук"
        "tmdb"->"Метаданные и изображения"
        "plugins"->"Установленные расширения и магазин"
        else->""
    }
}
@Composable private fun SettingsGroupTile(a:Action,wide:Boolean,act:(String,Boolean)->Unit){
    val accent=Ivory
    FocusTile(Modifier.fillMaxWidth().heightIn(min=if(wide)58.dp else 54.dp),shape=RoundedCornerShape(12.dp),color=Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
        Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(13.dp)){
            Box(Modifier.size(32.dp),contentAlignment=Alignment.Center){ActionGlyph(a,accent,Modifier.size(23.dp))}
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                Text(a.title,color=Ivory,fontSize=if(wide)18.sp else 16.sp,fontWeight=FontWeight.Medium,lineHeight=21.sp)
                val subtitle=a.description.ifBlank{a.value}
                if(subtitle.isNotBlank())Text(subtitle,color=Quiet,fontSize=12.sp,lineHeight=16.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
            }
            Glyph("next",Quiet,Modifier.size(16.dp))
        }
    }
}
@Composable private fun OptionsPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val groups=remember(s.actions){s.actions.groupBy{optionGroup(it,false)}.toSortedMap()}
    val gutter=if(wide)36.dp else 18.dp
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=gutter,vertical=12.dp),verticalArrangement=Arrangement.spacedBy(0.dp)){
        if(s.settingsRoot){
            val titles=listOf("Аккаунт","Интерфейс и воспроизведение","Источники","Прочее")
            groups.forEach{(group,entries)->
                item(key="group-"+group){Text(titles.getOrElse(group){"Настройки"},Modifier.padding(top=18.dp,bottom=9.dp,start=10.dp),color=Quiet,fontSize=13.sp,fontWeight=FontWeight.Medium)}
                items(entries,key={it.id}){a->
                    SettingsGroupTile(a,wide,act)
                    HorizontalDivider(Modifier.padding(start=52.dp),color=Hairline.copy(alpha=.45f))
                }
            }
        }else{
            items(s.actions,key={it.id}){item->
                if(item.kind=="heading")Text(item.title,Modifier.padding(top=20.dp,bottom=8.dp,start=12.dp),color=Quiet,fontSize=13.sp,fontWeight=FontWeight.Medium)
                else OptionRow(item,act,s.route=="choice")
            }
        }
        if(s.actions.isEmpty())item{Text(s.notice.ifBlank{"Нет доступных вариантов"},Modifier.padding(20.dp),color=Quiet)}

    }
}

@Composable private fun OptionRow(a:Action,act:(String,Boolean)->Unit,choice:Boolean){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=56.dp),shape=RoundedCornerShape(12.dp),color=if(a.kind=="button")Panel else Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
        Row(Modifier.fillMaxWidth().padding(horizontal=16.dp,vertical=14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){
            if(!choice && a.kind !in setOf("switch","toggle","select","input","button"))Box(Modifier.size(30.dp),contentAlignment=Alignment.Center){
                ActionGlyph(a,Accent,Modifier.size(22.dp))
            }
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                Text(a.title,color=Ivory,fontWeight=FontWeight.Medium,fontSize=16.sp,lineHeight=21.sp)
                if(a.value.isNotBlank()&&a.kind!="switch")Text(a.value,color=Quiet,fontSize=13.sp,lineHeight=18.sp)
                if(a.description.isNotBlank())Text(a.description,color=Quiet,fontSize=13.sp,lineHeight=18.sp)
            }
            if(a.kind=="switch"){
                Switch(checked=a.selected,onCheckedChange=if(LocalCinemaTv.current)null else { _ -> act(a.id,false) },colors=SwitchDefaults.colors(checkedThumbColor=Ink,checkedTrackColor=Accent,uncheckedThumbColor=Quiet,uncheckedTrackColor=Raised,uncheckedBorderColor=Hairline))
            } else if(choice||a.kind=="checkbox"){
                Box(Modifier.size(22.dp).clip(RoundedCornerShape(if(a.kind=="checkbox")6.dp else 11.dp)).background(if(a.selected)Ivory else Raised).border(1.dp,if(a.selected)Ivory else Hairline,RoundedCornerShape(if(a.kind=="checkbox")6.dp else 11.dp)),contentAlignment=Alignment.Center){
                    if(a.selected)Canvas(Modifier.size(14.dp)){drawLine(Ink,Offset(size.width*.15f,size.height*.52f),Offset(size.width*.42f,size.height*.79f),2.dp.toPx(),cap=StrokeCap.Round);drawLine(Ink,Offset(size.width*.42f,size.height*.79f),Offset(size.width*.86f,size.height*.23f),2.dp.toPx(),cap=StrokeCap.Round)}
                }
            } else Glyph("next",Quiet,Modifier.size(17.dp))
        }
    }
}

@Composable private fun SearchPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    var query by remember(s.scope){mutableStateOf(s.query)}
    var lastSent by remember(s.scope){mutableStateOf(s.query)}
    val keyboard=LocalSoftwareKeyboardController.current
    val focus=remember{FocusRequester()}
    LaunchedEffect(s.scope){if(!wide){delay(100);runCatching{focus.requestFocus()};keyboard?.show()}}
    LaunchedEffect(query){delay(300);if(query!=lastSent){lastSent=query;cmd("query",query)}}
    val sources=s.actions.filter{it.kind=="source"}
    val history=s.actions.filter{it.kind=="history"}
    val other=s.actions.filter{it.kind!="source"&&it.kind!="history"&&it.kind!="heading"}
    val films=remember(s.rows){s.rows.flatMap{it.cards}.distinctBy{it.id}}
    val ordered=s.rows.sortedBy{when(it.media){"movie"->0;"tv"->1;"anime"->2;"person"->3;else->4}}
    val gutter=if(wide)30.dp else 16.dp
    Column(Modifier.fillMaxSize()){
        OutlinedTextField(query,{query=it.take(256)},Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=8.dp).focusRequester(focus),
            placeholder={Text("Фильм, сериал, актёр",color=Quiet)},singleLine=true,shape=RoundedCornerShape(16.dp),
            leadingIcon={Glyph("search",Quiet)},trailingIcon={if(query.isNotEmpty())IconButton(onClick={query=""}){Glyph("close",Quiet)}},
            keyboardOptions=KeyboardOptions(imeAction=ImeAction.Search),keyboardActions=KeyboardActions(onSearch={lastSent=query;cmd("query",query);keyboard?.hide()}),
            colors=OutlinedTextFieldDefaults.colors(focusedTextColor=Ivory,unfocusedTextColor=Ivory,focusedBorderColor=Accent,unfocusedBorderColor=Hairline,cursorColor=Accent,focusedContainerColor=Panel,unfocusedContainerColor=Panel))
        if(sources.isNotEmpty())LazyRow(contentPadding=PaddingValues(horizontal=gutter,vertical=6.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
            items(sources,key={it.id}){a->FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(22.dp),color=if(a.selected)Accent else Panel,onClick={act(a.id,false)}){Text(listOf(a.title,a.value.takeIf{query.length>=3&&it!="0"}.orEmpty()).filter{it.isNotBlank()}.joinToString(" · "),Modifier.padding(horizontal=14.dp,vertical=10.dp),color=if(a.selected)Ink else Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium)}}
        }
        LazyColumn(Modifier.weight(1f).fillMaxWidth(),contentPadding=PaddingValues(top=12.dp,bottom=28.dp),verticalArrangement=Arrangement.spacedBy(22.dp)){
            if(query.isBlank()&&history.isNotEmpty())item(key="history"){
                Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                    Text("Недавние запросы",Modifier.padding(horizontal=gutter),color=Ivory,fontSize=18.sp,fontWeight=FontWeight.SemiBold)
                    LazyRow(contentPadding=PaddingValues(horizontal=gutter),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                        items(history,key={it.id}){h->FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(16.dp),color=Panel,onClick={query=h.title;lastSent=h.title;act(h.id,false)},onLong={act(h.id,true)}){Text(h.title,Modifier.padding(horizontal=14.dp,vertical=10.dp),color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis,fontSize=14.sp)}}
                    }
                }
            }
            if(s.loading&&films.isEmpty())item(key="search-loading"){LoadingSkeleton(wide)}
            if(films.isEmpty()&&!s.loading)item(key="search-empty"){
                Column(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                    Text(if(query.isBlank())"Найдите что-то для вечера" else if(query.length<3)"Введите ещё немного" else "Результаты поиска",color=Ivory,fontSize=20.sp,fontWeight=FontWeight.SemiBold)
                    Text(if(query.isBlank())"Название фильма, сериала или имя актёра" else s.notice.ifBlank{"Ничего не найдено"},color=Quiet,fontSize=14.sp,lineHeight=20.sp)
                }
            }
            items(ordered,key={it.id}){rail->RailView(rail,wide,{id,longPress->keyboard?.hide();act(id,longPress)})}
            if(s.loading&&films.isNotEmpty())item(key="search-progress"){Row(Modifier.fillMaxWidth().padding(16.dp),horizontalArrangement=Arrangement.Center){CircularProgressIndicator(Modifier.size(24.dp),color=Accent,strokeWidth=2.dp)}}
            if(other.isNotEmpty())item(key="search-actions"){ActionStrip(other,act,wide)}
        }
    }
}

private fun clockTime(value:Double):String {
    val total=value.coerceIn(0.0,356400.0).toLong()
    val hours=total/3600
    val minutes=(total%3600)/60
    val seconds=total%60
    return if(hours>0) "%d:%02d:%02d".format(hours,minutes,seconds) else "%d:%02d".format(minutes,seconds)
}

@Composable private fun NativePlayer(s:Screen,cmd:(String,String)->Unit,act:(String,Boolean)->Unit){
    var options by remember{mutableStateOf(false)}
    BoxWithConstraints(Modifier.fillMaxSize()){
        val tv=LocalCinemaTv.current
        val wide=tv||maxWidth>=720.dp
        var visible by remember{mutableStateOf(true)}
        var interaction by remember{mutableIntStateOf(0)}
        var seeking by remember{mutableStateOf(false)}
        var position by remember{mutableFloatStateOf(0f)}
        val maxDuration=s.duration.coerceAtLeast(1.0).coerceAtMost(356400.0).toFloat()
        LaunchedEffect(s.position,seeking){if(!seeking)position=s.position.toFloat().coerceIn(0f,maxDuration)}
        LaunchedEffect(s.paused,interaction,wide,seeking,options,s.loading){if(!s.paused&&!wide&&!seeking&&!options&&!s.loading){delay(4500);visible=false}}
        LaunchedEffect(s.paused){if(s.paused)visible=true}
        Box(Modifier.fillMaxSize().clickable(interactionSource=remember{MutableInteractionSource()},indication=null){visible=!visible;interaction++})
        if(s.loading&&s.notice.isBlank())CircularProgressIndicator(Modifier.align(Alignment.Center).size(38.dp),color=Accent,strokeWidth=3.dp)
        if(s.notice.isNotBlank())Surface(Modifier.align(Alignment.Center).padding(22.dp),shape=RoundedCornerShape(20.dp),color=Panel,contentColor=Ivory){Column(Modifier.padding(20.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){Text(s.notice,color=Ivory);TextButton(onClick={cmd("back","")}){Text("Назад",color=Accent)}}}
        AnimatedVisibility(visible,modifier=Modifier.align(Alignment.TopCenter),enter=if(tv)fadeIn(tween(100)) else fadeIn(tween(210))+slideInVertically(tween(240)){ -it/4 },exit=if(tv)fadeOut(tween(100)) else fadeOut(tween(180))+slideOutVertically(tween(210)){ -it/4 }){
            Row(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Black.copy(alpha=.85f),Color.Transparent))).padding(if(wide)24.dp else 14.dp),
                verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                FocusTile(Modifier.size(48.dp),color=Ink.copy(alpha=.8f),onClick={cmd("back","")}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}}
                Text(s.title,Modifier.weight(1f),fontSize=if(wide)24.sp else 17.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                FocusTile(Modifier.heightIn(min=46.dp),shape=RoundedCornerShape(22.dp),color=Ink.copy(alpha=.8f),onClick={options=true}){
                    Text("Настройки",Modifier.padding(12.dp),fontSize=13.sp)
                }
            }
        }
        AnimatedVisibility(visible,modifier=Modifier.align(Alignment.BottomCenter),enter=if(tv)fadeIn(tween(100)) else fadeIn(tween(210))+slideInVertically(tween(240)){ it/4 },exit=if(tv)fadeOut(tween(100)) else fadeOut(tween(180))+slideOutVertically(tween(210)){ it/4 }){
            Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Black.copy(alpha=.9f)))).padding(horizontal=if(wide)32.dp else 16.dp,vertical=20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                Slider(value=position.coerceIn(0f,maxDuration),onValueChange={seeking=true;position=it;interaction++},valueRange=0f..maxDuration,
                    enabled=s.duration>0,onValueChangeFinished={cmd("seek",position.toDouble().toString());seeking=false;interaction++},
                    colors=SliderDefaults.colors(thumbColor=Ivory,activeTrackColor=Accent,inactiveTrackColor=Color.White.copy(alpha=.24f)))
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){
                    Text(clockTime(position.toDouble()),fontSize=13.sp,color=Ivory)
                    Text(clockTime(s.duration),fontSize=13.sp,color=Quiet)
                }
                Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                    FocusTile(Modifier.size(58.dp),shape=RoundedCornerShape(29.dp),color=Ink.copy(alpha=.8f),onClick={cmd("skipback","");interaction++}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("rewind",Ivory,Modifier.size(28.dp))}}
                    Spacer(Modifier.width(18.dp))
                    FocusTile(Modifier.size(76.dp),shape=RoundedCornerShape(38.dp),color=Ivory,onClick={cmd("playpause","");interaction++}){
                        Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){
                            if(s.paused)Glyph("play",Ink,Modifier.size(31.dp)) else Canvas(Modifier.size(26.dp)){val w=size.width*.27f;drawRect(Ink,Offset(size.width*.12f,0f),androidx.compose.ui.geometry.Size(w,size.height));drawRect(Ink,Offset(size.width*.61f,0f),androidx.compose.ui.geometry.Size(w,size.height))}
                        }
                    }
                    Spacer(Modifier.width(18.dp))
                    FocusTile(Modifier.size(58.dp),shape=RoundedCornerShape(29.dp),color=Ink.copy(alpha=.8f),onClick={cmd("skipforward","");interaction++}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("forward",Ivory,Modifier.size(28.dp))}}
                }
            }
        }
    }
    if(options) androidx.compose.ui.window.Dialog(onDismissRequest={options=false}){
        Surface(shape=RoundedCornerShape(24.dp),color=Panel,contentColor=Ivory){
            LazyColumn(Modifier.fillMaxWidth().heightIn(max=420.dp).padding(14.dp),verticalArrangement=Arrangement.spacedBy(7.dp)){
                item{Text("Настройки воспроизведения",Modifier.padding(10.dp),fontSize=20.sp,fontWeight=FontWeight.SemiBold)}
                items(s.actions,key={it.id}){a->OptionRow(a,{id,longPress->options=false;act(id,longPress)},false)}
                item{TextButton(onClick={options=false;cmd("playeroptions","")}){Text("Параметры плеера",color=Accent)}}
            }
        }
    }
}

@Composable private fun NativeInput(s:Screen,cmd:(String,String)->Unit){
    var value by remember(s.scope){mutableStateOf(s.query)}
    Column(Modifier.fillMaxSize().background(Ink).padding(24.dp),verticalArrangement=Arrangement.spacedBy(18.dp)){
        Text(s.title.ifBlank{"Изменить значение"},fontSize=26.sp,fontWeight=FontWeight.SemiBold,color=Ivory)
        OutlinedTextField(value,{value=it.take(4096)},Modifier.fillMaxWidth(),singleLine=true,
            visualTransformation=if(s.secret)androidx.compose.ui.text.input.PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
            keyboardOptions=androidx.compose.foundation.text.KeyboardOptions(keyboardType=if(s.secret)androidx.compose.ui.text.input.KeyboardType.Password else androidx.compose.ui.text.input.KeyboardType.Text),
            colors=OutlinedTextFieldDefaults.colors(focusedTextColor=Ivory,unfocusedTextColor=Ivory,focusedBorderColor=Accent,cursorColor=Accent),
            shape=RoundedCornerShape(16.dp))
        if(s.secret)Text("Введите новое значение. Текущее не отображается.",fontSize=13.sp,color=Quiet)
        Button(onClick={cmd("inputSubmit",value)},modifier=Modifier.fillMaxWidth().heightIn(min=50.dp),enabled=!s.secret||value.isNotBlank()){Text("Сохранить",color=Ink)}
        if(s.canLoadMore&&!s.secret)OutlinedButton(onClick={cmd("inputLinks","")},modifier=Modifier.fillMaxWidth()){Text("Сохранённые значения",color=Ivory)}
        TextButton(onClick={cmd("inputCancel","")}){Text("Отмена",color=Quiet)}
    }
}

@Composable private fun RecoveryPage(s:Screen,cmd:(String,String)->Unit){
    Column(Modifier.fillMaxSize().padding(28.dp),verticalArrangement=Arrangement.Center,horizontalAlignment=Alignment.CenterHorizontally){
        LampMark(Modifier.size(90.dp))
        Text(s.notice.ifBlank{"Не удалось открыть раздел"},color=Ivory,fontSize=21.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
        Spacer(Modifier.height(20.dp))
        Button(onClick={cmd("reload","")}){Text("Перезапустить",color=Ink)}
        TextButton(onClick={cmd("back","")}){Text("Назад",color=Quiet)}
    }
}
