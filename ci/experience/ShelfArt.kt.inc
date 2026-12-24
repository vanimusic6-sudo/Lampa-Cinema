@Composable
private fun ShelfArt(entry: ProviderShelf, page: ProviderPage?, modifier: Modifier, onClick: () -> Unit) {
    val urls = remember(page,entry.key) {
        val cards = page?.items.orEmpty().take(12)
        val offset = (entry.key.hashCode() and Int.MAX_VALUE) % cards.size.coerceAtLeast(1)
        (cards.drop(offset) + cards.take(offset)).flatMap { card ->
            listOfNotNull(ART_FIELDS)
        }.filter { it.isNotBlank() }.distinct().take(12)
    }
    var cover by remember(urls) { mutableIntStateOf(0) }
    val url = urls.getOrNull(cover)
    val context = coil3.compose.LocalPlatformContext.current
    val imageModel = remember(url, context) { coil3.request.ImageRequest.Builder(context).data(url).crossfade(180)
        .memoryCachePolicy(coil3.request.CachePolicy.ENABLED)
        .diskCachePolicy(coil3.request.CachePolicy.ENABLED).build() }
    val shape = androidx.compose.foundation.shape.RoundedCornerShape(RADIUS.dp)
    val shelfBackground = androidx.compose.material3.MaterialTheme.colorScheme.background
    var focused by remember { mutableStateOf(false) }
    val focusBorder by androidx.compose.animation.core.animateDpAsState(
        targetValue = if (focused) 2.dp else 1.dp,
        animationSpec = androidx.compose.animation.core.tween(durationMillis = 180),
        label = "shelf-focus-border"
    )
    val interactionSource = remember { androidx.compose.foundation.interaction.MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()
    val cardScale by androidx.compose.animation.core.animateFloatAsState(
        targetValue = if (pressed) 0.985f else if (focused) 1.012f else 1f,
        animationSpec = androidx.compose.animation.core.tween(durationMillis = 170),
        label = "shelf-card-scale"
    )
    val heading = entry.title
    Box(modifier.heightIn(min = HEIGHT.dp).clip(shape).background(shelfBackground)
        .border(focusBorder, if (focused) Color.White else Color.White.copy(alpha = 0.14f), shape)
        .onFocusChanged { focused = it.isFocused }
        .graphicsLayer { scaleX = cardScale; scaleY = cardScale }
        .clickable(interactionSource = interactionSource, indication = null, onClick = onClick)) {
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
            0.0f to shelfBackground.copy(alpha = 0.78f),
            0.34f to shelfBackground.copy(alpha = 0.58f),
            0.64f to shelfBackground.copy(alpha = 0.18f),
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
