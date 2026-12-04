// SPDX-License-Identifier: GPL-2.0-only
package cinema.reference

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val Ink = Color(0xFF0C0E12)
private val Surface = Color(0xFF15181E)
private val Elevated = Color(0xFF272D36)
private val Ivory = Color(0xFFE6C499)
private val Paper = Color(0xFFF3F4F6)
private val Muted = Color(0xFFB3BAC6)
private val Line = Color(0xFF343A44)
private val Scheme = darkColorScheme(primary = Ivory, onPrimary = Color(0xFF21180F), background = Ink,
    onBackground = Paper, surface = Surface, onSurface = Paper, surfaceVariant = Elevated, onSurfaceVariant = Muted)

/** Native UI reference. Host supplies a real image loader and the original plugin WebView surface.
 * No provider logic is duplicated; action list is dynamic and never truncated. */
@Composable
fun CinemaApp(state: CinemaState, dispatch: CinemaDispatcher,
              artwork: @Composable (Film, Modifier) -> Unit = { _, modifier -> ArtworkPlaceholder(modifier) },
              pluginSurface: @Composable () -> Unit = { Text("Plugin host is not connected", color = Muted) },
              videoSurface: @Composable () -> Unit = {}) {
    MaterialTheme(colorScheme = Scheme) {
        BoxWithConstraints(Modifier.fillMaxSize().background(Ink)) {
            val wide = maxWidth >= 840.dp
            Row(Modifier.fillMaxSize()) {
                if (wide && state.destination != Destination.PLAYER) Rail(state.destination, dispatch)
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    if (state.destination != Destination.PLAYER) {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                            TextButton(onClick = { dispatch.dispatch(CinemaEvent.Back) }) { Text("Назад") }
                            Text(state.heading, Modifier.weight(1f).padding(horizontal = 8.dp), fontSize = 24.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            if (state.offline) Text("Офлайн", color = Ivory, fontSize = 12.sp)
                        }
                    }
                    Box(Modifier.weight(1f).fillMaxWidth()) {
                        when (state.destination) {
                            Destination.HOME -> Catalogue(state, dispatch, artwork, wide)
                            Destination.SEARCH -> SearchScreen(state, dispatch, artwork)
                            Destination.LIBRARY -> Catalogue(state, dispatch, artwork, wide)
                            Destination.DOWNLOADS -> DownloadScreen(state, dispatch)
                            Destination.SETTINGS, Destination.PLUGINS -> SettingsScreen(state, dispatch)
                            Destination.DETAIL -> Details(state, dispatch, artwork, wide)
                            Destination.PLAYER -> PlayerScreen(state.playback, dispatch, videoSurface)
                            Destination.PLUGIN_SCREEN -> pluginSurface()
                        }
                        if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.TopCenter))
                        state.error?.let { error ->
                            Card(Modifier.align(Alignment.Center).padding(24.dp), colors = CardDefaults.cardColors(containerColor = Surface)) {
                                Column(Modifier.padding(20.dp)) { Text(error); Button(onClick = { dispatch.dispatch(CinemaEvent.Retry) }) { Text("Повторить") } }
                            }
                        }
                    }
                    if (!wide && state.destination != Destination.PLAYER && state.destination != Destination.PLUGIN_SCREEN) BottomNav(state.destination, dispatch)
                }
            }
        }
    }
}
private val tabs = listOf(Destination.HOME to "Главная", Destination.SEARCH to "Поиск", Destination.LIBRARY to "Моё", Destination.DOWNLOADS to "Загрузки", Destination.SETTINGS to "Настройки", Destination.PLUGINS to "Плагины")
@Composable private fun BottomNav(current: Destination, dispatch: CinemaDispatcher) {
    NavigationBar(containerColor = Surface) {
        tabs.filter { it.first in listOf(Destination.HOME,Destination.SEARCH,Destination.LIBRARY,Destination.SETTINGS) }.forEach { (destination, label) ->
            NavigationBarItem(selected = current == destination, onClick = { dispatch.dispatch(CinemaEvent.Navigate(destination)) },
                icon = { Text(when(destination) { Destination.HOME -> "⌂"; Destination.SEARCH -> "⌕"; Destination.LIBRARY -> "▤"; else -> "⚙" }, fontSize = 22.sp) }, label = { Text(label) })
        }
    }
}
@Composable private fun Rail(current: Destination, dispatch: CinemaDispatcher) {
    Column(Modifier.width(212.dp).fillMaxHeight().background(Ink).padding(12.dp)) {
        Text("LAMPA", fontWeight = FontWeight.Bold, fontSize = 26.sp, modifier = Modifier.padding(12.dp)); Text("CINEMA", color = Ivory, modifier = Modifier.padding(start=12.dp,bottom=24.dp))
        tabs.forEach { (destination, label) ->
            val selected = current == destination
            TextButton(onClick = { dispatch.dispatch(CinemaEvent.Navigate(destination)) }, modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(if(selected) Elevated else Ink)) {
                Text(label, color = if(selected) Ivory else Paper, modifier = Modifier.fillMaxWidth())
            }
        }
    }
}
@Composable private fun ArtworkPlaceholder(modifier: Modifier) {
    Canvas(modifier.background(Surface)) {
        drawRect(Brush.verticalGradient(listOf(Color(0xFF18313A), Color(0xFF9C785E), Ink)))
        drawCircle(Color(0xFFF0D2A9).copy(alpha=.75f), radius = size.minDimension*.18f, center=Offset(size.width*.58f,size.height*.32f))
    }
}
@Composable private fun Catalogue(state: CinemaState, dispatch: CinemaDispatcher, artwork: @Composable (Film,Modifier)->Unit, wide:Boolean) {
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(24.dp)) {
        state.featured?.let { film -> item { Box(Modifier.fillMaxWidth().height(if(wide) 360.dp else 300.dp).clip(RoundedCornerShape(24.dp))) {
            artwork(film, Modifier.matchParentSize())
            Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Ink.copy(alpha=.92f)))))
            Column(Modifier.align(Alignment.BottomStart).padding(24.dp)) { Text("РЕКОМЕНДУЕМ",color=Ivory,fontSize=12.sp,fontWeight=FontWeight.Bold);Text(film.title,fontSize=36.sp,fontWeight=FontWeight.Bold);Text(film.subtitle,color=Muted);Spacer(Modifier.height(12.dp));Button(onClick={dispatch.dispatch(CinemaEvent.OpenFilm(film.id))}){Text("Подробнее")} }
        } } }
        items(state.shelves) { shelf -> Column { Text(shelf.title,fontSize=23.sp,fontWeight=FontWeight.SemiBold);Spacer(Modifier.height(12.dp));LazyRow(horizontalArrangement=Arrangement.spacedBy(12.dp)) { items(shelf.items) { film -> Poster(film,dispatch,artwork) } } } }
        if(state.shelves.isEmpty()&&state.featured==null&&!state.busy) item { Text("Нет доступных материалов",color=Muted) }
    }
}
@Composable private fun Poster(film: Film,dispatch:CinemaDispatcher,artwork:@Composable(Film,Modifier)->Unit) {
    Column(Modifier.width(144.dp).clip(RoundedCornerShape(12.dp)).clickable{dispatch.dispatch(CinemaEvent.OpenFilm(film.id))}.focusable()) {
        artwork(film,Modifier.fillMaxWidth().height(210.dp).clip(RoundedCornerShape(12.dp)))
        film.progress?.let { if(it.isFinite()) LinearProgressIndicator(progress={it.coerceIn(0f,1f)},modifier=Modifier.fillMaxWidth().padding(top=4.dp)) }
        Text(film.title,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis,modifier=Modifier.padding(top=8.dp));Text(film.subtitle,color=Muted,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
    }
}
@Composable private fun SearchScreen(state:CinemaState,dispatch:CinemaDispatcher,artwork:@Composable(Film,Modifier)->Unit) {
    LazyColumn(contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
        item { OutlinedTextField(value=state.query,onValueChange={dispatch.dispatch(CinemaEvent.Search(it))},modifier=Modifier.fillMaxWidth(),label={Text("Фильмы, сериалы, актёры")},singleLine=true,shape=RoundedCornerShape(14.dp)) }
        items(state.results.chunked(2)) { row -> Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) { row.forEach{Poster(it,dispatch,artwork)} } }
        if(state.results.isEmpty()&&!state.busy) item{Text("Нет результатов",color=Muted)}
    }
}
@Composable private fun Details(state:CinemaState,dispatch:CinemaDispatcher,artwork:@Composable(Film,Modifier)->Unit,wide:Boolean) {
    val film=state.film ?: return
    LazyColumn(contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
        item { artwork(film,Modifier.fillMaxWidth().height(if(wide)320.dp else 280.dp).clip(RoundedCornerShape(20.dp))) }
        item { Text(film.title,fontSize=38.sp,fontWeight=FontWeight.Bold);Text(film.subtitle,color=Muted) }
        items(state.detailActions) { action -> ActionButton(action,dispatch,film.id) }
        item { Text(state.description,color=Muted,lineHeight=24.sp) }
        items(state.shelves){shelf->Text(shelf.title,fontSize=22.sp,fontWeight=FontWeight.Bold);LazyRow(horizontalArrangement=Arrangement.spacedBy(12.dp)){items(shelf.items){Poster(it,dispatch,artwork)}}}
    }
}
@Composable private fun ActionButton(action:UiAction,dispatch:CinemaDispatcher,owner:String?=null){
    if(action.primary) Button(onClick={dispatch.dispatch(CinemaEvent.Invoke(action.id,owner))},enabled=action.enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(14.dp)){Text(action.label)}
    else OutlinedButton(onClick={dispatch.dispatch(CinemaEvent.Invoke(action.id,owner))},enabled=action.enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(14.dp)){Text(action.label)}
}
@Composable private fun SettingsScreen(state:CinemaState,dispatch:CinemaDispatcher){
    LazyColumn(contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
        if(state.destination==Destination.SETTINGS){item{TextButton(onClick={dispatch.dispatch(CinemaEvent.Navigate(Destination.PLUGINS))}){Text("Плагины")};TextButton(onClick={dispatch.dispatch(CinemaEvent.Navigate(Destination.DOWNLOADS))}){Text("Загрузки")}}}
        items(state.settings){setting->Card(colors=CardDefaults.cardColors(containerColor=Surface),shape=RoundedCornerShape(14.dp),onClick={dispatch.dispatch(CinemaEvent.ChangeSetting(setting.id))}){Column(Modifier.fillMaxWidth().padding(16.dp)){Row(verticalAlignment=Alignment.CenterVertically){Text(setting.title,Modifier.weight(1f),fontWeight=FontWeight.Medium);setting.value?.let{Text(it,color=Ivory)}};setting.description?.let{Text(it,color=Muted,fontSize=13.sp)}}}}
    }
}
@Composable private fun DownloadScreen(state:CinemaState,dispatch:CinemaDispatcher){
    LazyColumn(contentPadding=PaddingValues(20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
        items(state.downloads){download->Card(colors=CardDefaults.cardColors(containerColor=Surface)){Column(Modifier.fillMaxWidth().padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){Text(download.title,fontWeight=FontWeight.Bold);Text(download.description,color=Muted);download.progress?.let{if(it.isFinite())LinearProgressIndicator(progress={it.coerceIn(0f,1f)},modifier=Modifier.fillMaxWidth())};download.actions.forEach{ActionButton(it,dispatch,download.id)}}}}
        if(state.downloads.isEmpty())item{Text("Нет загрузок",color=Muted)}
    }
}
@Composable private fun PlayerScreen(playback:Playback?,dispatch:CinemaDispatcher,videoSurface:@Composable()->Unit){
    Box(Modifier.fillMaxSize().background(Color.Black)){
        videoSurface()
        playback?.let{p->Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Black.copy(alpha=.94f)))).padding(24.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
            Text(p.title,fontSize=25.sp,fontWeight=FontWeight.Bold);Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text(p.time);Text(p.duration)}
            val position=if(p.position.isFinite())p.position.coerceIn(0f,1f) else 0f
            var dragging by remember{mutableStateOf<Float?>(null)}
            Slider(value=dragging?:position,onValueChange={dragging=it},onValueChangeFinished={dragging?.let{dispatch.dispatch(CinemaEvent.Seek(it))};dragging=null})
            LazyRow(horizontalArrangement=Arrangement.spacedBy(8.dp)){items(p.actions){a->Button(onClick={dispatch.dispatch(CinemaEvent.Invoke(a.id))},enabled=a.enabled){Text(a.label)}}}
        }}
        TextButton(onClick={dispatch.dispatch(CinemaEvent.Back)},modifier=Modifier.align(Alignment.TopStart).padding(16.dp)){Text("Назад")}
    }
}
