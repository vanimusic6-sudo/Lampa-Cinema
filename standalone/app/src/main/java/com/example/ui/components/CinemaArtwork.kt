package com.example.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import coil.request.ImageRequest
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite

@Composable
fun CinemaArtworkImage(
    imageUrl: String,
    title: String,
    accentColorHex: Long,
    contentDescription: String?,
    modifier: Modifier = Modifier,
    showFallbackTitle: Boolean = true
) {
    var loadFailed by remember(imageUrl) { mutableStateOf(false) }
    var activeUrl by remember(imageUrl){mutableStateOf(imageUrl)}
    val accent = Color(accentColorHex)

    Box(
        modifier = modifier.background(
            Brush.linearGradient(
                colors = listOf(
                    accent.copy(alpha = 0.55f),
                    MaterialTheme.colorScheme.surfaceVariant,
                    ObsidianVoid
                )
            )
        )
    ) {
        if (imageUrl.isNotBlank() && !loadFailed) {
            AsyncImage(
                model = ImageRequest.Builder(LocalContext.current)
                    .data(activeUrl)
                    .crossfade(if(com.example.ui.theme.LocalCinemaTokens.current.reduceMotion)0 else 120)
                    .build(),
                contentDescription = contentDescription,
                contentScale = ContentScale.Crop,
                onError = {
                    val host=runCatching{java.net.URI(activeUrl).host}.getOrNull()
                    val alternate=when(host){"imagetmdb.com"->activeUrl.replace("https://imagetmdb.com/","https://image.tmdb.org/");"image.tmdb.org"->activeUrl.replace("https://image.tmdb.org/","https://imagetmdb.com/");else->activeUrl}
                    if(activeUrl==imageUrl&&alternate!=activeUrl)activeUrl=alternate else loadFailed=true
                },
                modifier = Modifier.fillMaxSize()
            )
        } else if (showFallbackTitle) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(14.dp),
                contentAlignment = Alignment.BottomStart
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold),
                    color = SilkWhite.copy(alpha = 0.92f),
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}
