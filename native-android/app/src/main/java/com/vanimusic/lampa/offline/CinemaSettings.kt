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

@Composable internal fun ExtensionsPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    var filter by rememberSaveable(s.scope){mutableStateOf("")}
    var installedOnly by rememberSaveable(s.scope){mutableStateOf(false)}
    val add=s.rows.flatMap{it.actions}.firstOrNull{it.kind=="extension_add"}
    val groups=s.rows.map{row->row.copy(actions=row.actions.filter{a->a.kind!="extension_add"&&(!installedOnly||a.kind=="extension_installed")&&(filter.isBlank()||listOf(a.title,a.value,a.description).any{it.contains(filter.trim(),true)})})}.filter{it.actions.isNotEmpty()}
    val count=s.rows.sumOf{row->row.actions.count{it.kind=="extension_installed"}}
    val gutter=if(wide)36.dp else 20.dp
    LazyVerticalGrid(GridCells.Adaptive(if(wide)300.dp else 500.dp),Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=gutter,vertical=12.dp),horizontalArrangement=Arrangement.spacedBy(12.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
        item(span={GridItemSpan(maxLineSpan)}){
            Column(Modifier.fillMaxWidth().padding(vertical=12.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                Surface(shape=RoundedCornerShape(24.dp),color=Panel,border=androidx.compose.foundation.BorderStroke(1.dp,Hairline)){
                    Row(Modifier.fillMaxWidth().padding(18.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){
                        Box(Modifier.size(48.dp).background(Accent.copy(alpha=.14f),RoundedCornerShape(16.dp)),contentAlignment=Alignment.Center){Glyph("plugin",Accent,Modifier.size(24.dp))}
                        Column(Modifier.weight(1f)){Text("Расширения Lampa",color=Ivory,fontSize=19.sp,fontWeight=FontWeight.SemiBold);Text("Установлено: $count",color=Quiet,fontSize=13.sp)}
                    }
                }
                if(add!=null)CinemaButton(add.title,"",Modifier.fillMaxWidth(),onClick={act(add.id,false)})
            }
        }
        item(span={GridItemSpan(maxLineSpan)}){
            Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
                OutlinedTextField(filter,{filter=it.take(120)},Modifier.fillMaxWidth(),singleLine=true,placeholder={Text("Найти расширение",color=Quiet)},leadingIcon={Glyph("search",Quiet)},shape=RoundedCornerShape(15.dp),colors=OutlinedTextFieldDefaults.colors(focusedTextColor=Ivory,unfocusedTextColor=Ivory,focusedBorderColor=Accent,unfocusedBorderColor=Hairline,cursorColor=Accent))
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){
                    listOf(false to "Все",true to "Установленные").forEach{(selected,label)->
                        FocusTile(Modifier.heightIn(min=42.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(installedOnly==selected)Ivory else Raised,onClick={installedOnly=selected}){Text(label,Modifier.padding(horizontal=15.dp,vertical=11.dp),color=if(installedOnly==selected)Ink else Ivory,fontSize=13.sp,fontWeight=FontWeight.Medium)}
                    }
                }
            }
        }
        if(s.loading)item(span={GridItemSpan(maxLineSpan)}){Row(Modifier.padding(vertical=12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(10.dp)){CircularProgressIndicator(Modifier.size(20.dp),color=Accent,strokeWidth=2.dp);Text("Обновляем каталог расширений",color=Quiet,fontSize=13.sp)}}
        if(s.notice.isNotBlank())item(span={GridItemSpan(maxLineSpan)}){Text(s.notice,color=Quiet,fontSize=14.sp,lineHeight=20.sp)}
        if(groups.isEmpty()&&!s.loading)item(span={GridItemSpan(maxLineSpan)}){Text(if(filter.isNotBlank())"Ничего не найдено" else "Нет расширений в этом разделе",Modifier.padding(vertical=24.dp),color=Quiet,fontSize=16.sp)}
        groups.forEach{row->
            item(key="section-"+row.id,span={GridItemSpan(maxLineSpan)}){Text(row.title,Modifier.padding(top=14.dp,bottom=4.dp),color=Ivory,fontSize=21.sp,fontWeight=FontWeight.SemiBold,letterSpacing=(-.3).sp)}
            items(row.actions,key={row.id+"-"+it.id}){a->
                FocusTile(Modifier.fillMaxWidth().heightIn(min=92.dp),shape=RoundedCornerShape(20.dp),color=Panel,onClick={act(a.id,false)}){
                    Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                        Box(Modifier.size(49.dp).clip(RoundedCornerShape(15.dp)).background(Raised),contentAlignment=Alignment.Center){ActionGlyph(a,if(a.selected)Accent else Quiet,Modifier.size(28.dp))}
                        Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(5.dp)){
                            Text(a.title,color=Ivory,fontSize=16.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
                            if(a.value.isNotBlank())Text(a.value,color=if(a.selected)Accent else Quiet,fontSize=12.sp,lineHeight=17.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
                            if(a.description.isNotBlank())Text(a.description,color=Quiet,fontSize=13.sp,lineHeight=18.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                        }
                        Glyph("next",Quiet,Modifier.size(18.dp))
                    }
                }
            }
        }
    }
}

@Composable internal fun DialogPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=if(wide)64.dp else 22.dp,vertical=26.dp),verticalArrangement=Arrangement.spacedBy(14.dp)){
        if(s.description.isNotBlank())item{
            Text(s.description,fontSize=16.sp,lineHeight=24.sp,color=Ivory)
        }
        items(s.actions,key={it.id}){a->OptionRow(a,act,false)}
    }
}

