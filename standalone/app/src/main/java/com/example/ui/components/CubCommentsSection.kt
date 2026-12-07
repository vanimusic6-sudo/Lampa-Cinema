package com.example.ui.components

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.data.LampaNetworkClient
import com.example.model.MediaItem
import com.example.model.MediaType
import org.json.JSONObject
import kotlinx.coroutines.CancellationException

private data class CubComment(val id:String,val text:String,val liked:Int)
@Composable
fun CubCommentsSection(item:MediaItem){
    var expanded by remember(item.id){mutableStateOf(false)}
    var loading by remember(item.id){mutableStateOf(false)}
    var failed by remember(item.id){mutableStateOf(false)}
    var comments by remember(item.id){mutableStateOf<List<CubComment>>(emptyList())}
    var page by remember(item.id){mutableIntStateOf(1)}
    var retry by remember(item.id){mutableIntStateOf(0)}
    var end by remember(item.id){mutableStateOf(false)}
    LaunchedEffect(item.id,expanded,page,retry){
        if(!expanded)return@LaunchedEffect
        loading=true;failed=false
        try{
            val id=item.id.substringAfterLast('_').toIntOrNull()?.takeIf{it>0}?:error("id")
            val kind=if(item.mediaType==MediaType.MOVIE)"movie" else "tv"
            val raw=LampaNetworkClient.fetchText("https://cub.red/api/discuss/get/"+kind+"_"+id+"/"+page+"/ru",timeoutMs=5500L).getOrThrow().body
            val rows=JSONObject(raw).optJSONArray("results")?:error("schema")
            val batch=(0 until minOf(rows.length(),50)).mapNotNull{i->
                val row=rows.optJSONObject(i)?:return@mapNotNull null
                val text=row.optString("comment").ifBlank{row.optString("text")}.take(3000)
                if(text.isBlank()||text=="null")null else CubComment(row.optString("id").ifBlank{"$page-$i"},text,row.optInt("liked"))
            }
            val next=(comments+batch).distinctBy{it.id}
            end=next.size==comments.size||batch.isEmpty()
            comments=next
        }catch(e:CancellationException){throw e}catch(_:Exception){failed=true}
        finally{loading=false}
    }
    Column(Modifier.fillMaxWidth().padding(horizontal=18.dp,vertical=12.dp),verticalArrangement=Arrangement.spacedBy(10.dp)){
        Text("Комментарии CUB",style=MaterialTheme.typography.titleLarge)
        if(!expanded)OutlinedButton(onClick={expanded=true}){Text("Показать комментарии")}
        else {
            if(loading)LinearProgressIndicator(Modifier.fillMaxWidth())
            if(comments.isNotEmpty())LazyRow(horizontalArrangement=Arrangement.spacedBy(10.dp)){
                items(comments,key={it.id}){comment->
                    var full by remember(comment.id){mutableStateOf(false)}
                    Surface(onClick={full=!full},shape=RoundedCornerShape(18.dp),color=MaterialTheme.colorScheme.surfaceVariant){
                        Column(Modifier.width(242.dp).padding(14.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                            Text(comment.text,maxLines=if(full)Int.MAX_VALUE else 5,overflow=TextOverflow.Ellipsis,style=MaterialTheme.typography.bodyMedium)
                            Text("Оценка: "+comment.liked,style=MaterialTheme.typography.labelSmall)
                        }
                    }
                }
            }
            if(failed)OutlinedButton(onClick={retry++}){Text("Не удалось загрузить · повторить")}
            else if(!loading&&comments.isEmpty())Text("Комментарии не найдены",color=MaterialTheme.colorScheme.onSurfaceVariant)
            else if(!loading&&!end)TextButton(onClick={page++}){Text("Ещё комментарии")}
        }
    }
}
