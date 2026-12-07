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

@Composable internal fun Catalogue(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,nextPage:()->Unit,prefetch:(Int)->Unit,topInset:androidx.compose.ui.unit.Dp=0.dp,bottomInset:androidx.compose.ui.unit.Dp=22.dp,openMenu:()->Unit,reload:()->Unit,navigate:(String,String)->Unit){
    val gridState=rememberLazyGridState()
    val listState=rememberLazyListState()
    val isGrid=s.route=="catalog"&&s.destination!="collection"&&s.rows.size==1&&s.rows.first().cards.isNotEmpty()&&s.rows.first().cards.all{it.shape=="poster"}
    val nearEnd by remember(isGrid,gridState,listState){derivedStateOf{if(isGrid){val l=gridState.layoutInfo;l.totalItemsCount>0&&(l.visibleItemsInfo.maxOfOrNull{it.index}?:-1)>=l.totalItemsCount-12}else{val l=listState.layoutInfo;l.totalItemsCount>0&&(l.visibleItemsInfo.maxOfOrNull{it.index}?:-1)>=l.totalItemsCount-4}}}
    val interactive=LocalCinemaInteractive.current
    val home=s.route=="home"
    val collection=s.destination=="collection"
    val prefs=LocalUiPrefs.current
    val heroes=remember(s.rows,home){if(home)homeHeroFilms(s.rows).filter{it.canBookmark} else emptyList()}
    val headerItems=homeHeaderCount(home,!home&&s.actions.isNotEmpty()&&s.rows.isNotEmpty())
    // Keep four rows beyond the visible rows. Quantize demand to pairs of rows
    // so a moving viewport does not issue a command for every pixel or frame.
    val target by remember(listState,headerItems,s.rows.size){derivedStateOf{
        catalogueTarget(listState.layoutInfo.visibleItemsInfo.maxOfOrNull{it.index}?:-1,headerItems,s.rows.size)
    }}
    LaunchedEffect(interactive,home,target,s.canLoadMore,s.pageError,s.scope){
        if(interactive&&home&&s.canLoadMore&&!s.pageError&&target>s.rows.size)prefetch(target)
    }
    LaunchedEffect(interactive,home,nearEnd,s.pageRevision,s.canLoadMore,s.loading,s.pageError){
        if(interactive&&!home&&!collection&&nearEnd&&s.canLoadMore&&!s.loading&&!s.pageError)nextPage()
    }
    if(home){
        com.example.ui.screens.HomeScreen(
            state=listState,
            heroContent={
                if(!prefs.light){
                    if(heroes.isNotEmpty())GeminiHero(heroes,act,navigate)
                    else if(!s.offline&&(s.loading||s.canLoadMore||!s.ready))HeroPlaceholder(wide)
                }
            },
            genreContent={GeminiGenreStrip(navigate)},
            railsContent={
                items(s.rows,key={it.id}){rail->GeminiRail(rail,wide,act,navigate)}
                if(s.loading||s.pageError)item(key="home-more"){PageStatus(s,nextPage)}
                if(s.rows.isEmpty()&&!s.loading)item(key="home-empty"){
                    Column(Modifier.fillMaxWidth().padding(24.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                        Text(s.notice.ifBlank{"Каталог недоступен"},color=Quiet)
                        if(s.offline)CinemaButton("Открыть разделы","menu",onClick=openMenu)
                        else CinemaButton("Обновить","sync",onClick=reload)
                    }
                }
            }
        )
    } else if(collection){
        // Preserve engine collection actions and scroll demand in the original
        // Gemini collection shell. Use one lazy list, not a nested vertical list.
        com.example.ui.screens.CollectionScreen(
            state=listState,
            headerContent={CollectionLinks(s.collectionSection,wide,navigate,false,s.downloadsAvailable)},
            collectionContent={
                if(s.actions.isNotEmpty())item(key="collection-actions"){ActionStrip(s.actions,act,wide)}
                items(s.rows,key={it.id}){rail->GeminiRail(rail,wide,act,navigate,onNearEnd=if(interactive&&s.canLoadMore&&!s.loading&&!s.pageError)nextPage else null)}
                if(s.loading||s.pageError)item(key="collection-progress"){PageStatus(s,nextPage)}
                if(s.rows.isEmpty()&&!s.loading)item(key="collection-empty"){
                    Text(s.notice.ifBlank{"В этой коллекции пока ничего нет"},Modifier.padding(horizontal=18.dp,vertical=20.dp),color=Quiet)
                }
            }
        )
    } else if(isGrid){
        val rail=s.rows.first()
        LazyVerticalGrid(columns=if(wide)GridCells.Adaptive(154.dp) else GridCells.Fixed(3),state=gridState,modifier=Modifier.fillMaxSize(),contentPadding=PaddingValues(start=if(wide)26.dp else 16.dp,end=if(wide)26.dp else 16.dp,top=topInset+12.dp,bottom=bottomInset),horizontalArrangement=Arrangement.spacedBy(8.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
            if(collection)item(key="collection-links",span={GridItemSpan(maxLineSpan)}){CollectionLinks(s.collectionSection,wide,navigate,false,s.downloadsAvailable)}
            if(s.actions.isNotEmpty())item(span={GridItemSpan(maxLineSpan)}){ActionStrip(s.actions,act,wide,innerPadding=false)}
            items(rail.cards,key={"film:"+it.id}){FilmTile(it,wide,act,Modifier.fillMaxWidth())}
            items(rail.actions,key={"action:"+it.id}){a->FocusTile(Modifier.fillMaxWidth().heightIn(min=90.dp),onClick={act(a.id,false)}){Text(a.title,Modifier.padding(12.dp),maxLines=3,overflow=TextOverflow.Ellipsis)}}
            if(s.loading||s.pageError)item(span={GridItemSpan(maxLineSpan)}){PageStatus(s,nextPage)}
        }
    } else LazyColumn(Modifier.fillMaxSize(),state=listState,contentPadding=PaddingValues(top=topInset,bottom=bottomInset),verticalArrangement=Arrangement.spacedBy(CinemaGeometry.sectionGap)){
        if(collection)item(key="collection-links"){CollectionLinks(s.collectionSection,wide,navigate,true,s.downloadsAvailable)}
        if(!home&&s.actions.isNotEmpty()&&s.rows.isNotEmpty())item(key="filters"){ActionStrip(s.actions,act,wide)}
        // The first lazy item must exist before catalogue data arrives. Inserting a new
        // item above the genre strip would retain its scroll anchor and hide the hero.
        if(home)item(key="home-header"){
            Column(verticalArrangement=Arrangement.spacedBy(18.dp)){
                if(!prefs.light){
                    if(heroes.isNotEmpty())GeminiHero(heroes,act,navigate)
                    else if(!s.offline&&(s.loading||s.canLoadMore||!s.ready))HeroPlaceholder(wide)
                }
                GeminiGenreStrip(navigate)
            }
        }
        items(s.rows,key={it.id}){rail->GeminiRail(rail,wide,act,navigate)}
        if((s.loading||s.pageError)&&s.rows.isNotEmpty())item(key="more-content"){PageStatus(s,nextPage)}
        if(s.rows.isEmpty()&&s.loading&&(!home||prefs.light))item(key="initial-load"){
            LoadingSkeleton(wide)
        }
        if(s.rows.isEmpty()&&!s.loading)item{
            Column(Modifier.fillMaxWidth().padding(horizontal=if(wide)64.dp else 24.dp,vertical=if(wide)64.dp else 42.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                Box(Modifier.size(86.dp).clip(RoundedCornerShape(26.dp)).background(Panel),contentAlignment=Alignment.Center){LampMark(Modifier.size(70.dp))}
                Text(if(s.offline)"Кино даже без сети" else s.notice.ifBlank{"Здесь пока пусто"},color=Ivory,fontSize=if(wide)28.sp else 23.sp,fontWeight=FontWeight.SemiBold,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
                if(s.offline)Text("Скачанные материалы и сохранённые коллекции можно открыть в разделах.",color=Quiet,fontSize=15.sp,lineHeight=22.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center,modifier=Modifier.widthIn(max=420.dp))
                if(s.route=="home"&&s.offline)CinemaButton("Открыть разделы","menu",onClick=openMenu)
                if(!s.offline)CinemaButton("Обновить каталог","sync",onClick=reload)
                if(s.actions.isNotEmpty())ActionStrip(s.actions,act,wide)
            }
        }
    }
}

@Composable internal fun PageStatus(s:Screen,retry:()->Unit){
    Row(Modifier.fillMaxWidth().padding(18.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
        if(s.loading)CircularProgressIndicator(Modifier.size(24.dp),color=Accent,strokeWidth=2.dp)
        else if(s.pageError)TextButton(onClick=retry){Text("Повторить загрузку",color=Accent)}

    }
}

@Composable internal fun HeroDeck(films:List<Film>,wide:Boolean,act:(String,Boolean)->Unit,navigate:(String,String)->Unit){
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.let{it.animation&&it.advanced}
    val interactive=LocalCinemaInteractive.current
    if(films.isEmpty())return
    val pager=rememberPagerState(pageCount={films.size})
    val identities=remember(films){films.map{it.id}}
    LaunchedEffect(identities){if(!pager.isScrollInProgress&&pager.currentPage !in films.indices)pager.scrollToPage(0)}
    LaunchedEffect(pager.settledPage,pager.isScrollInProgress,identities,motion,interactive){if(!tv&&motion&&interactive&&films.size>1&&!pager.isScrollInProgress){delay(8000L);if(!pager.isScrollInProgress)pager.animateScrollToPage((pager.currentPage+1)%films.size)}}
    Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
        HorizontalPager(state=pager,contentPadding=PaddingValues(0.dp),pageSpacing=0.dp,key={page->films.getOrNull(page)?.id?:"hero-fallback-$page"}){ page ->
            val f=films.getOrNull(page)?:return@HorizontalPager
            Box(Modifier.fillMaxWidth()){Featured(f,wide,{act(f.id,false)},{act(f.id,true)},{navigate("card_bookmark",f.id)})}
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
            repeat(films.size){i->
                val current=i==pager.currentPage
                val width by animateFloatAsState(if(current)22f else 5f,animationSpec=tween(if(motion)150 else 0),label="pageIndicator")
                Box(Modifier.padding(horizontal=2.dp).size(width.dp,5.dp).clip(RoundedCornerShape(50)).background(if(current)Accent else Hairline))
            }
        }
    }
}

@Composable private fun CollectionLinks(selected:String,wide:Boolean,navigate:(String,String)->Unit,padded:Boolean,downloadsAvailable:Boolean){
    LazyRow(contentPadding=PaddingValues(horizontal=if(!padded)0.dp else if(wide)40.dp else 18.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
        items(collectionDestinations(downloadsAvailable),key={it.first}){(id,title,glyph)->
            val active=id==selected
            FocusTile(Modifier.heightIn(min=44.dp),shape=RoundedCornerShape(14.dp),color=if(active)Accent.copy(alpha=.17f) else Panel,onClick={navigate(if(id=="menu")"menu" else "collection",if(id=="menu")"" else id)}){
                Row(Modifier.padding(horizontal=12.dp,vertical=10.dp),horizontalArrangement=Arrangement.spacedBy(7.dp),verticalAlignment=Alignment.CenterVertically){Glyph(glyph,if(active)Accent else Quiet,Modifier.size(19.dp));Text(title,color=if(active)Accent else Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium)}
            }
        }
    }
}
@Composable private fun HomeGenreStrip(wide:Boolean,navigate:(String,String)->Unit){
    val entries=listOf("Все" to "", "Фильмы" to "movie","Сериалы" to "tv","Мультфильмы" to "cartoon","Аниме" to "anime","Новинки" to "relise","Жанры" to "catalog")
    LazyRow(contentPadding=PaddingValues(horizontal=if(wide)40.dp else 18.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
        items(entries,key={it.second}){(title,id)->
            FocusTile(Modifier.heightIn(min=44.dp),shape=RoundedCornerShape(14.dp),color=if(id.isEmpty())Accent.copy(alpha=.20f) else Panel,onClick={if(id.isEmpty())navigate("home","") else navigate("genre",id)}){
                Text(title,Modifier.padding(horizontal=14.dp,vertical=10.dp),fontSize=13.sp,fontWeight=FontWeight.Medium,color=if(id.isEmpty())Accent else Ivory)
            }
        }
    }
}

@Composable private fun HeroPlaceholder(wide:Boolean){
    BoxWithConstraints(Modifier.fillMaxWidth()){
        val height=if(com.example.ui.theme.LocalCinemaTokens.current.isTvLayout)440.dp else 490.dp
        Box(Modifier.fillMaxWidth().height(height).background(Brush.verticalGradient(listOf(Panel,Ink))),contentAlignment=Alignment.BottomStart){
            Column(Modifier.fillMaxWidth().padding(horizontal=if(wide)40.dp else 18.dp,vertical=24.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                Box(Modifier.width(64.dp).height(24.dp).background(Raised,RoundedCornerShape(8.dp)))
                Box(Modifier.fillMaxWidth(.75f).height(30.dp).background(Raised,RoundedCornerShape(9.dp)))
                Box(Modifier.fillMaxWidth(.48f).height(14.dp).background(Raised,RoundedCornerShape(6.dp)))
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)){repeat(2){Box(Modifier.weight(1f).height(48.dp).background(Raised,RoundedCornerShape(16.dp)))}}
            }
        }
    }
}

@Composable internal fun Featured(f:Film,wide:Boolean,onClick:()->Unit,onLong:()->Unit,onBookmark:()->Unit){
    BoxWithConstraints(Modifier.fillMaxWidth()){
        val height=if(wide)(maxWidth*.48f).coerceIn(300.dp,440.dp) else (maxWidth*1.25f).coerceIn(360.dp,490.dp)
        val pad=if(wide)40.dp else 18.dp
        Box(Modifier.fillMaxWidth().height(height)){
            val prefs=LocalUiPrefs.current
            val heroArt=if(prefs.cover)f.backdrop.ifBlank{if(prefs.poster)f.poster else ""} else if(prefs.poster)f.poster else ""
            Art(heroArt,Modifier.matchParentSize()){
                Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Raised,Panel,Ink))),contentAlignment=Alignment.Center){LampMark(Modifier.size(64.dp),light=.40f)}
            }
            Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Ink.copy(alpha=.35f),.45f to Ink.copy(alpha=.15f),.72f to Ink.copy(alpha=.72f),1f to Ink)))
            if(wide)Box(Modifier.matchParentSize().background(Brush.horizontalGradient(0f to Ink.copy(alpha=.92f),.48f to Ink.copy(alpha=.62f),.82f to Color.Transparent)))
            Column(Modifier.align(if(wide)Alignment.CenterStart else Alignment.BottomStart).fillMaxWidth(if(wide).62f else 1f).padding(horizontal=pad,vertical=24.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
                if(f.rating.isNotBlank())Box(Modifier.clip(RoundedCornerShape(8.dp)).background(Accent.copy(alpha=.18f)).border(1.dp,Accent.copy(alpha=.45f),RoundedCornerShape(8.dp))){
                    Text("★ "+f.rating,Modifier.padding(horizontal=9.dp,vertical=5.dp),color=Accent,fontSize=13.sp,fontWeight=FontWeight.SemiBold)
                }
                Text(f.title,color=Ivory,fontSize=if(wide)42.sp else 30.sp,fontWeight=FontWeight.Bold,lineHeight=if(wide)46.sp else 34.sp,maxLines=2,overflow=TextOverflow.Ellipsis,letterSpacing=(-.8).sp)
                if(f.meta.isNotBlank())Text(f.meta,color=Ivory.copy(alpha=.82f),fontSize=13.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
                if(f.description.isNotBlank())Text(f.description,color=Quiet,fontSize=14.sp,lineHeight=19.sp,maxLines=if(wide)3 else 2,overflow=TextOverflow.Ellipsis)
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp),verticalAlignment=Alignment.CenterVertically){
                    FocusTile(Modifier.weight(1f).heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),color=Accent,onClick=onClick){
                        Row(Modifier.padding(horizontal=14.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(6.dp)){Glyph("info",Ink,Modifier.size(20.dp));Text("Подробнее",color=Ink,fontSize=14.sp,fontWeight=FontWeight.SemiBold,maxLines=1,overflow=TextOverflow.Ellipsis)}
                    }
                    if(f.canBookmark)FocusTile(Modifier.size(48.dp).semantics{contentDescription=if(f.bookmarked)"Убрать из закладок" else "Добавить в закладки"},shape=RoundedCornerShape(16.dp),color=if(f.bookmarked)Accent.copy(alpha=.24f) else Panel.copy(alpha=.85f),onClick=onBookmark){Glyph(if(f.bookmarked)"check" else "bookmark",if(f.bookmarked)Accent else Ivory,Modifier.size(23.dp))}
                    FocusTile(Modifier.weight(1f).heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),color=Panel.copy(alpha=.85f),onClick=onLong){
                        Row(Modifier.padding(horizontal=8.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(5.dp)){Glyph("more",Ivory,Modifier.size(20.dp));Text("Ещё",color=Ivory,fontSize=14.sp,maxLines=1,overflow=TextOverflow.Ellipsis)}
                    }
                }
            }
        }
    }
}

