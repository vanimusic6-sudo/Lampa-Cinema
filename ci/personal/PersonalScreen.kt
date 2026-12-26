@file:OptIn(androidx.tv.material3.ExperimentalTvMaterial3Api::class)

package com.nuvio.tv.ui.screens.personal

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.tv.material3.Button
import androidx.tv.material3.Icon
import androidx.tv.material3.Text
import com.nuvio.tv.domain.model.ContentType
import com.nuvio.tv.domain.model.MetaPreview
import com.nuvio.tv.domain.model.PosterShape
import com.nuvio.tv.ui.components.GridContentCard
import com.nuvio.tv.ui.navigation.Screen
import java.text.DateFormat
import java.util.Date

@Composable private fun ru() = LocalConfiguration.current.locales[0].language == "ru"
private fun Shelf.label(russian:Boolean) = if (russian) ru else en
private fun Shelf.symbol() = when (this) {
    Shelf.RESUME -> Icons.Default.PlayArrow
    Shelf.HISTORY -> Icons.Default.History
    Shelf.FAVORITE -> Icons.Default.Favorite
    Shelf.BOOKMARKS -> Icons.Default.BookmarkBorder
    Shelf.LATER -> Icons.Default.Timer
    Shelf.LIKE -> Icons.Default.ThumbUp
    Shelf.WATCHING -> Icons.Default.Visibility
    Shelf.PLANNED -> Icons.Default.Event
    Shelf.SEEN -> Icons.Default.CheckCircle
    Shelf.WAITING -> Icons.Default.QueuePlayNext
    Shelf.DROPPED -> Icons.Default.VisibilityOff
    Shelf.PEOPLE -> Icons.Default.People
    Shelf.FOLLOWING -> Icons.Default.Notifications
    Shelf.CALENDAR -> Icons.Default.DateRange
    Shelf.FEED -> Icons.Default.ViewList
    Shelf.STATS -> Icons.Default.EmojiEvents
    Shelf.PICKS -> Icons.Default.GridView
    Shelf.CUSTOM -> Icons.Default.FolderOpen
    Shelf.MOVIES -> Icons.Default.Movie
    Shelf.SERIES -> Icons.Default.Tv
    Shelf.CARTOONS -> Icons.Default.Animation
    Shelf.ANIME -> Icons.Default.AutoAwesome
    Shelf.NEW -> Icons.Default.NewReleases
    Shelf.CATALOG -> Icons.Default.Explore
    Shelf.FILTER -> Icons.Default.Tune
    Shelf.CLOUD -> Icons.Default.CloudDownload
    Shelf.SEARCH -> Icons.Default.Search
    Shelf.SETTINGS -> Icons.Default.Settings
}
private val backdrop = Brush.verticalGradient(listOf(Color(0xFF191A1F),Color(0xFF101115),Color(0xFF090A0D)))
private val white = Color.White
private val faint = Color(0xFFB8B9C1)

