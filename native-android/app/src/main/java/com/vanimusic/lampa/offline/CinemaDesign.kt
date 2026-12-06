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
import androidx.compose.ui.focus.focusProperties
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

@OptIn(ExperimentalFoundationApi::class)
@Composable internal fun FocusTile(
    modifier:Modifier=Modifier, shape:RoundedCornerShape=RoundedCornerShape(CinemaGeometry.control),
    color:Color=Panel,onClick:()->Unit,onLong:(()->Unit)?=null,enabled:Boolean=true, content:@Composable ()->Unit
){
    var focused by remember { mutableStateOf(false) }
    val interactive=LocalCinemaInteractive.current&&enabled
    val interaction=remember{MutableInteractionSource()}
    val pressed by interaction.collectIsPressedAsState()
    val tv=LocalCinemaTv.current
    val prefs=LocalUiPrefs.current
    val motion=prefs.animation&&!prefs.light
    val scale by animateFloatAsState(if(tv||!motion||!interactive)1f else if(pressed).96f else 1f,
        spring(dampingRatio=.86f,stiffness=Spring.StiffnessMedium),label="tileMotion")
    val ring by animateColorAsState(if(focused&&interactive)Ivory else Color.Transparent,tween(if(!motion)0 else if(tv)90 else 170),label="focusRing")
    val fill=when { !enabled&&color!=Color.Transparent -> color.copy(alpha=.45f); focused&&interactive&&color==Color.Transparent -> Ivory.copy(alpha=.09f); focused&&interactive&&color!=Ivory&&color!=Accent -> androidx.compose.ui.graphics.lerp(color,Raised,.35f); else -> color }
    Box(modifier.then(if(tv)Modifier else Modifier.graphicsLayer{scaleX=scale;scaleY=scale})
        .clip(shape).background(if(fill==Panel||fill==Raised)(if(prefs.black)Color(0xff181818) else fill).copy(alpha=prefs.surfaceOpacity()) else fill).drawBehind{if(pressed&&interactive)drawRect(if(color==Ivory)Ink.copy(alpha=.08f) else Ivory.copy(alpha=.06f))}
        .then(if(tv&&prefs.mask&&!focused&&interactive)Modifier.graphicsLayer{alpha=.92f} else Modifier)
        .focusProperties { canFocus=interactive }
        .onFocusChanged { focused=it.isFocused }
        .border(if(tv)CinemaGeometry.focus else 1.dp,ring,shape)
        .combinedClickable(enabled=interactive,interactionSource=interaction,indication=null,onClick=onClick,onLongClick=onLong),
        contentAlignment=Alignment.Center) { content() }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable internal fun CinemaSheet(dismiss:()->Unit,content:@Composable ()->Unit){
    if(LocalCinemaTv.current){
        androidx.compose.ui.window.Dialog(onDismissRequest=dismiss){
            Surface(shape=RoundedCornerShape(CinemaGeometry.sheet),color=Panel,contentColor=Ivory){content()}
        }
    }else{
        ModalBottomSheet(onDismissRequest=dismiss,containerColor=Panel,contentColor=Ivory,shape=RoundedCornerShape(topStart=CinemaGeometry.sheet,topEnd=CinemaGeometry.sheet),
            dragHandle={Box(Modifier.padding(vertical=12.dp).size(36.dp,4.dp).background(Quiet.copy(alpha=.5f),RoundedCornerShape(2.dp)))}){content()}
    }
}
@Composable internal fun CinemaHeading(title:String,subtitle:String="",modifier:Modifier=Modifier){
    Column(modifier,verticalArrangement=Arrangement.spacedBy(4.dp)){
        Text(title,color=Ivory,fontSize=22.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.5).sp,maxLines=3,overflow=TextOverflow.Ellipsis)
        if(subtitle.isNotBlank())Text(subtitle,color=Quiet,fontSize=13.sp,lineHeight=18.sp)
    }
}
@Composable internal fun CinemaButton(title:String,glyph:String,modifier:Modifier=Modifier,primary:Boolean=true,enabled:Boolean=true,onClick:()->Unit){
    val ink=if(primary)Ink else Ivory
    FocusTile(modifier.heightIn(min=48.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(primary)Ivory else Raised,enabled=enabled,onClick=onClick){
        Row(Modifier.padding(horizontal=14.dp,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
            if(glyph.isNotBlank()){Glyph(glyph,ink,Modifier.size(20.dp));Spacer(Modifier.width(8.dp))}
            Text(title,color=ink,fontSize=14.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
        }
    }
}
internal fun actionIcon(a:Action):String{
    val value=(a.kind+" "+a.title).lowercase()
    return when{
        a.kind in setOf("play","online")->"play"
        a.kind in setOf("extension_installed","extension_store","extension_add")->"plugin"
        a.kind=="sort"->"sort"
        a.kind=="notification"->"subscribe"
        a.kind in setOf("plugin_header","plugin_widget")->"plugin"
        a.kind in setOf("comment","comment_add","comments")->"comments"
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

@Composable internal fun ActionGlyph(a:Action,tint:Color,modifier:Modifier=Modifier.size(23.dp)){
    val builtin=a.glyph.takeIf{it in setOf("account","display","player","parser","server","database","plugin","shield","settings","channels","home","feed","movie","cartoon","collection","calendar","history","bookmark","download","info","terminal","sort","search")}
    if(a.kind in setOf("play","online","download","trailer","torrent","bookmark","reaction","subscribe","more"))Glyph(if(a.kind=="torrent")"download" else actionIcon(a),tint,modifier)
    else if(builtin!=null)Glyph(builtin,tint,modifier)
    else if(a.icon.isNotBlank())Art(a.icon,modifier,ContentScale.Fit,true,deferPlaceholder=false){Glyph(actionIcon(a),tint,Modifier.fillMaxSize())}
    else Glyph(actionIcon(a),tint,modifier)
}

@Composable internal fun Glyph(name:String,tint:Color=Ivory,modifier:Modifier=Modifier.size(23.dp)){
    Canvas(modifier){
        scale(size.width/24f,size.height/24f,pivot=Offset.Zero){
            fun line(x:Float,y:Float,a:Float,b:Float)=drawLine(tint,Offset(x,y),Offset(a,b),2.3f,cap=StrokeCap.Round)
            val stroke=Stroke(2.3f,cap=StrokeCap.Round,join=androidx.compose.ui.graphics.StrokeJoin.Round)
            when(name){
                "movie"->{drawRoundRect(tint,Offset(3f,8f),Size(18f,12f),androidx.compose.ui.geometry.CornerRadius(3f),style=stroke);line(3f,8f,20f,3f);line(7f,7f,10f,3f);line(14f,5f,17f,1f)}
                "sort"->{line(4f,6f,20f,6f);line(4f,12f,15f,12f);line(4f,18f,10f,18f)}
                "home" -> {drawPath(Path().apply{moveTo(3f,10f);quadraticBezierTo(3f,9f,5f,7.5f);lineTo(10.5f,3.5f);quadraticBezierTo(12f,2.5f,13.5f,3.5f);lineTo(19f,7.5f);quadraticBezierTo(21f,9f,21f,10f);lineTo(21f,19f);quadraticBezierTo(21f,21f,19f,21f);lineTo(15f,21f);lineTo(15f,15f);quadraticBezierTo(15f,13f,13f,13f);lineTo(11f,13f);quadraticBezierTo(9f,13f,9f,15f);lineTo(9f,21f);lineTo(5f,21f);quadraticBezierTo(3f,21f,3f,19f);close()},tint,style=stroke)}
                "search" -> {drawCircle(tint,6.7f,Offset(10.5f,10.5f),style=stroke);line(15.5f,15.5f,21f,21f)}
                "settings" -> {drawCircle(tint,7.5f,Offset(12f,12f),style=stroke);for(i in 0..7){val a=i*Math.PI/4;line(12+7.5f*kotlin.math.cos(a).toFloat(),12+7.5f*kotlin.math.sin(a).toFloat(),12+10f*kotlin.math.cos(a).toFloat(),12+10f*kotlin.math.sin(a).toFloat())};drawCircle(tint,3f,Offset(12f,12f),style=stroke)}
                "feed"->{for(y in listOf(5f,12f,19f)){drawCircle(tint,1.5f,Offset(4f,y));line(9f,y,21f,y)}}
                "calendar"->{drawPath(Path().apply{moveTo(4f,5f);lineTo(20f,5f);lineTo(20f,21f);lineTo(4f,21f);close()},tint,style=stroke);line(4f,10f,20f,10f);line(8f,3f,8f,7f);line(16f,3f,16f,7f);for(x in listOf(8f,12f,16f))drawCircle(tint,1f,Offset(x,15f))}
                "cartoon"->{drawCircle(tint,9f,Offset(12f,12f),style=stroke);drawCircle(tint,1.25f,Offset(8f,10f));drawCircle(tint,1.25f,Offset(16f,10f));drawArc(tint,0f,180f,false,topLeft=Offset(7f,10f),size=Size(10f,7f),style=stroke)}
                "terminal"->{drawPath(Path().apply{moveTo(3f,4f);lineTo(21f,4f);lineTo(21f,20f);lineTo(3f,20f);close()},tint,style=stroke);line(7f,8f,11f,12f);line(11f,12f,7f,16f);line(13f,16f,17f,16f)}
                "back" -> {line(14f,5f,7f,12f);line(7f,12f,14f,19f)}
                "pause"->{drawRoundRect(tint,Offset(5f,4f),Size(5f,16f),androidx.compose.ui.geometry.CornerRadius(2f));drawRoundRect(tint,Offset(14f,4f),Size(5f,16f),androidx.compose.ui.geometry.CornerRadius(2f))}
                "queue"->{line(3f,5f,20f,5f);line(3f,11f,15f,11f);line(3f,17f,12f,17f);drawPath(Path().apply{moveTo(16f,14f);lineTo(21f,18f);lineTo(16f,22f);close()},tint)}
                "subtitles"->{drawRoundRect(tint,Offset(2.5f,5f),Size(19f,14f),androidx.compose.ui.geometry.CornerRadius(3f),style=stroke);line(6f,11f,10f,11f);line(13f,11f,18f,11f);line(6f,15f,12f,15f);line(15f,15f,18f,15f)}
                "audio_track"->{drawPath(Path().apply{moveTo(3f,9f);lineTo(7f,9f);lineTo(12f,5f);lineTo(12f,19f);lineTo(7f,15f);lineTo(3f,15f);close()},tint,style=stroke);drawArc(tint,-55f,110f,false,Offset(10f,6f),Size(10f,12f),style=stroke);drawArc(tint,-48f,96f,false,Offset(8f,2f),Size(15f,20f),style=stroke)}
                "play" -> {drawPath(Path().apply{moveTo(7f,5f);quadraticBezierTo(7f,3f,9f,4f);lineTo(20f,11f);quadraticBezierTo(21.5f,12f,20f,13f);lineTo(9f,20f);quadraticBezierTo(7f,21f,7f,19f);close()},tint)}
                "more" -> {for(x in listOf(5f,12f,19f))drawCircle(tint,1.5f,Offset(x,12f))}
                "download" -> {line(12f,3f,12f,14f);line(7f,10f,12f,15f);line(12f,15f,17f,10f);drawPath(Path().apply{moveTo(4f,15f);lineTo(4f,19f);quadraticBezierTo(4f,21f,6f,21f);lineTo(18f,21f);quadraticBezierTo(20f,21f,20f,19f);lineTo(20f,15f)},tint,style=stroke)}
                "bookmark" -> {drawPath(Path().apply{moveTo(8f,3f);lineTo(16f,3f);quadraticBezierTo(19f,3f,19f,6f);lineTo(19f,20f);lineTo(12f,16f);lineTo(5f,20f);lineTo(5f,6f);quadraticBezierTo(5f,3f,8f,3f);close()},tint,style=stroke)}
                "trailer" -> {drawRoundRect(tint,Offset(3f,5f),Size(18f,14f),androidx.compose.ui.geometry.CornerRadius(3f),style=stroke);drawPath(Path().apply{moveTo(10f,8f);lineTo(16f,12f);lineTo(10f,16f);close()},tint)}
                "account"->{drawCircle(tint,4f,Offset(12f,7f),style=stroke);drawPath(Path().apply{moveTo(4f,21f);quadraticBezierTo(4f,13f,12f,13f);quadraticBezierTo(20f,13f,20f,21f)},tint,style=stroke)}
                "plugin"->{drawPath(Path().apply{moveTo(4f,4f);lineTo(9f,4f);quadraticBezierTo(9f,0f,12f,2f);quadraticBezierTo(15f,2f,15f,4f);lineTo(20f,4f);lineTo(20f,9f);quadraticBezierTo(24f,9f,22f,12f);quadraticBezierTo(22f,15f,20f,15f);lineTo(20f,20f);lineTo(15f,20f);quadraticBezierTo(15f,16f,12f,18f);quadraticBezierTo(9f,18f,9f,20f);lineTo(4f,20f);close()},tint,style=stroke)}
                "display","player"->{drawRoundRect(tint,Offset(3f,4f),Size(18f,13f),androidx.compose.ui.geometry.CornerRadius(2f),style=stroke);line(8f,21f,16f,21f);if(name=="player")drawPath(Path().apply{moveTo(10f,7f);lineTo(15f,10.5f);lineTo(10f,14f);close()},tint)}
                "network"->{drawCircle(tint,9f,Offset(12f,12f),style=stroke);line(3f,12f,21f,12f);drawPath(Path().apply{moveTo(12f,3f);quadraticBezierTo(4f,12f,12f,21f);quadraticBezierTo(20f,12f,12f,3f)},tint,style=stroke)}
                "channels"->{drawRoundRect(tint,Offset(3f,6f),Size(18f,13f),androidx.compose.ui.geometry.CornerRadius(2f),style=stroke);line(7f,2f,12f,6f);line(17f,2f,12f,6f);line(7f,22f,17f,22f)}
                "parser"->{drawPath(Path().apply{moveTo(3f,4f);lineTo(21f,4f);lineTo(15f,12f);lineTo(15f,20f);lineTo(9f,17f);lineTo(9f,12f);close()},tint,style=stroke)}
                "database"->{drawOval(tint,topLeft=Offset(3f,3f),size=androidx.compose.ui.geometry.Size(18f,7f),style=stroke);line(3f,6.5f,3f,18f);line(21f,6.5f,21f,18f);drawArc(tint,0f,180f,false,topLeft=Offset(3f,14f),size=androidx.compose.ui.geometry.Size(18f,8f),style=stroke);drawArc(tint,0f,180f,false,topLeft=Offset(3f,8f),size=androidx.compose.ui.geometry.Size(18f,8f),style=stroke)}
                "server"->{for(y in listOf(4f,13f)){drawRoundRect(tint,Offset(3f,y),Size(18f,7f),androidx.compose.ui.geometry.CornerRadius(2.5f),style=stroke);drawCircle(tint,1f,Offset(7f,y+3.5f));line(11f,y+3.5f,17f,y+3.5f)}}
                "shield"->{drawPath(Path().apply{moveTo(12f,3f);lineTo(20f,6f);lineTo(19f,15f);quadraticBezierTo(17f,20f,12f,22f);quadraticBezierTo(7f,20f,5f,15f);lineTo(4f,6f);close()},tint,style=stroke);line(8f,12f,11f,15f);line(11f,15f,16f,9f)}
                "sync","history"->{drawArc(tint,35f,290f,false,topLeft=Offset(3f,3f),size=Size(18f,18f),style=stroke);if(name=="history"){line(12f,7f,12f,12f);line(12f,12f,16f,14f)}else{line(20f,4f,20f,10f);line(20f,10f,14f,10f)}}
                "info"->{drawCircle(tint,9f,Offset(12f,12f),style=stroke);drawCircle(tint,1.3f,Offset(12f,7f));line(12f,11f,12f,17f)}
                "reaction" -> {drawPath(Path().apply{moveTo(12f,3f);lineTo(14.8f,9f);lineTo(21.5f,10f);lineTo(16.7f,14.8f);lineTo(17.8f,21f);lineTo(12f,18f);lineTo(6.2f,21f);lineTo(7.3f,14.8f);lineTo(2.5f,10f);lineTo(9.2f,9f);close()},tint,style=stroke)}
                "comments"->{drawPath(Path().apply{moveTo(6f,4f);lineTo(18f,4f);quadraticBezierTo(21f,4f,21f,7f);lineTo(21f,15f);quadraticBezierTo(21f,18f,18f,18f);lineTo(11f,18f);lineTo(6f,21f);lineTo(6f,18f);quadraticBezierTo(3f,18f,3f,15f);lineTo(3f,7f);quadraticBezierTo(3f,4f,6f,4f);close()},tint,style=stroke);line(7f,9f,17f,9f);line(7f,13f,14f,13f)}
                "subscribe"->{drawPath(Path().apply{moveTo(5f,17f);lineTo(7f,13f);lineTo(7f,8f);quadraticBezierTo(12f,0f,17f,8f);lineTo(17f,13f);lineTo(19f,17f);close()},tint,style=stroke);line(10f,21f,14f,21f)}
                "previous","episode_next"->{val start=if(name=="previous")19f else 5f;val end=if(name=="previous")5f else 19f;drawPath(Path().apply{moveTo(start,5f);lineTo(end,12f);lineTo(start,19f);close()},tint);line(end,5f,end,19f)}
                "skip10back","skip10forward"->{val back=name=="skip10back";drawArc(tint,if(back)-75f else -105f,290f,false,topLeft=Offset(4f,4f),size=Size(16f,16f),style=stroke);if(back){line(4f,9f,4f,3f);line(4f,9f,10f,9f)}else{line(20f,9f,20f,3f);line(20f,9f,14f,9f)};line(10f,11f,10f,16f);drawRoundRect(tint,Offset(12.5f,11f),Size(3.5f,5f),androidx.compose.ui.geometry.CornerRadius(1f),style=Stroke(1.4f))}
                "speed"->{drawArc(tint,180f,180f,false,topLeft=Offset(3f,5f),size=Size(18f,18f),style=stroke);line(12f,14f,17f,8f);drawCircle(tint,1.5f,Offset(12f,14f))}
                "check"->{line(5f,12f,10f,17f);line(10f,17f,20f,7f)}
                "rewind","forward"->{val start=if(name=="rewind")19f else 5f;val end=if(name=="rewind")5f else 19f;drawPath(Path().apply{moveTo(start,5f);lineTo(end,12f);lineTo(start,19f);close()},tint,style=stroke);line(end,5f,end,19f)}
                "close" -> {line(6f,6f,18f,18f);line(18f,6f,6f,18f)}
                "menu" -> {for(y in listOf(4f,13f))for(x in listOf(4f,13f))drawRoundRect(tint,Offset(x,y),Size(7f,7f),androidx.compose.ui.geometry.CornerRadius(2.5f),style=stroke)}
                "collection"->{for(x in listOf(4f,10f,16f)){drawPath(Path().apply{moveTo(x,4f);lineTo(x+4f,4f);lineTo(x+4f,20f);lineTo(x,20f);close()},tint,style=stroke)}}
                else -> {line(9f,5f,16f,12f);line(16f,12f,9f,19f)}
            }
        }
    }
}

@Composable internal fun LampMark(modifier:Modifier=Modifier.size(48.dp), light:Float=1f, pull:Float=0f) {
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

@Composable internal fun Startup(){
    val motion=LocalUiPrefs.current.animation
    val reveal=remember{Animatable(if(motion)0f else 1f)}
    LaunchedEffect(Unit){reveal.animateTo(1f,tween(if(motion)340 else 0,easing=FastOutSlowInEasing))}
    val light=reveal.value
    Box(Modifier.fillMaxSize().background(Ink).pointerInput(Unit){awaitPointerEventScope{while(true)awaitPointerEvent().changes.forEach{it.consume()}}},contentAlignment=Alignment.Center){
        Canvas(Modifier.fillMaxSize()){
            drawCircle(Brush.radialGradient(listOf(Color(0xffcf8637).copy(alpha=.23f*light),Color.Transparent),center=Offset(size.width*.5f,size.height*.43f),radius=size.minDimension*.6f),radius=size.minDimension*.6f,center=Offset(size.width*.5f,size.height*.43f))
        }
        Column(horizontalAlignment=Alignment.CenterHorizontally){
            LampMark(Modifier.size(112.dp),light,0f)
            Text("Lampa",fontSize=36.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-1.4).sp,color=Ivory)
            Spacer(Modifier.height(8.dp))
            Text("Cinema",fontSize=13.sp,color=Quiet,letterSpacing=2.2.sp)
        }
    }
}

@Composable internal fun LoadingSkeleton(wide:Boolean){
    val tv=LocalCinemaTv.current
    val pulse:State<Float> = if(tv||!LocalUiPrefs.current.animation)remember{mutableStateOf(.60f)} else {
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

@Composable internal fun PendingPage(s:Screen,cmd:(String,String)->Unit){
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

// The ring reports real source progress; no fabricated percentage or timed completion.
@Composable internal fun CinemaProgress(progress:Float,modifier:Modifier=Modifier.size(42.dp),showPercent:Boolean=false){
    val motion=LocalUiPrefs.current.animation&&!LocalCinemaTv.current
    val known=progress.isFinite()&&progress>=0f
    val target=if(known)progress.coerceIn(0f,100f)/100f else 0f
    val value by animateFloatAsState(target,tween(if(motion)240 else 0),label="cinemaProgress")
    val red=Color(0xffe97970);val yellow=Color(0xfff3c078);val green=Color(0xff7bcda0)
    val color=when{value<.5f->androidx.compose.ui.graphics.lerp(red,yellow,value*2f);else->androidx.compose.ui.graphics.lerp(yellow,green,(value-.5f)*2f)}
    Box(modifier.semantics{contentDescription=if(known)"Прогресс: "+progress.coerceIn(0f,100f).toInt()+"%" else "Загрузка"},contentAlignment=Alignment.Center){
        if(!known)CircularProgressIndicator(Modifier.fillMaxSize(),color=Accent,trackColor=Hairline,strokeWidth=4.dp)
        else Canvas(Modifier.fillMaxSize()){
            val strokeWidth=if(showPercent)6.dp.toPx() else 3.dp.toPx()
            val inset=strokeWidth/2
            val arcSize=Size((size.width-strokeWidth).coerceAtLeast(0f),(size.height-strokeWidth).coerceAtLeast(0f))
            val style=Stroke(strokeWidth,cap=StrokeCap.Round)
            drawArc(Hairline,0f,360f,false,Offset(inset,inset),arcSize,style=style)
            if(value>0f)drawArc(color,-90f,360f*value,false,Offset(inset,inset),arcSize,style=style) else drawCircle(red,strokeWidth/2,Offset(size.width/2,inset))
        }
        if(known&&showPercent)Text(progress.coerceIn(0f,100f).toInt().toString()+"%",color=Ivory,fontSize=22.sp,fontWeight=FontWeight.SemiBold)
    }
}