@Composable internal fun RailView(rail:Rail,wide:Boolean,act:(String,Boolean)->Unit,detail:Boolean=false){
    val gutter=if(detail){if(wide)40.dp else 16.dp}else if(wide)40.dp else 18.dp
    val tv=LocalCinemaTv.current
    // Do not replay decorative entrance motion as items enter a scrolling viewport.
    Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
        if(rail.title.isNotBlank()||rail.actions.isNotEmpty()){
            Row(Modifier.fillMaxWidth().padding(horizontal=gutter),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                Text(rail.title,Modifier.weight(1f),fontWeight=FontWeight.SemiBold,fontSize=if(wide)24.sp else 19.sp,lineHeight=if(wide)28.sp else 23.sp,letterSpacing=(-.4).sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                rail.actions.firstOrNull()?.let{a->FocusTile(Modifier.heightIn(min=44.dp).widthIn(max=120.dp).semantics{contentDescription=a.title},shape=RoundedCornerShape(14.dp),color=Color.Transparent,onClick={act(a.id,false)}){Row(Modifier.padding(horizontal=8.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(3.dp)){Text(a.title,fontSize=12.sp,color=Quiet,maxLines=1,overflow=TextOverflow.Ellipsis);Glyph("next",Quiet,Modifier.size(15.dp))}}}
            }
        }
        LazyRow(contentPadding=PaddingValues(horizontal=gutter),horizontalArrangement=Arrangement.spacedBy(CinemaGeometry.posterGap)){
            items(rail.cards,key={"film:"+it.id}){f->if(rail.media=="continue"&&f.shape=="poster")ContinueFilmTile(f,wide,act) else FilmTile(f,wide,act,Modifier.width(when(f.shape){"logo"->if(wide)180.dp else 142.dp;"episode"->if(wide)228.dp else 174.dp;"person"->if(wide)114.dp else 94.dp;else->if(wide)168.dp else 138.dp}))}
            items(rail.actions.drop(1),key={"action:"+it.id}){a->FocusTile(Modifier.width(124.dp).height(150.dp),onClick={act(a.id,false)}){Box(Modifier.fillMaxSize().padding(12.dp),contentAlignment=Alignment.Center){Text(a.title,maxLines=4,overflow=TextOverflow.Ellipsis)}}}
        }
    }
}

@Composable private fun ContinueFilmTile(f:Film,wide:Boolean,act:(String,Boolean)->Unit){
    val progress=resumeFraction(f.progress)
    FocusTile(Modifier.width(if(wide)284.dp else 226.dp).semantics{contentDescription=listOf(f.title,f.resumeLabel).filter{it.isNotBlank()}.joinToString(", ")},shape=RoundedCornerShape(18.dp),color=Color.Transparent,enabled=!f.disabled,onClick={act(f.id,false)},onLong={act(f.id,true)}){
        Column(verticalArrangement=Arrangement.spacedBy(7.dp)){
            Box(Modifier.fillMaxWidth().aspectRatio(16f/9f).clip(RoundedCornerShape(18.dp)).background(Panel)){
                Art(f.backdrop.ifBlank{f.poster},Modifier.matchParentSize()){LampMark(Modifier.size(42.dp),light=.45f)}
                Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Black.copy(alpha=.10f),Color.Black.copy(alpha=.68f)))))
                Box(Modifier.align(Alignment.Center).size(44.dp).background(Ink.copy(alpha=.68f),RoundedCornerShape(50)),contentAlignment=Alignment.Center){Glyph("play",Ivory,Modifier.size(25.dp))}
                if(progress!=null){
                    Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(4.dp).background(Ivory.copy(alpha=.24f))){
                        Box(Modifier.fillMaxWidth(progress).fillMaxHeight().background(Accent))
                    }
                }
            }
            Text(f.title,color=Ivory,fontSize=15.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
            if(f.resumeLabel.isNotBlank())Text(f.resumeLabel,color=Quiet,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
    }
}

