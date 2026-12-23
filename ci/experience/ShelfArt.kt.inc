private data class ShelfStyle(val tint: Color, val icon: String)

private fun shelfStyle(entry: ProviderShelf): ShelfStyle {
    // One coherent graphite/indigo surface across every shelf. The artwork
    // supplies the color; the overlay only protects text contrast.
    val text = (entry.genre.orEmpty() + " " + entry.title + " " + entry.provider).lowercase()
    val icon = when {
        listOf("ужас","horror","триллер","thriller").any(text::contains) -> "🌘"
        listOf("фантаст","sci-fi","science fiction","фэнтези").any(text::contains) -> "🪐"
        listOf("комеди","comedy","юмор").any(text::contains) -> "🎭"
        listOf("анимац","animation","мульт","anime").any(text::contains) -> "✨"
        listOf("детектив","криминал","mystery","crime").any(text::contains) -> "🔎"
        listOf("боевик","action","приключен").any(text::contains) -> "⚡"
        listOf("лучш","рейтинг","top","best").any(text::contains) -> "🏆"
        listOf("популяр","popular","trending").any(text::contains) -> "🔥"
        else -> if (entry.type == "movie") "🎬" else "📺"
    }
    return ShelfStyle(Color(0xFF293247), icon)
}

@Composable
private fun ShelfArt(entry: ProviderShelf, page: ProviderPage?, modifier: Modifier, onClick: () -> Unit) {
    val style = remember(entry.key) { shelfStyle(entry) }
    val urls = remember(page,entry.key) {
        val cards = page?.items.orEmpty().take(12)
        val offset = (entry.key.hashCode() and Int.MAX_VALUE) % cards.size.coerceAtLeast(1)
        (cards.drop(offset) + cards.take(offset)).flatMap { card ->
            listOfNotNull(ART_FIELDS)
        }.filter { it.isNotBlank() }.distinct().take(5)
    }
    var cover by remember(urls) { mutableIntStateOf(0) }
    val url = urls.getOrNull(cover)
    val imageModel = remember(url) { ART_MODEL }
    val shape = androidx.compose.foundation.shape.RoundedCornerShape(RADIUS.dp)
    var focused by remember { mutableStateOf(false) }
    val media = stringResource(if (entry.type == "movie") RESOURCE.string.pcore_provider_movie else RESOURCE.string.pcore_provider_series)
    val genre = entry.genre?.trim()?.takeIf { it.isNotEmpty() && it.toIntOrNull() == null }
    val heading = genre ?: entry.title
    val line = if (genre != null && entry.title != genre) entry.title else entry.provider
    Box(modifier.heightIn(min = HEIGHT.dp).clip(shape).background(style.tint)
        .border(if (focused) 3.dp else 1.dp, if (focused) Color.White else Color.White.copy(alpha = 0.14f), shape)
        .onFocusChanged { focused = it.isFocused }
        .clickable(onClick = onClick)) {
        if (url != null) {
            ProviderPreviewArt(url,Modifier.matchParentSize())
            key(url) {
                coil3.compose.AsyncImage(model = imageModel, contentDescription = null,
                    modifier = Modifier.matchParentSize().padding(start = ART_START.dp),
                    alignment = androidx.compose.ui.Alignment.Center, contentScale = ContentScale.Crop,
                    onError = { if (urls.getOrNull(cover) == url) cover++ })
            }
        }
        Box(Modifier.matchParentSize().background(Brush.horizontalGradient(
            0.0f to style.tint.copy(alpha = 0.84f),
            0.34f to style.tint.copy(alpha = 0.70f),
            0.64f to style.tint.copy(alpha = 0.24f),
            0.93f to Color.Transparent)))
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(
            0f to Color.Transparent, 0.55f to Color.Black.copy(alpha = 0.07f),
            1f to Color.Black.copy(alpha = 0.69f))))
        Column(Modifier.fillMaxWidth(0.76f).padding(PAD.dp)) {
            Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                Text(style.icon, fontSize = ICON.sp, color = Color.White)
                Text(media, color = Color.White.copy(alpha = 0.93f),
                    style = MaterialTheme.typography.labelLarge, maxLines = 1,
                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
            }
            Spacer(Modifier.height(GAP.dp))
            Text(heading, color = Color.White, fontSize = TITLE.sp, lineHeight = LINE.sp,
                fontWeight = androidx.compose.ui.text.font.FontWeight.Bold, maxLines = 2,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
            Spacer(Modifier.height(4.dp))
            Text(line, color = Color.White.copy(alpha = 0.80f), style = MaterialTheme.typography.bodySmall,
                maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
        }
    }
}
