package com.example.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.example.ui.theme.ObsidianVoid
import com.example.ui.theme.SilkWhite
import com.vanimusic.lampa.offline.Art
import com.vanimusic.lampa.offline.art

// Gemini artwork surface, backed by the original Cinema engine's validated
// artwork cache/proxy (including webart tokens). No second image network stack.
@Composable
fun CinemaArtworkImage(
    imageUrl: String,
    title: String,
    accentColorHex: Long,
    contentDescription: String?,
    modifier: Modifier = Modifier,
    showFallbackTitle: Boolean = true
) {
    Box(modifier.background(Brush.linearGradient(listOf(
        Color(accentColorHex).copy(alpha=.55f),MaterialTheme.colorScheme.surfaceVariant,ObsidianVoid
    )))){
        Art(art(imageUrl),Modifier.fillMaxSize()){
            if(showFallbackTitle)Box(Modifier.fillMaxSize().padding(14.dp),contentAlignment=Alignment.BottomStart){
                Text(title,style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.Bold),
                    color=SilkWhite.copy(alpha=.92f),maxLines=2,overflow=TextOverflow.Ellipsis)
            }
        }
    }
}
