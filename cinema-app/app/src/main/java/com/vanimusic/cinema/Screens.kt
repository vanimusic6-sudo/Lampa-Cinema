package com.vanimusic.cinema

import android.app.DownloadManager
import android.content.res.Configuration
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.tween
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable internal fun CinemaRoot(catalog:Catalog,local:List<Movie>,favorites:Set<String>,transfers:List<Transfer>,notice:String,loading:Boolean,motion:Boolean,initial:String?,forceTv:Boolean,onImport:()->Unit,onLocal:()->Unit,onFavorite:(String)->Unit,onDownload:(String,Stream)->Unit,onRemove:(Long)->Unit,onMotion:(Boolean)->Unit,onDismissNotice:()->Unit){
 CinemaTheme(motion){
  val all=(local+catalog.movies).distinctBy{it.id}
  var page by rememberSaveable{mutableStateOf(when(initial){"settings"->Page.SETTINGS;"details","series"->Page.DETAILS;"downloads"->Page.DOWNLOADS;else->Page.HOME})}
  var detailId by rememberSaveable{mutableStateOf(if(initial=="series")"p2" else if(initial=="details")"p1" else "")}
  var previous by rememberSaveable{mutableStateOf(Page.HOME)}
  var playing by remember{mutableStateOf<Selection?>(null)}
  var picking by remember{mutableStateOf<Pair<Movie,Boolean>?>(null)}
  var deleting by remember{mutableStateOf<Transfer?>(null)}
  var splash by remember{mutableStateOf(initial==null)}
  LaunchedEffect(Unit){if(splash){kotlinx.coroutines.delay(if(motion)600 else 100);splash=false}}
  val movie=all.firstOrNull{it.id==detailId}
  fun open(m:Movie){previous=page;detailId=m.id;page=Page.DETAILS}
  fun back(){when(page){Page.PLAYBACK->{playing=null;page=if(movie!=null)Page.DETAILS else Page.DOWNLOADS};Page.DETAILS->page=previous;else->page=Page.HOME}}
  BackHandler(page!=Page.HOME||picking!=null||deleting!=null){when{picking!=null->picking=null;deleting!=null->deleting=null;else->back()}}
  val snackbar=remember{SnackbarHostState()}
  LaunchedEffect(notice){if(notice.isNotBlank()){snackbar.showSnackbar(notice);onDismissNotice()}}
  val configuration=LocalConfiguration.current
  val television=forceTv||((configuration.uiMode and Configuration.UI_MODE_TYPE_MASK)==Configuration.UI_MODE_TYPE_TELEVISION)
  BoxWithConstraints(Modifier.fillMaxSize().background(Black).windowInsetsPadding(WindowInsets.safeDrawing)){
   val tv=television||(maxWidth>=720.dp && maxWidth>maxHeight)
   if(splash){
    Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){
     Column(horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(14.dp)){
      InkIcon("logo",Modifier.size(116.dp),Red)
      Text("cinema.",fontSize=44.sp,fontWeight=FontWeight.Black,letterSpacing=(-2).sp)
      Spin(Modifier.size(22.dp))
     }
    }
   }else if(page==Page.PLAYBACK&&playing!=null){
    Playback(playing!!,onClose={back()})
   }else{
    val mainPage=page!=Page.DETAILS
    Row(Modifier.fillMaxSize()){
     if(tv)Navigation(page,television=true,onPage={page=it},modifier=Modifier.fillMaxHeight().width(112.dp))
     Column(Modifier.weight(1f).fillMaxHeight()){
      if(page!=Page.DETAILS)TopBar(page,tv,{page=Page.SEARCH},{page=Page.SETTINGS})
      Box(Modifier.weight(1f).fillMaxWidth()){
       Crossfade(page,animationSpec=tween(if(motion)170 else 0),label="screen"){current->
        when(current){
         Page.HOME->Home(catalog,local,tv,onOpen=::open,onImport=onImport,onLocal=onLocal)
         Page.SEARCH->Search(all,tv,::open)
         Page.COLLECTION->Collection(all.filter{it.id in favorites||it.localUri.isNotBlank()},tv,::open,onLocal)
         Page.DOWNLOADS->Downloads(transfers,tv,{t->
          val m=Movie("transfer-${t.id}",t.title,"","Загружено","","","",false,emptyList(),emptyList(),t.uri)
          detailId="";playing=Selection(m);page=Page.PLAYBACK
         },{deleting=it})
         Page.SETTINGS->Settings(catalog.provider,catalog.movies.size,motion,loading,tv,onMotion,onImport,onLocal)
         Page.DETAILS->if(movie!=null)Detail(movie,tv,movie.id in favorites,{back()},{onFavorite(movie.id)},
          {if(movie.localUri.isNotBlank()){playing=Selection(movie);page=Page.PLAYBACK}else picking=movie to false},
          {picking=movie to true}) else Empty("Карточка недоступна","Вернитесь в каталог","back","Назад",::back)
         Page.PLAYBACK->Box(Modifier.fillMaxSize())
        }
       }
      }
      if(!tv&&mainPage)Navigation(page,false,{page=it},Modifier.fillMaxWidth())
     }
    }
   }
   SnackbarHost(snackbar,Modifier.align(Alignment.BottomCenter).padding(bottom=if(tv)16.dp else 80.dp))
   if(loading)Box(Modifier.fillMaxSize().background(Black.copy(alpha=.65f)).clickable(enabled=true,onClick={}),contentAlignment=Alignment.Center){Spin(Modifier.size(42.dp))}
  }
  picking?.let{(m,download)->LaunchSheet(m,download,television,{picking=null}){episode,stream->
   picking=null
   if(download){
    if(!m.fixture)onDownload(if(episode==null)m.title else "${m.title} · S${episode.season} E${episode.number}",stream)
   }else if(!m.fixture){playing=Selection(m,episode,stream);page=Page.PLAYBACK}
  }}
  deleting?.let{d->AlertDialog(onDismissRequest={deleting=null},title={Text("Удалить загрузку?")},text={Text(d.title)},confirmButton={TextButton(onClick={onRemove(d.id);deleting=null}){Text("Удалить",color=Red)}},dismissButton={TextButton(onClick={deleting=null}){Text("Отмена")}})}
 }
}

