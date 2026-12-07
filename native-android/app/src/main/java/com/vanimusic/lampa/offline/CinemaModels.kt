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

internal val Ink = Color(0xff141210)
internal val Panel = Color(0xff211e1b)
internal val Raised = Color(0xff2e2925)
internal val Ivory = Color(0xfff5eee5)
internal val Quiet = Color(0xffbcb0a5)
internal val Accent = Color(0xffe7b98e)
internal val Hairline = Color(0xff403730)
// Device capabilities, not orientation, select the motion profile.
internal val LocalCinemaTv=staticCompositionLocalOf{false}
internal object CinemaGeometry {
    val poster = 18.dp
    val control = 18.dp
    val sheet = 28.dp
    val posterGap = 12.dp
    val sectionGap = 18.dp
    val focus = 2.dp
}
internal val CinemaTypography = androidx.compose.material3.Typography(
    headlineLarge=androidx.compose.ui.text.TextStyle(fontSize=32.sp,lineHeight=36.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.9).sp),
    titleLarge=androidx.compose.ui.text.TextStyle(fontSize=24.sp,lineHeight=29.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.5).sp),
    titleMedium=androidx.compose.ui.text.TextStyle(fontSize=16.sp,lineHeight=22.sp,fontWeight=FontWeight.Medium),
    bodyMedium=androidx.compose.ui.text.TextStyle(fontSize=14.sp,lineHeight=20.sp),
    labelLarge=androidx.compose.ui.text.TextStyle(fontSize=14.sp,lineHeight=18.sp,fontWeight=FontWeight.SemiBold)
)
internal val LocalCinemaInteractive=staticCompositionLocalOf{true}
internal data class UiPrefs(val animation:Boolean=true,val advanced:Boolean=true,val size:String="normal",val poster:Boolean=true,val cover:Boolean=true,val reactions:Boolean=true,val background:Boolean=true,val backgroundType:String="simple",val black:Boolean=false,val glass:Boolean=true,val glassOpacity:String="easy",val mask:Boolean=true,val menuAlways:Boolean=false,val light:Boolean=false,val cardStyle:String="new")
internal val LocalUiPrefs=staticCompositionLocalOf{UiPrefs()}

