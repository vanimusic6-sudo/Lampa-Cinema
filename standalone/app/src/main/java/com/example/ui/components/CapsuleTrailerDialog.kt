package com.example.ui.components

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.data.CapsuleTrailerRepository
import com.example.data.NativeTrailerResolver
import com.example.data.NativeTrailerStream
import com.example.data.TrailerCandidate
import com.example.model.MediaItem
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
fun CapsuleTrailerDialog(item: MediaItem, onPlay: (TrailerCandidate, NativeTrailerStream) -> Unit, onDismiss: () -> Unit) {
    var loading by remember(item.id) { mutableStateOf(true) }
    var candidates by remember(item.id) { mutableStateOf<List<TrailerCandidate>>(emptyList()) }
    var attempt by remember(item.id) { mutableIntStateOf(0) }
    var selected by remember(item.id) { mutableStateOf<TrailerCandidate?>(null) }
    var failed by remember(item.id) { mutableStateOf<String?>(null) }
    val latestPlay by rememberUpdatedState(onPlay)
    LaunchedEffect(item.id, item.trailerUrl, attempt) {
        loading = true
        try {
            candidates = withContext(Dispatchers.Default) { CapsuleTrailerRepository.search(item) }
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { candidates = emptyList() }
        finally { loading = false }
    }
    LaunchedEffect(item.id, selected) {
        val candidate = selected ?: return@LaunchedEffect
        failed = null
        try {
            val stream = NativeTrailerResolver.resolve(candidate)
            if (stream != null) latestPlay(candidate, stream)
            else failed = "Источник не предоставил совместимый видеопоток. Выберите другой трейлер."
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { failed = "Не удалось получить видеопоток. Попробуйте ещё раз." }
        finally { selected = null }
    }
    AlertDialog(onDismissRequest = onDismiss, title = { Text("Capsule Trailer") }, text = {
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(item.title, style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (loading || selected != null) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Text(if (loading) "Ищем трейлеры…" else "Подготавливаем видео…")
            }
            failed?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            if (!loading && candidates.isEmpty()) Text("Подходящие трейлеры не найдены.")
            else LazyColumn(Modifier.heightIn(max = 360.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(candidates, key = { it.url }) { trailer ->
                    val nativeSupported = trailer.provider in setOf("OK.ru", "Дзен")
                    Surface(
                        onClick = { selected = trailer },
                        enabled = nativeSupported && selected == null,
                        shape = RoundedCornerShape(14.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant
                    ) {
                        Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                            Text(trailer.title, style = MaterialTheme.typography.titleMedium, maxLines = 3, overflow = TextOverflow.Ellipsis)
                            Text(trailer.provider + if (trailer.duration > 0) " · " + (trailer.duration/60) + ":" + String.format("%02d",trailer.duration%60) else "", style = MaterialTheme.typography.bodySmall)
                            if (!nativeSupported) Text("Нативное воспроизведение недоступно", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }, confirmButton = {
        if (!loading && candidates.isEmpty()) TextButton(onClick = { attempt++ }) { Text("Повторить") }
        else TextButton(onClick = onDismiss) { Text("Закрыть") }
    }, dismissButton = { if (!loading && candidates.isEmpty()) TextButton(onClick = onDismiss) { Text("Закрыть") } })
}
