package com.example.ui.screens

import android.content.Intent
import android.net.Uri
import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable fun ServicesScreen(content: androidx.compose.foundation.lazy.LazyListScope.() -> Unit) {
    val tokens = LocalCinemaTokens.current
    LazyColumn(Modifier.fillMaxSize().background(ObsidianVoid), contentPadding = PaddingValues(start=tokens.screenHorizontalPadding, end=tokens.screenHorizontalPadding, top=18.dp, bottom=120.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { Text("Сервисы", style=MaterialTheme.typography.headlineMedium) }
        content()
    }
}
