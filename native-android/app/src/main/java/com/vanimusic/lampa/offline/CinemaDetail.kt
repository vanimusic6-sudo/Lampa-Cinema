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
import androidx.compose.ui.draw.blur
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

@Composable internal fun DetailPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,back:()->Unit){
    val prefs=LocalUiPrefs.current
    val actions=remember(s.actions,s.extraActions,s.headerActions,prefs.reactions){detailActions(s,prefs.reactions)}
    val (primary,download,quick,other)=actions
    val comments=remember(s.actions,s.extraActions){(s.actions+s.extraActions).distinctBy{it.id}.filter{it.kind in setOf("comment","comment_add","comments")}}
    var moreActions by remember(s.scope){mutableStateOf(false)}
    val gutter=if(wide)36.dp else 18.dp
    val scroll=rememberLazyListState()
    var expanded by rememberSaveable(s.scope){mutableStateOf(false)}
    var truncated by remember(s.scope,s.description){mutableStateOf(false)}
    val tv=LocalCinemaTv.current
    val drift by remember(tv,prefs.animation,prefs.advanced,prefs.light){derivedStateOf{if(!tv&&prefs.animation&&prefs.advanced&&!prefs.light&&scroll.firstVisibleItemIndex==0)scroll.firstVisibleItemScrollOffset*.06f else 0f}}
    val collapseOffset=with(androidx.compose.ui.platform.LocalDensity.current){120.dp.roundToPx()}
    val collapsed by remember(scroll,collapseOffset){derivedStateOf{scroll.firstVisibleItemIndex>0||scroll.firstVisibleItemScrollOffset>collapseOffset}}
    val toolbarAlpha by animateFloatAsState(if(collapsed).98f else if(wide).65f else .08f,tween(if(!prefs.animation)0 else if(tv)100 else 240),label="detailToolbar")
    BoxWithConstraints(Modifier.fillMaxSize()){
    val showPoster=prefs.poster&&s.poster.isNotBlank()
    val showBackdrop=prefs.cover&&s.backdrop.isNotBlank()
    val portraitArt=!wide&&showPoster&&(!showBackdrop||prefs.cardStyle=="old")
    val artHeight=if(wide||prefs.cardStyle=="old")CinemaLayout.detailArtHeight(maxWidth.value,maxHeight.value,wide,portraitArt).dp else minOf(430.dp,(maxHeight*.56f).coerceAtLeast(180.dp),(maxWidth*1.12f).coerceAtLeast(180.dp))
    val statusHeight=if(tv)0.dp else WindowInsets.safeDrawing.asPaddingValues().calculateTopPadding()
    val heroHeight=if(showPoster||showBackdrop)artHeight+statusHeight else 0.dp
    val titleInHero=wide&&heroHeight>=320.dp
    LazyColumn(Modifier.fillMaxSize(),state=scroll,contentPadding=PaddingValues(bottom=40.dp),verticalArrangement=Arrangement.spacedBy(if(wide)24.dp else 18.dp)){
        item(key="film"){
            Column{
                Box(Modifier.fillMaxWidth()){
                    val atmosphere=if(portraitArt)s.poster else if(showBackdrop)s.backdrop else s.poster.takeIf{showPoster}.orEmpty()
                    if(atmosphere.isNotBlank()&&prefs.background){
                        if(!wide)DetailAtmosphere(atmosphere,heroHeight,statusHeight,drift,Modifier.matchParentSize())
                        else {
                            Art(atmosphere,Modifier.matchParentSize().blur(30.dp),ContentScale.Crop)
                            Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Ink.copy(alpha=.35f),.45f to Ink.copy(alpha=.64f),1f to Ink)))
                        }
                    }
                Column{
                if(heroHeight>0.dp&&!wide){
                    Box(Modifier.fillMaxWidth().height(heroHeight)){
                        if(!prefs.background)Art(if(portraitArt)s.poster else if(showBackdrop)s.backdrop else s.poster,Modifier.matchParentSize())
                        Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Ink.copy(alpha=.10f),.48f to Color.Transparent,1f to Ink.copy(alpha=.82f))))
                        Column(Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal=gutter,vertical=16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                            if(s.rating.isNotBlank())Box(Modifier.clip(RoundedCornerShape(8.dp)).background(Accent.copy(alpha=.18f))){Text("★ "+s.rating,Modifier.padding(horizontal=9.dp,vertical=5.dp),color=Accent,fontSize=13.sp,fontWeight=FontWeight.SemiBold)}
                            Text(s.title,color=Ivory,fontSize=30.sp,lineHeight=34.sp,fontWeight=FontWeight.Bold,maxLines=2,overflow=TextOverflow.Ellipsis)
                            if(s.meta.isNotBlank())Text(s.meta,color=Ivory.copy(alpha=.82f),fontSize=13.sp,lineHeight=18.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                        }
                    }
                }
                if(heroHeight>0.dp&&wide)Box(Modifier.fillMaxWidth().height(heroHeight).clip(RoundedCornerShape(0.dp)).background(Ink)){
                    val image=if(showBackdrop)s.backdrop else s.poster
                    if(image.isNotBlank()&&!portraitArt)Art(image,Modifier.matchParentSize().graphicsLayer{translationY=drift.coerceAtMost(10.dp.toPx());scaleX=if(tv||!prefs.animation||!prefs.advanced)1f else 1.025f;scaleY=scaleX},if(!showBackdrop)ContentScale.Fit else ContentScale.Crop){
                        Text(s.title,Modifier.padding(24.dp),color=Quiet,fontSize=22.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center,maxLines=4,overflow=TextOverflow.Ellipsis)
                    }
                    Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Ink.copy(alpha=if(portraitArt).46f else .16f),.24f to Ink.copy(alpha=if(portraitArt).32f else 0f),.70f to Ink.copy(alpha=if(portraitArt).65f else 0f),1f to Ink)))
                    if(wide)Box(Modifier.matchParentSize().background(Brush.horizontalGradient(0f to Ink,.34f to Ink.copy(alpha=.72f),.78f to Color.Transparent)))
                    if(titleInHero)Row(Modifier.align(Alignment.BottomStart).fillMaxWidth(.76f).padding(horizontal=gutter,vertical=20.dp),verticalAlignment=Alignment.Bottom,horizontalArrangement=Arrangement.spacedBy(24.dp)){
                        if(showPoster&&showBackdrop)Art(s.poster,Modifier.width((heroHeight*.48f).coerceIn(150.dp,240.dp)).aspectRatio(2f/3f).clip(RoundedCornerShape(12.dp)))
                        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(10.dp)){
                            DetailTitle(s,true)
                        }
                    }
                }
                if(!titleInHero&&(wide||heroHeight==0.dp))Column(Modifier.fillMaxWidth().padding(top=if(heroHeight==0.dp)72.dp+statusHeight else 6.dp,bottom=8.dp,start=gutter,end=gutter),horizontalAlignment=Alignment.Start,verticalArrangement=Arrangement.spacedBy(6.dp)){
                    DetailTitle(s,wide)
                }
                Column(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=6.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                        if(primary!=null)FocusTile(Modifier.weight(1f).heightIn(min=56.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Accent,onClick={act(primary.id,false)},onLong={act(primary.id,true)}){
                            Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                                Glyph("play",Ink,Modifier.size(22.dp));Spacer(Modifier.width(8.dp))
                                Text(primary.title,Modifier.weight(1f,fill=false),color=Ink,fontWeight=FontWeight.SemiBold,fontSize=15.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                            }
                        }
                        if(download!=null)FocusTile((if(primary==null)Modifier.weight(1f) else Modifier.widthIn(min=64.dp,max=if(wide)230.dp else 140.dp)).heightIn(min=56.dp),shape=RoundedCornerShape(16.dp),color=Raised,onClick={act(download.id,false)},onLong={act(download.id,true)}){
                            Row(Modifier.padding(horizontal=12.dp,vertical=15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){Glyph("download",Ivory,Modifier.size(21.dp));Text(download.title,Modifier.weight(1f,fill=false),color=Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis)}
                        }
                    }
                    if(primary==null&&download==null&&s.notice.isNotBlank())Text(s.notice,color=Quiet,fontSize=14.sp)
                }
                if(quick.isNotEmpty()||other.isNotEmpty())Row(Modifier.fillMaxWidth().padding(horizontal=gutter).padding(top=4.dp,bottom=6.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    quick.forEach{a->
                        FocusTile(Modifier.weight(1f).heightIn(min=64.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(CinemaGeometry.control),color=if(a.selected)Accent.copy(alpha=.16f) else Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                            Column(Modifier.fillMaxWidth().padding(horizontal=3.dp,vertical=4.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(4.dp)){
                                ActionGlyph(a,if(a.selected)Accent else Ivory,Modifier.size(23.dp))
                                Text(when(a.kind){"bookmark"->"Список";"reaction"->"Оценка";"subscribe"->"Следить";"trailer"->"Трейлер";else->a.title},fontSize=if(quick.size>=4)10.sp else 12.sp,color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis)
                            }
                        }
                    }
                    if(other.isNotEmpty())FocusTile(Modifier.weight(1f).heightIn(min=64.dp).semantics{contentDescription="Другие действия"},shape=RoundedCornerShape(CinemaGeometry.control),color=Panel,onClick={if(other.size==1&&other[0].kind=="more")act(other[0].id,false) else moreActions=true}){
                        Column(Modifier.fillMaxWidth(),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(4.dp)){Glyph("more",Ivory);Text("Ещё",color=Ivory,fontSize=12.sp,maxLines=1)}
                    }
                }
                }
                }
                val synopsis=remember(s.tagline,s.description){detailSynopsis(s.tagline,s.description)}
                if(synopsis.first.isNotBlank()||synopsis.second.isNotBlank())Column(Modifier.fillMaxWidth().padding(horizontal=gutter).padding(top=16.dp).then(if(LocalCinemaTv.current)Modifier else Modifier.animateContentSize(tween(280,easing=FastOutSlowInEasing))),verticalArrangement=Arrangement.spacedBy(9.dp)){
                    Text("Описание",color=Ivory,fontSize=20.sp,fontWeight=FontWeight.SemiBold)
                    if(synopsis.first.isNotBlank())Text(synopsis.first,color=Accent,fontSize=14.sp,lineHeight=20.sp,fontStyle=androidx.compose.ui.text.font.FontStyle.Italic)
                    if(synopsis.second.isNotBlank())Text(synopsis.second,color=Quiet,fontSize=15.sp,lineHeight=23.sp,maxLines=if(expanded||wide)Int.MAX_VALUE else 4,overflow=TextOverflow.Ellipsis,onTextLayout={if(!expanded&&!wide)truncated=it.hasVisualOverflow})
                    if(synopsis.second.isNotBlank()&&!wide&&(truncated||expanded))FocusTile(Modifier.fillMaxWidth().heightIn(min=42.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Color.Transparent,onClick={expanded=!expanded}){Row(Modifier.fillMaxWidth().padding(12.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){Text(if(expanded)"Свернуть" else "Подробнее",color=Ivory,fontSize=13.sp);Spacer(Modifier.width(7.dp));Glyph("next",Quiet,Modifier.size(14.dp))}}
                }
            }
        }
        if(comments.isNotEmpty())item(key="comments"){
            Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
                Row(Modifier.fillMaxWidth().padding(horizontal=gutter),verticalAlignment=Alignment.CenterVertically){
                    Text("Комментарии",Modifier.weight(1f),color=Ivory,fontSize=20.sp,fontWeight=FontWeight.SemiBold)
                    comments.firstOrNull{it.kind=="comments"}?.let{a->FocusTile(Modifier.heightIn(min=40.dp),color=Color.Transparent,onClick={act(a.id,false)}){Text("Все",Modifier.padding(horizontal=12.dp),color=Quiet,fontSize=13.sp)}}
                }
                if(comments.any{it.kind!="comments"})BoxWithConstraints(Modifier.fillMaxWidth()){
                    val cardWidth=(maxWidth*.74f).coerceIn(180.dp,320.dp)
                    LazyRow(contentPadding=PaddingValues(horizontal=gutter),horizontalArrangement=Arrangement.spacedBy(12.dp)){
                        items(comments.filter{it.kind!="comments"},key={it.id}){a->
                            FocusTile(Modifier.width(cardWidth).height(146.dp),shape=RoundedCornerShape(22.dp),color=Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                                Column(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
                                    Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                                        Box(Modifier.size(30.dp).background(Raised,RoundedCornerShape(50)),contentAlignment=Alignment.Center){Glyph("comments",Accent,Modifier.size(17.dp))}
                                        Text(if(a.kind=="comment_add")"Ваше мнение" else "Отзыв",color=Quiet,fontSize=12.sp)
                                    }
                                    Text(if(a.kind=="comment_add")"Написать комментарий" else a.title,Modifier.weight(1f),color=Ivory,fontSize=14.sp,lineHeight=20.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                                }
                            }
                        }
                    }
                }
            }
        }
        items(s.rows.filterNot{rail->rail.cards.isEmpty()&&rail.actions.isNotEmpty()&&rail.actions.all{a->a.kind in setOf("comment","comment_add","comments")}},key={it.id}){rail->RailView(rail,wide,act,detail=true)}
    }
    Box(Modifier.align(Alignment.TopCenter).fillMaxWidth().height((if(wide)92.dp else 84.dp)+statusHeight).drawBehind{
        val a=toolbarAlpha
        drawRect(Brush.verticalGradient(0f to Ink.copy(alpha=a),.18f to Ink.copy(alpha=a*.96f),.38f to Ink.copy(alpha=a*.70f),.62f to Ink.copy(alpha=a*.32f),.84f to Ink.copy(alpha=a*.07f),1f to Color.Transparent))
    }){
        Row(Modifier.fillMaxWidth().padding(top=statusHeight).padding(horizontal=gutter,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},shape=RoundedCornerShape(22.dp),color=Ink.copy(alpha=.72f),onClick=back){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}}
            AnimatedVisibility(collapsed,enter=fadeIn(),exit=fadeOut()){Text(s.title,color=Ivory,fontSize=18.sp,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)}
        }
    }
    }
    LaunchedEffect(other.isEmpty()){if(other.isEmpty())moreActions=false}
    if(moreActions&&other.isNotEmpty())DetailMoreMenu(s.title,other,wide,{moreActions=false}){id,longPress->moreActions=false;act(id,longPress)}
}

