package com.example.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.model.GenreFilter
import com.example.model.MediaItem
import com.example.ui.components.CinemaContentRail
import com.example.ui.components.GenreFilterStrip
import com.example.ui.components.HeroCarousel
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid

@Composable
fun HomeScreen(
    state: androidx.compose.foundation.lazy.LazyListState,
    modifier: Modifier = Modifier,
    heroContent: @Composable () -> Unit,
    genreContent: @Composable () -> Unit,
    railsContent: androidx.compose.foundation.lazy.LazyListScope.() -> Unit
) {
    val tokens = LocalCinemaTokens.current

    LazyColumn(
        state = state,
        modifier = modifier
            .fillMaxSize()
            .background(ObsidianVoid),
        contentPadding = PaddingValues(bottom = if (tokens.isTvLayout) 48.dp else 112.dp)
    ) {
        item(key = "home-header") {
            Column {
                heroContent()
                Spacer(modifier=Modifier.height(6.dp))
                genreContent()
                Spacer(modifier=Modifier.height(4.dp))
            }
        }
        railsContent()
    }
}
