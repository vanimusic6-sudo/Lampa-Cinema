package com.vanimusic.cinema

import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.enableEdgeToEdge
import androidx.activity.SystemBarStyle
import androidx.compose.runtime.*
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class CinemaActivity:ComponentActivity(){
 private lateinit var prefs:android.content.SharedPreferences
 private val downloader by lazy{getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager}
 private var catalog by mutableStateOf(Catalog(emptyList(),"Не подключён"))
 private var local by mutableStateOf<List<Movie>>(emptyList())
 private var favorites by mutableStateOf<Set<String>>(emptySet())
 private var transfers by mutableStateOf<List<Transfer>>(emptyList())
 private var notice by mutableStateOf("")
 private var loading by mutableStateOf(false)
 private var motion by mutableStateOf(true)
 private val openCatalog=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
  if(uri!=null) lifecycleScope.launch{
   loading=true
   try{
    val pair=withContext(Dispatchers.IO){
     val raw=contentResolver.openInputStream(uri)?.bufferedReader()?.use{r->
      val buffer=CharArray(8192);val out=StringBuilder();while(true){val n=r.read(buffer);if(n<0)break;require(out.length+n<=2_000_000){"Каталог слишком большой"};out.append(buffer,0,n)};out.toString()
     }?:error("Не удалось открыть документ")
     val parsed=CatalogCodec.parse(raw)
     val target=File(filesDir,"catalog-v1.json")
     val atomic=android.util.AtomicFile(target);val out=atomic.startWrite()
     try{out.write(raw.toByteArray(Charsets.UTF_8));atomic.finishWrite(out)}catch(e:Exception){atomic.failWrite(out);throw e}
     parsed
    }
    catalog=pair;notice="Каталог обновлён: ${pair.movies.size}"
   }catch(e:Exception){notice="Не удалось импортировать каталог: ${e.message?.take(100)?:"ошибка формата"}"}finally{loading=false}
  }
 }
 private val openVideo=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
  if(uri!=null)try{
   contentResolver.takePersistableUriPermission(uri,android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION)
   var title="Локальное видео"
   contentResolver.query(uri,arrayOf(android.provider.OpenableColumns.DISPLAY_NAME),null,null,null)?.use{c->if(c.moveToFirst())title=c.getString(0)?.take(300)?:title}
   val entry=Movie("local-"+uri.toString().hashCode().toUInt(),title,"","Локальное видео","","","",false,emptyList(),emptyList(),uri.toString())
   local=(listOf(entry)+local).distinctBy{it.localUri}
   prefs.edit().putString("local",JSONArray(local.map{JSONObject().put("id",it.id).put("title",it.title).put("uri",it.localUri)}).toString()).apply()
   notice="Видео добавлено"
  }catch(e:Exception){notice="Нет доступа к выбранному файлу"}
 }
 override fun onCreate(savedInstanceState:Bundle?){
  super.onCreate(savedInstanceState)
  enableEdgeToEdge(statusBarStyle=SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),navigationBarStyle=SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
  prefs=getSharedPreferences("cinema-standalone-v1",MODE_PRIVATE)
  favorites=prefs.getStringSet("favorites",emptySet())?.toSet()?:emptySet()
  motion=prefs.getBoolean("motion",true)
  local=runCatching{val a=JSONArray(prefs.getString("local","[]"));(0 until a.length()).mapNotNull{i->a.optJSONObject(i)?.let{o->Movie(o.optString("id"),o.optString("title"),"","Локальное видео","","","",false,emptyList(),emptyList(),o.optString("uri"))}}}.getOrDefault(emptyList())
  transfers=runCatching{val a=JSONArray(prefs.getString("transfers","[]"));(0 until a.length()).mapNotNull{i->a.optJSONObject(i)?.let{o->Transfer(o.optLong("id"),o.optString("title"),o.optInt("quality"))}}}.getOrDefault(emptyList())
  lifecycleScope.launch{
   val restored=withContext(Dispatchers.IO){runCatching{val file=File(filesDir,"catalog-v1.json");if(file.isFile&&file.length()<=8_000_000)CatalogCodec.parse(file.readText())else null}.getOrNull()}
   if(restored!=null)catalog=restored
  }
  val fixture=BuildConfig.DEBUG&&intent.getBooleanExtra("fixture",false)
  val initial=if(fixture)intent.getStringExtra("screen") else null
  val forceTv=fixture&&intent.getBooleanExtra("tv",false)
  setContent {
   LaunchedEffect(transfers.map{it.id}){
    while(transfers.isNotEmpty()){
     refreshTransfers()
     kotlinx.coroutines.delay(1500)
    }
   }
   CinemaRoot(if(fixture)PreviewCatalog else catalog,local,favorites,transfers,notice,loading,motion,initial,forceTv,
    onImport={openCatalog.launch(arrayOf("application/json","text/plain","application/octet-stream"))},
    onLocal={openVideo.launch(arrayOf("video/*"))},onFavorite=::favorite,onDownload=::download,onRemove=::removeTransfer,
    onMotion={motion=it;prefs.edit().putBoolean("motion",it).apply()},onDismissNotice={notice=""})
  }
 }
 private fun favorite(id:String){
  favorites=if(id in favorites)favorites-id else favorites+id
  prefs.edit().putStringSet("favorites",favorites).apply()
 }
 private fun saveTransfers(){prefs.edit().putString("transfers",JSONArray(transfers.map{JSONObject().put("id",it.id).put("title",it.title).put("quality",it.quality)}).toString()).apply()}
 private fun download(title:String,stream:Stream){
  if(!stream.downloadable||stream.mime!="video/mp4"||https(stream.url).isBlank()){notice="Для загрузки необходим доступный MP4";return}
  try{
   val request=DownloadManager.Request(Uri.parse(stream.url)).setTitle(title.take(160)).setMimeType("video/mp4")
    .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
    .setDestinationInExternalFilesDir(this,Environment.DIRECTORY_MOVIES,"cinema-${java.util.UUID.randomUUID()}.mp4")
   val id=downloader.enqueue(request)
   transfers=listOf(Transfer(id,title,stream.quality))+transfers
   saveTransfers();notice="Загрузка добавлена"
  }catch(e:Exception){notice="Не удалось начать загрузку"}
 }
 private fun removeTransfer(id:Long){
  runCatching{downloader.remove(id)}
  transfers=transfers.filterNot{it.id==id};saveTransfers()
 }
 private suspend fun refreshTransfers(){
  val snapshot=transfers
  val updated=withContext(Dispatchers.IO){snapshot.map{item->
   runCatching{
    downloader.query(DownloadManager.Query().setFilterById(item.id))?.use{c->
     if(!c.moveToFirst())item.copy(state=DownloadManager.STATUS_FAILED) else {
      val status=c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS))
      val done=c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR))
      val total=c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES))
      item.copy(state=status,progress=if(total>0)(done.toDouble()/total).toFloat().coerceIn(0f,1f)else 0f,uri=if(status==DownloadManager.STATUS_SUCCESSFUL)downloader.getUriForDownloadedFile(item.id)?.toString().orEmpty()else "")
     }
    }?:item
   }.getOrDefault(item)
  }}
  val indexed=updated.associateBy{it.id}
  transfers=transfers.map{indexed[it.id]?:it}
 }
}

internal val PreviewCatalog=Catalog(listOf(
 Movie("p1","За пределами света","2026","Научная фантастика · 2 ч 8 мин","На краю известного мира экспедиция обнаруживает сигнал, который меняет её путь.","","",false,listOf(Stream("preview","Дубляж",1080,"https://example.invalid/preview.mp4","video/mp4",true)),emptyList(),fixture=true),
 Movie("p2","Город после полуночи","2025","Триллер","История ночного города.","","",true,emptyList(),(1..8).map{Episode("ep$it",1,it,"Эпизод $it",it<7,emptyList())},fixture=true),
 Movie("p3","Океан между нами","2024","Драма","","","",false,emptyList(),emptyList(),fixture=true),
 Movie("p4","Дорога, которая ведёт к самому далёкому горизонту","2026","Приключения","","","",false,emptyList(),emptyList(),fixture=true),
 Movie("p5","Тихие звёзды","2025","Фантастика","","","",false,emptyList(),emptyList(),fixture=true)
),"Демонстрационные данные для тестов")