private data class Destination(val page:Page,val icon:String,val title:String)
private val destinations=listOf(Destination(Page.HOME,"home","Главная"),Destination(Page.SEARCH,"search","Поиск"),Destination(Page.COLLECTION,"collection","Моё"),Destination(Page.DOWNLOADS,"download","Загрузки"),Destination(Page.SETTINGS,"settings","Настройки"))

@Composable private fun Navigation(page:Page,television:Boolean,onPage:(Page)->Unit,modifier:Modifier){
 if(television){
  Column(modifier.background(Graphite).padding(horizontal=10.dp,vertical=20.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
   InkIcon("logo",Modifier.size(44.dp),Red);Spacer(Modifier.height(12.dp))
   destinations.forEach{NavTile(it,page==it.page,Modifier.fillMaxWidth(),onPage)}
  }
 }else{
  Surface(modifier.padding(horizontal=12.dp,vertical=7.dp),shape=RoundedCornerShape(26.dp),color=Graphite,border=BorderStroke(1.dp,Line)){
   Row(Modifier.padding(5.dp),horizontalArrangement=Arrangement.spacedBy(2.dp)){destinations.forEach{NavTile(it,page==it.page,Modifier.weight(1f),onPage)}}
  }
 }
}
@Composable private fun NavTile(d:Destination,active:Boolean,modifier:Modifier,onPage:(Page)->Unit){
 Touch(modifier.heightIn(min=64.dp),d.title,RoundedCornerShape(19.dp),if(active)Raised else Color.Transparent,onClick={onPage(d.page)}){
  Column(Modifier.fillMaxWidth().padding(horizontal=1.dp,vertical=8.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(5.dp)){
   InkIcon(d.icon,Modifier.size(23.dp),if(active)Red else Muted)
   Text(d.title,fontSize=10.sp,fontWeight=if(active)FontWeight.Bold else FontWeight.Medium,color=if(active)Paper else Muted,maxLines=2,lineHeight=12.sp,overflow=TextOverflow.Ellipsis)
  }
 }
}
@Composable private fun TopBar(page:Page,tv:Boolean,search:()->Unit,settings:()->Unit){
 val requester=remember{FocusRequester()}
 LaunchedEffect(page,tv){if(tv)runCatching{requester.requestFocus()}}
 Row(Modifier.fillMaxWidth().padding(horizontal=if(tv)30.dp else 20.dp,vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){
  if(page==Page.HOME){
   Row(Modifier.weight(1f),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(8.dp)){
    InkIcon("logo",Modifier.size(34.dp),Red);Text("cinema.",fontSize=32.sp,fontWeight=FontWeight.Black,letterSpacing=(-1.7).sp)
   }
   IconButtonInk("search","Поиск",search,Modifier.size(48.dp).focusRequester(requester))
   IconButtonInk("settings","Настройки",settings)
  }else{
   Text(destinations.firstOrNull{it.page==page}?.title.orEmpty(),Modifier.weight(1f),fontSize=if(tv)31.sp else 28.sp,fontWeight=FontWeight.Bold,letterSpacing=(-.8).sp)
   if(page!=Page.SETTINGS)IconButtonInk("settings","Настройки",settings,Modifier.size(48.dp).focusRequester(requester))
  }
 }
}
@Composable private fun Home(catalog:Catalog,local:List<Movie>,tv:Boolean,onOpen:(Movie)->Unit,onImport:()->Unit,onLocal:()->Unit){
 val films=catalog.movies
 var filter by rememberSaveable{mutableStateOf(0)}
 val visible=films.filter{filter==0||(filter==1&&!it.series)||(filter==2&&it.series)}
 LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(bottom=26.dp),verticalArrangement=Arrangement.spacedBy(24.dp)){
  item{
   Row(Modifier.padding(horizontal=if(tv)30.dp else 20.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)){
    listOf("Для вас","Фильмы","Сериалы").forEachIndexed{i,title->
     Touch(Modifier.heightIn(min=46.dp),title,RoundedCornerShape(24.dp),if(filter==i)Paper else Graphite,onClick={filter=i}){
      Text(title,Modifier.padding(horizontal=15.dp,vertical=12.dp),color=if(filter==i)Black else Paper,fontSize=13.sp,fontWeight=FontWeight.SemiBold)
     }
    }
   }
  }
  if(visible.isNotEmpty()){
   item(key="hero"){HeroCarousel(visible.take(5),tv,onOpen)}
   item(key="new"){Rail(if(filter==2)"Сериалы" else "Сейчас в кинотеке",visible,tv,onOpen)}
  }else item{
   Empty(if(films.isEmpty())"Ваш кинотеатр" else "Здесь пока пусто",if(films.isEmpty())"Добавьте каталог Capsule Online или откройте видео с устройства. Без интернета локальные файлы останутся доступны." else "Попробуйте другую категорию.","plus",if(films.isEmpty())"Подключить каталог" else "Показать всё",if(films.isEmpty())onImport else { { filter=0 } })
  }
  if(local.isNotEmpty())item(key="local"){Rail("На устройстве",local,tv,onOpen)}
  if(visible.isEmpty()&&films.isEmpty())item{Box(Modifier.fillMaxWidth().padding(horizontal=if(tv)30.dp else 20.dp)){ActionButton("Открыть файл","file",Modifier.fillMaxWidth(),onClick=onLocal)}}
 }
}
@Composable private fun HeroCarousel(films:List<Movie>,tv:Boolean,onOpen:(Movie)->Unit){
 val pager=rememberPagerState(pageCount={films.size})
 Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
  HorizontalPager(pager,contentPadding=PaddingValues(horizontal=if(tv)30.dp else 16.dp),pageSpacing=12.dp,key={films[it].id}){index->
   val m=films[index]
   Touch(Modifier.fillMaxWidth(),m.title,RoundedCornerShape(24.dp),Graphite,onClick={onOpen(m)}){
    Box(Modifier.fillMaxWidth().heightIn(min=if(tv)335.dp else 390.dp)){
     Art(m,true,Modifier.matchParentSize())
     Box(Modifier.matchParentSize().background(if(tv)Brush.horizontalGradient(0f to Black,.42f to Black.copy(alpha=.85f),1f to Color.Transparent)else Brush.verticalGradient(0f to Color.Transparent,.35f to Color.Transparent,.75f to Black.copy(alpha=.86f),1f to Black)))
     Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Black.copy(alpha=.7f)))))
     Column(Modifier.align(Alignment.BottomStart).fillMaxWidth(if(tv).65f else 1f).padding(if(tv)30.dp else 22.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
      Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(7.dp)){Box(Modifier.size(7.dp).background(Red,RoundedCornerShape(3.dp)));Text("ВЫБОР КИНОТЕКИ",fontSize=10.sp,fontWeight=FontWeight.Bold,letterSpacing=1.5.sp)}
      Text(m.title,fontSize=if(tv)44.sp else 33.sp,fontWeight=FontWeight.Black,lineHeight=if(tv)48.sp else 36.sp,letterSpacing=(-1.2).sp,maxLines=3,overflow=TextOverflow.Ellipsis)
      Text(listOf(m.year,m.genre).filter{it.isNotBlank()}.joinToString("  ·  "),color=Muted,fontSize=13.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
      if(m.synopsis.isNotBlank())Text(m.synopsis,color=Paper.copy(alpha=.85f),maxLines=if(tv)3 else 2,overflow=TextOverflow.Ellipsis,fontSize=14.sp,lineHeight=20.sp)
      Row(Modifier.fillMaxWidth(if(tv).65f else 1f).clip(RoundedCornerShape(14.dp)).background(Paper).padding(14.dp),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){InkIcon("play",Modifier.size(18.dp),Black);Spacer(Modifier.width(8.dp));Text("Подробнее",color=Black,fontWeight=FontWeight.Bold)}
     }
    }
   }
  }
  Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.Center){repeat(films.size){i->Box(Modifier.padding(3.dp).size(if(i==pager.currentPage)21.dp else 6.dp,5.dp).background(if(i==pager.currentPage)Red else Line,RoundedCornerShape(5.dp)))}}
 }
}
@Composable private fun Rail(title:String,movies:List<Movie>,tv:Boolean,open:(Movie)->Unit){
 Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
  Text(title,Modifier.padding(horizontal=if(tv)30.dp else 20.dp),fontSize=if(tv)26.sp else 22.sp,fontWeight=FontWeight.Bold,letterSpacing=(-.5).sp)
  LazyRow(contentPadding=PaddingValues(horizontal=if(tv)30.dp else 20.dp),horizontalArrangement=Arrangement.spacedBy(if(tv)16.dp else 11.dp)){
   items(movies,key={it.id}){Poster(it,Modifier.width(if(tv)155.dp else 122.dp),open)}
  }
 }
}
@Composable private fun Poster(m:Movie,modifier:Modifier,open:(Movie)->Unit){
 Touch(modifier,m.title,RoundedCornerShape(14.dp),onClick={open(m)}){
  Column(Modifier.padding(2.dp),verticalArrangement=Arrangement.spacedBy(7.dp)){
   Box(Modifier.fillMaxWidth().aspectRatio(2f/3f).clip(RoundedCornerShape(12.dp))){
    Art(m,false,Modifier.fillMaxSize())
    if(m.fixture)Text(m.title,Modifier.align(Alignment.BottomStart).fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent,Black))).padding(9.dp),fontSize=13.sp,fontWeight=FontWeight.Black,lineHeight=15.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
    if(m.series)Text("Сериал",Modifier.align(Alignment.TopStart).padding(6.dp).background(Black.copy(alpha=.8f),RoundedCornerShape(6.dp)).padding(horizontal=6.dp,vertical=4.dp),fontSize=10.sp)
   }
   Text(m.title,Modifier.heightIn(min=38.dp).padding(horizontal=3.dp),fontSize=14.sp,lineHeight=18.sp,fontWeight=FontWeight.Medium,maxLines=2,overflow=TextOverflow.Ellipsis)
   Text(m.year.ifBlank{if(m.localUri.isNotBlank())"На устройстве" else ""},Modifier.padding(horizontal=3.dp),color=Muted,fontSize=12.sp,maxLines=1,overflow=TextOverflow.Ellipsis)
  }
 }
}
@Composable private fun Grid(movies:List<Movie>,tv:Boolean,open:(Movie)->Unit,header:(@Composable ()->Unit)?=null){
 LazyVerticalGrid(GridCells.Adaptive(if(tv)155.dp else 104.dp),Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(tv)30.dp else 18.dp,vertical=14.dp),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalArrangement=Arrangement.spacedBy(14.dp)){
  if(header!=null)item(span={GridItemSpan(maxLineSpan)}){header()}
  items(movies,key={it.id}){Poster(it,Modifier.fillMaxWidth(),open)}
 }
}
@Composable private fun Search(movies:List<Movie>,tv:Boolean,open:(Movie)->Unit){
 var query by rememberSaveable{mutableStateOf("")}
 val found=remember(movies,query){if(query.isBlank())movies else movies.filter{it.title.contains(query.trim(),true)||it.genre.contains(query.trim(),true)}}
 Grid(found,tv,open){
  Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
   OutlinedTextField(query,{query=it.take(200)},Modifier.fillMaxWidth(),singleLine=true,leadingIcon={InkIcon("search",tint=Muted)},placeholder={Text("Название или жанр")},keyboardOptions=KeyboardOptions(imeAction=ImeAction.Search),shape=RoundedCornerShape(18.dp),colors=OutlinedTextFieldDefaults.colors(focusedBorderColor=Red,unfocusedBorderColor=Line))
   Text(if(found.isEmpty())"Ничего не найдено" else if(query.isBlank())"Весь каталог" else "Найдено: ${found.size}",color=Muted,fontSize=14.sp)
  }
 }
}
@Composable private fun Collection(movies:List<Movie>,tv:Boolean,open:(Movie)->Unit,onLocal:()->Unit){
 if(movies.isEmpty())Empty("Соберите своё кино","Избранное и видео с устройства будут здесь.","plus","Добавить видео",onLocal)
 else Grid(movies,tv,open){ActionButton("Добавить видео","plus",Modifier.fillMaxWidth(),onClick=onLocal)}
}
@Composable private fun Empty(title:String,body:String,icon:String,action:String,onClick:()->Unit){
 Column(Modifier.fillMaxWidth().padding(horizontal=30.dp,vertical=32.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(15.dp)){
  Box(Modifier.size(76.dp).background(Graphite,RoundedCornerShape(23.dp)),contentAlignment=Alignment.Center){InkIcon("logo",Modifier.size(45.dp),Red)}
  Text(title,fontSize=26.sp,fontWeight=FontWeight.Bold,letterSpacing=(-.5).sp)
  Text(body,color=Muted,fontSize=15.sp,lineHeight=22.sp,textAlign=androidx.compose.ui.text.style.TextAlign.Center)
  ActionButton(action,icon,Modifier.widthIn(max=350.dp),primary=true,onClick=onClick)
 }
}
@Composable private fun Detail(m:Movie,tv:Boolean,saved:Boolean,back:()->Unit,favorite:()->Unit,play:()->Unit,download:()->Unit){
 val hasStream=m.localUri.isNotBlank()||m.streams.isNotEmpty()||m.episodes.any{it.released&&it.streams.isNotEmpty()}
 val downloadable=m.streams.any{it.downloadable}||m.episodes.any{it.released&&it.streams.any{it.downloadable}}
 LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(bottom=35.dp),verticalArrangement=Arrangement.spacedBy(22.dp)){
  item{
   Box(Modifier.fillMaxWidth().heightIn(min=if(tv)360.dp else 360.dp)){
    Art(m,true,Modifier.matchParentSize())
    Box(Modifier.matchParentSize().background(Brush.verticalGradient(0f to Black.copy(alpha=.28f),.35f to Color.Transparent,.76f to Black.copy(alpha=.78f),1f to Black)))
    if(tv)Box(Modifier.matchParentSize().background(Brush.horizontalGradient(listOf(Black.copy(alpha=.95f),Black.copy(alpha=.2f),Color.Transparent))))
    IconButtonInk("back","Назад",back,Modifier.align(Alignment.TopStart).padding(16.dp).size(48.dp),Black.copy(alpha=.74f))
    Column(Modifier.align(Alignment.BottomStart).fillMaxWidth(if(tv).72f else 1f).padding(horizontal=if(tv)34.dp else 22.dp,vertical=22.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
     Text(m.title,fontSize=if(tv)44.sp else 34.sp,fontWeight=FontWeight.Black,lineHeight=if(tv)48.sp else 37.sp,maxLines=5,overflow=TextOverflow.Ellipsis,letterSpacing=(-1).sp)
     Text(listOf(m.year,m.genre,if(m.series)"Сериал" else "").filter{it.isNotBlank()}.joinToString("  ·  "),color=Muted,fontSize=14.sp,maxLines=4)
    }
   }
   Column(Modifier.padding(horizontal=if(tv)34.dp else 20.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
    ActionButton(if(m.series)"Выбрать серию" else "Смотреть","play",Modifier.fillMaxWidth(),true,hasStream,play)
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
     ActionButton(if(saved)"В коллекции" else "В коллекцию",if(saved)"check" else "plus",Modifier.weight(1f),onClick=favorite)
     ActionButton("Скачать","download",Modifier.weight(1f),enabled=downloadable,onClick=download)
    }
    if(!hasStream)Text("Провайдер пока не передал доступные потоки",color=Muted,fontSize=13.sp)
   }
  }
  if(m.synopsis.isNotBlank())item{
   Column(Modifier.padding(horizontal=if(tv)34.dp else 22.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
    Text("О фильме",fontSize=24.sp,fontWeight=FontWeight.Bold)
    Text(m.synopsis,fontSize=15.sp,color=Muted,lineHeight=23.sp)
   }
  }
  if(m.series)item{
   Column(Modifier.padding(horizontal=if(tv)34.dp else 22.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
    Text("Сезоны",fontSize=24.sp,fontWeight=FontWeight.Bold)
    m.episodes.groupBy{it.season}.forEach{(season,episodes)->Text("Сезон $season  ·  ${episodes.count{it.released}} из ${episodes.size} серий",color=Muted,fontSize=14.sp)}
   }
  }
 }
}

@Composable private fun LaunchSheet(m:Movie,download:Boolean,tv:Boolean,dismiss:()->Unit,confirm:(Episode?,Stream)->Unit){
 var season by remember(m.id){mutableIntStateOf(m.episodes.firstOrNull()?.season?:1)}
 val episodes=m.episodes.filter{it.season==season}
 var episodeId by remember(m.id,season){mutableStateOf(episodes.firstOrNull{it.released&&it.streams.any{s->!download||s.downloadable}}?.id)}
 val episode=episodes.firstOrNull{it.id==episodeId}
 val streams=(if(m.series)episode?.streams.orEmpty() else m.streams).filter{!download||it.downloadable}
 val voices=streams.map{it.voice}.distinct()
 var voice by remember(m.id,episodeId,download){mutableStateOf(voices.firstOrNull())}
 val variants=streams.filter{it.voice==voice}
 var chosen by remember(m.id,episodeId,voice,download){mutableStateOf(variants.firstOrNull()?.id)}
 val stream=variants.firstOrNull{it.id==chosen}
 androidx.compose.ui.window.Dialog(onDismissRequest=dismiss,properties=androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth=false)){
  Surface(Modifier.fillMaxWidth(if(tv).68f else .94f).heightIn(max=if(tv)580.dp else 660.dp),color=Graphite,shape=RoundedCornerShape(28.dp),border=BorderStroke(1.dp,Line)){
   Column(Modifier.padding(20.dp)){
    Row(verticalAlignment=Alignment.CenterVertically){Column(Modifier.weight(1f)){Text(if(download)"Загрузка" else "Воспроизведение",fontSize=24.sp,fontWeight=FontWeight.Bold);Text(m.title,color=Muted,fontSize=13.sp,maxLines=2,overflow=TextOverflow.Ellipsis)};IconButtonInk("close","Закрыть",dismiss,color=Raised)}
    Spacer(Modifier.height(18.dp))
    LazyColumn(Modifier.weight(1f,fill=false),verticalArrangement=Arrangement.spacedBy(10.dp)){
     if(m.series){
      item{Text("Сезон",fontWeight=FontWeight.Bold);LazyRow(horizontalArrangement=Arrangement.spacedBy(8.dp),contentPadding=PaddingValues(vertical=8.dp)){items(m.episodes.map{it.season}.distinct()){n->ChoiceChip("Сезон $n",n==season,true){season=n}}}}
      item{Text("Серия",fontWeight=FontWeight.Bold)}
      items(episodes,key={it.id}){e->ChoiceRow("${e.number}. ${e.title}",if(!e.released)"Скоро выйдет" else if(e.streams.isEmpty())"Нет потока" else "",e.id==episodeId,e.released&&e.streams.any{!download||it.downloadable}){episodeId=e.id}}
     }
     item{Text("Озвучка",fontWeight=FontWeight.Bold)}
     items(voices){v->ChoiceRow(v,"",v==voice,true){voice=v}}
     item{Text("Качество",fontWeight=FontWeight.Bold)}
     items(variants,key={it.id}){v->ChoiceRow(qualityLabel(v.quality),if(v.mime=="video/mp4")"MP4" else "HLS",chosen==v.id,true){chosen=v.id}}
     if(streams.isEmpty())item{Text(if(download)"Нет доступных MP4 для загрузки" else "Нет доступного видео",color=Muted)}
    }
    Spacer(Modifier.height(14.dp))
    ActionButton(if(download)"Начать загрузку" else "Воспроизвести",if(download)"download" else "play",Modifier.fillMaxWidth(),true,stream!=null){stream?.let{confirm(episode,it)}}
   }
  }
 }
}
@Composable private fun ChoiceChip(title:String,selected:Boolean,enabled:Boolean,click:()->Unit){
 Touch(Modifier.heightIn(min=44.dp),title,RoundedCornerShape(14.dp),if(selected)Paper else Raised,enabled,click){
  Text(title,Modifier.padding(12.dp),color=if(selected)Black else Paper,fontWeight=FontWeight.Medium,fontSize=13.sp)
 }
}
@Composable private fun ChoiceRow(title:String,subtitle:String,selected:Boolean,enabled:Boolean,click:()->Unit){
 Touch(Modifier.fillMaxWidth().heightIn(min=52.dp),title,RoundedCornerShape(13.dp),Raised,enabled,click){
  Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
   Column(Modifier.weight(1f)){Text(title,fontWeight=FontWeight.Medium,lineHeight=20.sp);if(subtitle.isNotBlank())Text(subtitle,fontSize=12.sp,color=Muted)}
   if(selected)InkIcon("check",tint=Red)
  }
 }
}
@Composable private fun Downloads(transfers:List<Transfer>,tv:Boolean,play:(Transfer)->Unit,remove:(Transfer)->Unit){
 LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(tv)30.dp else 18.dp,vertical=12.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
  if(transfers.isEmpty())item{
   Column(Modifier.fillMaxWidth().padding(32.dp),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(13.dp)){InkIcon("download",Modifier.size(46.dp),Red);Text("Загрузок пока нет",fontSize=23.sp,fontWeight=FontWeight.Bold);Text("Скачанные фильмы появятся здесь",color=Muted)}
  }
  items(transfers,key={it.id}){t->
   val complete=t.state==DownloadManager.STATUS_SUCCESSFUL
   val failed=t.state==DownloadManager.STATUS_FAILED
   Surface(shape=Corners,color=Graphite){
    Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
     Box(Modifier.size(49.dp).background(Raised,RoundedCornerShape(14.dp)),contentAlignment=Alignment.Center){if(!complete&&!failed)Spin()else InkIcon(if(complete)"check" else "close",tint=if(complete)Paper else Red)}
     Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(6.dp)){
      Text(t.title,fontSize=15.sp,fontWeight=FontWeight.SemiBold,maxLines=3,overflow=TextOverflow.Ellipsis)
      Text(qualityLabel(t.quality)+" · "+if(complete)"Готово" else if(failed)"Ошибка" else "${(t.progress*100).toInt()}%",fontSize=12.sp,color=Muted)
      if(!complete&&!failed)LinearProgressIndicator(progress={t.progress},modifier=Modifier.fillMaxWidth().height(3.dp).clip(RoundedCornerShape(3.dp)),color=Red,trackColor=Line)
     }
     if(complete&&t.uri.isNotBlank())IconButtonInk("play","Воспроизвести",{play(t)},Modifier.size(44.dp),Raised)
     IconButtonInk("close","Удалить",{remove(t)},Modifier.size(44.dp),Raised)
    }
   }
  }
 }
}
@Composable private fun Settings(provider:String,count:Int,motion:Boolean,loading:Boolean,tv:Boolean,onMotion:(Boolean)->Unit,onImport:()->Unit,local:()->Unit){
 LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(tv)36.dp else 20.dp,vertical=12.dp),verticalArrangement=Arrangement.spacedBy(16.dp)){
  item{Surface(shape=RoundedCornerShape(23.dp),color=Graphite){Row(Modifier.fillMaxWidth().padding(20.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(16.dp)){InkIcon("logo",Modifier.size(66.dp),Red);Column(Modifier.weight(1f)){Text("cinema.",fontSize=30.sp,fontWeight=FontWeight.Black,letterSpacing=(-1).sp);Text("0.6.0 · Native",color=Muted,fontSize=12.sp)}}}}
  item{Text("Контент",fontSize=22.sp,fontWeight=FontWeight.Bold)}
  item{SettingsRow("collection","Capsule Online","$provider · $count карточек",onImport)}
  item{SettingsRow("file","Локальные видео","Добавить файл с устройства",local)}
  item{Text("Интерфейс",fontSize=22.sp,fontWeight=FontWeight.Bold)}
  item{
   Surface(shape=Corners,color=Graphite){
    Row(Modifier.fillMaxWidth().padding(16.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
     InkIcon("settings",tint=Red)
     Column(Modifier.weight(1f)){Text("Плавные анимации",fontWeight=FontWeight.SemiBold);Text("Отключите для экономии энергии",fontSize=13.sp,color=Muted)}
     Switch(motion,onMotion,colors=SwitchDefaults.colors(checkedThumbColor=Paper,checkedTrackColor=Red))
    }
   }
  }
  item{Text("О приложении",fontSize=22.sp,fontWeight=FontWeight.Bold);Text("Нативная кинотека. AndroidX Media3. Каталог и потоки передаются через версионированный контракт.",Modifier.padding(top=10.dp),fontSize=14.sp,color=Muted,lineHeight=21.sp)}
 }
}
@Composable private fun SettingsRow(icon:String,title:String,subtitle:String,onClick:()->Unit){
 Touch(Modifier.fillMaxWidth().heightIn(min=76.dp),title,Corners,Graphite,onClick=onClick){
  Row(Modifier.fillMaxWidth().padding(16.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(13.dp)){
   Box(Modifier.size(43.dp).background(Raised,RoundedCornerShape(12.dp)),contentAlignment=Alignment.Center){InkIcon(icon,tint=Red)}
   Column(Modifier.weight(1f)){Text(title,fontSize=16.sp,fontWeight=FontWeight.SemiBold);Text(subtitle,color=Muted,fontSize=13.sp,lineHeight=17.sp,maxLines=3,overflow=TextOverflow.Ellipsis)}
   InkIcon("next",Modifier.size(20.dp),Muted)
  }
 }
}
