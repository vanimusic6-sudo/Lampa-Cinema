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
    private var bridgeTicket=0L
    private var bridgeDeadline=0L
    private var bridgeBlocked=false
    private var bridgeWatchdog:kotlinx.coroutines.Job?=null
    private var busy = false
    private var generation = 0L
    private var loadingSince = 0L
    private var forceFrame = true
    private val dispatch = CinemaDispatch()
    private fun commandScope():String = screen.route+":"+screen.scope+":"+screen.offlineRevision
    private var pageInFlight=false
    private data class PageDemand(val scope:String,val revision:Int,val target:Int=0)
    private var pagePending: PageDemand? = null
    private var lastGoodFrame = android.os.SystemClock.elapsedRealtime()
    private var mediaActive=false
    private var mediaRetryAfter=0L
    private var pausedSince=0L
    private var backgroundPoll:kotlinx.coroutines.Job?=null
    private val artworkBridgePermits=Semaphore(2)
    internal val skazStore by lazy { com.example.data.SkazDeviceStore(applicationContext) }
    internal var skazApplied by mutableStateOf(false)
        private set
    internal var skazSyncStatus by mutableStateOf("")
        private set
    private var skazSession:JSONObject?=null
    private var skazSessionVersion=0L
    private var skazNeedsSync=true
    private var skazPageVersion=0L
    private var skazNextSyncAt=0L
    private var skazReadJob:kotlinx.coroutines.Job?=null
    internal fun refreshSkazApproval(){
        skazReadJob?.cancel()
        val revision=++skazSessionVersion
        skazApplied=false
        skazSyncStatus=""
        skazSession=null
        skazNeedsSync=true
        skazNextSyncAt=0L
        skazReadJob=lifecycleScope.launch{
            val session=withContext(Dispatchers.IO){runCatching{
                val approval=skazStore.approval()
                JSONObject().put("uid",skazStore.deviceId()).put("email",approval?.email.orEmpty()).put("key",approval?.key.orEmpty())
            }.getOrNull()}
            if(revision==skazSessionVersion){skazSession=session;skazNeedsSync=true;forceFrame=true;if(session==null)skazSyncStatus="[SYNC: LOCAL] Не удалось прочитать привязку"}
        }
    }
    override fun onEnginePageStarted(){
        skazPageVersion++
        skazNextSyncAt=0L
        skazNeedsSync=true
        skazApplied=false
    }

    override fun installContent(root: FrameLayout, view: WebView) {
        web = view
        refreshSkazApproval()
        Artwork.disk = File(cacheDir,"cinema-art-v1")
        Artwork.clearSession()
        Artwork.proxy = { url -> proxyArtwork(url) }
        root.setOnApplyWindowInsetsListener(null)
        root.setPadding(0,0,0,0)
        androidx.core.view.WindowCompat.setDecorFitsSystemWindows(window,false)
        @Suppress("DEPRECATION")
        window.statusBarColor=android.graphics.Color.TRANSPARENT
        if(android.os.Build.VERSION.SDK_INT>=29)window.isStatusBarContrastEnforced=false
        androidx.core.view.WindowCompat.getInsetsController(window,window.decorView).isAppearanceLightStatusBars=false
        setContent {
            val mode=LocalConfiguration.current.uiMode
            val isTv=remember(mode){(mode and Configuration.UI_MODE_TYPE_MASK)==Configuration.UI_MODE_TYPE_TELEVISION || packageManager.hasSystemFeature("android.software.leanback")}
            com.example.ui.theme.LampaCinemaTheme(isTvLayout=isTv,reduceMotion=!screen.ui.animation||screen.ui.light) {
                val density=androidx.compose.ui.platform.LocalDensity.current
                val factor=when(screen.ui.size){"small"->.90f;"bigger"->1.12f;else->1f}
                CompositionLocalProvider(LocalSkazActivity provides this@CinemaActivity,LocalContentColor provides Ivory,LocalCinemaTv provides isTv,LocalUiPrefs provides screen.ui,androidx.compose.ui.platform.LocalDensity provides androidx.compose.ui.unit.Density(density.density*factor,density.fontScale)) {
                var starting by remember { mutableStateOf(true) }
                val screenStates=rememberSaveableStateHolder()
                var lastCatalogue by remember{mutableStateOf<Screen?>(null)}
                SideEffect{if(screen.route in setOf("home","catalog","search")||(screen.route=="settings"&&screen.settingsRoot))lastCatalogue=screen;Artwork.tmdbProxy=screen.tmdbProxy}
                val retained=remember{linkedSetOf<String>()}
                LaunchedEffect(screen.route,screen.scope){
                    val id=screen.route+":"+screen.scope
                    if(screen.route!="menu"){retained.remove(id);retained.add(id)}
                    while(retained.size>12){val expired=retained.first();retained.remove(expired);screenStates.removeState(expired)}
                }
                LaunchedEffect(Unit) {
                    val start = android.os.SystemClock.elapsedRealtime()
                    while (true) {
                        if (lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) poll()
                        val elapsed = android.os.SystemClock.elapsedRealtime() - start
                        if ((screen.ready && screen.route!="pending" && elapsed > 500L) || screen.route=="error") starting = false
                        else if(starting&&elapsed>100000L){screen=Screen(route="error",notice="Не удалось завершить запуск кинотеки");starting=false}
                        delay(if(starting||screen.route=="pending")150L else if(screen.route in setOf("player","offline_player")||screen.loading)240L else if(screen.route=="home"||screen.route=="catalog")500L else 650L)
                    }
                }
                val local = !starting && screen.route == "surface"
                val player = !starting && screen.route == "player"
                val offlinePlayer = !starting && screen.route == "offline_player"
                val covered = !local && !player && !offlinePlayer
                val drawerOpen = screen.route=="menu"
                val contentScreen = if(drawerOpen)lastCatalogue ?: screen else screen
                var navTarget by remember{mutableFloatStateOf(0f)}
                val navIndex=mobileNavigation.indexOfFirst{navSelected(contentScreen,it.first)}
                LaunchedEffect(navIndex){if(navIndex>=0)navTarget=navIndex.toFloat()}
                val navPosition by animateFloatAsState(navTarget,if(screen.ui.animation&&!screen.ui.light)spring(dampingRatio=.88f,stiffness=Spring.StiffnessMedium) else tween(0),label="persistentNavCapsule")
                // Only film detail draws artwork behind the status bar. Other routes keep their existing safe area.
                val edgeDetail=!starting&&!isTv&&screen.route=="detail"
                val immersive=player||offlinePlayer
                val screenInsets=if(edgeDetail)WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal+WindowInsetsSides.Bottom) else WindowInsets.safeDrawing
                LaunchedEffect(immersive){
                    val bars=androidx.core.view.WindowCompat.getInsetsController(window,window.decorView)
                    bars.systemBarsBehavior=androidx.core.view.WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                    if(android.os.Build.VERSION.SDK_INT>=28){
                        val attrs=window.attributes
                        attrs.layoutInDisplayCutoutMode=if(immersive&&android.os.Build.VERSION.SDK_INT>=30)3 else if(immersive)1 else 0
                        window.attributes=attrs
                    }
                    if(immersive)bars.hide(androidx.core.view.WindowInsetsCompat.Type.systemBars()) else bars.show(androidx.core.view.WindowInsetsCompat.Type.systemBars())
                }
                Box(Modifier.fillMaxSize().background(if(immersive)Color.Black else screen.ui.canvasColor()).then(if(immersive)Modifier else Modifier.windowInsetsPadding(screenInsets))) {
                    AndroidView(factory = { root }, modifier = Modifier.fillMaxSize().then(
                        if(local) Modifier.padding(top=70.dp,bottom=8.dp,start=8.dp,end=8.dp).clip(RoundedCornerShape(20.dp)) else Modifier
                    ), update = {
                        val blocked = !local && (!offlinePlayer || screen.onlineMode=="offline-native")
                        val wasBlocked = it.descendantFocusability == ViewGroup.FOCUS_BLOCK_DESCENDANTS
                        it.alpha = if (covered) 0f else 1f
                        it.descendantFocusability = if (blocked) ViewGroup.FOCUS_BLOCK_DESCENDANTS else ViewGroup.FOCUS_AFTER_DESCENDANTS
                        it.importantForAccessibility = if (blocked) View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS else View.IMPORTANT_FOR_ACCESSIBILITY_AUTO
                        if (blocked && !wasBlocked) view.clearFocus()
                        if (!blocked && wasBlocked) view.requestFocus()
                    })
                    if(!starting) {
                        key(contentScreen.route, contentScreen.scope) {
                            when {
                                local -> Surface(Modifier.align(Alignment.TopCenter).fillMaxWidth().height(64.dp),color=Ink,contentColor=Ivory) {
                                    Row(Modifier.padding(horizontal=16.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                                        FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},color=Color.Transparent,onClick={command("back","")}){
                                            Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}
                                        }
                                        Text(screen.title.ifBlank{"Lampa"},Modifier.weight(1f),fontSize=22.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                                        LampMark(Modifier.size(40.dp))
                                    }
                                }
                                offlinePlayer -> if(screen.onlineMode=="offline-native")NativePlayer(screen,::command,::activate) else Unit
                                player -> NativePlayer(screen,::command,::activate)
                                screen.route=="input" -> NativeInput(screen,::command)
                                screen.route=="error" -> RecoveryPage(screen,::command)
                                else -> if(contentScreen.route!="menu"){
                                    CompositionLocalProvider(LocalCinemaInteractive provides !drawerOpen,LocalCinemaNavPosition provides navPosition){
                                        screenStates.SaveableStateProvider(contentScreen.route+":"+contentScreen.scope){
                                            ScreenEntrance(contentScreen.route,contentScreen.scope){CinemaScreen(contentScreen, ::activate, ::command)}
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if(!starting && drawerOpen) key(screen.scope){
                        SectionsDrawer(screen,::activate,::command){}
                    }
                    AnimatedVisibility(starting, enter = fadeIn(tween(120)), exit = fadeOut(tween(180))) { Startup() }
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

    private fun beginBridgeRequest():Long {
        val ticket=++bridgeTicket
        bridgeDeadline=android.os.SystemClock.elapsedRealtime()+12000L
        bridgeWatchdog?.cancel()
        bridgeWatchdog=lifecycleScope.launch {
            delay(12000L)
            if(ticket==bridgeTicket&&bridgeDeadline!=0L&&!isFinishing) {
                // Never retry a possibly executed non-idempotent command.
                // A renderer that did not respond must be explicitly restarted.
                bridgeBlocked=true
                generation++;bridgeTicket++;bridgeDeadline=0L
                inFlight=false;busy=false;pageInFlight=false
                dispatch.clear();pagePending=null
                releaseMedia()
                screen=Screen(route="error",notice="Ядро Лампы не отвечает. Перезапустите приложение.")
            }
        }
        return ticket
    }

    private fun endBridgeRequest(ticket:Long):Boolean {
        if(ticket!=bridgeTicket||bridgeBlocked)return false
        bridgeWatchdog?.cancel();bridgeWatchdog=null;bridgeDeadline=0L
        return true
    }

    private fun poll(skipSkaz:Boolean=false) {
        val view=web?:return
        if(bridgeBlocked||!trustedOrigin()||inFlight||busy||pageInFlight)return
        val session=skazSession
        if(!skipSkaz&&skazNeedsSync&&session!=null&&android.os.SystemClock.elapsedRealtime()>=skazNextSyncAt){
            val version=skazSessionVersion
            val pageVersion=skazPageVersion
            val stamp=generation
            inFlight=true
            val ticket=beginBridgeRequest()
            // Quote the JSON as data, never interpolate executable text from a server.
            val payload=JSONObject.quote(session.toString())
            view.evaluateJavascript("(function(){try{return typeof window.__capsuleSetSkazApproval==='function' && window.__capsuleSetSkazApproval(JSON.parse("+payload+"))===true}catch(e){return false}})()"){result->
                if(view!==web||stamp!=generation||isFinishing||!endBridgeRequest(ticket))return@evaluateJavascript
                inFlight=false
                if(version==skazSessionVersion&&pageVersion==skazPageVersion&&result=="true"){
                    skazNeedsSync=false
                    skazApplied=session.optString("email").isNotBlank()
                    skazSyncStatus=""
                }else {
                    skazNextSyncAt=android.os.SystemClock.elapsedRealtime()+2500L
                    if(version==skazSessionVersion&&pageVersion==skazPageVersion&&session.optString("email").isNotBlank())skazSyncStatus="[SYNC: MODULE] Online не подтвердил получение аккаунта"
                }
                poll(true)
            }
            return
        }
        inFlight=true
        val ticket=beginBridgeRequest()
        val stamp=generation
        val force=forceFrame
        forceFrame=false
        view.evaluateJavascript("(function(){try{return (window.CinemaNative && window.CinemaNative.version===1) ? window.CinemaNative.readFrame("+force+") : null}catch(e){return {ready:!!window.show_app,route:'error'}}})()"){raw->
            if(ticket!=bridgeTicket||bridgeBlocked)return@evaluateJavascript
            lifecycleScope.launch {
                var verified=false
                try{
                    if(stamp!=generation||view!==web||!trustedOrigin()||isFinishing){forceFrame=true;return@launch}
                    if(raw.isNullOrBlank()||raw=="null"){
                        verified=!force&&screen.ready
                        if(force&&!verified)forceFrame=true
                        if(!screen.ready&&android.os.SystemClock.elapsedRealtime()-lastGoodFrame>20000L&&screen.route!="error"){
                            screen=Screen(route="error",notice="Не удалось запустить кинотеку. Попробуйте перезапустить приложение.")
                        }
                        return@launch
                    }
                    val next=withContext(Dispatchers.Default){runCatching{parseScreen(raw)}.getOrNull()}
                    if(stamp!=generation||view!==web||!trustedOrigin()||isFinishing){forceFrame=true;return@launch}
                    if(next==null){forceFrame=true;if(android.os.SystemClock.elapsedRealtime()-lastGoodFrame>20000L)screen=Screen(route="error",notice="Не удалось прочитать данные экрана");return@launch}
                    lastGoodFrame=android.os.SystemClock.elapsedRealtime()
                    if(next.route=="pending"&&screen.ready&&screen.route!="pending"){
                        val now=android.os.SystemClock.elapsedRealtime()
                        if(loadingSince==0L)loadingSince=now
                        if(!next.detailPending&&now-loadingSince<120L){forceFrame=true;return@launch}
                    }else loadingSince=0L
                    // The bridge already scopes HTML to the active controller. Do not wait for a duplicate frame.
                    if(screen!=next)screen=next
                    syncMedia(next)
                    verified=true
                }finally{
                    if(endBridgeRequest(ticket)){
                        inFlight=false
                        if(!busy&&view===web&&!isFinishing&&verified)drainCommands()
                    }
                }
            }
        }
    }

    private fun send(script:String, kind:String="action"){
        if(bridgeBlocked||!trustedOrigin()||isFinishing)return
        val guard="window.CinemaNative && window.CinemaNative.matchesScope("+JSONObject.quote(screen.route)+","+JSONObject.quote(screen.scope)+","+screen.offlineRevision+")"
        dispatch.offer(CinemaDispatch.Request(commandScope(),kind,"(function(){if(!("+guard+"))return false;return ("+script+")})()"))
        drainCommands()
    }

    private fun drainCommands(){
        val view=web?:return
        if(bridgeBlocked||!trustedOrigin()||isFinishing||busy||inFlight||pageInFlight)return
        if(forceFrame){poll();return}
        val request=dispatch.take(commandScope())
        if(request==null){flushPage();return}
        val stamp=++generation
        busy=true
        val ticket=beginBridgeRequest()
        view.evaluateJavascript(request.script){raw->
            if(view!==web||stamp!=generation||isFinishing||!endBridgeRequest(ticket))return@evaluateJavascript
            busy=false
            if(request.kind=="back"&&raw=="\"exit\""){dispatch.clear();finish();return@evaluateJavascript}
            forceFrame=true
            poll()
        }
    }

    private fun activate(id: String, longPress: Boolean = false) {
        if (!id.matches(Regex("[0-9]{1,14}"))) return
        send("window.CinemaNative && window.CinemaNative.activate(" + JSONObject.quote(id) + "," + longPress + ")")
    }

    private fun flushPage(){
        val request=pagePending?:return
        val view=web?:return
        if(bridgeBlocked||!trustedOrigin()||busy||inFlight||pageInFlight||dispatch.hasPending())return
        pagePending=null
        if(screen.route !in setOf("home","catalog")||request.scope!=screen.scope||!screen.canLoadMore)return
        if(request.target==0&&(request.revision!=screen.pageRevision||screen.loading))return
        if(request.target>0&&(screen.route!="home"||screen.pageError||screen.rows.size>=request.target))return
        pageInFlight=true
        val ticket=beginBridgeRequest()
        val stamp=generation
        val value=if(request.target>0)request.target.toString() else ""
        view.evaluateJavascript("window.CinemaNative && window.CinemaNative.command(\"nextpage\","+JSONObject.quote(value)+")"){
            if(stamp!=generation||view!==web||isFinishing||!endBridgeRequest(ticket))return@evaluateJavascript
            pageInFlight=false
            forceFrame=true;poll()
        }
    }

    private fun command(name: String, value: String = "") {
        if (name !in setOf("home","menu","search","settings","services","collection","plugins","genre","card_bookmark","card_play","query","back","playpause","skipback","skipforward","seek","playeroptions","nextpage","inputSubmit","inputCancel","inputLinks","reload","refresh","menuclose","menu_settings","cancel_online","close_player","offline_previous","offline_next","offline_fit","offline_speed","offline_auto","player_episode","player_previous","player_next","player_speed","player_fit","player_volume","player_auto","player_retry","media_play","media_pause") || value.length > (if(name=="inputSubmit")4096 else 256)) return
        if(name=="reload"){
            if(bridgeBlocked){recreate();return}
            if(trustedOrigin()){
                releaseMedia();generation++;bridgeTicket++;bridgeWatchdog?.cancel();bridgeWatchdog=null;bridgeDeadline=0L
                forceFrame=true;dispatch.clear();pagePending=null;pageInFlight=false;busy=false;inFlight=false
                loadingSince=0L;lastGoodFrame=android.os.SystemClock.elapsedRealtime();screen=Screen();Artwork.clearSession();web?.reload()
            };return
        }
        if(bridgeBlocked)return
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
        if (name == "back") { onBackPressed(); return }
        send("window.CinemaNative && window.CinemaNative.command(" + JSONObject.quote(name) + "," + JSONObject.quote(value) + ")",if(name in setOf("close_player","cancel_online","inputCancel","menuclose"))"back" else name)
    }

    @Deprecated("Existing Lampa back-stack integration")
    override fun onBackPressed() {
        if(screen.route=="offline_player"){send("window.CinemaNative && window.CinemaNative.command(\"back\",\"\")","back");return}
        if(screen.route=="player"){command("close_player");return}
        if(screen.route=="detail"&&screen.onlineMode=="film"){command("cancel_online");return}
        if(screen.route=="input"){command("inputCancel","");return}
        if(screen.route=="surface"&&screen.widget){send("window.CinemaNative && window.CinemaNative.command(\"back\",\"\")","back");return}
        if(screen.route=="menu"){command("menuclose");return}
        if(screen.scope=="language")return
        if(screen.route=="error"){finish();return}
        if(web==null||!trustedOrigin()||!screen.ready){super.onBackPressed();return}
        pagePending=null
        send("(function(){var l=window.Lampa;if(!window.appready||!l)return 'exit';var a=l.Activity.active(),c=l.Controller.enabled().name;if(a&&a.component==='main'&&c==='content')return 'exit';l.Controller.back();return 'handled';})()","back")
    }

    private suspend fun proxyArtwork(url:String):ByteArray?=artworkBridgePermits.withPermit { withContext(Dispatchers.Main){
        val view=web?:return@withContext null
        if(!trustedOrigin())return@withContext null
        suspend fun evaluate(script:String):String?=suspendCancellableCoroutine{continuation->
            if(bridgeBlocked||view!==web||!trustedOrigin()){continuation.resume(null);return@suspendCancellableCoroutine}
            view.evaluateJavascript(script){raw->if(continuation.isActive)continuation.resume(raw)}
        }
        withTimeoutOrNull(8500L){
            val raw=evaluate("window.CinemaNative && window.CinemaNative.artStart("+JSONObject.quote(url)+")")
            val id=raw?.trim('"')?.takeIf{it.matches(Regex("[0-9]{1,14}"))}?:return@withTimeoutOrNull null
            repeat(26){
                delay(260)
                val frame=evaluate("window.CinemaNative && window.CinemaNative.artRead("+JSONObject.quote(id)+")")?:return@withTimeoutOrNull null
                if(frame.length>1_900_000)return@withTimeoutOrNull null
                val data=withContext(Dispatchers.Default){runCatching{JSONObject(frame)}.getOrNull()}?:return@withTimeoutOrNull null
                if(data.optBoolean("done")){
                    val encoded=data.optString("data")
                    return@withTimeoutOrNull if(encoded.length in 1..1800000)withContext(Dispatchers.Default){runCatching{android.util.Base64.decode(encoded,android.util.Base64.DEFAULT)}.getOrNull()}else null
                }
            }
            null
        }
    }}

    private fun syncMedia(s:Screen){
        if(s.route!="player"||s.notice.isNotBlank()){releaseMedia();return}
        val now=android.os.SystemClock.elapsedRealtime()
        if(s.paused){if(pausedSince==0L)pausedSince=now;if(now-pausedSince>120000L){releaseMedia();return}}else pausedSince=0L
        if(!mediaActive&&!s.paused&&!s.loading&&now>=mediaRetryAfter&&lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)){
            mediaActive=CinemaMediaService.begin(this,s)
            if(!mediaActive)mediaRetryAfter=now+30000L
        }else if(mediaActive)CinemaMediaService.update(this,s)
    }
    private fun releaseMedia(){
        pausedSince=0L
        if(mediaActive){mediaActive=false;CinemaMediaService.end(this)}
    }
    internal fun mediaServiceFailed(){
        releaseMedia();mediaRetryAfter=android.os.SystemClock.elapsedRealtime()+30000L
        if(!lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED))mediaCommand("media_pause")
    }
    internal fun mediaCommand(name:String,value:String=""){
        if(screen.route!="player"||!trustedOrigin()||isFinishing)return
        command(name,value)
    }
    override fun onEngineRendererLost(){
        bridgeWatchdog?.cancel();bridgeTicket++;generation++;bridgeDeadline=0L;bridgeBlocked=true
        web=null;inFlight=false;busy=false;pageInFlight=false;pagePending=null;dispatch.clear()
        releaseMedia()
        screen=Screen(route="error",notice="Процесс ядра завершился. Перезапустите приложение.")
    }
    override fun onResume(){
        super.onResume()
        backgroundPoll?.cancel();backgroundPoll=null
        forceFrame=true
    }
    override fun onPause(){
        // Continue the existing WebView stream, not a second decoder. Start foreground ownership
        // while visible; never attempt to start a media service from a stopped Activity.
        if(mediaActive){
            backgroundPoll?.cancel()
            backgroundPoll=lifecycleScope.launch{
                while(mediaActive&&!isFinishing){
                    delay(800)
                    if(!lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED))poll()
                }
            }
        }else if(trustedOrigin()&&screen.route=="player"){
            web?.evaluateJavascript("(function(){try{var p=window.Lampa;if(p&&p.Player.opened()){p.PlayerVideo.pause();}}catch(e){}})()",null)
        }
        super.onPause()
    }
    override fun onDestroy() { skazReadJob?.cancel();skazSession=null;skazSessionVersion++;bridgeWatchdog?.cancel();bridgeTicket++;backgroundPoll?.cancel();releaseMedia();generation++;dispatch.clear();web=null;Artwork.proxy=null;super.onDestroy() }
}
