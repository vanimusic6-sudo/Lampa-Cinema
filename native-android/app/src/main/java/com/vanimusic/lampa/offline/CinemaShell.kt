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
    val navigation=s.route in setOf("home","catalog","search")||(s.route=="settings"&&s.settingsRoot)
    BoxWithConstraints(Modifier.fillMaxSize().background(Ink).semantics{contentDescription="Cinema screen: "+s.route}){
        val layout=CinemaLayout.from(maxWidth.value,maxHeight.value,tv)
        val overlay=navigation&&!layout.wide&&s.route=="home"
        Row(Modifier.fillMaxSize()){
            if(layout.wide&&navigation)NavigationRailContent(s,layout,cmd)
            Box(Modifier.weight(1f).fillMaxHeight()){
                Column(Modifier.fillMaxSize()){
                    if(!overlay&&s.route !in setOf("detail","pending","online"))Header(s,layout.wide,cmd,act)
                    Box(Modifier.weight(1f).fillMaxWidth()){
                        CinemaPageContent(s,layout,interactive,act,cmd,overlay)
                    }
                    if(!overlay&&!layout.wide&&navigation)BottomNavigation(s,mobileNavigation,cmd)
                }
                if(overlay){
                    Box(Modifier.align(Alignment.TopCenter).fillMaxWidth()){
                        Box(Modifier.fillMaxWidth().height((layout.headerHeight+30).dp).drawBehind{
                            drawRect(Brush.verticalGradient(0f to Ink,.50f to Ink.copy(alpha=.92f),1f to Color.Transparent))
                        })
                        Header(s,false,cmd,act)
                    }
                    Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth()){BottomNavigation(s,mobileNavigation,cmd)}
                }
            }
        }
    }
}
@Composable private fun CinemaPageContent(s:Screen,layout:CinemaLayout,interactive:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit,overlay:Boolean){
    val wide=layout.wide
    when(s.route){
        "settings","menu","choice"->OptionsPage(s,wide,act,cmd)
        "extensions"->ExtensionsPage(s,wide,act)
        "online"->CapsuleOnlinePage(s,wide,act){cmd("back","")}
        "dialog"->DialogPage(s,wide,act)
        "search"->SearchPage(s,wide,act,cmd)
        "detail"->Box(Modifier.fillMaxSize()){
            CompositionLocalProvider(LocalCinemaInteractive provides (interactive&&s.onlineMode!="film")){DetailPage(s,wide,act,{cmd("back","")})}
            if(s.onlineMode=="film"&&s.loading)FilmResolveOverlay(s,cmd)
        }
        "pending"->PendingPage(s,cmd)
        else->Catalogue(s,wide,act,{cmd("nextpage","")},prefetch={cmd("nextpage",it.toString())},topInset=if(overlay)(layout.headerHeight+8).dp else 0.dp,bottomInset=if(overlay)(layout.bottomHeight+20).dp else 0.dp,openMenu={cmd("menu","")},reload={cmd("refresh","")})
    }
}
@Composable private fun FilmResolveOverlay(s:Screen,cmd:(String,String)->Unit){
    Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.82f)),contentAlignment=Alignment.Center){
        Column(horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(14.dp)){
            CircularProgressIndicator(progress={ (s.position/100.0).toFloat().coerceIn(0f,1f) },modifier=Modifier.size(60.dp),color=if(s.position<35)Color(0xffe35a59) else if(s.position<75)Accent else Color(0xff56c995),trackColor=Hairline,strokeWidth=4.dp)
            Text("Подбираем видео",color=Ivory,fontWeight=FontWeight.SemiBold)
            TextButton(onClick={cmd("cancel_online","")}){Text("Отмена",color=Accent)}
        }
    }
}