internal fun optionGroup(a:Action,menu:Boolean):Int{
    val k=(a.kind+" "+a.title).lowercase()
    if(menu)return when{
        listOf("history","favorite","bookmark","download","истори","избран","заклад","загруз","смотрю").any{k.contains(it)}->0
        listOf("movie","tv","anime","film","фильм","сериал","аниме","мульт","каталог").any{k.contains(it)}->1
        else->2
    }
    return when{
        listOf("account","sync","parent","синхрон","аккаунт","профил","родитель").any{k.contains(it)}->0
        listOf("interface","player","channel","интерфейс","плеер","канал").any{k.contains(it)}->1
        listOf("parser","server","tmdb","cub","proxy","плагин","расширен","plugin","прокси","торр","парсер").any{k.contains(it)}->2
        else->3
    }
}
internal fun optionSubtitle(a:Action):String{
    if(a.description.isNotBlank())return a.description
    if(a.value.isNotBlank())return a.value
    return when(a.kind){
        "account"->"Аккаунт и синхронизация"
        "interface"->"Оформление и поведение"
        "player"->"Воспроизведение и звук"
        "tmdb"->"Метаданные и изображения"
        "plugins"->"Установленные расширения и магазин"
        else->""
    }
}
@Composable internal fun SettingsGroupTile(a:Action,wide:Boolean,act:(String,Boolean)->Unit){
    val accent=Accent
    FocusTile(Modifier.fillMaxWidth().heightIn(min=if(wide)58.dp else 60.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
        Row(Modifier.fillMaxWidth().padding(horizontal=12.dp,vertical=9.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(13.dp)){
            Box(Modifier.size(38.dp).background(Raised,RoundedCornerShape(12.dp)),contentAlignment=Alignment.Center){ActionGlyph(a,accent,Modifier.size(20.dp))}
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                Text(a.title,color=Ivory,fontSize=if(wide)19.sp else 16.sp,fontWeight=FontWeight.SemiBold,lineHeight=21.sp)
                val subtitle=optionSubtitle(a)
                if(subtitle.isNotBlank())Text(subtitle,color=Quiet,fontSize=12.sp,lineHeight=16.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
            }
            Glyph("next",Quiet,Modifier.size(16.dp))
        }
    }
}
@Composable internal fun OptionsPage(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val groups=remember(s.actions){s.actions.filter{it.kind!="heading"}.distinctBy{it.id}.groupBy{optionGroup(it,false)}.toSortedMap()}
    val gutter=if(wide)40.dp else 18.dp
    val advanced=remember(s.actions){settingSections(s.actions.filterNot{it.settingKey in visualSettingKeys},true)}
    val visual=remember(s.actions){s.actions.filter{it.settingKey in visualSettingKeys}.distinctBy{it.id}}
    val simple=remember(s.actions){settingSections(s.actions.filterNot{it.settingKey in visualSettingKeys},false)}
    var expanded by rememberSaveable(s.scope){mutableStateOf(true)}
    LazyColumn(Modifier.fillMaxSize(),contentPadding=PaddingValues(horizontal=gutter,vertical=6.dp),verticalArrangement=Arrangement.spacedBy(6.dp)){
        if(s.settingsRoot){
            val titles=listOf("Аккаунт","Интерфейс и воспроизведение","Источники","Прочее")
            groups.forEach{(group,entries)->
                item(key="group-"+group){Text(titles.getOrElse(group){"Настройки"},Modifier.padding(top=16.dp,bottom=6.dp,start=4.dp),color=Ivory,fontSize=17.sp,fontWeight=FontWeight.SemiBold)}
                item(key="settings-block-$group"){
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(Panel).border(1.dp,Hairline.copy(alpha=.65f),RoundedCornerShape(24.dp)).padding(vertical=4.dp)){
                        entries.forEachIndexed{index,a->
                            SettingsGroupTile(a,wide,act)
                            if(index<entries.lastIndex)HorizontalDivider(Modifier.padding(start=64.dp,end=12.dp),color=Hairline.copy(alpha=.48f))
                        }
                    }
                }
            }
        }else{
            if(s.route=="settings"){
                if(visual.isNotEmpty()){
                    item(key="appearance-preview"){AppearancePreview(s.ui)}
                    item(key="appearance-heading"){SettingHeading("Оформление")}
                    items(visual,key={it.id}){item->OptionRow(item,act,false);HorizontalDivider(Modifier.padding(start=16.dp),color=Hairline.copy(alpha=.30f))}
                }
                simple.forEachIndexed{index,section->
                    if(section.title.isNotBlank())item(key="basic-heading-$index"){SettingHeading(section.title)}
                    items(section.entries,key={it.id}){item->OptionRow(item,act,false);HorizontalDivider(Modifier.padding(start=16.dp),color=Hairline.copy(alpha=.30f))}
                }
                if(advanced.isNotEmpty()){
                item(key="advanced-toggle"){FocusTile(Modifier.fillMaxWidth().padding(top=12.dp).heightIn(min=52.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=Panel,onClick={expanded=!expanded}){Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=Alignment.CenterVertically){Glyph("settings",Accent);Spacer(Modifier.width(12.dp));Text(if(expanded)"Скрыть дополнительные" else "Дополнительные настройки",Modifier.weight(1f),fontWeight=FontWeight.Medium);Glyph("next",Quiet)}}}
                if(expanded)advanced.forEachIndexed{index,section->
                    if(section.title.isNotBlank())item(key="advanced-heading-$index"){SettingHeading(section.title)}
                    items(section.entries,key={it.id}){item->OptionRow(item,act,false)}
                }
                }
            }else items(s.actions,key={it.id}){item->
                if(item.kind=="heading")Text(item.title,Modifier.padding(top=20.dp,bottom=8.dp,start=12.dp),color=Quiet,fontSize=13.sp,fontWeight=FontWeight.Medium)
                else OptionRow(item,act,s.route=="choice")
            }
        }
        if(s.actions.none{it.kind!="heading"})item{Text(s.notice.ifBlank{"Нет доступных вариантов"},Modifier.padding(20.dp),color=Quiet)}

    }
}

@Composable internal fun OptionRow(a:Action,act:(String,Boolean)->Unit,choice:Boolean){
    FocusTile(Modifier.fillMaxWidth().heightIn(min=56.dp),shape=RoundedCornerShape(CinemaGeometry.control),color=if(a.kind=="button"||choice&&a.selected)Panel else Color.Transparent,onClick={act(a.id,false)},onLong={act(a.id,true)}){
        Row(Modifier.fillMaxWidth().padding(horizontal=16.dp,vertical=14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(14.dp)){
            if(!choice && a.kind !in setOf("switch","toggle","select","input","button"))Box(Modifier.size(30.dp),contentAlignment=Alignment.Center){
                ActionGlyph(a,Accent,Modifier.size(22.dp))
            }
            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(4.dp)){
                Text(a.title,color=Ivory,fontWeight=FontWeight.Medium,fontSize=15.sp,lineHeight=20.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
                if(a.value.isNotBlank()&&a.kind !in setOf("switch","toggle"))Text(a.value,color=Quiet,fontSize=13.sp,lineHeight=18.sp)
                if(a.description.isNotBlank())Text(a.description,color=Quiet,fontSize=12.sp,lineHeight=17.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
            }
            if(a.kind=="switch"||a.kind=="toggle"){
                Switch(checked=a.selected,onCheckedChange=null,colors=SwitchDefaults.colors(checkedThumbColor=Ink,checkedTrackColor=Ivory,uncheckedThumbColor=Quiet,uncheckedTrackColor=Raised,uncheckedBorderColor=Hairline))
            } else if(choice||a.kind=="checkbox"){
                Box(Modifier.size(22.dp).clip(RoundedCornerShape(if(a.kind=="checkbox")6.dp else 11.dp)).background(if(a.selected)Ivory else Raised).border(1.dp,if(a.selected)Ivory else Hairline,RoundedCornerShape(if(a.kind=="checkbox")6.dp else 11.dp)),contentAlignment=Alignment.Center){
                    if(a.selected)Canvas(Modifier.size(14.dp)){drawLine(Ink,Offset(size.width*.15f,size.height*.52f),Offset(size.width*.42f,size.height*.79f),2.dp.toPx(),cap=StrokeCap.Round);drawLine(Ink,Offset(size.width*.42f,size.height*.79f),Offset(size.width*.86f,size.height*.23f),2.dp.toPx(),cap=StrokeCap.Round)}
                }
            } else Glyph("next",Quiet,Modifier.size(17.dp))
        }
    }
}

@Composable private fun AppearancePreview(prefs:UiPrefs){
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(prefs.canvasColor()).border(1.dp,Hairline,RoundedCornerShape(24.dp)).padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
        Text("Предпросмотр оформления",color=Ivory,fontSize=16.sp,fontWeight=FontWeight.SemiBold)
        Box(Modifier.fillMaxWidth().height(114.dp).clip(RoundedCornerShape(18.dp)).background(Brush.verticalGradient(if(prefs.background&&!prefs.black&&!prefs.light)listOf(Accent.copy(alpha=.27f),Panel,Ink) else listOf(prefs.canvasColor(),prefs.canvasColor())))){
            Row(Modifier.fillMaxSize().padding(12.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
                if(prefs.poster)Box(Modifier.width(56.dp).fillMaxHeight().clip(RoundedCornerShape(12.dp)).background(Raised),contentAlignment=Alignment.Center){Glyph("movie",Accent,Modifier.size(26.dp))}
                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(6.dp)){
                    Box(Modifier.fillMaxWidth(.85f).height(12.dp).background(Ivory.copy(alpha=.8f),RoundedCornerShape(5.dp)))
                    Box(Modifier.fillMaxWidth(.55f).height(7.dp).background(Quiet.copy(alpha=.48f),RoundedCornerShape(5.dp)))
                    Box(Modifier.width(90.dp).height(26.dp).background(Accent,RoundedCornerShape(9.dp)),contentAlignment=Alignment.Center){Glyph("play",Ink,Modifier.size(16.dp))}
                }
            }
        }
        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(Panel.copy(alpha=prefs.surfaceOpacity())).border(1.dp,Hairline,RoundedCornerShape(18.dp)).padding(6.dp),horizontalArrangement=Arrangement.SpaceEvenly,verticalAlignment=Alignment.CenterVertically){
            listOf("home","search","bookmark","plugin","settings").forEachIndexed{index,glyph->Box(Modifier.size(36.dp).background(if(index==0)Accent.copy(alpha=.16f) else Color.Transparent,RoundedCornerShape(12.dp)),contentAlignment=Alignment.Center){Glyph(glyph,if(index==0)Accent else Quiet,Modifier.size(20.dp))}}
        }
    }
}
@Composable private fun SettingHeading(title:String){Text(title,Modifier.padding(top=24.dp,bottom=8.dp,start=12.dp),color=Accent,fontSize=12.sp,fontWeight=FontWeight.SemiBold)}
