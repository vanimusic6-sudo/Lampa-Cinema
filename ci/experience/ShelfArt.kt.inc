@Composable
private fun ShelfArt(entry: ProviderShelf, page: ProviderPage?, modifier: Modifier, onClick: () -> Unit) {
    val urls = remember(page?.items, entry.key) {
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
    val shelfBackground = androidx.compose.material3.MaterialTheme.colorScheme.background
    var focused by remember(entry.key) { mutableStateOf(false) }
    val lift = androidx.compose.animation.core.animateFloatAsState(
        targetValue = if (focused) 1.034f else 1f,
        animationSpec = androidx.compose.animation.core.tween(if (focused) 155 else 120),
        label = "shelfLift"
    )
    val heading = entry.title

    Box(
        modifier.heightIn(min = HEIGHT.dp)
            .graphicsLayer {
                scaleX = lift.value
                scaleY = lift.value
            }
            .clip(shape)
            .background(shelfBackground)
            .border(
                if (focused) 2.dp else 1.dp,
                if (focused) Color.White else Color.White.copy(alpha = 0.08f),
                shape
            )
            .onFocusChanged { focused = it.isFocused }
            .clickable(onClick = onClick)
    ) {
        if (url != null) {
            key(url) {
                coil3.compose.AsyncImage(
                    model = imageModel,
                    contentDescription = null,
                    modifier = Modifier.matchParentSize(),
                    alignment = androidx.compose.ui.Alignment.Center,
                    contentScale = ContentScale.Crop,
                    onError = { if (urls.getOrNull(cover) == url) cover++ }
                )
            }
        }
        Box(
            Modifier.matchParentSize().background(
                Brush.horizontalGradient(
                    0f to shelfBackground.copy(alpha = 0.95f),
                    0.34f to shelfBackground.copy(alpha = 0.75f),
                    0.64f to shelfBackground.copy(alpha = 0.30f),
                    0.93f to Color.Transparent
                )
            )
        )
        Box(
            Modifier.matchParentSize().background(
                Brush.verticalGradient(
                    0f to Color.Transparent,
                    0.55f to Color.Black.copy(alpha = 0.07f),
                    1f to Color.Black.copy(alpha = 0.54f)
                )
            )
        )
        Column(
            Modifier.fillMaxWidth(0.76f).padding(PAD.dp),
            verticalArrangement = Arrangement.Center
        ) {
            Text(
                heading,
                color = Color.White,
                fontSize = TITLE.sp,
                lineHeight = LINE.sp,
                fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold,
                maxLines = 2,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis
            )
        }
    }
}
