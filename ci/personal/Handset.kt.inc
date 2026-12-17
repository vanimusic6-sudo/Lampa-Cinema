
@Composable
private fun ProfileCatalog(tab:Int, onOpenMeta:(MetaPreview)->Unit) {
    val progress by com.nuvio.app.features.watchprogress.WatchProgressRepository.uiState.collectAsState()
    val library by com.nuvio.app.features.library.LibraryRepository.uiState.collectAsState()
    LaunchedEffect(tab) {
        if(tab==3) com.nuvio.app.features.library.LibraryRepository.ensureLoaded()
        else com.nuvio.app.features.watchprogress.WatchProgressRepository.ensureLoaded()
    }
    // Build the list outside composition on large synced profiles. Reset it before switching sources.
    val input = if(tab==3) library.items else progress.entries
    val cards by key(tab,input,progress.hiddenContentIds) {
        produceState<List<MetaPreview>?>(null) {
            value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
                if (tab==3) library.items.sortedByDescending { it.savedAtEpochMs }
                    .distinctBy { it.type to it.id }.map { it.toMetaPreview() }
                else progress.entries.sortedByDescending { it.lastUpdatedEpochMs }
                    .filter { it.parentMetaId.isNotBlank() && it.parentMetaType.isNotBlank() }
                    .distinctBy { it.parentMetaType to it.parentMetaId }
                    .filter { tab==1 || (!it.isEffectivelyCompleted && it.parentMetaId !in progress.hiddenContentIds &&
                        (it.progressFraction>0f || it.lastPositionMs>0L)) }
                    .map { entry ->
                        val detail=buildList {
                            entry.episodeNumber?.let { add("S${entry.seasonNumber ?: 1} E$it") }
                            if(entry.isEffectivelyCompleted) add("✓")
                            else if(entry.progressFraction>0f) add("${(entry.progressFraction*100f).toInt()}%")
                        }.joinToString(" · ")
                        MetaPreview(id=entry.parentMetaId,type=entry.parentMetaType,name=entry.title,
                            poster=entry.poster ?: entry.background,banner=entry.background,
                            logo=entry.logo,releaseInfo=detail.takeIf { it.isNotEmpty() })
                    }
            }
        }
    }
    val titles=cards
    if(titles.isNullOrEmpty()) {
        val waiting=titles==null || tab==3 && library.isLoading
        Text(stringResource(if(waiting) Res.string.pcore_curated_loading else Res.string.pcore_personal_empty),
            color=Color.White.copy(alpha=0.76f),modifier=Modifier.padding(18.dp))
        return
    }
    val grid=key(tab) { androidx.compose.foundation.lazy.grid.rememberLazyGridState() }
    androidx.compose.foundation.lazy.grid.LazyVerticalGrid(
        columns=androidx.compose.foundation.lazy.grid.GridCells.Adaptive(100.dp),
        state=grid,modifier=Modifier.fillMaxSize(),
        contentPadding=PaddingValues(12.dp),horizontalArrangement=Arrangement.spacedBy(10.dp),
        verticalArrangement=Arrangement.spacedBy(15.dp)
    ) {
        items(count=titles.size,key={ i -> titles[i].type + ":" + titles[i].id }) { i ->
            val card=titles[i]
            ProviderPoster(card) { onOpenMeta(card) }
        }
    }
}