@Composable private fun DetailTitle(s:Screen,wide:Boolean,center:Boolean=false){
    val alignment=if(center)androidx.compose.ui.text.style.TextAlign.Center else androidx.compose.ui.text.style.TextAlign.Start
    Text(s.title,color=Ivory,fontSize=if(wide)40.sp else 28.sp,fontWeight=FontWeight.Bold,lineHeight=if(wide)44.sp else 32.sp,maxLines=3,overflow=TextOverflow.Ellipsis,letterSpacing=(-.8).sp,textAlign=alignment)
    val parts=remember(s.meta){detailMetadata(s.meta)}
    val lead=listOf(s.rating.takeIf{it.isNotBlank()}?.let{"★ "+it}.orEmpty(),parts.first).filter{it.isNotBlank()}.joinToString("  ·  ")
    if(lead.isNotBlank())Text(lead,color=Ivory.copy(alpha=.86f),fontSize=14.sp,fontWeight=FontWeight.Medium,lineHeight=19.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
    if(parts.second.isNotBlank())Text(parts.second,color=Quiet,fontSize=13.sp,lineHeight=18.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
}

@Composable private fun DetailMoreMenu(title:String,actions:List<Action>,wide:Boolean,dismiss:()->Unit,act:(String,Boolean)->Unit){
    CinemaSheet(dismiss){DetailMoreContent(title,actions,act,dismiss)}
}
@Composable private fun DetailMoreContent(title:String,actions:List<Action>,act:(String,Boolean)->Unit,dismiss:()->Unit){
    val playback=actions.filter{it.kind in setOf("play","online","torrent","trailer","download")}
    val card=actions.filter{it.kind in setOf("more","bookmark","reaction","subscribe")}
    val extensions=actions.filter{a->playback.none{it.id==a.id}&&card.none{it.id==a.id}}
    var expanded by remember{mutableStateOf(false)}
    LazyColumn(Modifier.fillMaxWidth().heightIn(max=460.dp),contentPadding=PaddingValues(start=16.dp,end=16.dp,top=4.dp,bottom=20.dp),verticalArrangement=Arrangement.spacedBy(2.dp)){
        item(key="heading"){
            Row(Modifier.fillMaxWidth().padding(horizontal=6.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically){
                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){Text("Ещё",fontSize=23.sp,fontWeight=FontWeight.SemiBold,color=Ivory);Text(title,color=Quiet,fontSize=13.sp,maxLines=1,overflow=TextOverflow.Ellipsis)}
                TextButton(onClick=dismiss){Text("Закрыть",color=Accent)}
            }
        }
        if(playback.isNotEmpty()){
            item(key="viewing"){Text("Просмотр",Modifier.padding(start=10.dp,top=8.dp,bottom=5.dp),color=Quiet,fontSize=12.sp,fontWeight=FontWeight.Medium)}
            items(playback,key={it.id}){a->DetailMenuRow(a,act)}
        }
        if(card.isNotEmpty()){
            item(key="card"){Text("Карточка",Modifier.padding(start=10.dp,top=14.dp,bottom=5.dp),color=Quiet,fontSize=12.sp,fontWeight=FontWeight.Medium)}
            items(card,key={it.id}){a->DetailMenuRow(if(a.kind=="more")a.copy(title="Действия карточки",description="",glyph="settings") else a,act)}
        }
        if(extensions.isNotEmpty()){
            item(key="extensions"){FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp).padding(top=6.dp),shape=RoundedCornerShape(10.dp),color=Color.Transparent,onClick={expanded=!expanded}){
                Row(Modifier.fillMaxWidth().padding(horizontal=10.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Glyph("plugin",Quiet);Text("Дополнения",Modifier.weight(1f),color=Ivory,fontSize=15.sp,fontWeight=FontWeight.Medium);Text(extensions.size.toString(),color=Quiet,fontSize=12.sp);Glyph(if(expanded)"back" else "next",Quiet,Modifier.size(16.dp))}
            }}
            if(expanded)items(extensions,key={it.id}){a->DetailMenuRow(a,act)}
        }
    }
}
@Composable private fun DetailMenuRow(a:Action,act:(String,Boolean)->Unit){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=50.dp),shape=RoundedCornerShape(11.dp),color=if(a.selected)Raised else Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
        Row(Modifier.fillMaxWidth().padding(horizontal=10.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            if(a.kind=="more")Glyph("settings",Quiet,Modifier.size(22.dp)) else ActionGlyph(a,if(a.selected)Accent else Quiet,Modifier.size(22.dp))
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                Text(a.title,color=Ivory,fontSize=15.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis)
                if(a.value.isNotBlank())Text(a.value,color=Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            }
            if(a.selected)Glyph("check",Accent,Modifier.size(17.dp))
        }
    }
}
