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

@Composable internal fun CapsuleOnlinePage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,back:()->Unit){
    val downloading=s.onlineMode in setOf("download","manage")
    val library=s.onlineMode in setOf("library","manage")
    val controls=remember(s.onlineControls){s.onlineControls.filterNot{item->
        val kind=item.kind.lowercase();val title=item.title.lowercase().trim()
        kind in setOf("source","voice","translation","provider","voiceover","dub","audio","voice_select","source_select","select_voice","select_source")||title.startsWith("источник")||title.startsWith("озвучка")||title.startsWith("озвучивание")||title.startsWith("перевод")||title.startsWith("source:")||title.startsWith("voice:")
    }}
    BoxWithConstraints(Modifier.fillMaxSize().background(Ink)){
        val layout=CinemaLayout.from(maxWidth.value,maxHeight.value,LocalCinemaTv.current)
        val gutter=layout.gutter.dp
        val sideSeasons=layout.wide&&maxWidth>=640.dp&&s.onlineSeasons.isNotEmpty()
        Column(Modifier.fillMaxSize()){
            OnlineHeader(s,library,gutter,back)
            Row(Modifier.weight(1f).fillMaxWidth()){
                if(sideSeasons){
                    LazyColumn(Modifier.width(154.dp).fillMaxHeight().padding(horizontal=10.dp),contentPadding=PaddingValues(vertical=12.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
                        item{Text("Сезоны",Modifier.padding(10.dp),color=Quiet,fontSize=12.sp,fontWeight=FontWeight.Medium)}
                        items(s.onlineSeasons,key={it.id}){item->OnlineControl(item,act,Modifier.fillMaxWidth())}
                    }
                    VerticalDivider(color=Hairline.copy(alpha=.5f))
                }
                LazyColumn(Modifier.weight(1f).fillMaxHeight(),contentPadding=PaddingValues(start=gutter,end=gutter,top=10.dp,bottom=24.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                    if(controls.isNotEmpty())item(key="controls"){Column(verticalArrangement=Arrangement.spacedBy(8.dp)){Text(if(downloading)"Управление загрузками" else "Параметры просмотра",color=Quiet,fontSize=13.sp,fontWeight=FontWeight.Medium);OnlineControls(controls,act)}}
                    if(!sideSeasons&&s.onlineSeasons.isNotEmpty())item(key="seasons"){
                        Column(verticalArrangement=Arrangement.spacedBy(6.dp)){Text("Сезоны",color=Quiet,fontSize=12.sp,fontWeight=FontWeight.Medium);OnlineControls(s.onlineSeasons,act)}
                    }
                    if(s.loading)item(key="loading"){Row(Modifier.fillMaxWidth().background(Panel,RoundedCornerShape(20.dp)).padding(16.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){CinemaProgress(-1f,Modifier.size(36.dp));Text(if(library)"Обновляем загрузки" else "Ищем доступные материалы",color=Ivory,fontSize=14.sp)}}
                    if(s.notice.isNotBlank())item(key="notice"){Text(s.notice,Modifier.padding(vertical=8.dp),color=Quiet,fontSize=13.sp,maxLines=4,overflow=TextOverflow.Ellipsis)}
                    if(s.onlineEntries.isNotEmpty())item(key="entry-heading"){CinemaHeading(if(library)"Материалы" else if(downloading)"Выбор эпизодов" else "Эпизоды",modifier=Modifier.padding(top=8.dp,bottom=4.dp))}
                    items(s.onlineEntries,key={it.id}){item->OnlineEntry(item,wide&&!layout.compact,downloading,library,act)}
                    if(s.onlineEntries.isEmpty()&&!s.loading&&s.notice.isBlank())item(key="empty"){Column(Modifier.fillMaxWidth().padding(vertical=32.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){Box(Modifier.size(56.dp).background(Panel,RoundedCornerShape(20.dp)),contentAlignment=Alignment.Center){Glyph(if(library)"download" else "trailer",Quiet,Modifier.size(28.dp))};Text("Нет доступных материалов",color=Quiet,fontSize=15.sp)}}
                }
            }
        }
    }
}
@Composable private fun OnlineHeader(s:Screen,library:Boolean,gutter:androidx.compose.ui.unit.Dp,back:()->Unit){
    Box(Modifier.fillMaxWidth().heightIn(min=90.dp)){
        if(s.backdrop.isNotBlank())Art(s.backdrop,Modifier.matchParentSize())
        Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Ink,Ink.copy(alpha=.93f),Ink.copy(alpha=.65f)))))
        Row(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},shape=RoundedCornerShape(50),color=Panel,onClick=back){Glyph("back")}
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                Text(if(library)"Загрузки" else "Capsule Online",color=Accent,fontSize=12.sp,fontWeight=FontWeight.Medium)
                Text(s.title.ifBlank{"Видео"},color=Ivory,fontSize=20.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(s.meta.isNotBlank())Text(s.meta,color=Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
        }
    }
}
@Composable private fun OnlineControls(entries:List<OnlineItem>,act:(String,Boolean)->Unit){
    val state=rememberLazyListState()
    val selected=entries.indexOfFirst{it.selected}
    LaunchedEffect(selected){if(selected>=0&&state.layoutInfo.visibleItemsInfo.none{it.index==selected})state.scrollToItem(selected)}
    LazyRow(state=state,horizontalArrangement=Arrangement.spacedBy(8.dp)){items(entries,key={it.id}){item->OnlineControl(item,act)}}
}
@Composable private fun OnlineEntry(item:OnlineItem,wide:Boolean,downloading:Boolean,library:Boolean,act:(String,Boolean)->Unit){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=if(wide)104.dp else 88.dp),shape=RoundedCornerShape(22.dp),color=if(item.selected)Raised else Panel,onClick={act(item.id,false)},onLong=if(item.disabled)null else ({act(item.id,true)}),enabled=!item.disabled){
        Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            Box(Modifier.width(if(wide)160.dp else 108.dp).aspectRatio(16f/9f).clip(RoundedCornerShape(14.dp)),contentAlignment=Alignment.Center){
                Art(item.art,Modifier.fillMaxSize()){Glyph(if(library)"download" else "trailer",Quiet)}
                if(item.disabled)Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.40f)))
            }
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                Text(item.title,color=if(item.disabled)Quiet else Ivory,fontSize=if(wide)17.sp else 15.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(item.value.isNotBlank())Text(item.value,color=if(item.selected)Accent else Quiet,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(wide&&item.description.isNotBlank())Text(item.description,color=Quiet,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(item.progress>=0f&&(downloading||library||item.progress>0f))Text(if(item.progress>=100f){if(downloading||library)"Готово" else "Просмотрено"} else item.progress.coerceIn(0f,100f).toInt().toString()+"%",color=if(item.progress>=100f)Color(0xff7bcda0) else Quiet,fontSize=12.sp)
            }
            if(!item.disabled){
                if(downloading)Box(Modifier.size(30.dp).clip(RoundedCornerShape(50)).border(1.5.dp,if(item.selected)Accent else Quiet,RoundedCornerShape(50)).background(if(item.selected)Accent else Color.Transparent),contentAlignment=Alignment.Center){if(item.selected)Glyph("check",Ink,Modifier.size(18.dp))}
                else if(item.progress>=0f&&(library||item.progress>0f))CinemaProgress(item.progress,Modifier.size(34.dp))
                else Box(Modifier.size(36.dp).background(Raised,RoundedCornerShape(50)),contentAlignment=Alignment.Center){Glyph(if(library)"next" else "play",Ivory,Modifier.size(19.dp))}
            }else if(item.progress>=0f)CinemaProgress(item.progress,Modifier.size(34.dp))
        }
    }
}
@Composable internal fun OnlineControl(item:OnlineItem,act:(String,Boolean)->Unit,modifier:Modifier=Modifier){
    FocusTile(modifier.widthIn(max=240.dp).heightIn(min=48.dp),shape=RoundedCornerShape(50),color=if(item.selected)Accent else Raised,onClick={act(item.id,false)},onLong=if(item.disabled)null else ({act(item.id,true)}),enabled=!item.disabled){
        Column(Modifier.padding(horizontal=14.dp,vertical=9.dp),verticalArrangement=Arrangement.spacedBy(3.dp)){
            Text(item.title,color=if(item.selected)Ink else Ivory,fontSize=14.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis)
            if(item.value.isNotBlank())Text(item.value,color=if(item.selected)Ink.copy(alpha=.8f) else Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
    }
}
