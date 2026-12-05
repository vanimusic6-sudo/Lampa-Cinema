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

internal fun clockTime(value:Double):String {
    val total=value.coerceIn(0.0,356400.0).toLong()
    val hours=total/3600
    val minutes=(total%3600)/60
    val seconds=total%60
    return if(hours>0) "%d:%02d:%02d".format(hours,minutes,seconds) else "%d:%02d".format(minutes,seconds)
}

@Composable internal fun NativePlayer(s:Screen,cmd:(String,String)->Unit,act:(String,Boolean)->Unit){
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
                    Row(Modifier.padding(horizontal=12.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){Glyph("settings",Ivory,Modifier.size(19.dp));Text("Настройки",fontSize=13.sp)}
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

@Composable internal fun NativeInput(s:Screen,cmd:(String,String)->Unit){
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

@Composable internal fun RecoveryPage(s:Screen,cmd:(String,String)->Unit){
    Column(Modifier.fillMaxSize().padding(28.dp),verticalArrangement=Arrangement.Center,horizontalAlignment=Alignment.CenterHorizontally){
        LampMark(Modifier.size(90.dp))
        Text(s.notice.ifBlank{"Не удалось открыть раздел"},color=Ivory,fontSize=21.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
        Spacer(Modifier.height(20.dp))
        Button(onClick={cmd("reload","")}){Text("Перезапустить",color=Ink)}
        TextButton(onClick={cmd("back","")}){Text("Назад",color=Quiet)}
    }
}