internal data class Action(val id:String,val title:String,val value:String,val description:String,val kind:String,val selected:Boolean,val icon:String="",val glyph:String="",val settingKey:String="")
internal data class Film(val id:String,val title:String,val meta:String,val poster:String,val backdrop:String,val description:String,val rating:String,val shape:String="poster",val disabled:Boolean=false,val progress:Float=-1f,val resumeLabel:String="",val bookmarked:Boolean=false,val canBookmark:Boolean=false)
internal data class Rail(val id:String,val title:String,val cards:List<Film>,val actions:List<Action>,val media:String="")
internal data class OnlineItem(val id:String,val title:String,val value:String,val description:String,val kind:String,val selected:Boolean,val disabled:Boolean,val art:String,val progress:Float)
internal data class Screen(
    val ready:Boolean=false,val route:String="pending",val title:String="Lampa",
    val rows:List<Rail> = emptyList(),val actions:List<Action> = emptyList(),
    val description:String="",val poster:String="",val backdrop:String="",val meta:String="",val notice:String="",
    val position:Double=0.0,val duration:Double=0.0,val paused:Boolean=true,val scope:String="",val query:String="",val headerActions:List<Action> = emptyList(),val canLoadMore:Boolean=false,val secret:Boolean=false,val loading:Boolean=false,val pageError:Boolean=false,val extraActions:List<Action> = emptyList(),val rating:String="",val tagline:String="",val settingsRoot:Boolean=false,val offline:Boolean=false,val pageRevision:Int=0,val customStore:Boolean=false,val widget:Boolean=false,val detailPending:Boolean=false,val tmdbProxy:Boolean=false,val ui:UiPrefs=UiPrefs(),val onlineMode:String="",val onlineControls:List<OnlineItem> = emptyList(),val onlineSeasons:List<OnlineItem> = emptyList(),val onlineEntries:List<OnlineItem> = emptyList(),val offlinePrevious:Boolean=false,val offlineNext:Boolean=false,val offlineRevision:Int=0,val playbackSpeed:Double=1.0,val playbackVolume:Double=1.0,val playbackFit:String="default",val playbackAuto:Boolean=false,val buffered:Double=0.0,val destination:String="",val collectionSection:String="",val downloadsAvailable:Boolean=false
)
internal val token = Regex("[0-9]{1,14}")
internal val artRule = Regex("https://image\\.tmdb\\.org/t/p/w(200|300|342|500|780)/[A-Za-z0-9_-]+\\.(jpg|jpeg|png|webp)", RegexOption.IGNORE_CASE)
internal val cubArtRule=Regex("https://(?:(?:img|image|images|cdn|tmdb)\\.)?(?:cub\\.best|cub\\.black|durex\\.monster|cubnotrip\\.top)/[A-Za-z0-9_./-]+\\.(jpg|jpeg|png|webp)",RegexOption.IGNORE_CASE)
internal val webArtRule=Regex("webart:[0-9]{1,14}")
internal fun directArt(value:String)=artRule.matches(value)||(cubArtRule.matches(value)&&!value.contains(".."))
internal fun art(value:String) = value.takeIf { directArt(it)||webArtRule.matches(it) }.orEmpty()
internal fun JSONArray?.objects(max:Int):List<JSONObject> = if(this==null) emptyList() else (0 until minOf(length(),max)).mapNotNull { optJSONObject(it) }
internal fun parseActions(a:JSONArray?) = a.objects(500).mapNotNull {
    val id=it.optString("id")
    if(!token.matches(id)) null else Action(id,it.optString("title").take(300),it.optString("value").take(300),it.optString("description").take(400),it.optString("kind").take(64),it.optBoolean("selected"),art(it.optString("icon")),it.optString("glyph").take(32),it.optString("settingKey").take(100))
}.distinctBy { it.id }
internal fun parseOnline(a:JSONArray?,limit:Int):List<OnlineItem> = a.objects(limit).mapNotNull { o ->
    val id=o.optString("id")
    if(!token.matches(id))null else OnlineItem(id,o.optString("title").take(300),o.optString("value").take(120),o.optString("description").take(1000),o.optString("kind").take(32),o.optBoolean("selected"),o.optBoolean("disabled"),art(o.optString("art")),o.optDouble("progress",-1.0).takeIf{it.isFinite()&&it in 0.0..100.0}?.toFloat()?:-1f)
}.distinctBy{it.id}
internal fun parseScreen(raw:String?):Screen {
    require(!raw.isNullOrBlank() && raw != "null" && raw.length <= 8_000_000) { "Invalid snapshot" }
    val o=JSONObject(raw)
    val route=o.optString("route").takeIf { it in setOf("home","catalog","detail","search","settings","menu","player","choice","dialog","surface","pending","input","error","extensions","online","offline_player") } ?: "pending"
    val rows=o.optJSONArray("rows").objects(400).mapNotNull { r ->
        val id=r.optString("id")
        if(!token.matches(id)) null else Rail(id,r.optString("title").take(250),
            r.optJSONArray("cards").objects(1800).mapNotNull { c ->
                val cid=c.optString("id")
                if(!token.matches(cid)) null else Film(cid,c.optString("title").take(400),c.optString("meta").take(80),art(c.optString("poster")),art(c.optString("backdrop")),c.optString("description").take(1200),c.optString("rating").take(8),c.optString("shape").take(16),c.optBoolean("disabled"),c.optDouble("progress",-1.0).takeIf{it.isFinite()&&it in 0.0..100.0}?.toFloat()?:-1f,c.optString("resumeLabel").take(100),c.optBoolean("bookmarked"),c.optBoolean("canBookmark"))
            }.distinctBy { it.id },parseActions(r.optJSONArray("actions")),r.optString("media").take(20))
    }.distinctBy { it.id }
    return Screen(o.optBoolean("ready"),route,o.optString("title").take(400),rows,parseActions(o.optJSONArray("actions")),
        o.optString("description").take(4000),art(o.optString("poster")),art(o.optString("backdrop")),o.optString("meta").take(300),o.optString("notice").take(300),o.optDouble("position",0.0).takeIf{it.isFinite()}?:0.0,o.optDouble("duration",0.0).takeIf{it.isFinite()}?:0.0,o.optBoolean("paused",true),o.optString("scope").take(128),o.optString("query").take(if(route=="input")4096 else 256),parseActions(o.optJSONArray("headerActions")),o.optBoolean("canLoadMore"),o.optBoolean("secret"),o.optBoolean("loading"),o.optBoolean("pageError"),parseActions(o.optJSONArray("extraActions")),o.optString("rating").take(8),o.optString("tagline").take(250),o.optBoolean("settingsRoot"),o.optBoolean("offline"),o.optInt("pageRevision"),o.optBoolean("customStore"),o.optBoolean("widget"),o.optBoolean("detailPending"),o.optBoolean("tmdbProxy"),o.optJSONObject("ui")?.let{UiPrefs(it.optBoolean("animation",true),it.optBoolean("advanced",true),it.optString("size","normal").takeIf{v->v in setOf("small","normal","bigger") }?:"normal",it.optBoolean("poster",true),it.optBoolean("cover",true),it.optBoolean("reactions",true),it.optBoolean("background",true),it.optString("backgroundType","simple").takeIf{v->v in setOf("simple","complex","poster")}?:"simple",it.optBoolean("black",false),it.optBoolean("glass",true),it.optString("glassOpacity","easy").takeIf{v->v in setOf("easy","medium","blacked")}?:"easy",it.optBoolean("mask",true),it.optBoolean("menuAlways",false),it.optBoolean("light",false),it.optString("cardStyle","new").takeIf{v->v in setOf("old","new")}?: "new")}?:UiPrefs(),o.optString("onlineMode").take(16),parseOnline(o.optJSONArray("onlineControls"),100),parseOnline(o.optJSONArray("onlineSeasons"),80),parseOnline(o.optJSONArray("onlineEntries"),500),o.optBoolean("offlinePrevious"),o.optBoolean("offlineNext"),o.optInt("offlineRevision"),o.optDouble("playbackSpeed",1.0).takeIf{it.isFinite()&&it in .25..4.0}?:1.0,o.optDouble("playbackVolume",1.0).takeIf{it.isFinite()&&it in 0.0..1.0}?:1.0,o.optString("playbackFit","default").take(16),o.optBoolean("playbackAuto"),o.optDouble("buffered",0.0).takeIf{it.isFinite()&&it>=0}?:0.0,o.optString("destination").takeIf{it in setOf("home","collection","plugins","search","settings","services","menu")}.orEmpty(),o.optString("collectionSection").takeIf{it in setOf("favorite","history","subscribes","mytorrents")}.orEmpty(),o.optBoolean("downloadsAvailable"))
}

internal fun UiPrefs.surfaceOpacity():Float=if(!glass||black)1f else when(glassOpacity){"blacked"->.94f;"medium"->.83f;else->.70f}
internal fun UiPrefs.canvasColor():Color=if(black)Color.Black else Ink
