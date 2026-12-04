package com.vanimusic.cinema

import android.net.Uri
import androidx.annotation.OptIn
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.PlaybackException
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import kotlinx.coroutines.delay

@OptIn(UnstableApi::class)
@Composable internal fun Playback(selection:Selection,onClose:()->Unit){
 val context=LocalContext.current
 val owner=LocalLifecycleOwner.current
 val raw=selection.movie.localUri.ifBlank{selection.stream?.url.orEmpty()}
 val source=remember(raw){runCatching{Uri.parse(raw)}.getOrNull()}
 val allowed=source!=null&&(source.scheme=="content"||https(raw).isNotBlank())
 if(!allowed){Box(Modifier.fillMaxSize(),contentAlignment=Alignment.Center){ActionButton("Видео недоступно · назад","back",onClick=onClose)};return}
 val player=remember(raw){ExoPlayer.Builder(context).build().apply{
  val item=MediaItem.Builder().setUri(source!!)
  selection.stream?.mime?.let{item.setMimeType(it)}
  setMediaItem(item.build());prepare();playWhenReady=true
 }}
 var playing by remember{mutableStateOf(false)}
 var buffering by remember{mutableStateOf(true)}
 var error by remember{mutableStateOf("")}
 var duration by remember{mutableLongStateOf(0L)}
 var position by remember{mutableLongStateOf(0L)}
 var seeking by remember{mutableStateOf(false)}
 var visible by remember{mutableStateOf(true)}
 var tick by remember{mutableIntStateOf(0)}
 var speed by remember{mutableFloatStateOf(1f)}
 var showSettings by remember{mutableStateOf(false)}
 DisposableEffect(player,owner){
  val listener=object:Player.Listener{
   override fun onIsPlayingChanged(value:Boolean){playing=value}
   override fun onPlaybackStateChanged(state:Int){buffering=state==Player.STATE_BUFFERING;if(state==Player.STATE_ENDED)visible=true}
   override fun onPlayerError(e:PlaybackException){error="Не удалось воспроизвести видео";buffering=false;visible=true}
  }
  val observer=LifecycleEventObserver{_,event->if(event==Lifecycle.Event.ON_STOP)player.pause()}
  player.addListener(listener);owner.lifecycle.addObserver(observer)
  onDispose{owner.lifecycle.removeObserver(observer);player.removeListener(listener);player.release()}
 }
 LaunchedEffect(player){while(true){duration=player.duration.coerceAtLeast(0);if(!seeking)position=player.currentPosition.coerceAtLeast(0);delay(500)}}
 LaunchedEffect(playing,tick,seeking,showSettings){if(playing&&!seeking&&!showSettings){delay(4500);visible=false}else if(!playing)visible=true}
 Box(Modifier.fillMaxSize().background(Color.Black)){
  AndroidView(factory={PlayerView(it).apply{useController=false;this.player=player;keepScreenOn=true}},modifier=Modifier.fillMaxSize(),update={it.player=player})
  Box(Modifier.fillMaxSize().clickable{visible=!visible;tick++})
  if(buffering)Spin(Modifier.align(Alignment.Center).size(42.dp))
  if(error.isNotBlank())Surface(Modifier.align(Alignment.Center).padding(20.dp),shape=Corners,color=Graphite){Column(Modifier.padding(20.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){Text(error);ActionButton("Повторить","play",onClick={error="";player.prepare();player.play()});ActionButton("Назад","back",onClick=onClose)}}
  AnimatedVisibility(visible,Modifier.align(Alignment.TopCenter)){
   Row(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Black.copy(alpha=.94f),Color.Transparent))).padding(18.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
    IconButtonInk("back","Назад",onClose)
    Column(Modifier.weight(1f)){
     Text(selection.movie.title,fontSize=20.sp,fontWeight=FontWeight.SemiBold,maxLines=2,overflow=TextOverflow.Ellipsis)
     selection.episode?.let{Text("Сезон ${it.season} · Серия ${it.number}",color=Muted,fontSize=13.sp)}
    }
    IconButtonInk("settings","Настройки плеера",{showSettings=true;tick++})
   }
  }
  AnimatedVisibility(visible&&error.isBlank(),Modifier.align(Alignment.BottomCenter)){
   Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent,Black.copy(alpha=.96f)))).padding(horizontal=22.dp,vertical=20.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
    Slider(value=position.coerceIn(0L,duration.coerceAtLeast(1L)).toFloat(),onValueChange={seeking=true;position=it.toLong()},valueRange=0f..duration.coerceAtLeast(1L).toFloat(),enabled=duration>0,onValueChangeFinished={player.seekTo(position);seeking=false;tick++},colors=SliderDefaults.colors(thumbColor=Paper,activeTrackColor=Red,inactiveTrackColor=Line))
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text(time(position),color=Paper,fontSize=13.sp);Text(time(duration),color=Muted,fontSize=13.sp)}
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.Center,verticalAlignment=Alignment.CenterVertically){
     IconButtonInk("skipback","Назад 10 секунд",{player.seekTo((player.currentPosition-10000).coerceAtLeast(0));tick++},Modifier.size(58.dp))
     Spacer(Modifier.width(18.dp))
     Touch(Modifier.size(76.dp),if(playing)"Пауза" else "Воспроизвести",RoundedCornerShape(38.dp),Paper,onClick={if(player.isPlaying)player.pause()else player.play();tick++}){InkIcon(if(playing)"pause" else "play",Modifier.align(Alignment.Center).size(31.dp),Black)}
     Spacer(Modifier.width(18.dp))
     IconButtonInk("skipforward","Вперёд 10 секунд",{if(duration>0)player.seekTo((player.currentPosition+10000).coerceAtMost(duration));tick++},Modifier.size(58.dp))
    }
   }
  }
 }
 if(showSettings)AlertDialog(onDismissRequest={showSettings=false},title={Text("Скорость")},text={Column{Text(String.format(java.util.Locale.US,"%.2f×",speed),color=Paper);Slider(speed,{speed=it;player.setPlaybackSpeed(it)},valueRange=.5f..2f,steps=5,colors=SliderDefaults.colors(activeTrackColor=Red))}},confirmButton={TextButton(onClick={showSettings=false}){Text("Готово")}})
}
private fun time(ms:Long):String{val seconds=ms.coerceAtLeast(0)/1000;return if(seconds>=3600)"%d:%02d:%02d".format(seconds/3600,(seconds/60)%60,seconds%60) else "%d:%02d".format(seconds/60,seconds%60)}
