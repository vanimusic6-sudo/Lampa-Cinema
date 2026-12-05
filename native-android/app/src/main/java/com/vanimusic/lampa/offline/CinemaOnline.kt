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
    val gutter=if(wide)32.dp else 16.dp
    val downloading=s.onlineMode=="download"||s.onlineMode=="manage"
    val library=s.onlineMode=="library"||s.onlineMode=="manage"
    Column(Modifier.fillMaxSize().background(Ink)){
        Box(Modifier.fillMaxWidth().heightIn(min=if(wide)104.dp else 92.dp)){
            if(s.backdrop.isNotBlank())Art(s.backdrop,Modifier.matchParentSize())
            Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Ink,Ink.copy(alpha=.94f),Ink.copy(alpha=.45f)))))
            Column(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=10.dp),verticalArrangement=Arrangement.spacedBy(4.dp)){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                    FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},color=Panel,onClick=back){Glyph("back")}
                    Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                        Text(if(library)"Загрузки" else "Capsule Online",color=Accent,fontSize=11.sp,fontWeight=FontWeight.Medium)
                        Text(s.title,fontSize=if(wide)25.sp else 21.sp,fontWeight=FontWeight.Bold,maxLines=2,overflow=TextOverflow.Ellipsis)
                    }
                }
                if(s.meta.isNotBlank())Text(s.meta,Modifier.padding(start=56.dp),color=Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
        }
        if(s.onlineControls.isNotEmpty())LazyRow(contentPadding=PaddingValues(horizontal=gutter,vertical=8.dp),horizontalArrangement=Arrangement.spacedBy(9.dp)){
            items(s.onlineControls,key={it.id}){item->OnlineControl(item,act)}
        }
        if(s.loading)LinearProgressIndicator(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=4.dp),color=Accent,trackColor=Hairline)
        if(s.notice.isNotBlank())Text(s.notice,Modifier.padding(horizontal=gutter,vertical=8.dp),color=Quiet,fontSize=13.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
        if(!wide&&s.onlineSeasons.isNotEmpty())LazyRow(contentPadding=PaddingValues(horizontal=gutter,vertical=8.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
            items(s.onlineSeasons,key={it.id}){item->OnlineControl(item,act)}
        }
        Row(Modifier.weight(1f).fillMaxWidth()){
            if(wide&&s.onlineSeasons.isNotEmpty())LazyColumn(Modifier.width(164.dp).fillMaxHeight().padding(start=gutter,end=10.dp),contentPadding=PaddingValues(vertical=12.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                items(s.onlineSeasons,key={it.id}){item->OnlineControl(item,act,Modifier.fillMaxWidth())}
            }
            LazyColumn(Modifier.weight(1f).fillMaxHeight(),contentPadding=PaddingValues(start=if(wide&&s.onlineSeasons.isNotEmpty())12.dp else gutter,end=gutter,top=10.dp,bottom=24.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                items(s.onlineEntries,key={it.id}){item->
                    FocusTile(Modifier.fillMaxWidth().heightIn(min=if(wide)104.dp else 86.dp),shape=RoundedCornerShape(12.dp),color=if(item.selected)Raised else if(item.disabled)Ink else Panel.copy(alpha=.65f),onClick={if(!item.disabled)act(item.id,false)},onLong=if(item.disabled)null else ({act(item.id,true)}),enabled=!item.disabled){
                        Row(Modifier.fillMaxWidth().padding(10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                            Box(Modifier.width(if(wide)150.dp else 108.dp).aspectRatio(16f/9f).clip(RoundedCornerShape(9.dp)),contentAlignment=Alignment.Center){
                                Art(item.art,Modifier.fillMaxSize()){Glyph(if(library)"download" else "trailer",Quiet)}
                                if(item.disabled)Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.42f)))
                            }
                            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                                Text(item.title,color=if(item.disabled)Quiet else Ivory,fontSize=if(wide)18.sp else 15.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                                if(item.value.isNotBlank())Text(item.value,color=if(item.selected)Accent else Quiet,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                                if(wide&&item.description.isNotBlank())Text(item.description,color=Quiet,fontSize=12.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                                if(item.progress>0f)LinearProgressIndicator(progress={item.progress/100f},modifier=Modifier.fillMaxWidth().height(3.dp).clip(RoundedCornerShape(3.dp)),color=if(item.progress>=100f)Color(0xff56c995) else if(item.progress<35f)Color(0xffe35a59) else Accent,trackColor=Hairline)
                            }
                            if(item.disabled&&item.value.contains("Загружено"))Glyph("download",Color(0xff56c995),Modifier.size(21.dp))
                            if(!item.disabled){
                                if(downloading)Box(Modifier.size(24.dp).clip(RoundedCornerShape(7.dp)).border(1.dp,if(item.selected)Accent else Quiet,RoundedCornerShape(7.dp)).background(if(item.selected)Accent else Color.Transparent),contentAlignment=Alignment.Center){if(item.selected)Text("✓",color=Ink,fontWeight=FontWeight.Bold)}
                                else Glyph(if(library)"next" else "play",if(item.selected)Accent else Ivory,Modifier.size(23.dp))
                            }
                        }
                    }
                }
                if(s.onlineEntries.isEmpty()&&!s.loading&&s.notice.isBlank())item{Text("Нет доступных материалов",color=Quiet,modifier=Modifier.padding(20.dp))}
            }
        }
    }
}
@Composable internal fun OnlineControl(item:OnlineItem,act:(String,Boolean)->Unit,modifier:Modifier=Modifier){
    FocusTile(modifier.widthIn(max=280.dp).heightIn(min=46.dp),shape=RoundedCornerShape(12.dp),color=if(item.selected)Accent else Panel,onClick={if(!item.disabled)act(item.id,false)},onLong=if(item.disabled)null else ({act(item.id,true)}),enabled=!item.disabled){
        Column(Modifier.padding(horizontal=14.dp,vertical=10.dp),horizontalAlignment=Alignment.Start){
            Text(item.title,color=if(item.selected)Ink else Ivory,fontSize=14.sp,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)
            if(item.value.isNotBlank())Text(item.value,color=if(item.selected)Ink.copy(alpha=.8f) else Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
    }
}
