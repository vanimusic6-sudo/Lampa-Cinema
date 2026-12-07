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
import androidx.compose.foundation.gestures.detectTapGestures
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
    val total=(if(value.isFinite())value else 0.0).coerceIn(0.0,356400.0).toLong()
    val hours=total/3600
    val minutes=(total%3600)/60
    val seconds=total%60
    return if(hours>0) "%d:%02d:%02d".format(hours,minutes,seconds) else "%d:%02d".format(minutes,seconds)
}

@Composable internal fun NativePlayer(s:Screen,cmd:(String,String)->Unit,act:(String,Boolean)->Unit){
    val offline=s.route=="offline_player"
    var panel by remember(s.scope,s.offlineRevision){mutableStateOf("")}
    fun touch(){}
    val scrub=remember(s.scope,s.offlineRevision){CinemaPlaybackState()}
    var seekTicket by remember(s.scope,s.offlineRevision){mutableIntStateOf(0)}
    var displayedPosition by remember(s.scope,s.offlineRevision){mutableStateOf(s.position)}
    val currentScreen by rememberUpdatedState(s)
    fun sync(snapshot:Screen){
        scrub.update(snapshot.position,snapshot.duration,snapshot.offlineRevision,android.os.SystemClock.elapsedRealtime())
        displayedPosition=scrub.position()
    }
    LaunchedEffect(s.position,s.duration,s.offlineRevision){sync(s)}
    LaunchedEffect(seekTicket){if(seekTicket>0){delay(1700);sync(currentScreen)}}
    fun seek(value:Double){
        if(s.duration<=0||!value.isFinite())return
        sync(s)
        scrub.drag(value)
        val target=scrub.release(android.os.SystemClock.elapsedRealtime())
        if(target.isFinite()){
            displayedPosition=target
            cmd("seek",target.toString())
            seekTicket++
        }
    }
    val state=remember(s.scope,s.offlineRevision,s.title,s.meta,displayedPosition,s.duration,s.paused,s.loading,s.notice,s.playbackFit,s.playbackSpeed,s.playbackVolume,s.buffered){
        com.example.model.PlayerUiState(
            mediaId=s.scope+":"+s.offlineRevision,title=s.title.ifBlank{"Видео"},
            voiceOver=if(offline)"На устройстве" else s.meta,quality="",
            status=when{
                s.notice.isNotBlank()->com.example.model.PlaybackStatus.Error(s.notice)
                s.loading->com.example.model.PlaybackStatus.Buffering
                s.paused->com.example.model.PlaybackStatus.Paused
                else->com.example.model.PlaybackStatus.Playing
            },
            positionMs=(displayedPosition.coerceIn(0.0,356400.0)*1000).toLong(),
            durationMs=(s.duration.coerceIn(0.0,356400.0)*1000).toLong(),
            playbackSpeed=s.playbackSpeed.toFloat(),
            aspectMode=when(s.playbackFit){
                "cover"->com.example.model.AspectRatioMode.FILL
                "fill","s115","s130"->com.example.model.AspectRatioMode.ZOOM
                else->com.example.model.AspectRatioMode.FIT
            },
            volumeLevel=s.playbackVolume.toFloat()
        )
    }
    com.example.ui.screens.PlayerScreen(
        state=state,onExitPlayer={cmd("back","")},
        onTogglePlay={cmd("playpause","")},
        onSeekBy={delta->seek(displayedPosition+delta/1000.0)},
        onSeekTo={ms->seek(ms/1000.0)},
        onSpeed={panel="speed"},onAspect={if(offline)cmd("offline_fit","") else panel="fit"},
        onRetry={cmd(if(offline)"playpause" else "player_retry","")},
        onSettings={panel="settings"},
        extraControls={
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp,Alignment.CenterHorizontally)){
                if(s.extraActions.size>1)PlayerAction("queue","Очередь",Modifier.weight(1f)){panel="queue"}
                if(!offline)s.actions.firstOrNull{it.kind=="subs"}?.let{a->PlayerAction("subtitles","Субтитры",Modifier.weight(1f)){act(a.id,false)}}
                if(!offline)s.actions.firstOrNull{it.kind=="tracks"}?.let{a->PlayerAction("audio_track","Звук",Modifier.weight(1f)){act(a.id,false)}}
                s.actions.firstOrNull{it.kind=="quality"}?.let{a->PlayerAction("display","Качество",Modifier.weight(1f)){act(a.id,false)}}
            }
        }
    )
    if(panel.isNotEmpty())PlayerPanel(dismiss={panel=""}){
            val queueIndex=s.extraActions.indexOfFirst{it.selected}.coerceAtLeast(0)
            val menuState=rememberLazyListState(initialFirstVisibleItemIndex=if(panel=="queue")queueIndex else 0)
            LaunchedEffect(panel){menuState.scrollToItem(if(panel=="queue")queueIndex else 0)}
            Column(Modifier.fillMaxWidth().padding(horizontal=16.dp,vertical=8.dp)){
                Row(Modifier.fillMaxWidth().padding(start=4.dp,bottom=12.dp),verticalAlignment=Alignment.CenterVertically){Text(when(panel){"queue"->"Очередь";"speed"->"Скорость видео";"fit"->"Размер изображения";"volume"->"Громкость";else->"Воспроизведение"},Modifier.weight(1f),fontSize=22.sp,fontWeight=FontWeight.SemiBold,color=Ivory);PlayerIcon(if(panel in setOf("speed","fit","volume"))"back" else "close",if(panel in setOf("speed","fit","volume"))"Назад" else "Закрыть",44.dp,{panel=if(panel in setOf("speed","fit","volume"))"settings" else "";touch()})}
                LazyColumn(Modifier.fillMaxWidth().heightIn(max=440.dp).weight(1f,fill=false),state=menuState,verticalArrangement=Arrangement.spacedBy(6.dp)){
                when(panel){
                    "queue"->items(s.extraActions,key={it.id}){row->PlayerQueueRow(row){panel="";if(!row.selected){if(offline)act(row.id,false) else cmd("player_episode",row.id)};touch()}}
                    "speed"->items(listOf("0.5","0.75","1","1.25","1.5","1.75","2")){speed->PlayerMenuRow(speed+"×",if(speed=="1")"Обычная скорость" else "","speed",(if(offline)s.actions.firstOrNull{it.kind=="speed"}?.value?.removeSuffix("×")?.toDoubleOrNull() else s.playbackSpeed)==speed.toDouble()){cmd(if(offline)"offline_speed" else "player_speed",speed);panel="settings";touch()}}
                    "fit"->items(listOf("default" to "По размеру экрана","cover" to "Заполнить без растяжения","fill" to "Растянуть","s115" to "Увеличить 115%","s130" to "Увеличить 130%")){(mode,label)->PlayerMenuRow(label,"","display",s.playbackFit==mode){cmd("player_fit",mode);panel="settings";touch()}}
                    "volume"->item{var volume by remember(s.scope){mutableFloatStateOf(s.playbackVolume.toFloat())};Column(Modifier.padding(12.dp)){Text((volume*100).toInt().toString()+"%",color=Ivory,fontSize=24.sp);Slider(value=volume,onValueChange={volume=it},onValueChangeFinished={cmd("player_volume",volume.toString());touch()},valueRange=0f..1f,colors=SliderDefaults.colors(thumbColor=Ivory,activeTrackColor=Accent))}}
                    else->if(offline){
                        items(s.actions,key={it.id}){row->PlayerMenuRow(row.title,row.value,when(row.kind){"fit"->"display";"speed"->"speed";else->"sync"},row.kind=="auto"&&row.selected){when(row.kind){"fit"->cmd("offline_fit","");"speed"->panel="speed";"auto"->cmd("offline_auto","")};touch()}}
                    }else{
                        item{PlayerMenuRow("Скорость видео",s.playbackSpeed.toString()+"×","speed",false){panel="speed"}}
                        item{PlayerMenuRow("Размер изображения",when(s.playbackFit){"cover"->"Заполнить";"fill"->"Растянуть";"s115"->"115%";"s130"->"130%";else->"По экрану"},"display",false){panel="fit"}}
                        item{PlayerMenuRow("Громкость",(s.playbackVolume*100).toInt().toString()+"%","audio_track",false){panel="volume"}}
                        if(s.extraActions.size>1)item{PlayerMenuRow("Автопереход к следующей серии",if(s.playbackAuto)"Включён" else "Выключен","sync",s.playbackAuto){cmd("player_auto","");touch()}}
                        items(s.actions,key={it.id}){row->PlayerMenuRow(row.title,row.value,when(row.kind){"quality"->"display";"tracks"->"audio_track";"subs"->"subtitles";else->"info"},row.selected){panel="";act(row.id,false);touch()}}
                        item{PlayerMenuRow("Дополнительные параметры","","settings",false){panel="";cmd("playeroptions","")}}
                    }
                }
            }
            }
    }
}
@Composable private fun PlayerPanel(dismiss:()->Unit,content:@Composable ()->Unit){
    val config=LocalConfiguration.current
    if(LocalCinemaTv.current||config.screenWidthDp>config.screenHeightDp){
        androidx.compose.ui.window.Dialog(onDismissRequest=dismiss,properties=androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth=false)){
            Box(Modifier.fillMaxSize().padding(12.dp),contentAlignment=Alignment.CenterEnd){
                Surface(Modifier.widthIn(max=420.dp).fillMaxWidth(.86f).heightIn(max=(config.screenHeightDp-24).coerceAtLeast(100).dp),shape=RoundedCornerShape(28.dp),color=Color(0xff211e1c),contentColor=Ivory){content()}
            }
        }
    }else CinemaSheet(dismiss=dismiss,content=content)
}
@Composable private fun PlayerAction(glyph:String,label:String,modifier:Modifier=Modifier,onClick:()->Unit){
    FocusTile(modifier.heightIn(min=44.dp).semantics{contentDescription=label},shape=RoundedCornerShape(14.dp),color=Color.Transparent,onClick=onClick){
        Column(Modifier.padding(horizontal=8.dp,vertical=4.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(3.dp)){
            Glyph(glyph,Ivory,Modifier.size(20.dp));Text(label,color=Ivory,fontSize=11.sp,fontWeight=FontWeight.Medium,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
    }
}
@Composable private fun PlayerQueueRow(row:Action,onClick:()->Unit){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=68.dp),shape=RoundedCornerShape(18.dp),color=if(row.selected)Accent.copy(alpha=.16f) else Color.White.copy(alpha=.055f),onClick=onClick){
        Row(Modifier.fillMaxWidth().padding(10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            Box(Modifier.size(42.dp).background(if(row.selected)Accent else Color.White.copy(alpha=.08f),RoundedCornerShape(14.dp)),contentAlignment=Alignment.Center){
                if(row.selected)Glyph("play",Ink,Modifier.size(20.dp)) else if(row.value.length in 1..3&&row.value.all{it.isDigit()})Text(row.value,color=Ivory,fontWeight=FontWeight.SemiBold,fontSize=15.sp) else Glyph("trailer",Quiet,Modifier.size(20.dp))
            }
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                Text(row.title,color=Ivory,fontWeight=FontWeight.Medium,fontSize=15.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(row.selected)Text("Сейчас воспроизводится",color=Accent,fontSize=12.sp) else if(row.value.isNotBlank()&&!row.value.all{it.isDigit()})Text(row.value,color=Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
            if(row.selected)Glyph("check",Accent,Modifier.size(18.dp)) else Glyph("play",Quiet,Modifier.size(18.dp))
        }
    }
}
@Composable private fun PlayerIcon(glyph:String,label:String,size:androidx.compose.ui.unit.Dp,onClick:()->Unit,enabled:Boolean=true){
    FocusTile(Modifier.size(size).semantics{contentDescription=label},shape=RoundedCornerShape(50),color=if(enabled)Color.Black.copy(alpha=.32f) else Color.Transparent,onClick=onClick,enabled=enabled){Glyph(glyph,if(enabled)Ivory else Quiet.copy(alpha=.38f),Modifier.size(if(size>50.dp)29.dp else 23.dp))}
}
@Composable private fun PlayerMenuRow(title:String,value:String,glyph:String,selected:Boolean,onClick:()->Unit){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=58.dp),shape=RoundedCornerShape(18.dp),color=if(selected)Accent.copy(alpha=.15f) else Color.White.copy(alpha=.055f),onClick=onClick){
        Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            Box(Modifier.size(36.dp).background(if(selected)Accent.copy(alpha=.15f) else Color.White.copy(alpha=.07f),RoundedCornerShape(12.dp)),contentAlignment=Alignment.Center){Glyph(glyph,if(selected)Accent else Ivory,Modifier.size(20.dp))}
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){Text(title,fontSize=15.sp,color=Ivory,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis);if(value.isNotBlank())Text(value,fontSize=12.sp,color=Quiet,maxLines=2,overflow=TextOverflow.Ellipsis)}
            if(selected)Glyph("check",Accent,Modifier.size(18.dp)) else Glyph("next",Quiet,Modifier.size(16.dp))
        }
    }
}

