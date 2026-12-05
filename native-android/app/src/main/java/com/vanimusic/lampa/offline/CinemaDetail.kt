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

@Composable internal fun DetailPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,back:()->Unit){
    val primary=s.actions.firstOrNull{it.kind=="online"} ?: s.actions.firstOrNull{it.kind=="play"}
    val download=s.actions.firstOrNull{it.kind=="download"}
    val prefs=LocalUiPrefs.current
    val remaining=s.actions.filter{it.id!=primary?.id&&it.id!=download?.id&&(prefs.reactions||it.kind!="reaction")}
    val quick=remaining.filter{it.kind in setOf("bookmark","reaction","subscribe")}.distinctBy{it.kind}.take(3)
    val other=(remaining.filter{a->quick.none{it.id==a.id}}+s.extraActions).distinctBy{it.id}.filterNot{a->a.id==primary?.id||a.id==download?.id||quick.any{it.id==a.id}}
    var moreActions by remember(s.scope){mutableStateOf(false)}
    val gutter=if(wide)36.dp else 18.dp
    val scroll=rememberLazyListState()
    var expanded by rememberSaveable(s.scope){mutableStateOf(false)}
    val tv=LocalCinemaTv.current
    val drift by remember(tv,prefs.animation,prefs.advanced){derivedStateOf{if(!tv&&prefs.animation&&prefs.advanced&&scroll.firstVisibleItemIndex==0)scroll.firstVisibleItemScrollOffset*.06f else 0f}}
    val collapseOffset=with(androidx.compose.ui.platform.LocalDensity.current){120.dp.roundToPx()}
    val collapsed by remember(scroll,collapseOffset){derivedStateOf{scroll.firstVisibleItemIndex>0||scroll.firstVisibleItemScrollOffset>collapseOffset}}
    val toolbarAlpha by animateFloatAsState(if(collapsed).98f else .65f,tween(if(!prefs.animation)0 else if(tv)100 else 240),label="detailToolbar")
    Box(Modifier.fillMaxSize()){
    LazyColumn(Modifier.fillMaxSize(),state=scroll,contentPadding=PaddingValues(bottom=40.dp),verticalArrangement=Arrangement.spacedBy(if(wide)24.dp else 18.dp)){
        item(key="film"){
            Column{
                Box(Modifier.fillMaxWidth().height(if(wide)410.dp else 365.dp).clip(RoundedCornerShape(0.dp)).background(Ink)){
                    if(prefs.cover)Art(s.backdrop.ifBlank{s.poster},Modifier.matchParentSize().graphicsLayer{translationY=drift;scaleX=if(tv||!prefs.animation||!prefs.advanced)1f else 1.025f;scaleY=scaleX})
                    Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Color.Transparent,.33f to Color.Transparent,.49f to Ink.copy(alpha=.09f),.64f to Ink.copy(alpha=.34f),.80f to Ink.copy(alpha=.72f),.94f to Ink.copy(alpha=.96f),1f to Ink)))
                    if(wide)Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Ink.copy(alpha=.98f),Ink.copy(alpha=.61f),Color.Transparent))))
                    Row(Modifier.align(Alignment.BottomStart).fillMaxWidth(if(wide).74f else 1f).padding(horizontal=gutter,vertical=14.dp),verticalAlignment=Alignment.Bottom,horizontalArrangement=Arrangement.spacedBy(18.dp)){
                        if(wide&&prefs.poster&&s.poster.isNotBlank())Art(s.poster,Modifier.width(144.dp).aspectRatio(2f/3f).clip(RoundedCornerShape(12.dp)).border(1.dp,Ivory.copy(alpha=.12f),RoundedCornerShape(12.dp)))
                        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(9.dp)){
                            Text(s.title,color=Ivory,fontSize=if(wide)43.sp else 32.sp,fontWeight=FontWeight.Bold,lineHeight=if(wide)47.sp else 36.sp,maxLines=4,overflow=TextOverflow.Ellipsis,letterSpacing=(-1).sp)
                            Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(9.dp)){
                                if(s.rating.isNotBlank())Surface(shape=RoundedCornerShape(7.dp),color=Accent){Text("★ "+s.rating,Modifier.padding(horizontal=8.dp,vertical=4.dp),color=Ink,fontSize=13.sp,fontWeight=FontWeight.Bold)}
                                if(s.meta.isNotBlank())Text(s.meta,Modifier.weight(1f),color=Ivory.copy(alpha=.83f),fontSize=13.sp,lineHeight=19.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                            }
                            if(s.tagline.isNotBlank())Text(s.tagline,color=Quiet,fontSize=14.sp,lineHeight=20.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                        }
                    }
                }
                Column(Modifier.fillMaxWidth().padding(horizontal=gutter),verticalArrangement=Arrangement.spacedBy(10.dp)){
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                        if(primary!=null)FocusTile(Modifier.weight(1f).heightIn(min=56.dp),shape=RoundedCornerShape(15.dp),color=Accent,onClick={act(primary.id,false)},onLong={act(primary.id,true)}){
                            Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.Center){
                                Glyph("play",Ink,Modifier.size(22.dp));Spacer(Modifier.width(8.dp))
                                Text(primary.title,color=Ink,fontWeight=FontWeight.Bold,fontSize=16.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                            }
                        }
                        if(download!=null)FocusTile((if(primary==null)Modifier.weight(1f) else Modifier.widthIn(min=56.dp,max=if(wide)230.dp else 126.dp)).heightIn(min=56.dp),shape=RoundedCornerShape(15.dp),color=Panel,onClick={act(download.id,false)},onLong={act(download.id,true)}){
                            Row(Modifier.padding(horizontal=12.dp,vertical=15.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){Glyph("download",Ivory,Modifier.size(21.dp));Text(download.title,color=Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis)}
                        }
                    }
                    if(primary==null&&s.notice.isNotBlank())Text(s.notice,color=Quiet,fontSize=14.sp)
                }
                if(quick.isNotEmpty()||other.isNotEmpty())Row(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=12.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    quick.forEach{a->
                        FocusTile(Modifier.weight(1f).height(48.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(15.dp),color=if(a.selected)Raised else Panel,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                            Row(Modifier.fillMaxWidth().padding(vertical=10.dp,horizontal=6.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
                                ActionGlyph(a,if(a.selected)Accent else Ivory,Modifier.size(23.dp))
                                if(wide){Spacer(Modifier.width(6.dp));Text(a.title,Modifier.weight(1f,fill=false),fontSize=12.sp,color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis)}
                                else if(quick.size<=2){Spacer(Modifier.width(6.dp));Text(when(a.kind){"bookmark"->"Список";"reaction"->"Оценка";"subscribe"->"Следить";else->"Ещё"},fontSize=11.sp,color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis)}
                            }
                        }
                    }
                    if(other.isNotEmpty())FocusTile(Modifier.weight(1f).height(48.dp).semantics{contentDescription="Другие действия"},shape=RoundedCornerShape(15.dp),color=Panel,onClick={if(other.size==1&&other[0].kind=="more")act(other[0].id,false) else moreActions=true}){
                        Row(Modifier.padding(horizontal=8.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(6.dp)){Glyph("more",Ivory);if(quick.size<=2||wide)Text("Ещё",color=Ivory,fontSize=12.sp,maxLines=1)}
                    }
                }
                if(s.description.isNotBlank())Column(Modifier.padding(horizontal=gutter).then(if(LocalCinemaTv.current)Modifier else Modifier.animateContentSize(tween(280,easing=FastOutSlowInEasing))),verticalArrangement=Arrangement.spacedBy(7.dp)){
                    Text("Описание",color=Ivory,fontSize=22.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.4).sp)
                    Text(s.description,color=Quiet,fontSize=15.sp,lineHeight=23.sp,maxLines=if(expanded||wide)Int.MAX_VALUE else 4,overflow=TextOverflow.Ellipsis)
                    if(!wide&&s.description.length>175)FocusTile(Modifier.fillMaxWidth().heightIn(min=42.dp),shape=RoundedCornerShape(12.dp),color=Color.Transparent,onClick={expanded=!expanded}){Row(Modifier.fillMaxWidth().padding(12.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){Text(if(expanded)"Свернуть" else "Подробнее",color=Ivory,fontSize=13.sp);Spacer(Modifier.width(7.dp));Glyph("next",Quiet,Modifier.size(14.dp))}}
                }
            }
        }
        items(s.rows,key={it.id}){rail->RailView(rail,wide,act,detail=true)}
        if(s.headerActions.isNotEmpty())item(key="additional-actions"){
            Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
                Text("Подробнее",Modifier.padding(horizontal=gutter),color=Ivory,fontSize=21.sp,fontWeight=FontWeight.SemiBold)
                ActionStrip(s.headerActions.distinctBy{it.id},act,wide)
            }
        }
    }
    Box(Modifier.align(Alignment.TopCenter).fillMaxWidth().height(if(wide)124.dp else 116.dp).drawBehind{
        val a=toolbarAlpha
        drawRect(Brush.verticalGradient(0f to Ink.copy(alpha=a),.18f to Ink.copy(alpha=a*.96f),.38f to Ink.copy(alpha=a*.70f),.62f to Ink.copy(alpha=a*.32f),.84f to Ink.copy(alpha=a*.07f),1f to Color.Transparent))
    }){
        Row(Modifier.fillMaxWidth().padding(horizontal=gutter,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
            FocusTile(Modifier.size(44.dp).semantics{contentDescription="Назад"},shape=RoundedCornerShape(22.dp),color=Ink.copy(alpha=.72f),onClick=back){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}}
            AnimatedVisibility(collapsed,enter=fadeIn(),exit=fadeOut()){Text(s.title,color=Ivory,fontSize=18.sp,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)}
        }
    }
    }
    if(moreActions)DetailMoreMenu(s.title,other,wide,{moreActions=false}){id,longPress->moreActions=false;act(id,longPress)}
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun DetailMoreMenu(title:String,actions:List<Action>,wide:Boolean,dismiss:()->Unit,act:(String,Boolean)->Unit){
    if(wide)androidx.compose.ui.window.Dialog(onDismissRequest=dismiss){
        Surface(shape=RoundedCornerShape(20.dp),color=Panel,contentColor=Ivory,border=androidx.compose.foundation.BorderStroke(1.dp,Hairline)){
            DetailMoreContent(title,actions,act,dismiss)
        }
    }else ModalBottomSheet(onDismissRequest=dismiss,containerColor=Panel,contentColor=Ivory,shape=RoundedCornerShape(topStart=24.dp,topEnd=24.dp),dragHandle={Box(Modifier.padding(top=12.dp,bottom=8.dp).size(36.dp,4.dp).clip(RoundedCornerShape(2.dp)).background(Quiet.copy(alpha=.4f)))}){
        DetailMoreContent(title,actions,act,dismiss)
    }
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
