private data class ShelfStyle(val tint: Color, val icon: String)

private fun shelfStyle(entry: ProviderShelf): ShelfStyle {
    val text = (entry.genre.orEmpty() + " " + entry.title + " " + entry.provider).lowercase()
    fun matches(vararg names: String) = names.any { text.contains(it) }
    return when {
        matches("ужас","horror","триллер","thriller") -> ShelfStyle(Color(0xFF591F34), "🌘")
        matches("фантаст","sci-fi","science fiction","фэнтези") -> ShelfStyle(Color(0xFF373077), "🪐")
        matches("комеди","comedy","юмор") -> ShelfStyle(Color(0xFF81421B), "🎭")
        matches("анимац","animation","мульт","anime") -> ShelfStyle(Color(0xFF135D61), "✨")
        matches("детектив","криминал","mystery","crime") -> ShelfStyle(Color(0xFF1B3F5E), "🔎")
        matches("боевик","action","приключен") -> ShelfStyle(Color(0xFF7A302B), "⚡")
        matches("романт","драма","drama","romance") -> ShelfStyle(Color(0xFF722E54), "🎭")
        matches("лучш","рейтинг","top","best") -> ShelfStyle(Color(0xFF72521F), "🏆")
        matches("новы","премьер","new","latest") -> ShelfStyle(Color(0xFF20547A), "✨")
        matches("популяр","popular","trending") -> ShelfStyle(Color(0xFF743145), "🔥")
        matches("netflix") -> ShelfStyle(Color(0xFF831925), "🎬")
        matches("кинопоиск") -> ShelfStyle(Color(0xFF8F3E16), "🎬")
        else -> if (entry.type == "movie") ShelfStyle(Color(0xFF394578), "🎬")
            else ShelfStyle(Color(0xFF1B5750), "📺")
    }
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
    ART_CONTEXT
    val imageModel = remember(url) { ART_MODEL }
    val shape = androidx.compose.foundation.shape.RoundedCornerShape(RADIUS.dp)
    var focused by remember { mutableStateOf(false) }
    val heading = entry.title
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
            0.0f to style.tint.copy(alpha = 0.78f),
            0.34f to style.tint.copy(alpha = 0.58f),
            0.64f to style.tint.copy(alpha = 0.18f),
            0.93f to Color.Transparent)))
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(
            0f to Color.Transparent, 0.55f to Color.Black.copy(alpha = 0.07f),
            1f to Color.Black.copy(alpha = 0.69f))))
        Column(Modifier.fillMaxWidth(0.76f).padding(PAD.dp),
            verticalArrangement = Arrangement.Center) {
            Text(heading, color = Color.White, fontSize = TITLE.sp, lineHeight = LINE.sp,
                fontWeight = androidx.compose.ui.text.font.FontWeight.Bold, maxLines = 2,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
        }
    }
}
