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

@Composable internal fun CinemaScreen(s:Screen,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val interactive=LocalCinemaInteractive.current
    val nav=s.route in setOf("home","catalog","search")
    BoxWithConstraints(Modifier.fillMaxSize().background(Ink).semantics{contentDescription="Cinema screen: "+s.route}){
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