@Composable internal fun NativeInput(s:Screen,cmd:(String,String)->Unit){
    var value by remember(s.scope){mutableStateOf(s.query)}
    Column(Modifier.fillMaxSize().background(Ink).padding(24.dp),verticalArrangement=Arrangement.spacedBy(18.dp)){
        CinemaHeading(s.title.ifBlank{"Изменить значение"})
        OutlinedTextField(value,{value=it.take(4096)},Modifier.fillMaxWidth(),singleLine=true,
            visualTransformation=if(s.secret)androidx.compose.ui.text.input.PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
            keyboardOptions=androidx.compose.foundation.text.KeyboardOptions(keyboardType=if(s.secret)androidx.compose.ui.text.input.KeyboardType.Password else androidx.compose.ui.text.input.KeyboardType.Text),
            colors=OutlinedTextFieldDefaults.colors(focusedTextColor=Ivory,unfocusedTextColor=Ivory,focusedBorderColor=Accent,cursorColor=Accent),
            shape=RoundedCornerShape(16.dp))
        if(s.secret)Text("Введите новое значение. Текущее не отображается.",fontSize=13.sp,color=Quiet)
        CinemaButton("Сохранить","check",Modifier.fillMaxWidth(),enabled=!s.secret||value.isNotBlank(),onClick={cmd("inputSubmit",value)})
        if(s.canLoadMore&&!s.secret)OutlinedButton(onClick={cmd("inputLinks","")},modifier=Modifier.fillMaxWidth()){Text("Сохранённые значения",color=Ivory)}
        TextButton(onClick={cmd("inputCancel","")}){Text("Отмена",color=Quiet)}
    }
}

@Composable internal fun RecoveryPage(s:Screen,cmd:(String,String)->Unit){
    Column(Modifier.fillMaxSize().padding(28.dp),verticalArrangement=Arrangement.Center,horizontalAlignment=Alignment.CenterHorizontally){
        LampMark(Modifier.size(90.dp))
        Text(s.notice.ifBlank{"Не удалось открыть раздел"},color=Ivory,fontSize=21.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
        Spacer(Modifier.height(20.dp))
        CinemaButton("Перезапустить","sync",onClick={cmd("reload","")})
        TextButton(onClick={cmd("back","")}){Text("Назад",color=Quiet)}
    }
}