@Composable private fun Tile(shelf:Shelf, label:String, count:Int?, selected:Boolean=false,
    focus:FocusRequester?=null, onFocus:()->Unit={}, edge: Boolean? = null, action:()->Unit) {
    var highlighted by remember { mutableStateOf(false) }
    val scale = androidx.compose.animation.core.animateFloatAsState(
        targetValue = if (highlighted) 1.042f else 1f,
        animationSpec = androidx.compose.animation.core.tween(if (highlighted) 150 else 110),
        label = "tileFocus"
    )
    val ink = if (highlighted) Color(0xFF101114) else white
    val shape = RoundedCornerShape(16.dp)
    val shade = when {
        highlighted -> white
        selected -> Color(0xFF393A40)
        else -> Color(0xFF24252A)
    }
    Row(Modifier.fillMaxWidth().height(64.dp)
        .graphicsLayer { scaleX = scale.value; scaleY = scale.value }
        .clip(shape).background(shade)
        .border(1.dp, white.copy(alpha = if (selected) 0.50f else 0.055f), shape)
        .then(if(focus != null && edge != null) com.nuvio.tv.sidebarItem(focus,edge) else Modifier)
        .then(if(focus!=null) Modifier.focusRequester(focus) else Modifier)
        .onFocusChanged { highlighted=it.isFocused; if(it.isFocused) onFocus() }
        .clickable(onClick=action).padding(horizontal=13.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(9.dp)) {
        Icon(if(selected) Icons.Default.CheckCircle else shelf.symbol(),null,
            tint=if(highlighted || selected) ink else faint,modifier=Modifier.size(21.dp))
        Text(label,Modifier.weight(1f),color=ink,fontSize=15.sp,lineHeight=18.sp,
            fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
        if(count!=null && count>0) Text(count.toString(),color=ink.copy(alpha=0.72f),fontSize=13.sp)
    }
}

@Composable private fun RequestOnce(requester:FocusRequester) {
    if (com.nuvio.tv.LocalSidebarExpanded.current) return
    LaunchedEffect(requester) {
        repeat(4) {
            withFrameNanos { }
            if (runCatching { requester.requestFocus() }.getOrDefault(false)) return@LaunchedEffect
        }
    }
}

@Composable internal fun PersonalHome(navigate:(String)->Unit, model:PersonalViewModel=hiltViewModel()) {
    val russian=ru()
    val rows by model.rows.collectAsState()
    val profile by model.profile.collectAsState()
    var last by rememberSaveable(profile) { mutableStateOf(Shelf.RESUME.name) }
    var restore by remember(profile) { mutableStateOf(true) }
    val grid=rememberLazyGridState()
    val groups=remember(russian) { listOf(
        (if(russian) "Моё" else "My space") to listOf(Shelf.RESUME,Shelf.HISTORY,Shelf.FAVORITE,Shelf.BOOKMARKS,
            Shelf.LATER,Shelf.LIKE,Shelf.WATCHING,Shelf.PLANNED,Shelf.SEEN,Shelf.WAITING,Shelf.DROPPED,Shelf.PEOPLE),
        (if(russian) "Обновления" else "Updates") to listOf(Shelf.FOLLOWING,Shelf.CALENDAR,Shelf.FEED,Shelf.STATS),
        (if(russian) "Что посмотреть" else "Explore") to listOf(Shelf.PICKS,Shelf.CUSTOM,Shelf.MOVIES,Shelf.SERIES,
            Shelf.CARTOONS,Shelf.ANIME,Shelf.NEW,Shelf.CATALOG,Shelf.FILTER,Shelf.CLOUD,Shelf.SEARCH,Shelf.SETTINGS)
    ) }
    LazyVerticalGrid(GridCells.Fixed(4),state=grid,modifier=Modifier.fillMaxSize().background(backdrop),
        contentPadding=PaddingValues(start=52.dp,end=46.dp,top=42.dp,bottom=54.dp),
        horizontalArrangement=Arrangement.spacedBy(14.dp),verticalArrangement=Arrangement.spacedBy(14.dp)) {
        groups.forEachIndexed { i, group ->
            item(span={GridItemSpan(maxLineSpan)}) {
                Text(group.first,Modifier.padding(top=if(i==0) 10.dp else 15.dp,bottom=5.dp),
                    color=white,fontWeight=FontWeight.Bold,fontSize=if(i==0) 31.sp else 21.sp)
            }
            itemsIndexed(group.second,key={ _, item -> item.name }) { index, shelf ->
                val focus=remember { FocusRequester() }
                if (restore && shelf.name==last) RequestOnce(focus)
                Tile(shelf,shelf.label(russian),rows[shelf]?.size,focus=focus,edge=index%4==0,onFocus={
                    last=shelf.name
                    restore=false
                }) {
                    last=shelf.name
                    navigate(when(shelf) {
                        Shelf.PICKS -> Screen.SmartCollections.route
                        Shelf.CUSTOM -> Screen.Collections.route
                        Shelf.SEARCH -> Screen.Search.route
                        Shelf.SETTINGS -> Screen.Settings.route
                        Shelf.FILTER -> Screen.Discover.route
                        Shelf.CLOUD -> "pcore_cloud"
                        Shelf.MOVIES,Shelf.SERIES,Shelf.CARTOONS,Shelf.NEW,Shelf.ANIME,Shelf.CATALOG ->
                            "pcore_catalog/" + shelf.name
                        else -> "pcore_personal/" + shelf.name
                    })
                }
            }
        }
    }
}

@Composable internal fun PersonalList(shelf:Shelf, navigate:(String)->Unit, back:()->Unit,
    model:PersonalViewModel=hiltViewModel()) {
    val rows by model.rows.collectAsState()
    val profile by model.profile.collectAsState()
    val russian=ru()
    val subscriptions = if (shelf == Shelf.CALENDAR) rows[Shelf.FOLLOWING].orEmpty() else emptyList()
    var capacity by remember(profile) { mutableIntStateOf(12) }
    var revision by remember { mutableIntStateOf(0) }
    val calendar by produceState(CalendarPage(), subscriptions, capacity, revision, profile) {
        value=CalendarPage()
        if (subscriptions.isNotEmpty()) model.calendar(subscriptions.take(capacity)).collect { value=it }
    }
    val list = if (shelf == Shelf.CALENDAR) calendar.episodes else rows[shelf].orEmpty()
    val focus = remember { FocusRequester() }
    val grid = rememberLazyGridState()
    var selected by remember(profile) { mutableStateOf<PersonalTitle?>(null) }
    var last by rememberSaveable(profile) { mutableStateOf("") }
    var restore by remember(profile) { mutableStateOf(true) }
    val isHistory = shelf == Shelf.HISTORY
    Column(Modifier.fillMaxSize().background(backdrop).padding(horizontal=36.dp,vertical=18.dp)) {
        Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(16.dp)) {
            Button(onClick=back,modifier=Modifier.focusRequester(focus)) { Text(if(russian) "Назад" else "Back") }
            Text(shelf.label(russian),color=white,fontWeight=FontWeight.Bold,fontSize=24.sp)
            if(shelf!=Shelf.STATS) Text(list.size.toString(),color=faint,fontSize=15.sp)
            Spacer(Modifier.weight(1f))
            if(shelf==Shelf.CALENDAR) Button(onClick={ revision++ }) { Text(if(russian) "Обновить" else "Refresh") }
        }
        val caption = when {
            shelf==Shelf.STATS -> if(russian) "По истории этого профиля" else "Based on this profile’s history"
            shelf==Shelf.CALENDAR && subscriptions.isEmpty() -> if(russian) "Подпишитесь на сериал через ♥ в карточке." else "Follow a series via ♥ on the details screen."
            shelf==Shelf.CALENDAR -> if(russian) "Проверено сериалов — ${calendar.finished} из ${subscriptions.size}. Недоступно — ${calendar.errors}." else "Checked ${calendar.finished} of ${subscriptions.size} shows. Unavailable — ${calendar.errors}."
            shelf==Shelf.BOOKMARKS -> if(russian) "Фильмы и сериалы из библиотеки. Добавляйте кнопкой + в карточке." else "Saved library titles. Use + on the details screen."
            shelf==Shelf.PEOPLE -> if(russian) "Добавляйте актёров со страницы персоны." else "Save actors from their profiles."
            shelf==Shelf.FEED -> if(russian) "Последние просмотры и изменения в списках" else "Recent activity and changes to your lists"
            shelf==Shelf.RESUME || isHistory -> if(russian) "ОК — открыть карточку. Удерживайте ОК для действий." else "OK opens details. Hold OK for actions."
            else -> if(russian) "Добавляйте через ♥ в карточке. Удерживайте ОК для изменения списков." else "Use ♥ on the details screen. Hold OK to edit lists."
        }
        Text(caption,Modifier.padding(vertical=12.dp),color=faint,fontSize=14.sp)
        if (shelf==Shelf.STATS) {
            RequestOnce(focus)
            val names = if(russian) listOf("Фильмов просмотрено","Серий просмотрено","Сериалов в истории","В избранном")
                else listOf("Movies watched","Episodes watched","Shows watched","Favorites")
            PersonalIndex.stats(rows).forEachIndexed { i,count ->
                val goal = listOf(10,50,10,10)[i]
                Column(Modifier.fillMaxWidth().padding(bottom=10.dp).clip(RoundedCornerShape(13.dp))
                        .background(Color(0xFF1B293F)).padding(15.dp)) {
                    Row { Text(names[i],Modifier.weight(1f),color=white); Text(if(count>=goal) "★  $count" else "$count / $goal",color=Color(0xFFE6E7EA)) }
                    Box(Modifier.padding(top=9.dp).fillMaxWidth().height(4.dp).background(white.copy(alpha=0.12f))) {
                        Box(Modifier.fillMaxHeight().fillMaxWidth((count.toFloat()/goal).coerceIn(0f,1f)).background(Color(0xFFE6E7EA)))
                    }
                }
            }
        } else {
            if (list.isEmpty()) {
                RequestOnce(focus)
                Text(when {
                    rows.isEmpty() -> if(russian) "Загрузка…" else "Loading…"
                    shelf==Shelf.CALENDAR && calendar.finished < minOf(subscriptions.size,capacity) -> if(russian) "Получаем даты выхода…" else "Loading air dates…"
                    shelf==Shelf.CALENDAR -> if(russian) "Нет известных дат выхода на ближайшее время" else "No announced air dates"
                    else -> if(russian) "Здесь пока пусто" else "Nothing here yet"
                },Modifier.padding(vertical=14.dp),color=white,fontSize=19.sp)
            }
            if(shelf==Shelf.CALENDAR && subscriptions.size>capacity) Button(onClick={ capacity+=12 }) {
                Text(if(russian) "Загрузить ещё" else "Load more")
            }
            val restoreKey = if (restore) last.takeIf { key -> list.any { it.episodeKey==key } }
                ?: list.firstOrNull()?.episodeKey else null
            LazyVerticalGrid(GridCells.Fixed(5),state=grid,modifier=Modifier.fillMaxWidth().weight(1f),
                contentPadding=PaddingValues(horizontal=8.dp,vertical=12.dp),
                horizontalArrangement=Arrangement.spacedBy(17.dp),verticalArrangement=Arrangement.spacedBy(20.dp)) {
                itemsIndexed(list,key={ _, item -> item.episodeKey }) { index, title ->
                    val cardFocus = remember { FocusRequester() }
                    if(restore && title.episodeKey==restoreKey) RequestOnce(cardFocus)
                    Column(com.nuvio.tv.sidebarItem(cardFocus,index%5==0)) {
                        val item = remember(title) {
                            MetaPreview(id=title.id,type=ContentType.fromString(title.type),rawType=title.type,
                                name=title.title,poster=title.art,posterShape=PosterShape.POSTER,
                                background=null,logo=null,description=null,releaseInfo=null,imdbRating=null,genres=emptyList())
                        }
                        GridContentCard(item=item,focusRequester=cardFocus,imageCrossfade=false,isWatched=title.complete,
                            onFocused={last=title.episodeKey;restore=false},onClick={
                                if(title.type=="person") title.id.toIntOrNull()?.let { navigate(Screen.CastDetail.createRoute(it,title.title,photo=title.art)) }
                                else navigate(Screen.Detail.createRoute(title.id,title.type,title.source,
                                    returnFocusSeason=title.season,returnFocusEpisode=title.episode,heroBackdropUrl=title.art))
                            },onLongPress={ selected=title })
                        val info = remember(title,isHistory) { buildList {
                            if(title.extra.isNotBlank()) add(title.extra)
                            else if(isHistory && title.time>0) add(DateFormat.getDateInstance(DateFormat.SHORT).format(Date(title.time)))
                            if(title.episode!=null) add("S${title.season ?: 1} E${title.episode}")
                            if(title.active) add("${title.percent}%")
                        }.joinToString(" · ") }
                        if(info.isNotBlank()) Text(info,color=faint,fontSize=12.sp,maxLines=2)
                        if(title.active) Box(Modifier.fillMaxWidth().height(3.dp).background(white.copy(alpha=0.14f))) {
                            Box(Modifier.fillMaxHeight().fillMaxWidth((title.percent ?: 0)/100f).background(Color(0xFFE6E7EA)))
                        }
                    }
                }
            }
        }
    }
    selected?.let { title -> MarkDialog(title,{selected=null},model,isHistory) }
}

@Composable internal fun TitleMarks(meta:com.nuvio.tv.domain.model.Meta,
    model:PersonalViewModel=hiltViewModel(),button:@Composable (Boolean,()->Unit)->Unit) {
    val title = PersonalTitle(meta.id,meta.apiType,meta.name,meta.poster ?: meta.backdropUrl)
    val marks by model.marks.collectAsState()
    var open by remember(title.key) { mutableStateOf(false) }
    button(marks.any { it.key==title.key && Shelf.FAVORITE in it.tags }) { open=true }
    if(open) MarkDialog(title,{open=false},model)
}

@Composable internal fun PersonMark(person:com.nuvio.tv.domain.model.PersonDetail,
    model:PersonalViewModel=hiltViewModel()) {
    if(person.tmdbId<=0) return
    val title = PersonalTitle(person.tmdbId.toString(),"person",person.name,person.profilePhoto)
    val marks by model.marks.collectAsState()
    val active = marks.any { it.key==title.key }
    Button(onClick={model.toggle(title,Shelf.PEOPLE)}) {
        Text((if(active) "✓ " else "+ ")+Shelf.PEOPLE.label(ru()))
    }
}

@Composable private fun MarkDialog(title:PersonalTitle,close:()->Unit,model:PersonalViewModel,
    history:Boolean=false) {
    val russian=ru()
    val marks by model.marks.collectAsState()
    val error by model.saveError.collectAsState()
    val selected = marks.firstOrNull { it.key==title.key }?.tags.orEmpty()
    var confirm by remember { mutableStateOf(false) }
    val focus=remember { FocusRequester() }
    val options = if(title.type=="person") listOf(Shelf.PEOPLE) else Shelf.actions.filter {
        it!=Shelf.FOLLOWING || title.type in setOf("tv","series","anime")
    }
    Dialog(onDismissRequest=close) {
        Column(Modifier.width(490.dp).clip(RoundedCornerShape(18.dp)).background(Color(0xFF202126)).padding(18.dp),
            verticalArrangement=Arrangement.spacedBy(14.dp)) {
            Text(title.title,color=white,fontSize=20.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
            if(error) Text(if(russian) "Изменение не сохранено" else "Could not save change",color=Color(0xFFFFB6B6))
            if(confirm) {
                Text(if(russian) "Удалить эту запись из истории? Изменение также затронет подключённые сервисы синхронизации."
                    else "Remove this entry from history and connected tracking services?", color=white)
                Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    Button(onClick={confirm=false},modifier=Modifier.focusRequester(focus)) { Text(if(russian) "Отмена" else "Cancel") }
                    Button(onClick={model.remove(title,close)}) { Text(if(russian) "Удалить" else "Remove") }
                }
                RequestOnce(focus)
            } else {
                LazyVerticalGrid(GridCells.Fixed(2),modifier=Modifier.heightIn(max=300.dp),
                    horizontalArrangement=Arrangement.spacedBy(8.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                    items(options,key={it.name}) { tag ->
                        val first=tag==options.first()
                        Tile(tag,tag.label(russian),null,tag in selected,if(first) focus else null) {
                            model.toggle(title,tag)
                        }
                        if(first) RequestOnce(focus)
                    }
                }
                Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    Button(onClick=close) { Text(if(russian) "Готово" else "Done") }
                    if(history) Button(onClick={confirm=true}) { Text(if(russian) "Удалить из истории" else "Remove from history") }
                }
            }
        }
    }
}