@Composable internal fun FilmTile(f:Film,wide:Boolean,act:(String,Boolean)->Unit,modifier:Modifier=Modifier.width(if(wide)154.dp else 116.dp)){
    val posterOnly=f.shape=="poster"
    val shape=RoundedCornerShape(if(f.shape=="person")48.dp else CinemaGeometry.poster)
    FocusTile(modifier.then(if(f.shape=="episode")Modifier.widthIn(min=132.dp) else Modifier).semantics{
        contentDescription=listOf(f.title,f.meta,f.rating).filter{it.isNotBlank()}.joinToString(", ")
    },shape=RoundedCornerShape(CinemaGeometry.poster),color=Color.Transparent,onClick={if(!f.disabled)act(f.id,false)},onLong=if(f.disabled)null else ({act(f.id,true)}),enabled=!f.disabled){
        Column(Modifier.padding(1.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
            Box(Modifier.fillMaxWidth().aspectRatio(when(f.shape){"logo","episode"->16f/9f;"person"->1f;else->2f/3f}).clip(shape).background(Panel)){
                if(f.shape=="logo"){
                    Art(f.poster,Modifier.fillMaxSize().padding(horizontal=12.dp,vertical=10.dp),ContentScale.Fit,true){Text(f.title,color=Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium,textAlign=androidx.compose.ui.text.style.TextAlign.Center,maxLines=2,overflow=TextOverflow.Ellipsis)}
                }else{
                    Art(f.poster,Modifier.fillMaxSize()){
                        if(posterOnly)Column(Modifier.fillMaxSize().padding(9.dp),verticalArrangement=Arrangement.Center,horizontalAlignment=Alignment.CenterHorizontally){
                            Glyph("movie",Quiet,Modifier.size(24.dp))
                            Spacer(Modifier.height(7.dp))
                            Text(f.title,color=Ivory,fontSize=12.sp,lineHeight=15.sp,maxLines=4,overflow=TextOverflow.Ellipsis,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
                        }else Glyph(if(f.shape=="person")"account" else "trailer",Quiet,Modifier.size(24.dp))
                    }
                }
                if(f.bookmarked&&!f.disabled)Box(Modifier.align(Alignment.TopEnd).padding(8.dp).size(25.dp).background(Ink.copy(alpha=.82f),RoundedCornerShape(8.dp)),contentAlignment=Alignment.Center){Glyph("bookmark",Accent,Modifier.size(15.dp))}
                if(f.disabled)Box(Modifier.fillMaxSize().background(Ink.copy(alpha=.66f)),contentAlignment=Alignment.Center){Text("Скоро",color=Ivory,fontSize=12.sp)}
                if(f.rating.isNotBlank()&&!f.disabled&&posterOnly)Box(Modifier.align(Alignment.TopStart).padding(8.dp).clip(RoundedCornerShape(8.dp)).background(Ink.copy(alpha=.78f))){
                    Text("★ "+f.rating,Modifier.padding(horizontal=6.dp,vertical=3.dp),fontSize=11.sp,fontWeight=FontWeight.SemiBold,color=Ivory)
                }
            }
            if(f.shape!="logo")Column(Modifier.padding(horizontal=2.dp)){
                Text(f.title,fontSize=13.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis,lineHeight=17.sp)
                val meta=if(posterOnly)posterMetadata(f.meta) else f.meta
                if(meta.isNotBlank())Text(meta,fontSize=11.sp,color=Quiet,maxLines=1,overflow=TextOverflow.Ellipsis,lineHeight=15.sp)
            }
        }
    }
}

@Composable internal fun ActionStrip(actions:List<Action>,act:(String,Boolean)->Unit,wide:Boolean,innerPadding:Boolean=true){
    LazyRow(contentPadding=PaddingValues(horizontal=if(!innerPadding)0.dp else if(wide)24.dp else 16.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
        items(actions,key={it.id}){a->
            FocusTile(Modifier.widthIn(max=if(wide)240.dp else 200.dp).heightIn(min=42.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(a.selected)Ivory else Raised,onClick={act(a.id,false)},onLong={act(a.id,true)}){
                Row(Modifier.padding(horizontal=12.dp,vertical=10.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    ActionGlyph(a,if(a.selected)Ink else Ivory,Modifier.size(19.dp))
                    Text(listOf(a.title,a.value).filter{it.isNotBlank()}.joinToString(" · "),Modifier.weight(1f,fill=false),maxLines=2,overflow=TextOverflow.Ellipsis,fontSize=13.sp,fontWeight=FontWeight.Medium,color=if(a.selected)Ink else Ivory)
                }
            }
        }
    }
}
