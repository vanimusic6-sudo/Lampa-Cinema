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

@Composable internal fun SearchPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    var query by rememberSaveable(s.scope){mutableStateOf(s.query)}
    var lastSent by rememberSaveable(s.scope){mutableStateOf(normalizedQuery(s.query))}
    val currentCmd by rememberUpdatedState(cmd)
    val interactive=LocalCinemaInteractive.current
    val normalized=normalizedQuery(query)
    val pending=normalized!=normalizedQuery(s.query)
    val waiting=pending&&normalized.length>=3
    val keyboard=LocalSoftwareKeyboardController.current
    val focus=remember{FocusRequester()}
    LaunchedEffect(s.scope){if(wide&&interactive)runCatching{focus.requestFocus()}}
    LaunchedEffect(normalized,s.scope,interactive){if(!interactive)return@LaunchedEffect;delay(250);if(normalized!=lastSent){lastSent=normalized;currentCmd("query",normalized)}}
    val sources=s.actions.filter{it.kind=="source"}
    val history=s.actions.filter{it.kind=="history"}
    val other=s.actions.filter{it.kind!="source"&&it.kind!="history"&&it.kind!="heading"}
    val hasFilms=remember(s.rows){s.rows.any{it.cards.isNotEmpty()}}
    val ordered=remember(s.rows){s.rows.sortedBy{when(it.media){"movie"->0;"tv"->1;"anime"->2;"person"->3;else->4}}}
    val gutter=if(wide)40.dp else 18.dp
    Column(Modifier.fillMaxSize()){
        Text("Поиск по каталогу",Modifier.padding(horizontal=gutter,vertical=8.dp),color=Ivory,fontSize=24.sp,fontWeight=FontWeight.SemiBold)
        OutlinedTextField(query,{query=it.take(256)},Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=8.dp).focusRequester(focus),
            placeholder={Text("Фильм, сериал, актёр",color=Quiet)},singleLine=true,enabled=interactive,shape=RoundedCornerShape(CinemaGeometry.control),
            leadingIcon={Glyph("search",Quiet)},trailingIcon={if(query.isNotEmpty())IconButton(onClick={query=""}){Glyph("close",Quiet)}},
            keyboardOptions=KeyboardOptions(imeAction=ImeAction.Search),keyboardActions=KeyboardActions(onSearch={lastSent=normalized;currentCmd("query",normalized);keyboard?.hide()}),
            colors=OutlinedTextFieldDefaults.colors(focusedTextColor=Ivory,unfocusedTextColor=Ivory,focusedBorderColor=Accent,unfocusedBorderColor=Hairline,cursorColor=Accent,focusedContainerColor=Panel,unfocusedContainerColor=Panel))
        if(sources.isNotEmpty())LazyRow(contentPadding=PaddingValues(horizontal=gutter,vertical=6.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
            items(sources,key={it.id}){a->FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(a.selected)Ivory else Raised,onClick={act(a.id,false)}){Text(listOf(a.title,a.value.takeIf{query.length>=3&&it!="0"}.orEmpty()).filter{it.isNotBlank()}.joinToString(" · "),Modifier.padding(horizontal=14.dp,vertical=10.dp),color=if(a.selected)Ink else Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium)}}
        }
        LazyVerticalGrid(columns=if(wide)GridCells.Adaptive(168.dp) else GridCells.Fixed(2),modifier=Modifier.weight(1f).fillMaxWidth(),contentPadding=PaddingValues(horizontal=gutter,vertical=12.dp),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalArrangement=Arrangement.spacedBy(16.dp)){
            if(query.isBlank()&&history.isNotEmpty())item(key="history",span={GridItemSpan(maxLineSpan)}){
                Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                    Text("Недавние запросы",Modifier,color=Ivory,fontSize=18.sp,fontWeight=FontWeight.SemiBold)
                    LazyRow(horizontalArrangement=Arrangement.spacedBy(8.dp)){
                        items(history,key={it.id}){h->FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Raised,onClick={query=h.title;lastSent=normalizedQuery(h.title);act(h.id,false)},onLong={act(h.id,true)}){Text(h.title,Modifier.padding(horizontal=14.dp,vertical=10.dp),color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis,fontSize=14.sp)}}
                    }
                }
            }
            if(waiting||(s.loading&&!hasFilms))item(key="search-loading",span={GridItemSpan(maxLineSpan)}){Row(Modifier.fillMaxWidth().padding(24.dp),horizontalArrangement=Arrangement.Center){CircularProgressIndicator(Modifier.size(24.dp),color=Accent,strokeWidth=2.dp)}}
            if((normalized.length<3||!hasFilms||pending)&&!s.loading&&!waiting)item(key="search-empty",span={GridItemSpan(maxLineSpan)}){
                Column(Modifier.fillMaxWidth().padding(vertical=20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                    if(query.isNotBlank())CinemaHeading(if(query.length<3)"Введите ещё немного" else "Ничего не найдено")
                    Text(if(query.isBlank())"Название фильма, сериала или имя актёра" else if(query.length<3)"Для поиска нужно не менее трёх символов" else s.notice.ifBlank{"Попробуйте другое название"},color=Quiet,fontSize=14.sp,lineHeight=20.sp)
                }
            }
            if(!pending&&normalized.length>=3)ordered.forEach{rail->
                if(rail.cards.isNotEmpty()){
                    item(key="heading:"+rail.id,span={GridItemSpan(maxLineSpan)}){
                        Text(rail.title.ifBlank{"Результаты"},Modifier.padding(top=10.dp,bottom=2.dp),color=Ivory,fontSize=19.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                    }
                    if(rail.cards.all{it.shape=="poster"}){
                        items(rail.cards,key={rail.id+":film:"+it.id}){f->FilmTile(f,wide,{id,longPress->keyboard?.hide();act(id,longPress)},Modifier.fillMaxWidth())}
                    }else item(key="rail:"+rail.id,span={GridItemSpan(maxLineSpan)}){RailView(rail.copy(title=""),wide,{id,longPress->keyboard?.hide();act(id,longPress)})}
                }
                if(rail.actions.isNotEmpty()&&rail.cards.all{it.shape=="poster"})item(key="actions:"+rail.id,span={GridItemSpan(maxLineSpan)}){ActionStrip(rail.actions,act,wide,innerPadding=false)}
            }
            if(!waiting&&s.loading&&hasFilms)item(key="search-progress",span={GridItemSpan(maxLineSpan)}){Row(Modifier.fillMaxWidth().padding(16.dp),horizontalArrangement=Arrangement.Center){CircularProgressIndicator(Modifier.size(24.dp),color=Accent,strokeWidth=2.dp)}}
            if(other.isNotEmpty())item(key="search-actions",span={GridItemSpan(maxLineSpan)}){ActionStrip(other,act,wide,innerPadding=false)}
        }
    }
}
