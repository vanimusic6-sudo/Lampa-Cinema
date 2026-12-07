package com.example.ui.components

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.data.CapsuleTrailerRepository
import com.example.data.TrailerCandidate
import com.example.model.MediaItem
import kotlinx.coroutines.CancellationException

@Composable
fun CapsuleTrailerDialog(item:MediaItem,onDismiss:()->Unit){
    val context=LocalContext.current
    var loading by remember(item.id){mutableStateOf(true)}
    var candidates by remember(item.id){mutableStateOf<List<TrailerCandidate>>(emptyList())}
    var attempt by remember(item.id){mutableIntStateOf(0)}
    LaunchedEffect(item.id,item.trailerUrl,attempt){
        loading=true
        try{candidates=CapsuleTrailerRepository.search(item)}
        catch(e:CancellationException){throw e}catch(_:Exception){candidates=emptyList()}
        finally{loading=false}
    }
    AlertDialog(onDismissRequest=onDismiss,title={Text("Capsule Trailer")},text={
        Column(verticalArrangement=Arrangement.spacedBy(10.dp)){
            Text(item.title,style=MaterialTheme.typography.bodyMedium,maxLines=2,overflow=TextOverflow.Ellipsis)
            if(loading){LinearProgressIndicator(Modifier.fillMaxWidth());Text("Ищем трейлеры…")}
            else if(candidates.isEmpty()){Text("Подходящие трейлеры не найдены. Попробуйте ещё раз.")}
            else LazyColumn(Modifier.heightIn(max=360.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                items(candidates,key={it.url}){trailer->
                    Surface(onClick={
                        runCatching{context.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(trailer.url)))}
                            .onFailure{android.widget.Toast.makeText(context,"Не удалось открыть видео",android.widget.Toast.LENGTH_SHORT).show()}
                    },shape=RoundedCornerShape(14.dp),color=MaterialTheme.colorScheme.surfaceVariant){
                        Column(Modifier.fillMaxWidth().padding(14.dp),verticalArrangement=Arrangement.spacedBy(5.dp)){
                            Text(trailer.title,style=MaterialTheme.typography.titleMedium,maxLines=3,overflow=TextOverflow.Ellipsis)
                            Text(trailer.provider+if(trailer.duration>0)" · "+(trailer.duration/60)+":"+String.format("%02d",trailer.duration%60) else "",style=MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        }
    },confirmButton={if(!loading&&candidates.isEmpty())TextButton(onClick={attempt++}){Text("Повторить")}else TextButton(onClick=onDismiss){Text("Закрыть")}},dismissButton={if(!loading&&candidates.isEmpty())TextButton(onClick=onDismiss){Text("Закрыть")}})
}
