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
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.draw.blur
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

internal object Artwork {
    private val cache=object:LruCache<String,Bitmap>(40*1024*1024){
        override fun sizeOf(key:String,value:Bitmap)=value.allocationByteCount
    }
    private val permits=Semaphore(6)
    private val stripes=Array(32){Semaphore(1)}
    @Volatile var disk:File?=null
    @Volatile var tmdbProxy=false
    private val imageHealth=LruCache<String,Long>(12)
    @Volatile var proxy:(suspend (String)->ByteArray?)?=null
    private val failed=LruCache<String,Long>(512)
    fun clearSession(){cache.evictAll();failed.evictAll();imageHealth.evictAll()}
    fun cached(url:String):Bitmap?=cache.get(url)
    private fun decode(bytes:ByteArray):Bitmap?{
        val bounds=BitmapFactory.Options().apply{inJustDecodeBounds=true}
        BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
        if(bounds.outWidth !in 1..4096||bounds.outHeight !in 1..4096)return null
        return BitmapFactory.decodeByteArray(bytes,0,bytes.size,BitmapFactory.Options().apply{inSampleSize=if(maxOf(bounds.outWidth,bounds.outHeight)>1600)2 else 1})
    }
    private fun file(url:String):File?=disk?.let{dir->val name=java.security.MessageDigest.getInstance("SHA-256").digest(url.toByteArray()).joinToString(""){"%02x".format(it)};File(dir,name+".img")}
    @Synchronized private fun save(file:File?,bytes:ByteArray){
        if(file==null)return
        runCatching{file.parentFile?.mkdirs();val tmp=File(file.parentFile,file.name+".tmp");tmp.writeBytes(bytes);if(!tmp.renameTo(file))tmp.delete();val files=file.parentFile?.listFiles()?.filter{it.extension=="img"}?.sortedBy{it.lastModified()}?:emptyList();var total=files.sumOf{it.length()};for(old in files){if(total<=96L*1024*1024)break;val size=old.length();if(old.delete())total-=size}}
    }
    suspend fun load(url:String):Bitmap? {
        if(art(url).isEmpty()) return null
        cache.get(url)?.let { return it }
        return withContext(Dispatchers.IO) { stripes[(url.hashCode() and Int.MAX_VALUE)%stripes.size].withPermit { permits.withPermit {
            cache.get(url)?.let { return@withPermit it }
            val file=if(directArt(url))file(url) else null
            if(file!=null&&file.isFile&&file.length() in 1L..4_000_000L){runCatching{decode(file.readBytes())}.getOrNull()?.let{file.setLastModified(System.currentTimeMillis());cache.put(url,it);return@withPermit it}}
            if((failed.get(url)?:0L)>android.os.SystemClock.elapsedRealtime())return@withPermit null
            if(webArtRule.matches(url)||(tmdbProxy&&artRule.matches(url)))proxy?.invoke(url)?.let{bytes->decode(bytes)?.let{cache.put(url,it);save(file,bytes);return@withPermit it}}
            if(!directArt(url)){failed.put(url,android.os.SystemClock.elapsedRealtime()+8000);return@withPermit null}
            val canonical=artRule.matches(url)
            val candidates=if(canonical&&tmdbProxy)listOf("https://imagetmdb.com/"+url.substringAfter("https://image.tmdb.org/"),url) else listOf(url)
            for(candidate in candidates.sortedBy{if((imageHealth.get(Uri.parse(it).host?:"")?:0L)>android.os.SystemClock.elapsedRealtime())1 else 0}){
                val host=Uri.parse(candidate).host?:continue
                try {
                    val connection=URL(candidate).openConnection() as HttpsURLConnection
                    connection.connectTimeout=3500;connection.readTimeout=4500
                    connection.instanceFollowRedirects=false
                    try {
                        if(connection.responseCode!=200||connection.contentLengthLong>4_000_000L){imageHealth.put(host,android.os.SystemClock.elapsedRealtime()+30000);continue}
                        val bytes=connection.inputStream.use { input ->
                            val output=ByteArrayOutputStream();val buffer=ByteArray(8192)
                            var n=input.read(buffer)
                            while(n!=-1){if(output.size()+n>4_000_000) return@withPermit null;output.write(buffer,0,n);n=input.read(buffer)}
                            output.toByteArray()
                        }
                        val bitmap=decode(bytes)
                        if(bitmap!=null){imageHealth.remove(host);cache.put(url,bitmap);save(file,bytes);return@withPermit bitmap}
                    } finally { connection.disconnect() }
                } catch(e:java.io.IOException){imageHealth.put(host,android.os.SystemClock.elapsedRealtime()+30000)} catch(e:IllegalArgumentException){continue}
            }
            failed.put(url,android.os.SystemClock.elapsedRealtime()+12000)
            null
        }}}
    }
}

