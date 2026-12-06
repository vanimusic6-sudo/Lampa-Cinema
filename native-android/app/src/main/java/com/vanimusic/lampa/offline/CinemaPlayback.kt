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
    val total=(if(value.isFinite())value else 0.0).coerceIn(0.0,356400.0).toLong()
    val hours=total/3600
    val minutes=(total%3600)/60
    val seconds=total%60
    return if(hours>0) "%d:%02d:%02d".format(hours,minutes,seconds) else "%d:%02d".format(minutes,seconds)
}

@Composable internal fun NativePlayer(s:Screen,cmd:(String,String)->Unit,act:(String,Boolean)->Unit){
    val offline=s.route=="offline_player"
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    var panel by remember(s.scope){mutableStateOf("")}
    var visible by remember(s.scope){mutableStateOf(true)}
    var interaction by remember{mutableIntStateOf(0)}
    val scrub=remember(s.scope){CinemaPlaybackState()}
    var seeking by remember(s.scope){mutableStateOf(false)}
    var seekTicket by remember(s.scope){mutableIntStateOf(0)}
    var position by remember(s.scope){mutableFloatStateOf(0f)}
    val currentScreen by rememberUpdatedState(s)
    fun sync(snapshot:Screen){scrub.update(snapshot.position,snapshot.duration,snapshot.offlineRevision,android.os.SystemClock.elapsedRealtime());position=scrub.position().toFloat();seeking=scrub.dragging()}
    val playFocus=remember{FocusRequester()}
    val maxDuration=s.duration.takeIf{it.isFinite()}?.coerceIn(1.0,356400.0)?.toFloat()?:1f
    LaunchedEffect(s.position,s.duration,s.offlineRevision){sync(s)}
    LaunchedEffect(seekTicket){if(seekTicket>0){delay(1700);sync(currentScreen)}}
    LaunchedEffect(s.paused,interaction,seeking,panel,s.loading,visible){
        if(!tv&&visible&&!s.paused&&!seeking&&panel.isEmpty()&&!s.loading&&s.notice.isBlank()){delay(5000);visible=false}
    }
    LaunchedEffect(s.paused,s.notice,s.loading){if(s.paused||s.loading||s.notice.isNotBlank())visible=true}
    LaunchedEffect(s.offlineRevision){visible=true;panel=""}
    LaunchedEffect(s.scope,visible,panel,s.loading,s.notice){if(tv&&visible&&panel.isEmpty()&&!s.loading&&s.notice.isBlank())runCatching{playFocus.requestFocus()}}
    val fadeDuration=if(motion&&!tv)220 else 0
    fun touch(){visible=true;interaction++}
    BoxWithConstraints(Modifier.fillMaxSize()){
        val wide=tv||maxWidth>=720.dp
        val compact=maxHeight<360.dp
        val narrow=maxWidth<340.dp
        val gutter=if(wide)32.dp else if(narrow)10.dp else 16.dp
        val buttonSize=if(wide&&!compact)56.dp else 44.dp
        val episodeButtons=s.extraActions.size>1&&maxWidth>=(if(wide&&!compact)440.dp else 340.dp)
        val transport:@Composable ()->Unit={
                    Row(Modifier,verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(if(wide&&!compact)18.dp else 6.dp)){
                        if(episodeButtons)PlayerIcon("previous","Предыдущая серия",buttonSize,{cmd(if(offline)"offline_previous" else "player_previous","");touch()},enabled=s.offlinePrevious)
                        PlayerIcon("skip10back","Назад 10 секунд",buttonSize,{cmd("skipback","");touch()})
                        FocusTile(Modifier.size(if(compact)52.dp else if(wide)72.dp else 60.dp).focusRequester(playFocus).semantics{contentDescription=if(s.paused)"Воспроизвести" else "Пауза"},shape=RoundedCornerShape(50),color=Ivory,onClick={cmd("playpause","");touch()}){
                            if(s.paused)Glyph("play",Ink,Modifier.size(29.dp)) else Canvas(Modifier.size(24.dp)){val w=size.width*.25f;drawRoundRect(Ink,Offset(size.width*.13f,0f),Size(w,size.height),androidx.compose.ui.geometry.CornerRadius(2.dp.toPx()));drawRoundRect(Ink,Offset(size.width*.62f,0f),Size(w,size.height),androidx.compose.ui.geometry.CornerRadius(2.dp.toPx()))}
                        }
                        PlayerIcon("skip10forward","Вперёд 10 секунд",buttonSize,{cmd("skipforward","");touch()})
                        if(episodeButtons)PlayerIcon("episode_next","Следующая серия",buttonSize,{cmd(if(offline)"offline_next" else "player_next","");touch()},enabled=s.offlineNext)
                    }
        }
        Box(Modifier.fillMaxSize().clickable(interactionSource=remember{MutableInteractionSource()},indication=null){visible=if(s.paused||s.loading||s.notice.isNotBlank())true else !visible;interaction++})
        if(s.loading&&s.notice.isBlank())Column(Modifier.align(Alignment.Center).background(Color.Black.copy(alpha=.58f),RoundedCornerShape(24.dp)).padding(horizontal=24.dp,vertical=20.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){CinemaProgress(-1f,Modifier.size(44.dp));Text("Загрузка видео",color=Ivory,fontSize=13.sp)}
        if(s.notice.isNotBlank())Surface(Modifier.align(Alignment.Center).padding(24.dp),shape=RoundedCornerShape(28.dp),color=Panel,contentColor=Ivory){
            Column(Modifier.padding(20.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                Glyph("sync",Accent,Modifier.size(32.dp));Text("Не удалось открыть видео",color=Ivory,fontSize=20.sp,fontWeight=FontWeight.SemiBold,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
                Text(s.notice,color=Quiet,fontSize=13.sp,lineHeight=18.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
                Row(horizontalArrangement=Arrangement.spacedBy(10.dp)){
                    TextButton(onClick={cmd("back","")}){Text("Назад",color=Quiet)}
                    CinemaButton("Повторить","sync",onClick={cmd(if(offline)"playpause" else "player_retry","");touch()})
                }
            }
        }
        AnimatedVisibility(visible,modifier=Modifier.align(Alignment.TopCenter),enter=fadeIn(tween(fadeDuration)),exit=fadeOut(tween(fadeDuration))){
            Row(Modifier.fillMaxWidth().background(Brush.verticalGradient(0f to Color.Black.copy(alpha=.88f),.65f to Color.Black.copy(alpha=.45f),1f to Color.Transparent)).padding(horizontal=gutter,vertical=if(compact)8.dp else if(wide)20.dp else 12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                PlayerIcon("back","Назад",buttonSize,{cmd("back","")})
                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                    Text(s.title.ifBlank{"Видео"},fontSize=if(wide)24.sp else 18.sp,fontWeight=FontWeight.SemiBold,color=Color.White,maxLines=2,overflow=TextOverflow.Ellipsis)
                    if(s.meta.isNotBlank())Text(s.meta,color=Color.White.copy(alpha=.72f),fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
                    if(offline)Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(5.dp)){
                        Glyph("download",Color(0xff87d2a7),Modifier.size(13.dp));Text("Загружено на устройство",fontSize=11.sp,color=Color(0xffb8dec6))
                    }
                }
                PlayerIcon("settings","Настройки",buttonSize,{panel="settings";touch()})
            }
        }
        if(!compact&&s.notice.isBlank()&&!s.loading)AnimatedVisibility(visible,modifier=Modifier.align(Alignment.Center),enter=fadeIn(tween(fadeDuration)),exit=fadeOut(tween(fadeDuration))){
            Box(Modifier.background(Color.Black.copy(alpha=.22f),RoundedCornerShape(50)).padding(horizontal=12.dp,vertical=5.dp),contentAlignment=Alignment.Center){transport()}
        }
        // The compact layout keeps transport below the timeline to avoid covering the video.
        AnimatedVisibility(visible,modifier=Modifier.align(Alignment.BottomCenter),enter=fadeIn(tween(fadeDuration)),exit=fadeOut(tween(fadeDuration))){
            Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(0f to Color.Transparent,.36f to Color.Black.copy(alpha=.45f),1f to Color.Black.copy(alpha=.94f))).padding(horizontal=gutter,vertical=if(compact)7.dp else if(wide)20.dp else 15.dp),verticalArrangement=Arrangement.spacedBy(4.dp)){
                if(!offline&&s.duration>0)Canvas(Modifier.fillMaxWidth().height(3.dp)){
                    val fraction=(s.buffered/s.duration).toFloat().coerceIn(0f,1f)
                    drawRoundRect(Color.White.copy(alpha=.16f),cornerRadius=androidx.compose.ui.geometry.CornerRadius(size.height/2))
                    drawRoundRect(Color.White.copy(alpha=.42f),size=Size(size.width*fraction,size.height),cornerRadius=androidx.compose.ui.geometry.CornerRadius(size.height/2))
                }
                Slider(value=position.coerceIn(0f,maxDuration),onValueChange={scrub.drag(it.toDouble());position=scrub.position().toFloat();seeking=scrub.dragging();touch()},valueRange=0f..maxDuration,enabled=s.duration>0&&!s.loading&&s.notice.isBlank(),onValueChangeFinished={val target=scrub.release(android.os.SystemClock.elapsedRealtime());seeking=false;if(target.isFinite()){cmd("seek",target.toString());seekTicket++};touch()},colors=SliderDefaults.colors(thumbColor=Ivory,activeTrackColor=Accent,inactiveTrackColor=Color.White.copy(alpha=.24f)))
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text(clockTime(position.toDouble()),fontSize=12.sp,color=Ivory);Text(clockTime(s.duration),fontSize=12.sp,color=Quiet)}
                if(compact&&!s.loading&&s.notice.isBlank())Box(Modifier.fillMaxWidth(),contentAlignment=Alignment.Center){transport()}
                if(s.extraActions.size>1)FocusTile(Modifier.align(Alignment.CenterHorizontally).heightIn(min=40.dp).padding(top=if(compact)0.dp else 4.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Color.Transparent,onClick={panel="queue";touch()}){
                    Row(Modifier.padding(horizontal=14.dp,vertical=8.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){Glyph("menu",Ivory,Modifier.size(18.dp));Text("Очередь",color=Ivory,fontSize=13.sp);Text(s.extraActions.size.toString(),color=Quiet,fontSize=12.sp)}
                }
            }
        }
    }
    if(panel.isNotEmpty())CinemaSheet(dismiss={panel=""}){
            val queueIndex=s.extraActions.indexOfFirst{it.selected}.coerceAtLeast(0)
            val menuState=rememberLazyListState(initialFirstVisibleItemIndex=if(panel=="queue")queueIndex else 0)
            LaunchedEffect(panel){menuState.scrollToItem(if(panel=="queue")queueIndex else 0)}
            LazyColumn(Modifier.fillMaxWidth().heightIn(max=440.dp).padding(14.dp),state=menuState,verticalArrangement=Arrangement.spacedBy(4.dp)){
                item{Row(Modifier.fillMaxWidth().padding(10.dp),verticalAlignment=Alignment.CenterVertically){Text(when(panel){"queue"->"Очередь";"speed"->"Скорость видео";"fit"->"Размер изображения";"volume"->"Громкость";else->"Воспроизведение"},Modifier.weight(1f),fontSize=21.sp,fontWeight=FontWeight.SemiBold);TextButton(onClick={panel=if(panel in setOf("speed","fit","volume"))"settings" else ""}){Text(if(panel in setOf("speed","fit","volume"))"Назад" else "Готово",color=Accent)}}}
                when(panel){
                    "queue"->items(s.extraActions,key={it.id}){row->PlayerMenuRow(row.title,if(row.selected)"Сейчас воспроизводится" else row.value,"play",row.selected){panel="";if(!row.selected){if(offline)act(row.id,false) else cmd("player_episode",row.id)};touch()}}
                    "speed"->items(listOf("0.5","0.75","1","1.25","1.5","1.75","2")){speed->PlayerMenuRow(speed+"×",if(speed=="1")"Обычная скорость" else "","speed",(if(offline)s.actions.firstOrNull{it.kind=="speed"}?.value?.removeSuffix("×")?.toDoubleOrNull() else s.playbackSpeed)==speed.toDouble()){cmd(if(offline)"offline_speed" else "player_speed",speed);panel="settings";touch()}}
                    "fit"->items(listOf("default" to "По размеру экрана","fill" to "Растянуть","s115" to "Увеличить 115%","s130" to "Увеличить 130%")){(mode,label)->PlayerMenuRow(label,"","display",s.playbackFit==mode){cmd("player_fit",mode);panel="settings";touch()}}
                    "volume"->item{var volume by remember(s.scope){mutableFloatStateOf(s.playbackVolume.toFloat())};Column(Modifier.padding(12.dp)){Text((volume*100).toInt().toString()+"%",color=Ivory,fontSize=24.sp);Slider(value=volume,onValueChange={volume=it},onValueChangeFinished={cmd("player_volume",volume.toString());touch()},valueRange=0f..1f,colors=SliderDefaults.colors(thumbColor=Ivory,activeTrackColor=Accent))}}
                    else->if(offline){
                        items(s.actions,key={it.id}){row->PlayerMenuRow(row.title,row.value,when(row.kind){"fit"->"display";"speed"->"speed";else->"sync"},row.kind=="auto"&&row.selected){when(row.kind){"fit"->cmd("offline_fit","");"speed"->panel="speed";"auto"->cmd("offline_auto","")};touch()}}
                    }else{
                        item{PlayerMenuRow("Скорость видео",s.playbackSpeed.toString()+"×","speed",false){panel="speed"}}
                        item{PlayerMenuRow("Размер изображения",when(s.playbackFit){"fill"->"Растянуть";"s115"->"115%";"s130"->"130%";else->"По экрану"},"display",false){panel="fit"}}
                        item{PlayerMenuRow("Громкость",(s.playbackVolume*100).toInt().toString()+"%","settings",false){panel="volume"}}
                        if(s.extraActions.size>1)item{PlayerMenuRow("Автопереход к следующей серии",if(s.playbackAuto)"Включён" else "Выключен","sync",s.playbackAuto){cmd("player_auto","");touch()}}
                        items(s.actions,key={it.id}){row->PlayerMenuRow(row.title,row.value,when(row.kind){"quality"->"display";"tracks"->"settings";"subs"->"comments";else->"info"},row.selected){panel="";act(row.id,false)}}
                        item{PlayerMenuRow("Дополнительные параметры","","settings",false){panel="";cmd("playeroptions","")}}
                    }
                }
            }
    }
}
@Composable private fun PlayerIcon(glyph:String,label:String,size:androidx.compose.ui.unit.Dp,onClick:()->Unit,enabled:Boolean=true){
    FocusTile(Modifier.size(size).semantics{contentDescription=label},shape=RoundedCornerShape(50),color=Color.Transparent,onClick=onClick,enabled=enabled){Glyph(glyph,if(enabled)Ivory else Quiet.copy(alpha=.38f),Modifier.size(if(size>50.dp)26.dp else 22.dp))}
}
@Composable private fun PlayerMenuRow(title:String,value:String,glyph:String,selected:Boolean,onClick:()->Unit){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(selected)Raised else Color.Transparent,onClick=onClick){
        Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            Glyph(glyph,if(selected)Accent else Quiet,Modifier.size(22.dp))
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
