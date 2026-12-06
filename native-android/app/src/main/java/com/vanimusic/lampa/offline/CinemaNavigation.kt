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
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.semantics.selected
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

internal val mobileNavigation=listOf("home" to "Главная","search" to "Поиск","collection" to "Моё","plugins" to "Плагины","settings" to "Настройки")
@Composable internal fun NavigationRailContent(s:Screen,layout:CinemaLayout,cmd:(String,String)->Unit){
    Column(Modifier.width(layout.railWidth.dp).fillMaxHeight().background(Ink).verticalScroll(rememberScrollState()).padding(horizontal=6.dp,vertical=16.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(4.dp)){
        LampMark(Modifier.size(48.dp))
        Spacer(Modifier.height(16.dp))
        (mobileNavigation+("menu" to "Разделы")).forEach{(id,title)->NavItem(id,title,navSelected(s,id),Modifier.fillMaxWidth()){name,value->cmd(if(name=="settings"&&s.route=="settings")"back" else name,value)}}
    }
}

private fun navSelected(s:Screen,id:String)=when(s.route){"home"->id=="home";"catalog"->id==s.destination.ifBlank{"home"};"search"->id=="search";"extensions"->id=="plugins";"settings"->id=="settings";else->false}
private fun navGlyph(id:String)=when(id){"collection"->"bookmark";"plugins"->"plugin";else->id}
@Composable internal fun BottomNavigation(s:Screen,controls:List<Pair<String,String>>,cmd:(String,String)->Unit){
    val prefs=LocalUiPrefs.current
    val motion=prefs.animation&&!prefs.light
    val surface=if(prefs.black)Color.Black else Color(0xff241f1c)
    val shape=RoundedCornerShape(28.dp)
    val selectedIndex=controls.indexOfFirst{navSelected(s,it.first)}
    val position by animateFloatAsState(selectedIndex.coerceAtLeast(0).toFloat(),spring(dampingRatio=.88f,stiffness=Spring.StiffnessMedium),label="navigationCapsule")
    Surface(Modifier.fillMaxWidth().padding(horizontal=16.dp,vertical=10.dp),shape=shape,color=surface.copy(alpha=prefs.surfaceOpacity()),border=androidx.compose.foundation.BorderStroke(1.dp,Ivory.copy(alpha=.10f)),shadowElevation=if(prefs.light)0.dp else 5.dp){
        BoxWithConstraints(Modifier.fillMaxWidth().padding(6.dp)){
            if(controls.isNotEmpty()){
                val cell=(maxWidth-(2.dp*(controls.size-1)))/controls.size
                val x=if(motion)position.coerceIn(0f,(controls.size-1).toFloat()) else selectedIndex.coerceAtLeast(0).toFloat()
                if(selectedIndex>=0)Box(Modifier.offset(x=(cell+2.dp)*x).width(cell).height(54.dp).background(Accent.copy(alpha=.17f),RoundedCornerShape(20.dp)))
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(2.dp),verticalAlignment=Alignment.CenterVertically){
                    controls.forEach{(id,title)->
                        val selected=navSelected(s,id)
                        val tint by animateColorAsState(if(selected)Accent else Quiet,tween(if(motion)160 else 0),label="navTint")
                        FocusTile(Modifier.weight(1f).height(54.dp).semantics{contentDescription=title;this.selected=selected},shape=RoundedCornerShape(20.dp),color=Color.Transparent,onClick={if(!selected||id=="settings"||(id=="home"&&s.route!="home"))cmd(if(id=="settings"&&s.route=="settings")"back" else id,"")}){
                            Column(Modifier.fillMaxWidth().padding(horizontal=1.dp,vertical=3.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(3.dp)){
                                Glyph(navGlyph(id),tint,Modifier.size(22.dp))
                                Text(title,fontSize=10.sp,color=if(selected)Ivory else Quiet,fontWeight=if(selected)FontWeight.SemiBold else FontWeight.Medium,maxLines=1,overflow=TextOverflow.Ellipsis,lineHeight=12.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable internal fun NavItem(id:String,title:String,selected:Boolean,modifier:Modifier,cmd:(String,String)->Unit){
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    val tint by animateColorAsState(if(selected)Ivory else Quiet,tween(if(motion&&!tv)150 else 0),label="navigationTint")
    val interactive=LocalCinemaInteractive.current
    val directional=if(tv&&interactive)Modifier.onPreviewKeyEvent{event->if(event.type==KeyEventType.KeyUp&&event.key==Key.DirectionLeft){cmd("menu","");true}else event.type==KeyEventType.KeyDown&&event.key==Key.DirectionLeft}else Modifier
    FocusTile(modifier.then(directional).heightIn(min=56.dp).semantics{contentDescription=title;this.selected=selected},shape=RoundedCornerShape(CinemaGeometry.control),color=if(selected)Panel else Color.Transparent,onClick={cmd(id,"")}){
        Column(Modifier.fillMaxWidth().padding(vertical=4.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(4.dp)){
            Box(Modifier.height(29.dp).fillMaxWidth(),contentAlignment=Alignment.Center){Glyph(navGlyph(id),tint,Modifier.size(24.dp))}
            Text(title,fontSize=11.sp,fontWeight=if(selected)FontWeight.SemiBold else FontWeight.Normal,color=if(selected)Ivory else Quiet,maxLines=1,overflow=TextOverflow.Ellipsis,lineHeight=14.sp)
            Box(Modifier.width(18.dp).height(2.dp).background(if(selected)Accent else Color.Transparent,RoundedCornerShape(2.dp)))
        }
    }
}

@Composable internal fun SectionsDrawer(s:Screen,act:(String,Boolean)->Unit,cmd:(String,String)->Unit,background:@Composable ()->Unit){
    val tv=LocalCinemaTv.current
    val focus=remember{FocusRequester()}
    val motion=LocalUiPrefs.current.animation
    val currentCmd by rememberUpdatedState(cmd)
    val progress=remember(s.scope,motion){Animatable(if(tv||!motion)1f else 0f)}
    val groups=remember(s.actions){s.actions.filterNot{it.kind=="settings"||it.kind=="heading"}.distinctBy{it.id}.groupBy{optionGroup(it,true)}.toSortedMap()}
    LaunchedEffect(s.scope,motion){if(tv)runCatching{focus.requestFocus()};if(!tv&&motion)progress.animateTo(1f,tween(220,easing=FastOutSlowInEasing))}
    BoxWithConstraints(Modifier.fillMaxSize().semantics{contentDescription="Cinema screen: menu"}){
        val drawerWidth=CinemaLayout.from(maxWidth.value,maxHeight.value,tv).drawerWidth.dp
        background()
        Box(Modifier.fillMaxSize().drawBehind{drawRect(Color.Black.copy(alpha=.66f*progress.value))}.pointerInput(s.scope){detectTapGestures{currentCmd("menuclose","")}})
        Column(Modifier.width(drawerWidth).fillMaxHeight().graphicsLayer{translationX=if(tv)0f else -(1f-progress.value)*size.width}.clip(RoundedCornerShape(topEnd=28.dp,bottomEnd=28.dp)).background(Panel).padding(horizontal=12.dp,vertical=12.dp)){
            Row(Modifier.fillMaxWidth().padding(start=6.dp,bottom=8.dp),verticalAlignment=Alignment.CenterVertically){
                LampMark(Modifier.size(32.dp));Spacer(Modifier.width(8.dp))
                Text("Lampa",Modifier.weight(1f),fontSize=23.sp,fontWeight=FontWeight.SemiBold,color=Ivory,maxLines=1)
                FocusTile(Modifier.size(44.dp).focusRequester(focus).semantics{contentDescription="Закрыть разделы"},shape=RoundedCornerShape(50),color=Raised,onClick={cmd("menuclose","")}){Glyph("close",Quiet)}
            }
            HorizontalDivider(color=Hairline)
            LazyColumn(Modifier.weight(1f).fillMaxWidth(),contentPadding=PaddingValues(top=4.dp,bottom=8.dp),verticalArrangement=Arrangement.spacedBy(2.dp)){
                groups.forEach{(group,entries)->
                    item(key="drawer-heading-$group"){Text(when(group){0->"Моя коллекция";1->"Каталог";else->"Разделы"},Modifier.padding(start=12.dp,top=10.dp,bottom=4.dp),color=Quiet,fontSize=12.sp,fontWeight=FontWeight.Medium)}
                    items(entries,key={it.id}){a->
                        FocusTile(Modifier.fillMaxWidth().heightIn(min=if(tv)54.dp else 44.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(a.selected)Accent.copy(alpha=.15f) else Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                            Row(Modifier.fillMaxWidth().padding(horizontal=8.dp,vertical=8.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
                                Box(Modifier.width(3.dp).height(24.dp).background(if(a.selected)Accent else Color.Transparent,RoundedCornerShape(2.dp)))
                                Box(Modifier.size(32.dp).background(if(a.selected)Accent.copy(alpha=.12f) else Raised,RoundedCornerShape(10.dp)),contentAlignment=Alignment.Center){ActionGlyph(a,if(a.selected)Accent else Ivory,Modifier.size(20.dp))}
                                Text(a.title,Modifier.weight(1f),color=Ivory,fontSize=if(tv)17.sp else 15.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                            }
                        }
                    }
                }
            }
            HorizontalDivider(color=Hairline)
            FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),color=Raised,onClick={cmd("menu_settings","")}){
                Row(Modifier.fillMaxWidth().padding(horizontal=14.dp,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                    Glyph("settings",Quiet);Text("Настройки",color=Ivory,fontSize=15.sp)
                }
            }
        }
    }
}

@Composable internal fun Header(s:Screen,wide:Boolean,cmd:(String,String)->Unit,act:(String,Boolean)->Unit){
    var more by remember(s.scope){mutableStateOf(false)}
    val focus=remember{FocusRequester()}
    val plugins=s.headerActions.filter{it.kind!="notification"}
    val notification=s.headerActions.firstOrNull{it.kind=="notification"}
    val back=s.route !in setOf("home","search")&&s.scope!="language"
    val menu=s.route in setOf("home","catalog","search")
    val interactive=LocalCinemaInteractive.current
    LaunchedEffect(s.route,wide){if(wide&&interactive&&back)runCatching{focus.requestFocus()}}
    val onCommand by rememberUpdatedState(cmd)
    val swipe=if(!wide&&interactive&&s.route in setOf("home","catalog","search"))Modifier.pointerInput(s.scope){var travel=0f;detectHorizontalDragGestures(onDragStart={travel=0f},onDragEnd={if(travel < -48.dp.toPx())onCommand("menu","")},onDragCancel={travel=0f}){change,amount->travel+=amount;change.consume()}}else Modifier
    BoxWithConstraints(Modifier.fillMaxWidth()){
    val layout=CinemaLayout.from(maxWidth.value,if(wide)0f else 100000f,wide)
    val showNotification=notification!=null&&maxWidth>=(if(back&&menu)440.dp else if(menu)420.dp else 390.dp)
    val direct=plugins.take(layout.headerActions(maxWidth.value,back,menu,showNotification))
    val overflow=s.headerActions.filter{p->direct.none{it.id==p.id}&&(!showNotification||p.id!=notification?.id)}
    val homeActions=if(s.route=="home"&&s.rows.isNotEmpty())s.actions.filter{a->s.headerActions.none{it.id==a.id}} else emptyList()
    Row(Modifier.fillMaxWidth().then(swipe).heightIn(min=layout.headerHeight.dp).padding(horizontal=layout.gutter.dp,vertical=8.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
        if(back){
            FocusTile(Modifier.size(44.dp).focusRequester(focus).semantics{contentDescription="Назад"},shape=RoundedCornerShape(22.dp),color=Color.Transparent,onClick={cmd("back","")}){
                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("back")}
            }
        }
        if(menu)FocusTile(Modifier.size(if(wide)42.dp else 38.dp).semantics{contentDescription="Разделы"},shape=RoundedCornerShape(CinemaGeometry.control),color=Panel,onClick={cmd("menu","")}){Glyph("menu",Ivory)}
        Column(Modifier.weight(1f)){
            if(s.route=="home"){
                Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(5.dp)){
                    LampMark(Modifier.size(36.dp))
                    Text("Lampa",fontSize=if(layout.compact)24.sp else 28.sp,fontWeight=FontWeight.Bold,letterSpacing=(-1.2).sp,color=Ivory,maxLines=1)
                }
            } else Text(s.title.ifBlank{"Lampa"},fontSize=if(wide)27.sp else 22.sp,fontWeight=FontWeight.SemiBold,color=Ivory,maxLines=1,overflow=TextOverflow.Ellipsis,lineHeight=27.sp,letterSpacing=(-.5).sp)
        }
        notification?.takeIf{showNotification}?.let{a->FocusTile(Modifier.size(44.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(22.dp),color=Color.Transparent,onClick={act(a.id,false)}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("subscribe",Quiet)}}}
        direct.forEach{a->FocusTile(Modifier.size(if(wide)48.dp else 38.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(20.dp),color=Panel.copy(alpha=.72f),onClick={act(a.id,false)},onLong={act(a.id,true)}){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){ActionGlyph(a,Ivory,Modifier.size(22.dp))}}}
        if(overflow.isNotEmpty()||homeActions.isNotEmpty()||menu)FocusTile(Modifier.size(44.dp).semantics{contentDescription="Дополнительно"},shape=RoundedCornerShape(22.dp),color=Color.Transparent,onClick={more=true}){
            Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("more",Ivory)}
        }
        if(s.route=="home"&&wide){
            FocusTile(Modifier.size(44.dp).focusRequester(focus).semantics{contentDescription="Поиск"},shape=RoundedCornerShape(22.dp),color=Panel.copy(alpha=.72f),onClick={cmd("search","")}){
                Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){Glyph("search")}
            }
        }
    }
    LaunchedEffect(interactive){if(!interactive)more=false}
    if(more&&interactive) CinemaSheet(dismiss={more=false}) {
            LazyColumn(Modifier.fillMaxWidth().heightIn(max=440.dp).padding(12.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
                item{CinemaHeading("Действия",modifier=Modifier.padding(12.dp))}
                if(menu)item(key="sections"){FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),color=Panel,onClick={more=false;cmd("menu","")}){Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Glyph("menu",Accent);Text("Все разделы",color=Ivory,fontSize=16.sp)}}}
                if(s.route=="home"||s.route=="catalog")item{FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Color.Transparent,onClick={more=false;cmd("refresh","")}){Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Glyph("sync",Quiet);Text("Обновить каталог",color=Ivory,fontSize=16.sp)}}}
                if(s.route=="home"||s.route=="catalog")item{FocusTile(Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Color.Transparent,onClick={more=false;cmd("settings","")}){Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){Glyph("settings",Ivory);Text("Настройки",color=Ivory,fontSize=16.sp)}}}
                if(overflow.isNotEmpty())item(key="header-actions-label"){Text("Расширения и сервисы",Modifier.padding(horizontal=12.dp,vertical=8.dp),color=Quiet,fontSize=12.sp)}
                items(overflow.mapIndexed{index,a->a.copy(title=extensionActionTitle(a,index))},key={it.id}){a->OptionRow(a,{id,longPress->more=false;act(id,longPress)},false)}
                if(homeActions.isNotEmpty())item(key="home-actions-label"){Text("Дополнительно на главной",Modifier.padding(horizontal=12.dp,vertical=8.dp),color=Quiet,fontSize=12.sp)}
                items(homeActions,key={"home:"+it.id}){a->OptionRow(a,{id,longPress->more=false;act(id,longPress)},false)}
            }
    }
}
}