@Composable internal fun Art(url:String,modifier:Modifier=Modifier,scale:ContentScale=ContentScale.Crop,transparent:Boolean=false,deferPlaceholder:Boolean=false,placeholder:@Composable ()->Unit={}){
    var bitmap by remember(url) { mutableStateOf(Artwork.cached(url)) }
    var finished by remember(url){mutableStateOf(url.isBlank()||bitmap!=null)}
    LaunchedEffect(url) { if(url.isNotBlank()&&bitmap==null){for(attempt in 0..2){bitmap=Artwork.load(url);if(bitmap!=null)break;if(attempt<2)delay(if(attempt==0)13000L else 20000L)};finished=true} }
    val tv=LocalCinemaTv.current
    val motion=LocalUiPrefs.current.animation
    val artAlpha by animateFloatAsState(if(bitmap==null)0f else 1f,tween(if(!motion)0 else if(tv)80 else 150),label="artReveal")
    Box(if(transparent)modifier else modifier.background(Raised),contentAlignment=Alignment.Center){
        if(bitmap==null&&(!deferPlaceholder||finished))placeholder()
        bitmap?.let { Image(it.asImageBitmap(),null,Modifier.fillMaxSize().then(if(tv||transparent||!motion)Modifier else Modifier.graphicsLayer{scaleX=1.012f-.012f*artAlpha;scaleY=scaleX}),contentScale=scale,alpha=artAlpha) }
    }
}


/** One source image, one coordinate system: the sharp and blurred layers never crop independently. */
@Composable internal fun DetailAtmosphere(url:String,heroHeight:androidx.compose.ui.unit.Dp,statusHeight:androidx.compose.ui.unit.Dp,drift:Float,modifier:Modifier=Modifier){
    var bitmap by remember(url){mutableStateOf(Artwork.cached(url))}
    LaunchedEffect(url){if(url.isNotBlank()&&bitmap==null){repeat(3){attempt->bitmap=Artwork.load(url);if(bitmap!=null)return@LaunchedEffect;if(attempt<2)delay(if(attempt==0)13000L else 20000L)}}}
    val source=bitmap?:return
    val prefs=LocalUiPrefs.current
    val reduced=remember(source,prefs.light){
        if(android.os.Build.VERSION.SDK_INT>=31&&!prefs.light)source else {
            val ratio=32f/maxOf(source.width,source.height)
            if(ratio>=1f)source else Bitmap.createScaledBitmap(source,(source.width*ratio).toInt().coerceAtLeast(1),(source.height*ratio).toInt().coerceAtLeast(1),true)
        }
    }
    Box(modifier.clip(RoundedCornerShape(0.dp))){
        DetailArtLayer(reduced,source.width,source.height,heroHeight,statusHeight,drift,false,Modifier.matchParentSize().then(if(android.os.Build.VERSION.SDK_INT>=31&&!prefs.light)Modifier.blur(14.dp) else Modifier))
        Canvas(Modifier.matchParentSize()){
            val edge=(heroHeight.toPx()/size.height.coerceAtLeast(1f)).coerceIn(.02f,.96f)
            val lower=(edge+(72.dp.toPx()/size.height.coerceAtLeast(1f))).coerceAtMost(.99f)
            // The continuation under the metadata and actions darkens gradually, not at the crop boundary.
            val dark=prefs.canvasColor()
            drawRect(Brush.verticalGradient(0f to dark.copy(alpha=.08f),edge to dark.copy(alpha=.37f),lower to dark.copy(alpha=.88f),1f to dark))
        }
        DetailArtLayer(source,source.width,source.height,heroHeight,statusHeight,drift,true,Modifier.matchParentSize())
    }
}

@Composable private fun DetailArtLayer(bitmap:Bitmap,originalWidth:Int,originalHeight:Int,heroHeight:androidx.compose.ui.unit.Dp,statusHeight:androidx.compose.ui.unit.Dp,drift:Float,sharp:Boolean,modifier:Modifier){
    val shader=remember(bitmap){android.graphics.BitmapShader(bitmap,android.graphics.Shader.TileMode.CLAMP,android.graphics.Shader.TileMode.CLAMP)}
    val matrix=remember(bitmap){android.graphics.Matrix()}
    val paint=remember(shader){android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG or android.graphics.Paint.FILTER_BITMAP_FLAG).apply{this.shader=shader}}
    Canvas(modifier.then(if(sharp)Modifier.graphicsLayer{compositingStrategy=CompositingStrategy.Offscreen} else Modifier)){
        if(size.width<=0f||size.height<=0f)return@Canvas
        val hero=heroHeight.toPx().coerceAtLeast(1f)
        val shift=drift.coerceIn(0f,12.dp.toPx())
        val zoom=1f+(shift/hero).coerceIn(0f,.035f)
        val factor=maxOf(size.width/originalWidth,hero/originalHeight)*zoom
        val width=originalWidth*factor
        // Keep the full-resolution original anchored to the same position in both layers.
        // CLAMP is only used when the actual source runs out; the real overflow remains visible as blur.
        matrix.setScale(width/bitmap.width,originalHeight*factor/bitmap.height)
        matrix.postTranslate((size.width-width)/2f,shift)
        shader.setLocalMatrix(matrix)
        drawIntoCanvas{canvas->canvas.nativeCanvas.drawRect(0f,0f,size.width,size.height,paint)}
        if(sharp){
            val h=size.height
            val top=(statusHeight.toPx()/h).coerceIn(0f,.25f)
            val topEnd=(top+if(statusHeight>0.dp)32.dp.toPx()/h else 0f).coerceAtMost(.32f)
            val bottom=((hero-44.dp.toPx())/h).coerceIn(topEnd,.98f)
            val bottomEnd=((hero+54.dp.toPx())/h).coerceIn(bottom,1f)
            val topColor=if(statusHeight>0.dp)Color.Transparent else Color.White
            drawRect(Brush.verticalGradient(0f to topColor,top to Color.White.copy(alpha=if(statusHeight>0.dp).55f else 1f),topEnd to Color.White,bottom to Color.White,bottomEnd to Color.Transparent,1f to Color.Transparent),blendMode=BlendMode.DstIn)
        }
    }
}
