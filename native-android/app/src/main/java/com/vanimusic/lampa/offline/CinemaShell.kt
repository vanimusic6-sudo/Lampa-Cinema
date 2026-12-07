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
import androidx.compose.ui.draw.blur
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

@Composable internal fun ScreenEntrance(route:String,scope:String,content:@Composable ()->Unit){
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    val progress=remember(route,scope,motion,tv){Animatable(if(tv||!motion||route=="pending"||route=="home")1f else 0f)}
    LaunchedEffect(route,scope,tv,motion){
        if(motion)progress.animateTo(1f,tween(if(tv)90 else 180,easing=FastOutSlowInEasing)) else progress.snapTo(1f)
    }
    Box(Modifier.fillMaxSize().graphicsLayer{
        val p=progress.value
        alpha=.96f+.04f*p
        if(!tv)translationY=(1f-p)*3.dp.toPx()
    }){content()}
}

@Composable internal fun CinemaScreen(s:Screen,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val interactive=LocalCinemaInteractive.current
    val tv=LocalCinemaTv.current
    val navigation=s.route in setOf("home","catalog","search","extensions")||(s.route=="settings"&&s.settingsRoot)
    BoxWithConstraints(Modifier.fillMaxSize().background(s.ui.canvasColor()).semantics{contentDescription="Cinema screen: "+s.route}){
        val layout=CinemaLayout.from(maxWidth.value,maxHeight.value,tv)
        val overlay=!layout.wide&&s.route in setOf("home","catalog")
        val backgroundFilm=remember(s.rows){s.rows.asSequence().flatMap{it.cards.asSequence()}.firstOrNull{it.backdrop.isNotBlank()||it.poster.isNotBlank()}}
        if(s.ui.background&&!s.ui.black&&!s.ui.light&&s.route in setOf("home","catalog","search")){
            val url=backgroundFilm?.let{if(s.ui.backgroundType=="poster")it.poster.ifBlank{it.backdrop} else it.backdrop.ifBlank{it.poster}}.orEmpty()
            if(url.isNotBlank()){
                Art(url,Modifier.matchParentSize().then(if(s.ui.backgroundType=="poster")Modifier else Modifier.blur(if(s.ui.backgroundType=="complex")32.dp else 18.dp)))
                Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Ink.copy(alpha=.92f),Ink.copy(alpha=if(s.ui.backgroundType=="poster").92f else .83f),Ink))))
            }
        }
        Row(Modifier.fillMaxSize()){
            if(layout.wide&&(navigation||(s.ui.menuAlways&&tv&&s.route in setOf("settings","extensions","choice")))){
                com.example.ui.components.CinemaSideNavRail(s.geminiTab(),{geminiNavigate(it,cmd)})
            }
            Box(Modifier.weight(1f).fillMaxHeight()){
                Column(Modifier.fillMaxSize()){
                    if(s.route !in setOf("detail","pending","online"))Header(s,layout.wide,cmd,act)
                    Box(Modifier.weight(1f).fillMaxWidth()){
                        CinemaPageContent(s,layout,interactive,act,cmd,overlay)
                    }
                    if(!overlay&&!layout.wide&&navigation)com.example.ui.components.FloatingGlassBottomBar(s.geminiTab(),{geminiNavigate(it,cmd)})
                }
                if(overlay){
                    Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth()){
                        Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,s.ui.canvasColor().copy(alpha=.42f),s.ui.canvasColor().copy(alpha=.85f)))))
                        com.example.ui.components.FloatingGlassBottomBar(s.geminiTab(),{geminiNavigate(it,cmd)})
                    }
                }
            }
        }
    }
}
@Composable private fun CinemaPageContent(s:Screen,layout:CinemaLayout,interactive:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit,overlay:Boolean){
    val wide=layout.wide
    when(s.route){
        "settings"->if(s.destination=="services"&&s.settingsRoot)GeminiServices(s,wide,act) else OptionsPage(s,wide,act,cmd)
        "menu","choice"->OptionsPage(s,wide,act,cmd)
        "extensions"->ExtensionsPage(s,wide,act)
        "online"->CapsuleOnlinePage(s,wide,act){cmd("back","")}
        "dialog"->DialogPage(s,wide,act)
        "search"->SearchPage(s,wide,act,cmd)
        "detail"->Box(Modifier.fillMaxSize()){
            CompositionLocalProvider(LocalCinemaInteractive provides (interactive&&s.onlineMode!="film")){GeminiDetail(s,wide,act,cmd)}
            if(s.onlineMode=="film"&&s.loading)FilmResolveOverlay(s,cmd)
        }
        "pending"->PendingPage(s,cmd)
        else->Catalogue(s,wide,act,{cmd("nextpage","")},prefetch={cmd("nextpage",it.toString())},topInset=0.dp,bottomInset=if(overlay)94.dp else 16.dp,openMenu={cmd("menu","")},reload={cmd("refresh","")},navigate=cmd)
    }
}
@Composable private fun FilmResolveOverlay(s:Screen,cmd:(String,String)->Unit){
    Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.78f)),contentAlignment=Alignment.Center){
        Surface(Modifier.padding(24.dp).widthIn(max=320.dp),shape=RoundedCornerShape(30.dp),color=Panel,contentColor=Ivory){
            Column(Modifier.padding(24.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(14.dp)){
                CinemaProgress(s.position.toFloat(),Modifier.size(92.dp),showPercent=true)
                Text("Подбираем видео",color=Ivory,fontSize=20.sp,fontWeight=FontWeight.SemiBold)
                Text(s.title, color=Quiet,fontSize=13.sp,maxLines=2,overflow=TextOverflow.Ellipsis,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
                CinemaButton("Отмена","close",Modifier.fillMaxWidth(),primary=false,onClick={cmd("cancel_online","")})
            }
        }
    }
}
