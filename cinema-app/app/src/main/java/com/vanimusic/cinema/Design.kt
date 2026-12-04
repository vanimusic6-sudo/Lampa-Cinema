package com.vanimusic.cinema

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.compose.animation.core.*
import androidx.compose.animation.Crossfade
import androidx.compose.foundation.*
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import java.net.URL
import java.net.InetAddress
import javax.net.ssl.HttpsURLConnection
import java.io.ByteArrayOutputStream

internal val Black=Color(0xff101013)
internal val Graphite=Color(0xff1a1b20)
internal val Raised=Color(0xff272930)
internal val Paper=Color(0xfff6f4f3)
internal val Muted=Color(0xffaaa9b2)
internal val Red=Color(0xffef5355)
internal val Line=Color(0xff35363d)
internal val LocalMotion=staticCompositionLocalOf{true}
internal val Corners=RoundedCornerShape(18.dp)

@Composable internal fun CinemaTheme(motion:Boolean, content:@Composable ()->Unit){
 CompositionLocalProvider(LocalMotion provides motion){
  MaterialTheme(colorScheme=darkColorScheme(primary=Red,onPrimary=Black,background=Black,onBackground=Paper,surface=Graphite,onSurface=Paper,surfaceVariant=Raised,onSurfaceVariant=Muted),content=content)
 }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable internal fun Touch(modifier:Modifier=Modifier, label:String?=null, shape:RoundedCornerShape=Corners, color:Color=Color.Transparent, enabled:Boolean=true, onClick:()->Unit, onLong:(()->Unit)?=null, content:@Composable BoxScope.()->Unit){
 val source=remember{MutableInteractionSource()};val pressed by source.collectIsPressedAsState()
 var focus by remember{mutableStateOf(false)}
 val motion=LocalMotion.current
 val target=if(pressed).97f else if(focus)1.025f else 1f
 val size by animateFloatAsState(if(motion)target else 1f,spring(dampingRatio=.8f,stiffness=Spring.StiffnessMedium),label="focus")
 Box(modifier.graphicsLayer{scaleX=size;scaleY=size;alpha=if(enabled)1f else .48f}
  .clip(shape).background(if(focus&&color==Color.Transparent)Raised else color)
  .border(if(focus)2.dp else 0.dp,if(focus)Paper else Color.Transparent,shape)
  .then(if(label!=null)Modifier.semantics{contentDescription=label} else Modifier)
  .onFocusChanged{focus=it.isFocused}
  .combinedClickable(enabled=enabled,interactionSource=source,indication=null,onClick=onClick,onLongClick=onLong),content=content)
}

@Composable internal fun InkIcon(name:String,modifier:Modifier=Modifier.size(24.dp),tint:Color=Paper){
 Canvas(modifier){
  scale(size.width/24f,size.height/24f,pivot=Offset.Zero){
   val stroke=Stroke(width=1.85f,cap=StrokeCap.Round,join=StrokeJoin.Round)
   fun path(block:Path.()->Unit){drawPath(Path().apply(block),tint,style=stroke)}
   fun line(x:Float,y:Float,a:Float,b:Float){drawLine(tint,Offset(x,y),Offset(a,b),1.85f,cap=StrokeCap.Round)}
   when(name){
    "logo"->{drawPath(Path().apply{moveTo(19f,5f);quadraticBezierTo(7f,-1f,4f,11f);quadraticBezierTo(0f,23f,19f,20f)},tint,style=Stroke(2.9f,cap=StrokeCap.Round));drawPath(Path().apply{moveTo(10f,7f);lineTo(19f,12f);lineTo(10f,17f);close()},tint);line(4f,4f,2f,2f);line(19f,21f,22f,23f)}
    "home"->path{moveTo(3f,11f);lineTo(12f,3f);lineTo(21f,10f);lineTo(20f,21f);lineTo(14.5f,21f);lineTo(14.5f,15f);lineTo(9f,15f);lineTo(9f,21f);lineTo(4f,21f);close()}
    "search"->{drawCircle(tint,6.7f,Offset(10f,10f),style=stroke);line(15.3f,15.3f,21f,21f)}
    "collection"-> {path{moveTo(4f,5f);lineTo(9f,5f);lineTo(9f,20f);lineTo(4f,20f);close()};path{moveTo(12f,4f);lineTo(16f,3f);lineTo(21f,19f);lineTo(17f,20f);close()}}
    "download"->{line(12f,3f,12f,15f);path{moveTo(7f,10f);lineTo(12f,15f);lineTo(17f,10f)};path{moveTo(4f,16f);lineTo(4f,21f);lineTo(20f,21f);lineTo(20f,16f)}}
    "settings"->{drawCircle(tint,6.5f,Offset(12f,12f),style=stroke);drawCircle(tint,2.4f,Offset(12f,12f),style=stroke);for(i in 0..7){val a=i*Math.PI/4;val x=kotlin.math.cos(a).toFloat();val y=kotlin.math.sin(a).toFloat();line(12+6.5f*x,12+6.5f*y,12+10*x,12+10*y)}}
    "back"->path{moveTo(14f,4f);lineTo(6f,12f);lineTo(14f,20f)}
    "next"->path{moveTo(9f,5f);lineTo(16f,12f);lineTo(9f,19f)}
    "play"->drawPath(Path().apply{moveTo(7f,3f);lineTo(21f,12f);lineTo(7f,21f);close()},tint)
    "pause"->{line(8f,5f,8f,19f);line(16f,5f,16f,19f)}
    "check"->path{moveTo(4f,12f);lineTo(9f,18f);lineTo(21f,5f)}
    "plus"->{line(12f,5f,12f,19f);line(5f,12f,19f,12f)}
    "close"->{line(5f,5f,19f,19f);line(19f,5f,5f,19f)}
    "file"->path{moveTo(5f,3f);lineTo(14f,3f);lineTo(20f,9f);lineTo(20f,21f);lineTo(5f,21f);close();moveTo(14f,3f);lineTo(14f,9f);lineTo(20f,9f)}
    "skipback","skipforward"->{val flip=name=="skipback";val x=if(flip)19f else 5f;val end=if(flip)5f else 19f;path{moveTo(x,5f);lineTo(end,12f);lineTo(x,19f);close()};line(end,5f,end,19f)}
    else->{for(x in listOf(5f,12f,19f))drawCircle(tint,1.5f,Offset(x,12f))}
   }
  }
 }
}

@Composable internal fun IconButtonInk(icon:String,label:String,onClick:()->Unit,modifier:Modifier=Modifier.size(48.dp),color:Color=Graphite){
 Touch(modifier,label,RoundedCornerShape(24.dp),color,onClick=onClick){InkIcon(icon,Modifier.align(Alignment.Center))}
}

@Composable internal fun ActionButton(text:String,icon:String,modifier:Modifier=Modifier,primary:Boolean=false,enabled:Boolean=true,onClick:()->Unit){
 val tint=if(primary)Black else Paper
 Touch(modifier.heightIn(min=54.dp),text,RoundedCornerShape(15.dp),if(primary)Paper else Raised,enabled,onClick){
  Row(Modifier.align(Alignment.Center).padding(horizontal=16.dp,vertical=14.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(9.dp)){
   InkIcon(icon,Modifier.size(21.dp),tint);Text(text,color=tint,fontSize=15.sp,fontWeight=FontWeight.Bold,lineHeight=19.sp,maxLines=3,overflow=TextOverflow.Ellipsis)
  }
 }
}

private object ArtCache {
 private val cache=object:LruCache<String,Bitmap>(20*1024*1024){override fun sizeOf(key:String,value:Bitmap)=value.allocationByteCount}
 private val permits=Semaphore(3)
 suspend fun load(url:String):Bitmap?{
  if(https(url).isBlank())return null
  cache.get(url)?.let{return it}
  return withContext(Dispatchers.IO){permits.withPermit{
   cache.get(url)?.let{return@withPermit it}
   try{
    val target=URL(url)
    val addresses=InetAddress.getAllByName(target.host)
    if(addresses.isEmpty()||addresses.any{it.isAnyLocalAddress||it.isLoopbackAddress||it.isLinkLocalAddress||it.isSiteLocalAddress||it.isMulticastAddress})return@withPermit null
    val c=target.openConnection() as HttpsURLConnection
    c.connectTimeout=5000;c.readTimeout=7000;c.instanceFollowRedirects=false
    try{
     if(c.responseCode!=200||c.contentLengthLong>3_000_000||c.contentType?.startsWith("image/")!=true)return@withPermit null
     val bytes=c.inputStream.use{input->val out=ByteArrayOutputStream();val b=ByteArray(8192);while(true){val n=input.read(b);if(n<0)break;if(out.size()+n>3_000_000)return@withPermit null;out.write(b,0,n)};out.toByteArray()}
     val bounds=BitmapFactory.Options().apply{inJustDecodeBounds=true}
     BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
     if(bounds.outWidth !in 1..4096||bounds.outHeight !in 1..4096)return@withPermit null
     BitmapFactory.decodeByteArray(bytes,0,bytes.size,BitmapFactory.Options().apply{inSampleSize=if(maxOf(bounds.outWidth,bounds.outHeight)>1400)2 else 1})?.also{cache.put(url,it)}
    }finally{c.disconnect()}
   }catch(e:Exception){if(e is kotlinx.coroutines.CancellationException)throw e;null}
  }}
 }
}
@Composable internal fun Art(movie:Movie,wide:Boolean,modifier:Modifier=Modifier){
 val url=if(wide)movie.backdrop.ifBlank{movie.poster}else movie.poster.ifBlank{movie.backdrop}
 // A new URL starts with a fresh state; the previous request is cancelled by Compose.
 var image by remember(url){mutableStateOf<Bitmap?>(null)}
 LaunchedEffect(url){
  image=ArtCache.load(url)
 }
 val palette=listOf(listOf(Color(0xff111b2c),Color(0xffa96a4a)),listOf(Color(0xff3b2034),Color(0xffa34338)),listOf(Color(0xff102b36),Color(0xff337b8b)),listOf(Color(0xff292333),Color(0xff77738e)))
 val colors=palette[(movie.id.hashCode() and Int.MAX_VALUE)%palette.size]
 Box(modifier.background(if(movie.fixture)Brush.linearGradient(colors)else Brush.linearGradient(listOf(Graphite,Raised)))){
  if(movie.fixture){
   Canvas(Modifier.fillMaxSize()){
    drawCircle(colors[1].copy(alpha=.7f),radius=size.minDimension*.31f,center=Offset(size.width*.67f,size.height*.37f))
    drawPath(Path().apply{moveTo(0f,size.height*.79f);lineTo(size.width*.38f,size.height*.38f);lineTo(size.width*.67f,size.height*.77f);lineTo(size.width,size.height*.54f);lineTo(size.width,size.height);lineTo(0f,size.height);close()},Black.copy(alpha=.62f))
   }
  }else if(image==null){InkIcon(if(movie.localUri.isNotBlank())"play" else "file",Modifier.align(Alignment.Center).size(36.dp),Muted.copy(alpha=.45f))}
  image?.let { bitmap -> Image(bitmap.asImageBitmap(),contentDescription=null,Modifier.matchParentSize(),contentScale=ContentScale.Crop) }
 }
}
@Composable internal fun Spin(modifier:Modifier=Modifier.size(28.dp)){
 val infinite=rememberInfiniteTransition(label="loading")
 val rotation by infinite.animateFloat(0f,360f,infiniteRepeatable(tween(900,easing=LinearEasing)),label="angle")
 val motion=LocalMotion.current
 Canvas(modifier.graphicsLayer{rotationZ=if(motion)rotation else 0f}){
  drawCircle(Line,style=Stroke(2.5.dp.toPx()))
  drawArc(Red,-90f,255f,false,style=Stroke(2.5.dp.toPx(),cap=StrokeCap.Round))
 }
}
